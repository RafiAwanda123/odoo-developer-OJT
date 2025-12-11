from odoo import models, fields, api
from odoo.exceptions import ValidationError
import uuid
import re
import random
import string
import logging

_logger = logging.getLogger(__name__)  # PERBAIKI: _logger bukan logger

class OJTParticipant(models.Model):
    _name = 'ojt.participant'
    _description = 'OJT Participant'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Participant Name', tracking=True)
    partner_id = fields.Many2one('res.partner', string='Partner', ondelete='set null')
    applicant_id = fields.Many2one('hr.applicant', string='Applicant')
    user_id = fields.Many2one('res.users', string='User Account', readonly=True)

    email = fields.Char(string='Email', tracking=True, required=True)
    phone = fields.Char(string='Phone', tracking=True)
    cv_link = fields.Char(string='CV Link')
    portfolio_url = fields.Char(string='Portfolio URL')

    batch_id = fields.Many2one('ojt.batch', string='Batch', required=True, ondelete='cascade')

    attendance_count = fields.Integer(
        string='Attendance Count', 
        compute='_compute_kpi', 
        store=True
    )
    
    attendance_rate = fields.Float(
        string='Attendance Rate (%)', 
        digits=(5, 2), 
        compute='_compute_kpi', 
        store=True
    )
    
    score_avg = fields.Float(
        string='Average Score', 
        digits=(5, 2), 
        compute='_compute_kpi', 
        store=True
    )
    
    score_final = fields.Float(
        string='Final Score', 
        digits=(5, 2), 
        compute='_compute_kpi', 
        store=True
    )

    certificate_rule_attendance = fields.Float(
        string='Min Attendance Requirement', 
        related='batch_id.certificate_rule_attendance',
        readonly=True,
        store=False
    )

    certificate_rule_score = fields.Float(
        string='Min Score Requirement', 
        related='batch_id.certificate_rule_score',
        readonly=True,
        store=False
    )
    
    mentor_score = fields.Float(string='Mentor Score', digits=(5, 2), default=0.0)

    state = fields.Selection([
        ('pending', 'Pending Approval'),
        ('active', 'Active'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('left', 'Left'),
        ('rejected', 'Rejected'),
    ], string='State', default='pending', tracking=True)

    assignment_submit_ids = fields.One2many('ojt.assignment.submit', 'participant_id', string='Assignment Submissions')
    attendance_ids = fields.One2many('ojt.attendance', 'participant_id', string='Attendances')
    certificate_id = fields.One2many('ojt.certificate', 'participant_id', string='Certificates')

    last_reactivated_date = fields.Datetime(string='Last Reactivated Date', readonly=True)
    completion_date = fields.Datetime(string='Completion Date', readonly=True)
    reactivation_count = fields.Integer(string='Reactivation Count', default=0, readonly=True)

    portal_token = fields.Char(string='Portal Token', copy=False, default=lambda self: uuid.uuid4().hex)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)

    _sql_constraints = [
        ('participant_email_batch_uniq', 'unique(email, batch_id)', 'This email has already registered for this batch.')
    ]

    # HAPUS: Method _auto_generate_certificate yang duplikat, kita buat satu versi yang benar saja

    def _send_certificate_email(self, certificate):
        """Send email notification when certificate is generated"""
        try:
            template = self.env.ref('solvera_ojt.email_template_certificate_issued', raise_if_not_found=False)
            if template and certificate.participant_id.email:
                template.sudo().send_mail(
                    certificate.id, 
                    email_values={'email_to': certificate.participant_id.email},
                    force_send=True
                )
                _logger.info(f"Certificate email sent to {certificate.participant_id.email}")
        except Exception as e:
            _logger.error(f"Error sending certificate email: {str(e)}")

    @api.depends('attendance_ids', 'attendance_ids.presence', 'attendance_ids.check_in',
             'assignment_submit_ids', 'assignment_submit_ids.score', 
             'assignment_submit_ids.state', 'batch_id.event_link_ids', 'state', 'mentor_score')
    def _compute_kpi(self):
        """Compute KPI dengan integrasi nilai mentor 30% - VERSI DIPERBAIKI"""
        for rec in self:
            try:
                # Hitung attendance rate
                mandatory_events = rec.batch_id.event_link_ids.filtered(lambda e: e.is_mandatory)
                total_mandatory = len(mandatory_events)
                
                if total_mandatory > 0:
                    present_attendance = rec.attendance_ids.filtered(
                        lambda a: a.event_link_id in mandatory_events and 
                                a.presence in ('present', 'late') and 
                                a.check_in
                    )
                    rec.attendance_count = len(present_attendance)
                    rec.attendance_rate = (rec.attendance_count / total_mandatory) * 100.0
                else:
                    rec.attendance_count = 0
                    rec.attendance_rate = 0.0

                # Hitung average score dari assignments
                scored_submissions = rec.assignment_submit_ids.filtered(
                    lambda s: s.state == 'scored' and s.score is not None
                )
                
                assignment_score = 0.0
                if scored_submissions:
                    total_weighted_score = 0
                    total_weight = 0
                    
                    for submission in scored_submissions:
                        if submission.assignment_id.max_score > 0:
                            normalized_score = (submission.score / submission.assignment_id.max_score) * 100.0
                            weighted_score = normalized_score * submission.assignment_id.weight
                            total_weighted_score += weighted_score
                            total_weight += submission.assignment_id.weight
                    
                    if total_weight > 0:
                        assignment_score = total_weighted_score / total_weight
                    else:
                        assignment_score = 0.0
                else:
                    assignment_score = 0.0
                
                rec.score_avg = assignment_score
                
                # FINAL SCORE DENGAN INTEGRASI MENTOR SCORE 30%
                # Rumus: 70% Assignment Score + 30% Mentor Score
                mentor_score = rec.mentor_score or 0.0
                
                if assignment_score > 0 and mentor_score > 0:
                    # Kedua nilai ada
                    rec.score_final = (assignment_score * 0.7) + (mentor_score * 0.3)
                elif assignment_score > 0:
                    # Hanya assignment score yang ada
                    rec.score_final = assignment_score
                elif mentor_score > 0:
                    # Hanya mentor score yang ada
                    rec.score_final = mentor_score
                else:
                    # Tidak ada nilai sama sekali
                    rec.score_final = 0.0
                
                _logger.info(f"Computed KPI for {rec.name}: "
                        f"Attendance={rec.attendance_rate}%, "
                        f"Assignment Score={assignment_score}, "
                        f"Mentor Score={mentor_score}, "
                        f"Final Score={rec.score_final}")
                
            except Exception as e:
                _logger.error(f"Error computing KPI for participant {rec.name}: {str(e)}")
                rec.attendance_rate = 0.0
                rec.score_avg = 0.0
                rec.score_final = 0.0

    def _generate_random_password(self):
        """Generate random password untuk peserta"""
        characters = string.ascii_letters + string.digits + "!@#$%^&*"
        return ''.join(random.choice(characters) for i in range(12))

    def action_approve_participant(self):
        """Approve participant - HANYA ubah state ke active, TIDAK generate sertifikat"""
        for rec in self:
            if rec.state != 'pending':
                continue
                
            # Cek apakah user sudah ada
            existing_user = self.env['res.users'].search([('login', '=', rec.email)], limit=1)
            
            if existing_user:
                rec.user_id = existing_user.id
                portal_group = self.env.ref('base.group_portal')
                if portal_group not in existing_user.groups_id:
                    existing_user.write({'groups_id': [(4, portal_group.id)]})
                password_context = "Gunakan password yang sudah ada"
            else:
                # Buat user baru
                password = self._generate_random_password()
                user_vals = {
                    'name': rec.name,
                    'login': rec.email,
                    'password': password,
                    'groups_id': [(6, 0, [self.env.ref('base.group_portal').id])],
                    'partner_id': rec.partner_id.id,
                }
                new_user = self.env['res.users'].create(user_vals)
                rec.user_id = new_user.id
                password_context = password
            
            # Update state menjadi active - TIDAK generate sertifikat
            rec.write({'state': 'active'})
            
            self._send_approval_email(rec, password_context)
            
            # Log activity
            rec.message_post(
                body=f"Peserta telah disetujui. Status: Active. Email approval dikirim ke {rec.email}",
                subject="Peserta Disetujui"
            )

    def _send_approval_email(self, participant, password):
        """Kirim email approval"""
        try:
            template = self.env.ref('solvera_ojt.email_template_ojt_approved', raise_if_not_found=False)
            if template and participant.email:
                template.sudo().send_mail(
                    participant.id, 
                    email_values={'email_to': participant.email},
                    force_send=True
                )
                _logger.info(f"Email approval berhasil dikirim ke {participant.email}")
                return True
        except Exception as e:
            _logger.error(f"Gagal mengirim email approval ke {participant.email}: {str(e)}")
        return False

    def action_reject_participant(self):
        """Reject participant"""
        for rec in self:
            rec.write({'state': 'rejected'})

    def action_reactivate_participant(self):
        """Action untuk mengaktifkan kembali peserta yang sudah completed"""
        for rec in self:
            if rec.state != 'completed':
                raise ValidationError("Hanya peserta dengan status Completed yang bisa diaktifkan kembali!")
            
            current_time = fields.Datetime.now()
            
            rec.write({
                'state': 'active',
                'last_reactivated_date': current_time,
                'reactivation_count': rec.reactivation_count + 1,
                'completion_date': False
            })
            
            self._auto_enroll_after_reactivation(rec)
            
            rec.message_post(
                body=f"Peserta diaktifkan kembali pada {current_time}. Reactivation count: {rec.reactivation_count}",
                subject="Peserta Reactivated"
            )
            
            _logger.info(f"Reactivated participant: {rec.name}, count: {rec.reactivation_count}")
    
    def _auto_enroll_after_reactivation(self, participant):
        """Auto enroll participant ke event dan assignment yang aktif setelah reactivation"""
        try:
            batch = participant.batch_id
            if not batch:
                return
            
            current_time = fields.Datetime.now()
            
            upcoming_events = self.env['ojt.event.link'].search([
                ('batch_id', '=', batch.id),
                ('date_begin', '>=', current_time)
            ])
            
            event_count = 0
            for event in upcoming_events:
                existing_attendance = self.env['ojt.attendance'].search([
                    ('participant_id', '=', participant.id),
                    ('event_link_id', '=', event.id)
                ])
                
                if not existing_attendance:
                    self.env['ojt.attendance'].create({
                        'batch_id': batch.id,
                        'event_link_id': event.id,
                        'participant_id': participant.id,
                        'presence': 'absent',
                    })
                    event_count += 1
            
            open_assignments = self.env['ojt.assignment'].search([
                ('batch_id', '=', batch.id),
                ('state', '=', 'open'),
                ('deadline', '>=', current_time)
            ])
            
            assignment_count = 0
            for assignment in open_assignments:
                existing_submission = self.env['ojt.assignment.submit'].search([
                    ('assignment_id', '=', assignment.id),
                    ('participant_id', '=', participant.id)
                ])
                
                if not existing_submission:
                    self.env['ojt.assignment.submit'].create({
                        'assignment_id': assignment.id,
                        'participant_id': participant.id,
                        'state': 'draft',
                    })
                    assignment_count += 1
            
            _logger.info(f"Auto-enrolled reactivated participant {participant.name} to {event_count} events and {assignment_count} assignments")
            
            if event_count > 0 or assignment_count > 0:
                participant.message_post(
                    body=f"Peserta telah di-enroll otomatis ke: {event_count} event yang akan datang dan {assignment_count} tugas yang masih terbuka",
                    subject="Auto Enrollment Setelah Reactivation"
                )
                
        except Exception as e:
            _logger.error(f"Error in auto-enrollment after reactivation for {participant.name}: {str(e)}")

    @api.model
    def create(self, vals):
        # Auto buat partner jika belum ada
        if vals.get('email') and not vals.get('partner_id'):
            existing_partner = self.env['res.partner'].sudo().search([('email', '=', vals['email'])], limit=1)
            if existing_partner:
                vals['partner_id'] = existing_partner.id
            else:
                partner = self.env['res.partner'].sudo().create({
                    'name': vals.get('name', vals['email'].split('@')[0]),
                    'email': vals['email'],
                    'phone': vals.get('phone'),
                })
                vals['partner_id'] = partner.id

        if not vals.get('name') and vals.get('email'):
            batch_name = ''
            if vals.get('batch_id'):
                batch = self.env['ojt.batch'].sudo().browse(vals['batch_id'])
                batch_name = batch.name if batch else ''
            vals['name'] = f"{vals['email'].split('@')[0]} - {batch_name}"

        return super(OJTParticipant, self).create(vals)

    @api.constrains('email')
    def _check_email_format(self):
        for rec in self:
            if rec.email and not re.match(r'[^@]+@[^@]+\.[^@]+', rec.email):
                raise ValidationError("Email tidak valid")
    
    def action_mark_completed(self):
        """Action to mark participant as completed dengan logika baru"""
        for rec in self:
            if rec.state != 'active':
                raise ValidationError("Hanya peserta dengan status Active yang bisa di-mark sebagai Completed!")
            
            rec._compute_kpi()
            
            completion_date = fields.Datetime.now()
            
            rec.write({
                'state': 'completed',
                'completion_date': completion_date
            })
            
            _logger.info(f"Marked participant as completed: {rec.name} at {completion_date}")
            
            rec._auto_generate_certificate()
            
            rec.message_post(
                body=f"Peserta telah diselesaikan pada {completion_date}. Attendance: {rec.attendance_rate}%, Final Score: {rec.score_final}.",
                subject="Peserta Completed"
            )

    def _auto_generate_certificate(self):
        """Automatically generate certificate when participant meets requirements - VERSI TUNGGAL YANG BENAR"""
        for participant in self:
            try:
                # Hanya generate untuk participant yang completed
                if participant.state != 'completed':
                    _logger.info(f"Participant {participant.name} not completed, skipping certificate")
                    continue
                    
                # Check certificate requirements dari batch
                batch = participant.batch_id
                if not batch:
                    _logger.error(f"No batch found for participant {participant.name}")
                    continue
                    
                min_attendance = batch.certificate_rule_attendance
                min_score = batch.certificate_rule_score
                
                _logger.info(f"Checking certificate eligibility for {participant.name}: "
                           f"Attendance={participant.attendance_rate}% (min: {min_attendance}%), "
                           f"Score={participant.score_final} (min: {min_score})")

                # Cek apakah memenuhi syarat
                meets_attendance = participant.attendance_rate >= min_attendance
                meets_score = participant.score_final >= min_score
                
                if meets_attendance and meets_score:
                    
                    # Cek apakah sertifikat sudah ada
                    existing_cert = self.env['ojt.certificate'].search([
                        ('batch_id', '=', participant.batch_id.id),
                        ('participant_id', '=', participant.id)
                    ])
                    
                    if existing_cert:
                        _logger.info(f"Certificate already exists for {participant.name}")
                        continue
                    
                    # Tentukan grade berdasarkan final score
                    if participant.score_final >= 85:
                        grade = 'A'
                    elif participant.score_final >= 75:
                        grade = 'B'
                    else:
                        grade = 'C'
                    
                    # Generate sequence untuk serial number
                    serial = self.env['ir.sequence'].next_by_code('ojt.certificate')
                    if not serial:
                        # Fallback jika sequence belum ada
                        serial = f"CERT-{participant.id}-{fields.Date.today().strftime('%Y%m%d')}"
                    
                    # Buat sertifikat
                    certificate_vals = {
                        'name': f"Sertifikat OJT - {participant.batch_id.name} - {participant.name}",
                        'batch_id': participant.batch_id.id,
                        'participant_id': participant.id,
                        'serial': serial,
                        'issued_on': fields.Date.today(),
                        'attendance_rate': participant.attendance_rate,
                        'final_score': participant.score_final,
                        'grade': grade,
                        'state': 'issued',
                    }
                    
                    certificate = self.env['ojt.certificate'].create(certificate_vals)
                    _logger.info(f"AUTO-GENERATED certificate for {participant.name} - Grade: {grade}, Serial: {serial}")
                    
                    # Kirim email sertifikat
                    self._send_certificate_email(certificate)
                    
                else:
                    _logger.warning(f"Participant {participant.name} tidak memenuhi syarat sertifikat: "
                                  f"Attendance {participant.attendance_rate}% < {min_attendance}% OR "
                                  f"Score {participant.score_final} < {min_score}")
                    # Beri notifikasi ke admin
                    participant.message_post(
                        body=f"Peserta tidak memenuhi syarat sertifikat:<br/>"
                             f"- Kehadiran: {participant.attendance_rate}% (min: {min_attendance}%)<br/>"
                             f"- Nilai: {participant.score_final} (min: {min_score})",
                        subject="Tidak Eligible Sertifikat"
                    )
                        
            except Exception as e:
                _logger.error(f"Error auto-generating certificate for {participant.name}: {str(e)}")
                import traceback
                _logger.error(traceback.format_exc())

    @api.model
    def _cron_auto_generate_certificates(self):
        """Cron job to auto-generate certificates for eligible participants"""
        try:
            eligible_participants = self.search([
                ('state', '=', 'completed'),
                ('attendance_rate', '>=', 80.0),
                ('score_final', '>=', 70.0)
            ])
            
            for participant in eligible_participants:
                existing_cert = self.env['ojt.certificate'].search([
                    ('batch_id', '=', participant.batch_id.id),
                    ('participant_id', '=', participant.id),
                    ('state', '=', 'issued')
                ])
                
                if not existing_cert:
                    participant._auto_generate_certificate()
                    
            _logger.info(f"Auto-certificate cron completed. Processed {len(eligible_participants)} participants")
            
        except Exception as e:
            _logger.error(f"Error in auto-certificate cron: {str(e)}")