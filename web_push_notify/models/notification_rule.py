from odoo import models, fields, api
from datetime import datetime, timedelta
import logging

_logger = logging.getLogger(__name__)

class NotificationRule(models.Model):
    _name = 'notification.rule'
    _description = 'Aturan Jadwal Notifikasi'

    name = fields.Char(string="Nama Aturan", required=True)
    active = fields.Boolean(default=True)
    
    # 1. Target Data
    model_id = fields.Many2one('ir.model', string="Model Target", required=True, 
                               domain="[('transient', '=', False)]",
                               help="Pilih model data, misal: Medical Visit (Kunjungan)")
    model_name = fields.Char(related='model_id.model', store=True)
    
    # Field tanggal yang dijadikan acuan (Misal: date_visit)
    date_field_id = fields.Many2one('ir.model.fields', string="Acuan Tanggal", 
                                    domain="[('model_id', '=', model_id), ('ttype', 'in', ['date', 'datetime'])]",
                                    required=True)
    
    # Filter Domain (Opsional: Misal hanya status 'confirmed')
    domain_filter = fields.Char(string="Filter Data (Domain)", default="[]", 
                                help="Contoh: [('state', '=', 'confirmed')]")

    # 2. Timing (Waktu)
    trigger_type = fields.Selection([
        ('offset', 'Waktu Relatif (Contoh: 2 Jam Sebelum)'),
        ('fixed', 'Jam Tertentu (Contoh: H-1 jam 07:00 Pagi)')
    ], string="Tipe Pemicu", default='offset', required=True)

    offset_amount = fields.Integer(string="Jarak Waktu", default=1)
    offset_unit = fields.Selection([
        ('minutes', 'Menit'),
        ('hours', 'Jam'),
        ('days', 'Hari')
    ], string="Satuan", default='days')
    
    offset_direction = fields.Selection([
        ('before', 'Sebelum'),
        ('after', 'Sesudah')
    ], string="Arah", default='before')

    # Hanya muncul jika trigger_type = 'fixed'
    fixed_hour = fields.Float(string="Pada Jam", default=7.0, help="Format 24 Jam (misal 14.5 = 14:30)")

    # 3. Konten Pesan
    title = fields.Char(string="Judul Notifikasi", required=True)
    message_template = fields.Text(string="Template Pesan", required=True, 
                                   help="Gunakan {field_name} untuk data dinamis. Contoh: Halo {patient_id.name}")

    def _process_rules(self):
        """Method ini dipanggil oleh Cron Job setiap X menit"""
        rules = self.search([('active', '=', True)])
        for rule in rules:
            try:
                rule._execute_rule_logic()
            except Exception as e:
                _logger.error(f"Gagal memproses Rule {rule.name}: {str(e)}")

    def _execute_rule_logic(self):
        """Logika pencarian data yang cocok"""
        now = datetime.now()
        target_model = self.env[self.model_name]
        
        # 1. Hitung Range Waktu yang dicari
        start_time = False
        end_time = False
        
        # Logic Waktu
        delta = timedelta(**{self.offset_unit: self.offset_amount})
        
        if self.trigger_type == 'offset':
            # Contoh: 2 Jam SEBELUM Janji.
            # Berarti kita cari janji yang waktunya = Sekarang + 2 Jam
            # Kita kasih toleransi window (misal cron jalan tiap 15 menit)
            base_time = now + delta if self.offset_direction == 'before' else now - delta
            
            # Window: Base time +/- 10 menit (agar tidak terlewat)
            start_time = base_time - timedelta(minutes=10)
            end_time = base_time + timedelta(minutes=10)
        
        elif self.trigger_type == 'fixed':
            # Contoh: 1 Hari SEBELUM Janji, jam 07:00 Pagi.
            # Cek dulu: Apakah SEKARANG jam 07:00 (toleransi 1 jam)?
            current_hour = now.hour + (now.minute / 60)
            if not (self.fixed_hour - 0.5 <= current_hour <= self.fixed_hour + 0.5):
                return # Bukan jamnya, skip.

            # Cari record yang tanggalnya BESOK (jika H-1)
            target_date = now.date() + delta if self.offset_direction == 'before' else now.date() - delta
            
            # Set window seharian penuh pada target date
            start_time = datetime.combine(target_date, datetime.min.time())
            end_time = datetime.combine(target_date, datetime.max.time())

        # 2. Cari Data di Database Target
        # Domain dasar dari user + Domain waktu
        search_domain = safe_eval(self.domain_filter) if self.domain_filter else []
        search_domain += [
            (self.date_field_id.name, '>=', start_time),
            (self.date_field_id.name, '<=', end_time)
        ]
        
        records = target_model.search(search_domain)
        
        # 3. Kirim Notif (Looping)
        for rec in records:
            self._send_notification_if_not_exists(rec)

    def _send_notification_if_not_exists(self, record):
        """Kirim notif dan catat log agar tidak spam"""
        Log = self.env['notification.log']
        
        # Cek Log: Apakah rule ini sudah pernah kirim ke record ini?
        exists = Log.search_count([
            ('rule_id', '=', self.id),
            ('res_id', '=', record.id),
            ('res_model', '=', self.model_name)
        ])
        
        if exists:
            return # Skip, sudah dikirim

        # Format Pesan Dinamis
        # Mengubah "Halo {name}" menjadi "Halo Budi"
        try:
            # Simple formatter (bisa dikembangkan pakai jinja2)
            # Kita ambil dictionary value dari record
            vals = {field: str(getattr(record, field) or '') for field in record._fields}
            
            # Khusus Relational Field (misal patient_id.name)
            # Simplifikasi: Admin harus pake field langsung atau kita buat logic recursive
            # Untuk sekarang support field direct dulu.
            
            final_message = self.message_template.format(**vals)
        except Exception as e:
            final_message = self.message_template # Fallback jika format error
            _logger.warning(f"Format error on rule {self.name}: {e}")

        # --- INTEGRASI WEB PUSH ---
        # Disini panggil fungsi kirim notif Firebase Anda
        # partner = record.patient_id.partner_id (Asumsi)
        # self.env['web.push'].send(partner, self.title, final_message)
        
        # Simulasi Kirim (Ganti dengan logic asli Anda)
        _logger.info(f"[PUSH] Sending to Record {record.id}: {final_message}")

        # Catat Log
        Log.create({
            'rule_id': self.id,
            'res_model': self.model_name,
            'res_id': record.id,
            'status': 'sent',
            'message_sent': final_message
        })

# Helper untuk safe eval domain
from odoo.tools.safe_eval import safe_eval