# -*- coding: utf-8 -*-
import logging
import json
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)

class WebPushSubscription(models.Model):
    _name = "web.push.subscription"
    _description = "Web Push Subscription"
    _order = "active desc, last_seen desc, id desc"

    user_id = fields.Many2one("res.users", required=True, ondelete="cascade", index=True)
    active = fields.Boolean(default=True, index=True)
    last_seen = fields.Datetime(index=True)

    endpoint = fields.Char(required=True, index=True)
    p256dh = fields.Char(string="p256dh", required=True)
    auth = fields.Char(string="auth", required=True)

    browser = fields.Char()
    user_agent = fields.Char()

    _sql_constraints = [
        ("endpoint_uniq", "unique(endpoint)", "This endpoint is already registered."),
    ]

    @api.model
    def _check_self_user(self, user_id):
        if not self.env.user.has_group("base.group_system") and self.env.user.id != user_id:
            raise AccessError(_("You can only manage your own subscriptions."))

    @api.model
    def register_from_browser(self, payload):
        if not payload:
            raise UserError(_("Empty payload"))

        user_id = self.env.user.id
        self._check_self_user(user_id)

        endpoint = (payload.get("endpoint") or "").strip()
        keys = payload.get("keys") or {}
        p256dh = (keys.get("p256dh") or "").strip()
        auth = (keys.get("auth") or "").strip()

        if not endpoint or not p256dh or not auth:
            raise UserError(_("Invalid subscription payload (missing endpoint/keys)."))

        vals = {
            "user_id": user_id,
            "endpoint": endpoint,
            "p256dh": p256dh,
            "auth": auth,
            "active": True,
            "last_seen": fields.Datetime.now(),
            "user_agent": payload.get("user_agent"),
            "browser": payload.get("browser"),
        }

        sub = self.search([("endpoint", "=", endpoint)], limit=1)
        if sub:
            if sub.user_id.id != user_id:
                sub.write({"active": False})
                sub = self.create(vals)
            else:
                sub.write(vals)
        else:
            sub = self.create(vals)

        return {"id": sub.id, "active": sub.active}

    @api.model
    def deactivate_current_browser(self, endpoint):
        user_id = self.env.user.id
        self._check_self_user(user_id)
        if not endpoint:
            return False
        sub = self.search([("user_id", "=", user_id), ("endpoint", "=", endpoint)], limit=1)
        if sub:
            sub.write({"active": False})
            return True
        return False

    @api.model
    def get_vapid_public_key(self):
        return self.env["ir.config_parameter"].sudo().get_param("web_push_notify.vapid_public_key") or ""

    # --- NEW: SENDING LOGIC ---
    def _send_push_notification(self, title, body, url="/web", alert_id=None):
        """
        Send a single push notification to this subscription using pywebpush.
        Dipanggil oleh clinic_queue atau modul lain.
        """
        try:
            from pywebpush import webpush, WebPushException
        except ImportError:
            _logger.error("WebPush: Library 'pywebpush' not installed. Please run 'pip install pywebpush'.")
            return

        # 1. Get VAPID Configuration from System Parameters
        params = self.env['ir.config_parameter'].sudo()
        private_key = params.get_param('web_push_notify.vapid_private_key')
        email = params.get_param('web_push_notify.vapid_subject', 'mailto:admin@example.com')

        if not private_key:
            _logger.warning("WebPush: VAPID Private Key not configured in Settings.")
            return

        # 2. Construct Payload (JSON)
        # Struktur ini harus cocok dengan sw.js yang kita buat (event.data.json())
        payload_data = {
            "title": title,
            "body": body,
            "url": url,
            "alert_id": alert_id,
            "icon": "/web/static/img/favicon.ico", # Optional: Icon Odoo
        }
        
        # 3. Prepare Subscription Info for pywebpush library
        subscription_info = {
            "endpoint": self.endpoint,
            "keys": {
                "p256dh": self.p256dh,
                "auth": self.auth
            }
        }

        # 4. Execute Send
        try:
            webpush(
                subscription_info=subscription_info,
                data=json.dumps(payload_data),
                vapid_private_key=private_key,
                vapid_claims={"sub": email},
                ttl=60 # Time to live (detik) di server FCM/Mozilla
            )
            _logger.info(f"WebPush: SUCCESS sent to user {self.user_id.name} (Sub ID: {self.id})")
        
        except WebPushException as ex:
            # 410 Gone = Subscription sudah mati/expired/user block
            if ex.response and ex.response.status_code == 410:
                _logger.info(f"WebPush: Subscription {self.id} is dead (410). Deactivating...")
                self.active = False
            else:
                _logger.error(f"WebPush: Failed to send to {self.id}. Error: {ex}")
        except Exception as e:
            _logger.error(f"WebPush: Generic Error: {e}")