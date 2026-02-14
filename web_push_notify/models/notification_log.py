from odoo import models, fields

class NotificationLog(models.Model):
    _name = 'notification.log'
    _description = 'Riwayat Notifikasi Otomatis'
    _order = 'create_date desc'

    rule_id = fields.Many2one('notification.rule', string="Rule", required=True, ondelete='cascade')
    res_model = fields.Char(string="Model", required=True)
    res_id = fields.Integer(string="Record ID", required=True)
    
    # Simpan snapshot pesan
    message_sent = fields.Text(string="Pesan Terkirim")
    
    status = fields.Selection([('sent', 'Terkirim'), ('failed', 'Gagal')], default='sent')
    create_date = fields.Datetime(string="Waktu Kirim", readonly=True)