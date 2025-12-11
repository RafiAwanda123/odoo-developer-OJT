from odoo import models, fields, api
import uuid
import qrcode
import base64
from io import BytesIO
import logging

_logger = logging.getLogger(__name__)

class OJTCertificate(models.Model):
    _name = 'ojt.certificate'
    _description = 'OJT Certificate'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    
    name = fields.Char(string='Certificate Title', required=True, tracking=True)
    batch_id = fields.Many2one('ojt.batch', string='Batch', required=True, index=True, tracking=True)
    participant_id = fields.Many2one('ojt.participant', string='Participant', required=True, index=True, tracking=True)
    partner_id = fields.Many2one('res.partner', string='Partner', related='participant_id.partner_id', store=True)
    serial = fields.Char(string='Serial Number', required=True, unique=True, index=True, tracking=True)
    issued_on = fields.Date(string='Issued On', default=fields.Date.today, tracking=True)
    attendance_rate = fields.Float(string='Attendance Rate', store=True, tracking=True)
    final_score = fields.Float(string='Final Score', store=True, tracking=True)
    grade = fields.Selection([('A','A'),('B','B'),('C','C')], string='Grade', tracking=True)
    qr_token = fields.Char(string='QR Token', required=True, unique=True, index=True, default=lambda self: str(uuid.uuid4()), tracking=True)
    qr_code = fields.Binary(string='QR Code', compute='_compute_qr_code', store=True)
    state = fields.Selection([('draft','Draft'),('issued','Issued'),('revoked','Revoked')], string='State', default='draft', tracking=True)
    pdf_report = fields.Binary(string='PDF Report', tracking=True)
    notes = fields.Text(string='Notes', tracking=True)
    
    _sql_constraints = [
        ('serial_unique', 'unique(serial)', 'Serial number must be unique!'),
        ('qr_token_unique', 'unique(qr_token)', 'QR Token must be unique!'),
    ]
    
    @api.depends('qr_token', 'serial')
    def _compute_qr_code(self):
        """Generate QR Code untuk verifikasi sertifikat"""
        for record in self:
            try:
                if record.qr_token and record.serial:
                    # Generate verification URL untuk QR code
                    base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
                    verification_url = f"{base_url}/ojt/certificate/verify/{record.serial}"
                    
                    # Buat QR code
                    qr = qrcode.QRCode(
                        version=1,
                        error_correction=qrcode.constants.ERROR_CORRECT_L,
                        box_size=10,
                        border=4,
                    )
                    qr.add_data(verification_url)
                    qr.make(fit=True)
                    
                    img = qr.make_image(fill_color="black", back_color="white")
                    temp = BytesIO()
                    img.save(temp, format="PNG")
                    qr_image = base64.b64encode(temp.getvalue())
                    record.qr_code = qr_image
                else:
                    record.qr_code = False
            except Exception as e:
                _logger.error(f"Error generating QR code for certificate {record.serial}: {str(e)}")
                record.qr_code = False

    @api.model
    def create(self, vals):
        if not vals.get('serial'):
            vals['serial'] = self.env['ir.sequence'].next_by_code('ojt.certificate') or 'CERT-0001'
        return super().create(vals)

    def action_generate_qr(self):
        """Action untuk regenerate QR code"""
        for record in self:
            record.qr_token = str(uuid.uuid4())
        return True

    def action_generate_pdf(self):
        """Generate PDF certificate"""
        self.ensure_one()
        return True