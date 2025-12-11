from odoo import models, fields, api
from odoo.exceptions import ValidationError

class OJTBatch(models.Model):
    _name = 'ojt.batch'
    _description = 'OJT Batch Program'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    
    name = fields.Char(string='Batch Name', required=True, tracking=True)
    code = fields.Char(string='Batch Code', required=True, index=True, copy=False)
    job_id = fields.Many2one('hr.job', string='Recruitment Job', tracking=True)
    description = fields.Html(string='Description')
    department_id = fields.Many2one('hr.department', string='Department')
    mentor_ids = fields.Many2many('res.partner', string='Mentors')
    start_date = fields.Date(string='Start Date', required=True, tracking=True)
    end_date = fields.Date(string='End Date', required=True, tracking=True)
    
    mode = fields.Selection([
        ('online', 'Online'),
        ('offline', 'Offline'), 
        ('hybrid', 'Hybrid')
    ], string='Mode', default='online', tracking=True)
    
    capacity = fields.Integer(string='Capacity', default=0)
    participant_ids = fields.One2many('ojt.participant', 'batch_id', string='Participants')
    event_link_ids = fields.One2many('ojt.event.link', 'batch_id', string='Event Links')
    course_ids = fields.Many2many('slide.channel', string='Courses')
    survey_id = fields.Many2one('survey.survey', string='Evaluation Survey')
    
    # Certificate rules
    certificate_rule_attendance = fields.Float(
        string='Min Attendance %', 
        default=80.0,
        help='Minimum attendance percentage for certificate'
    )
    certificate_rule_score = fields.Float(
        string='Min Score', 
        default=70.0,
        help='Minimum final score for certificate'
    )
    
    progress_ratio = fields.Float(
        string='Progress Ratio', 
        compute='_compute_progress_ratio',
        store=True,
        digits=(5, 2)
    )
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('recruitment', 'Recruitment'), 
        ('ongoing', 'Ongoing'),
        ('done', 'Done'),
        ('cancelled', 'Cancelled')
    ], string='State', default='draft', tracking=True)
    
    color = fields.Integer(string='Color Index')
    company_id = fields.Many2one('res.company', string='Company', 
                               default=lambda self: self.env.company)
    active = fields.Boolean(default=True)
    
    # Computed fields
    participant_count = fields.Integer(
        compute='_compute_participant_count',
        string='Participant Count'
    )
    
    assignment_count = fields.Integer(
        compute='_compute_assignment_count',
        string='Assignment Count'
    )
    
    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for record in self:
            if record.start_date and record.end_date:
                if record.start_date > record.end_date:
                    raise ValidationError("End date cannot be before start date!")
    
    @api.depends('participant_ids')
    def _compute_progress_ratio(self):
        for record in self:
            if record.participant_ids:
                active_participants = record.participant_ids.filtered(lambda p: p.state == 'active')
                if active_participants:
                    total_progress = sum(p.attendance_rate or 0 for p in active_participants) / len(active_participants)
                    record.progress_ratio = min(total_progress, 100.0)
                else:
                    record.progress_ratio = 0.0
            else:
                record.progress_ratio = 0.0
    
    def _compute_participant_count(self):
        for record in self:
            record.participant_count = len(record.participant_ids)
    
    def _compute_assignment_count(self):
        for record in self:
            record.assignment_count = self.env['ojt.assignment'].search_count([('batch_id', '=', record.id)])
    
    def action_start_recruitment(self):
        self.write({'state': 'recruitment'})
    
    def action_start_batch(self):
        self.write({'state': 'ongoing'})
    
    def action_complete_batch(self):
        self.write({'state': 'done'})
    
    def action_cancel_batch(self):
        self.write({'state': 'cancelled'})
    
    def action_draft_batch(self):
        self.write({'state': 'draft'})