from odoo import models, fields, api
import uuid
import qrcode
from io import BytesIO
import base64
import logging
from datetime import datetime, timedelta

_logger = logging.getLogger(__name__)

class OJTEventLink(models.Model):
    _name = 'ojt.event.link'
    _description = 'OJT Event Link'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    
    batch_id = fields.Many2one('ojt.batch', string='Batch', required=True, ondelete='cascade')
    event_id = fields.Many2one('event.event', string='Event', required=True)
    title = fields.Char(string='Title', related='event_id.name', readonly=True)
    date_begin = fields.Datetime(string='Date Start', related='event_id.date_begin', readonly=True, store=True)
    date_end = fields.Datetime(string='Date End', related='event_id.date_end', readonly=True, store=True)
    instructor_id = fields.Many2one('res.partner', string='Instructor/Speaker')
    online_meeting_url = fields.Char(string='Online Meeting URL')
    is_mandatory = fields.Boolean(string='Mandatory', default=True)
    weight = fields.Float(string='Weight', default=1.0)
    notes = fields.Text(string='Notes')
    
    qr_code = fields.Binary(string='QR Code', compute='_compute_qr_code', store=True)
    qr_token = fields.Char(string='QR Token', default=lambda self: str(uuid.uuid4()), copy=False, required=True)
    
    # Fields untuk tracking email status
    email_upcoming_sent = fields.Boolean(string='Upcoming Email Sent', default=False)
    email_started_sent = fields.Boolean(string='Started Email Sent', default=False)
    email_completed_sent = fields.Boolean(string='Completed Email Sent', default=False)
    last_email_sent = fields.Datetime(string='Last Email Sent')
    
    @api.depends('qr_token', 'batch_id.name', 'event_id.name')
    def _compute_qr_code(self):
        """Generate QR Code untuk attendance"""
        for record in self:
            try:
                if record.qr_token:
                    qr_data = f"OJT_ATTEND:{record.qr_token}"
                    
                    qr = qrcode.QRCode(
                        version=1,
                        error_correction=qrcode.constants.ERROR_CORRECT_L,
                        box_size=10,
                        border=4,
                    )
                    qr.add_data(qr_data)
                    qr.make(fit=True)
                    
                    img = qr.make_image(fill_color="black", back_color="white")
                    temp = BytesIO()
                    img.save(temp, format="PNG")
                    qr_image = base64.b64encode(temp.getvalue())
                    record.qr_code = qr_image
                else:
                    record.qr_code = False
            except Exception as e:
                _logger.error("Error generating QR code for event %s: %s", record.id, str(e))
                record.qr_code = False

    # =============================================
    # ACTION METHODS UNTUK BUTTON DI VIEW
    # =============================================

    def action_generate_qr(self):
        """Action untuk regenerate QR code"""
        for record in self:
            record.qr_token = str(uuid.uuid4())
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'QR Code Generated',
                'message': f'QR Code berhasil di-generate ulang untuk {len(self)} event',
                'type': 'success',
                'sticky': False,
            }
        }

    def action_manual_send_emails(self):
        """Manual action to send event emails (for testing)"""
        self._check_and_send_event_emails()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Email Notifications',
                'message': f'Email notifications processed for {len(self)} event(s)',
                'type': 'success',
                'sticky': False,
            }
        }

    def action_reset_email_flags(self):
        """Reset email flags for testing"""
        for event in self:
            event.email_upcoming_sent = False
            event.email_started_sent = False
            event.email_completed_sent = False
            event.last_email_sent = False
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Email Flags Reset',
                'message': f'Email flags reset for {len(self)} event(s)',
                'type': 'success',
                'sticky': False,
            }
        }

    # =============================================
    # EMAIL NOTIFICATION METHODS
    # =============================================

    def _send_event_upcoming_email(self):
        """Send email for upcoming event - VERSI DIPERBAIKI"""
        for event in self:
            try:
                if not event.email_upcoming_sent:
                    _logger.info(f"Sending upcoming email for event: {event.title}")
                    
                    # Dapatkan template
                    template = self.env.ref('solvera_ojt.email_template_event_upcoming', raise_if_not_found=False)
                    if not template:
                        _logger.error("Email template 'email_template_event_upcoming' not found!")
                        continue
                    
                    # Dapatkan peserta aktif
                    participants = event.batch_id.participant_ids.filtered(
                        lambda p: p.state == 'active' and p.email
                    )
                    
                    if not participants:
                        _logger.warning(f"No active participants with email found for event: {event.title}")
                        continue
                    
                    email_count = 0
                    for participant in participants:
                        try:
                            # Kirim email ke setiap peserta
                            template.sudo().with_context(
                                participant_name=participant.name
                            ).send_mail(
                                event.id, 
                                email_values={'email_to': participant.email},
                                force_send=True
                            )
                            email_count += 1
                            _logger.info(f"Upcoming event email sent to: {participant.email}")
                            
                        except Exception as e:
                            _logger.error(f"Failed to send email to {participant.email}: {str(e)}")
                    
                    if email_count > 0:
                        event.email_upcoming_sent = True
                        event.last_email_sent = fields.Datetime.now()
                        _logger.info(f"Successfully sent {email_count} upcoming emails for event: {event.title}")
                    else:
                        _logger.warning(f"No emails sent for event: {event.title}")
                        
            except Exception as e:
                _logger.error(f"Error sending event upcoming email for {event.title}: {str(e)}")

    def _send_event_started_email(self):
        """Send email when event is currently happening"""
        for event in self:
            try:
                if not event.email_started_sent:
                    _logger.info(f"Sending started email for event: {event.title}")
                    
                    participants = event.batch_id.participant_ids.filtered(
                        lambda p: p.state == 'active' and p.email
                    )
                    
                    if not participants:
                        _logger.warning(f"No active participants with email found for event: {event.title}")
                        continue
                    
                    template = self.env.ref('solvera_ojt.email_template_event_started', raise_if_not_found=False)
                    if template:
                        email_count = 0
                        for participant in participants:
                            try:
                                template.with_context(
                                    participant_name=participant.name
                                ).send_mail(event.id, 
                                          email_values={'email_to': participant.email},
                                          force_send=True)
                                email_count += 1
                                _logger.info(f"Started event email sent to: {participant.email}")
                            except Exception as e:
                                _logger.error(f"Failed to send email to {participant.email}: {str(e)}")
                        
                        if email_count > 0:
                            event.email_started_sent = True
                            event.last_email_sent = fields.Datetime.now()
                            _logger.info(f"Successfully sent {email_count} started emails for event: {event.title}")
                    else:
                        _logger.error("Email template 'email_template_event_started' not found!")
                        
            except Exception as e:
                _logger.error(f"Error sending event started email for {event.title}: {str(e)}")

    def _send_event_completed_email(self):
        """Send email when event is completed"""
        for event in self:
            try:
                if not event.email_completed_sent:
                    _logger.info(f"Sending completed email for event: {event.title}")
                    
                    participants = event.batch_id.participant_ids.filtered(
                        lambda p: p.state == 'active' and p.email
                    )
                    
                    if not participants:
                        _logger.warning(f"No active participants with email found for event: {event.title}")
                        continue
                    
                    template = self.env.ref('solvera_ojt.email_template_event_completed', raise_if_not_found=False)
                    if template:
                        email_count = 0
                        for participant in participants:
                            try:
                                template.with_context(
                                    participant_name=participant.name
                                ).send_mail(event.id, 
                                          email_values={'email_to': participant.email},
                                          force_send=True)
                                email_count += 1
                                _logger.info(f"Completed event email sent to: {participant.email}")
                            except Exception as e:
                                _logger.error(f"Failed to send email to {participant.email}: {str(e)}")
                        
                        if email_count > 0:
                            event.email_completed_sent = True
                            event.last_email_sent = fields.Datetime.now()
                            _logger.info(f"Successfully sent {email_count} completed emails for event: {event.title}")
                    else:
                        _logger.error("Email template 'email_template_event_completed' not found!")
                        
            except Exception as e:
                _logger.error(f"Error sending event completed email for {event.title}: {str(e)}")

    def _check_and_send_event_emails(self):
        """Check event timing and send appropriate emails - VERSI DIPERBAIKI"""
        current_time = fields.Datetime.now()
        _logger.info(f"Checking events for email notifications at: {current_time}")
        
        for event in self:
            try:
                if not event.date_begin or not event.date_end:
                    continue
                
                _logger.info(f"Processing event: {event.title} | Begin: {event.date_begin} | End: {event.date_end}")
                
                # Event akan datang (24 jam sebelumnya) - PERBAIKI LOGIKA WAKTU
                upcoming_start = event.date_begin - timedelta(hours=24)
                upcoming_end = event.date_begin
                
                # Event sedang berlangsung
                ongoing_start = event.date_begin
                ongoing_end = event.date_end
                
                # Event selesai (dalam 1 jam setelah selesai)
                completed_start = event.date_end
                completed_end = event.date_end + timedelta(hours=1)
                
                # Debug timing
                _logger.info(f"Event {event.title}: Upcoming[{upcoming_start} - {upcoming_end}], Ongoing[{ongoing_start} - {ongoing_end}], Completed[{completed_start} - {completed_end}]")
                
                # Periksa kondisi dengan benar
                if upcoming_start <= current_time <= upcoming_end and not event.email_upcoming_sent:
                    _logger.info(f"Event upcoming detected: {event.title}")
                    event._send_event_upcoming_email()
                
                elif ongoing_start <= current_time <= ongoing_end and not event.email_started_sent:
                    _logger.info(f"Event started detected: {event.title}")
                    event._send_event_started_email()
                
                elif completed_start <= current_time <= completed_end and not event.email_completed_sent:
                    _logger.info(f"Event completed detected: {event.title}")
                    event._send_event_completed_email()
                    
            except Exception as e:
                _logger.error(f"Error checking event timing for {event.title}: {str(e)}")

    @api.model
    def _cron_send_event_emails(self):
        """Cron job to send event emails - VERSI LEBIH ROBUST"""
        try:
            _logger.info("=== STARTING EVENT EMAIL CRON JOB ===")
            
            current_time = fields.Datetime.now()
            _logger.info(f"Cron job running at: {current_time}")
            
            # Cari semua event yang aktif (batch ongoing) dan belum dikirim email
            events = self.search([
                ('batch_id.state', '=', 'ongoing'),  # Hanya batch yang sedang berjalan
            ])
            
            _logger.info(f"Found {len(events)} events in ongoing batches")
            
            if events:
                events._check_and_send_event_emails()
            else:
                _logger.info("No events found in ongoing batches")
            
            _logger.info("=== FINISHED EVENT EMAIL CRON JOB ===")
            
        except Exception as e:
            _logger.error(f"Error in event email cron job: {str(e)}")

    # Override create and write methods
    @api.model
    def create(self, vals):
        record = super(OJTEventLink, self).create(vals)
        # Send emails when event is created
        record._check_and_send_event_emails()
        return record

    def write(self, vals):
        result = super(OJTEventLink, self).write(vals)
        # Send emails when event is updated
        if any(field in vals for field in ['date_begin', 'date_end', 'batch_id']):
            self._check_and_send_event_emails()
        return result