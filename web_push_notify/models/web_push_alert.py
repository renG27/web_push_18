# -*- coding: utf-8 -*-
import json
import logging
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class WebPushAlert(models.Model):
    _name = "web.push.alert"
    _description = "Web Push Alert"
    _order = "create_date desc, id desc"

    alert_type = fields.Selection([("manual", "Manual"), ("scheduled", "Scheduled")], required=True, default="manual", index=True)

    user_id = fields.Many2one("res.users", required=True, ondelete="cascade", index=True)
    title = fields.Char(required=True)
    body = fields.Text(required=True)
    url = fields.Char(required=True, default="/web")

    scheduled_at = fields.Datetime(index=True, help="Used for scheduled notifications (optional for manual).")
    h_minus_1_enabled = fields.Boolean(default=False)
    h_minus_1_at = fields.Datetime(index=True)

    repeat_enabled = fields.Boolean(default=True)
    repeat_interval_minutes = fields.Integer(default=1)
    repeat_max = fields.Integer(default=4)

    next_send_at = fields.Datetime(index=True)
    sent_count = fields.Integer(default=0)
    acknowledged = fields.Boolean(default=False, index=True)
    acknowledged_at = fields.Datetime(index=True)

    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("pending", "Pending"),
            ("done", "Done"),
            ("cancel", "Cancelled"),
        ],
        default="draft",
        index=True,
        required=True,
    )

    def action_mark_pending(self):
        for rec in self:
            if rec.state != "draft":
                continue
            first = rec.scheduled_at or fields.Datetime.now()
            rec.write({"state": "pending", "next_send_at": first})
        return True

    def action_mark_done(self):
        self.write({"state": "done"})
        return True

    def action_acknowledge(self):
        for rec in self:
            if rec.user_id.id != self.env.user.id and not self.env.user.has_group("base.group_system"):
                raise UserError(_("You can only acknowledge your own notifications."))
            rec.write({"acknowledged": True, "acknowledged_at": fields.Datetime.now(), "state": "done"})
        return True

    @api.model
    def _send_webpush(self, subscription, payload_dict):
        vapid_private = self.env["ir.config_parameter"].sudo().get_param("web_push_notify.vapid_private_key") or ""
        vapid_subject = self.env["ir.config_parameter"].sudo().get_param("web_push_notify.vapid_subject") or "mailto:admin@example.com"

        if not vapid_private:
            raise UserError(_("VAPID keys are not configured. Go to Settings → Web Push Notification."))

        try:
            from pywebpush import webpush
        except Exception as e:
            raise UserError(_("Missing dependency 'pywebpush'. Install it in the Odoo environment (pip install pywebpush).\n%s") % e)

        sub_info = {
            "endpoint": subscription.endpoint,
            "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth},
        }

        webpush(
            subscription_info=sub_info,
            data=json.dumps(payload_dict),
            vapid_private_key=vapid_private,
            vapid_claims={"sub": vapid_subject},
        )

    @api.model
    def cron_process_pending(self):
        now = fields.Datetime.now()
        _logger.info("WEBPUSH CRON START now=%s", now)

        alerts = self.search(
            [
                ("state", "=", "pending"),
                ("acknowledged", "=", False),
                ("next_send_at", "!=", False),
                ("next_send_at", "<=", now),
            ],
            limit=100,
        )

        if not alerts:
            _logger.info("WEBPUSH CRON EXIT no eligible alerts")
            return

        for alert in alerts:
            subs = self.env["web.push.subscription"].search(
                [("user_id", "=", alert.user_id.id), ("active", "=", True)],
                limit=20,
            )
            if not subs:
                _logger.warning("WEBPUSH SKIP alert=%s no active subscription", alert.id)
                alert.write({"state": "done"})
                continue

            payload = {"title": alert.title, "body": alert.body, "url": alert.url, "alert_id": alert.id}

            ok_any = False
            for sub in subs:
                try:
                    self._send_webpush(sub, payload)
                    ok_any = True
                except Exception:
                    _logger.exception("WEBPUSH SEND FAIL alert=%s sub=%s", alert.id, sub.id)

            if not ok_any:
                alert.write({"state": "done"})
                continue

            new_sent = alert.sent_count + 1
            vals = {"sent_count": new_sent}

            if not alert.repeat_enabled or new_sent >= (alert.repeat_max or 1):
                vals["state"] = "done"
            else:
                interval = max(1, int(alert.repeat_interval_minutes or 1))
                vals["next_send_at"] = now + timedelta(minutes=interval)

            alert.write(vals)
