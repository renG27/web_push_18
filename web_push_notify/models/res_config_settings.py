# -*- coding: utf-8 -*-
import logging
from odoo import fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    # VAPID Config
    webpush_vapid_public_key = fields.Char(string="VAPID Public Key", config_parameter="web_push_notify.vapid_public_key")
    webpush_vapid_private_key = fields.Char(string="VAPID Private Key", config_parameter="web_push_notify.vapid_private_key")
    webpush_vapid_subject = fields.Char(
        string="VAPID Subject",
        default="mailto:admin@example.com",
        config_parameter="web_push_notify.vapid_subject",
        help="Email kontak admin untuk klaim VAPID (wajib format mailto:)",
    )

    # Defaults - Manual
    webpush_manual_repeat_enabled = fields.Boolean(string="Manual: Repeat Enabled", default=True, config_parameter="web_push_notify.manual_repeat_enabled")
    webpush_manual_repeat_interval = fields.Integer(string="Manual: Repeat Interval (minutes)", default=1, config_parameter="web_push_notify.manual_repeat_interval")
    webpush_manual_repeat_max = fields.Integer(string="Manual: Max Repeat", default=4, config_parameter="web_push_notify.manual_repeat_max")

    # Defaults - Scheduled
    webpush_scheduled_repeat_enabled = fields.Boolean(string="Scheduled: Repeat Enabled", default=False, config_parameter="web_push_notify.scheduled_repeat_enabled")
    webpush_scheduled_repeat_interval = fields.Integer(string="Scheduled: Repeat Interval (minutes)", default=30, config_parameter="web_push_notify.scheduled_repeat_interval")
    webpush_scheduled_repeat_max = fields.Integer(string="Scheduled: Max Repeat", default=2, config_parameter="web_push_notify.scheduled_repeat_max")

    # H-1 defaults
    webpush_hminus1_enabled = fields.Boolean(string="Enable H-1 Default", default=True, config_parameter="web_push_notify.hminus1_enabled")
    webpush_hminus1_same_time = fields.Boolean(
        string="H-1 Use Same Time",
        default=True,
        config_parameter="web_push_notify.hminus1_same_time",
        help="If enabled, H-1 time is the same clock time as the scheduled time by default.",
    )

    def action_generate_vapid(self):
        """
        Generate VAPID keys using cryptography library.
        """
        try:
            import base64
            from cryptography.hazmat.primitives.asymmetric import ec
            from cryptography.hazmat.primitives import serialization
        except ImportError:
            raise UserError(_("Missing dependency 'cryptography'. Please install it via pip."))

        # Generate EC P-256 key
        private_key = ec.generate_private_key(ec.SECP256R1())

        # Private key (PEM format)
        private_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode("utf-8")

        # Public key (URL-safe Base64 format - Required by Browser)
        public_key = private_key.public_key()
        public_bytes = public_key.public_bytes(
            encoding=serialization.Encoding.X962,
            format=serialization.PublicFormat.UncompressedPoint,
        )
        # Odoo/Python base64 standard adds padding '=', but browser push API hates it. Strip '='.
        public_b64 = base64.urlsafe_b64encode(public_bytes).decode("utf-8").rstrip("=")

        # Save to System Parameters
        params = self.env["ir.config_parameter"].sudo()
        params.set_param("web_push_notify.vapid_public_key", public_b64)
        params.set_param("web_push_notify.vapid_private_key", private_pem)

        # Update current form view
        self.webpush_vapid_public_key = public_b64
        self.webpush_vapid_private_key = private_pem

        _logger.info("WEBPUSH: New VAPID keys generated successfully.")

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("VAPID Generated"),
                "message": _("Keys generated! Don't forget to SAVE this settings page."),
                "type": "success",
                "sticky": False,
            },
        }