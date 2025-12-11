from odoo import models, fields, api
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)

class OJTAssignment(models.Model):
    _name = 'ojt.assignment'
    _description = 'OJT Assignment'
    
    name = fields.Char(string='Assignment Name', required=True)
    batch_id = fields.Many2one('ojt.batch', string='Batch', required=True)
    event_link_id = fields.Many2one('ojt.event.link', string='Related Event')
    description = fields.Html(string='Description')
    
    type = fields.Selection([
        ('task', 'Task/Project'),
        ('quiz', 'Quiz'),
        ('presentation', 'Presentation')
    ], string='Type', default='task')
    
    deadline = fields.Datetime(string='Deadline')
    max_score = fields.Float(string='Max Score', default=100.0)
    weight = fields.Float(string='Weight', default=1.0)
    attachment_required = fields.Boolean(string='Attachment Required', default=True)
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('open', 'Open'),
        ('closed', 'Closed')
    ], string='State', default='open')
    
    company_id = fields.Many2one('res.company', string='Company', 
                               default=lambda self: self.env.company)
    
    submit_count = fields.Integer(
        compute='_compute_submit_count',
        string='Submission Count'
    )
    
    submitted_participant_ids = fields.Many2many(
        'ojt.participant',
        compute='_compute_submitted_participants',
        string='Participants Who Submitted'
    )
    
    def _compute_submit_count(self):
        for record in self:
            record.submit_count = self.env['ojt.assignment.submit'].search_count([
                ('assignment_id', '=', record.id)
            ])
    
    def _compute_submitted_participants(self):
        for record in self:
            submissions = self.env['ojt.assignment.submit'].search([
                ('assignment_id', '=', record.id)
            ])
            record.submitted_participant_ids = submissions.mapped('participant_id')

    def action_view_submissions(self):
        """Fallback ke default view"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': f'Submissions - {self.name}',
            'res_model': 'ojt.assignment.submit',
            'view_mode': 'tree,form',
            'domain': [('assignment_id', '=', self.id)],
            'target': 'current'
        }

class OJTAssignmentSubmit(models.Model):
    _name = 'ojt.assignment.submit'
    _description = 'OJT Assignment Submission'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'display_name'
    _order = 'submitted_on desc'
    
    display_name = fields.Char(string='Display Name', compute='_compute_display_name', store=True)
    
    assignment_id = fields.Many2one('ojt.assignment', string='Assignment', required=True, ondelete='cascade')
    participant_id = fields.Many2one('ojt.participant', string='Participant', required=True, ondelete='cascade')
    submitted_on = fields.Datetime(string='Submitted On', default=fields.Datetime.now)
    attachment_ids = fields.Many2many('ir.attachment', string='Attachments')
    url_link = fields.Char(string='Submission URL')
    score = fields.Float(string='Score')
    reviewer_id = fields.Many2one('res.partner', string='Reviewer')
    feedback = fields.Html(string='Feedback')
    late = fields.Boolean(string='Late Submission', compute='_compute_late', store=True)
    feedback_summary = fields.Char(string='Feedback Summary')
    reviewed_on = fields.Datetime(string='Reviewed On', default=fields.Datetime.now)
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('scored', 'Scored')
    ], string='State', default='submitted')
    
    batch_id = fields.Many2one(
        'ojt.batch', 
        string='Batch',
        related='assignment_id.batch_id',
        store=True
    )

    participant_notes = fields.Text(string='Catatan Peserta')
    
    @api.depends('participant_id', 'assignment_id', 'submitted_on')
    def _compute_display_name(self):
        for record in self:
            if record.participant_id and record.assignment_id:
                record.display_name = f"{record.participant_id.name} - {record.assignment_id.name} - {record.submitted_on}"
            else:
                record.display_name = "New Submission"
    
    @api.depends('submitted_on', 'assignment_id.deadline')
    def _compute_late(self):
        for record in self:
            if record.submitted_on and record.assignment_id.deadline:
                record.late = record.submitted_on > record.assignment_id.deadline
            else:
                record.late = False
    
    @api.constrains('score')
    def _check_score(self):
        for record in self:
            if record.score and record.assignment_id.max_score and record.score > record.assignment_id.max_score:
                raise ValidationError("Score cannot be greater than maximum score!")
    

    
    def action_mark_scored(self):
        """Action untuk menandai submission sudah dinilai"""
        for record in self:
            record.state = 'scored'
            # Trigger recompute KPI participant
            if record.participant_id:
                record.participant_id._compute_kpi()
    
    def action_mark_submitted(self):
        """Action untuk menandai submission sudah dikumpulkan"""
        for record in self:
            record.state = 'submitted'
    
    def _send_submission_email(self):
        """Send email when assignment is submitted"""
        try:
            template = self.env.ref('solvera_ojt.email_template_assignment_submitted', raise_if_not_found=False)
            if template and self.state == 'submitted':
                template.send_mail(self.id, force_send=True)
                _logger.info(f"Assignment submitted email sent: {self.participant_id.email}")
        except Exception as e:
            _logger.error(f"Error sending assignment submitted email: {str(e)}")

    def _send_scored_email(self):
        """Send email when assignment is scored - Versi Diperbaiki"""
        for rec in self:
            try:
                if rec.state == 'scored' and rec.score is not None and rec.participant_id.email:
                    _logger.info(f"Starting email process for participant: {rec.participant_id.name}")
                    
                    template = self.env.ref('solvera_ojt.email_template_assignment_scored', raise_if_not_found=False)
                    
                    if not template:
                        _logger.error("Email template 'email_template_assignment_scored' not found")
                        continue
                    
                    if not rec.participant_id.email or '@' not in rec.participant_id.email:
                        _logger.error(f"Invalid email for participant: {rec.participant_id.email}")
                        continue
                    
                    template_ctx = {
                        'object': rec,
                        'participant_name': rec.participant_id.name.split('-')[0].strip() if '-' in rec.participant_id.name else rec.participant_id.name,
                        'assignment_name': rec.assignment_id.name,
                        'score': rec.score,
                        'max_score': rec.assignment_id.max_score,
                        'reviewer_name': rec.reviewer_id.name if rec.reviewer_id else 'Admin',
                    }
                    
                    email_result = template.sudo().with_context(template_ctx).send_mail(
                        rec.id, 
                        force_send=True,
                        email_values={'email_to': rec.participant_id.email}
                    )
                    
                    if email_result:
                        _logger.info(f"Email scored successfully sent to: {rec.participant_id.email}")
                        rec.message_post(
                            body=f"Email notifikasi nilai telah dikirim ke {rec.participant_id.email}",
                            subject="Email Nilai Dikirim"
                        )
                    else:
                        _logger.error(f"Email scored failed to send to: {rec.participant_id.email}")
                        
            except Exception as e:
                _logger.error(f"Error in _send_scored_email: {str(e)}")
                import traceback
                _logger.error(traceback.format_exc())

    @api.model
    def create(self, vals):
        record = super(OJTAssignmentSubmit, self).create(vals)
        # Send email for new submission
        if record.state == 'submitted':
            record._send_submission_email()
        return record

    def write(self, vals):
        """Override write method dengan logika email yang lebih robust"""
        if 'score' in vals or 'state' in vals:
            _logger.info(f"Writing assignment submit - Score: {vals.get('score')}, State: {vals.get('state')}")
        
        send_scored_email = False
        score_changed = 'score' in vals and vals.get('score') is not None
        state_changed_to_scored = 'state' in vals and vals.get('state') == 'scored'
        
        if score_changed or state_changed_to_scored:
            send_scored_email = True
            _logger.info(f"Trigger scored email: score_changed={score_changed}, state_changed={state_changed_to_scored}")
        
        result = super(OJTAssignmentSubmit, self).write(vals)
        
        if send_scored_email:
            _logger.info(f"Starting email process for {len(self)} records")
            for record in self:
                try:
                    record._send_scored_email()
                    self.env.cr.commit()
                except Exception as e:
                    _logger.error(f"Error in post-write email: {str(e)}")
                    self.env.cr.rollback()
        
        return result
    
    