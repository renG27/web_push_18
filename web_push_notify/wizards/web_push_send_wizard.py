# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError


class WebPushSendWizard(models.TransientModel):
    _name = "web.push.send.wizard"
    _description = "Web Push Send Wizard"

    user_ids = fields.Many2many("res.users", string="Target Users", required=True)
    title = fields.Char(required=True, default="Panggilan")
    body = fields.Text(required=True, default="Anda dipanggil admin.")
    url = fields.Char(required=True, default="/web")

    repeat_enabled = fields.Boolean(default=True)
    repeat_interval_minutes = fields.Integer(default=1)
    repeat_max = fields.Integer(default=4)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        ICP = self.env["ir.config_parameter"].sudo()
        res.setdefault("repeat_enabled", ICP.get_param("web_push_notify.manual_repeat_enabled", "True") == "True")
        res.setdefault("repeat_interval_minutes", int(ICP.get_param("web_push_notify.manual_repeat_interval", "1") or 1))
        res.setdefault("repeat_max", int(ICP.get_param("web_push_notify.manual_repeat_max", "4") or 4))
        return res

    def action_send(self):
        self.ensure_one()
        if not self.user_ids:
            raise UserError(_("Please select at least one user."))

        now = fields.Datetime.now()
        for user in self.user_ids:
            self.env["web.push.alert"].create({
                "alert_type": "manual",
                "user_id": user.id,
                "title": self.title,
                "body": self.body,
                "url": self.url or "/web",
                "repeat_enabled": bool(self.repeat_enabled),
                "repeat_interval_minutes": max(1, int(self.repeat_interval_minutes or 1)),
                "repeat_max": max(1, int(self.repeat_max or 1)),
                "state": "pending",
                "next_send_at": now,
            })

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Web Push"),
                "message": _("Sent to %s user(s).") % len(self.user_ids),
                "sticky": False,
            },
        }
