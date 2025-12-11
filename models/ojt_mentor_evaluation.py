from odoo import models, fields, api
from odoo.exceptions import ValidationError

class OJTMentorEvaluation(models.Model):
    _name = 'ojt.mentor.evaluation'
    _description = 'Mentor Evaluation for OJT Participants'
    _rec_name = 'display_name'

    display_name = fields.Char(
        string='Display Name', 
        compute='_compute_display_name', 
        store=True
    )
    
    batch_id = fields.Many2one(
        'ojt.batch', 
        string='OJT Batch',
        required=True,
        domain="[('state', 'in', ['ongoing', 'done'])]"
    )
    mentor_id = fields.Many2one(
        'res.partner', 
        string='Mentor',
        required=True,
        domain="[('is_company', '=', False)]"
    )
    participant_id = fields.Many2one(
        'ojt.participant', 
        string='Participant',
        required=True,
        domain="[('batch_id', '=', batch_id)]"
    )
    
    # Evaluation Criteria (1-5 scale)
    discipline_score = fields.Float(
        string='Discipline',
        required=True,
        help="Score for discipline and punctuality (1-5)"
    )
    teamwork_score = fields.Float(
        string='Teamwork', 
        required=True,
        help="Score for teamwork and collaboration (1-5)"
    )
    initiative_score = fields.Float(
        string='Initiative',
        required=True,
        help="Score for initiative and proactivity (1-5)"
    )
    communication_score = fields.Float(
        string='Communication',
        required=True,
        help="Score for communication skills (1-5)"
    )
    learning_score = fields.Float(
        string='Learning Ability',
        required=True,
        help="Score for learning ability and adaptability (1-5)"
    )
    
    total_score = fields.Float(
        string='Total Score',
        compute='_compute_total_score',
        store=True,
        digits=(3, 2)
    )
    comments = fields.Text(string='Mentor Comments')
    
    evaluation_date = fields.Date(
        string='Evaluation Date',
        default=fields.Date.today
    )
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved')
    ], string='Status', default='draft')

    @api.depends('mentor_id', 'participant_id', 'evaluation_date')
    def _compute_display_name(self):
        for record in self:
            if record.mentor_id and record.participant_id:
                record.display_name = f"{record.mentor_id.name} - {record.participant_id.name} - {record.evaluation_date}"
            else:
                record.display_name = "New Evaluation"

    @api.depends('discipline_score', 'teamwork_score', 'initiative_score', 
                 'communication_score', 'learning_score')  # PERBAIKAN: communication_score bukan communition_score
    def _compute_total_score(self):
        for record in self:
            scores = [
                record.discipline_score,
                record.teamwork_score,
                record.initiative_score, 
                record.communication_score,  # PERBAIKAN: typo diperbaiki
                record.learning_score
            ]
            valid_scores = [s for s in scores if s > 0]
            record.total_score = sum(valid_scores) / len(valid_scores) if valid_scores else 0.0

    @api.constrains('discipline_score', 'teamwork_score', 'initiative_score',
                   'communication_score', 'learning_score')  # PERBAIKAN: typo diperbaiki
    def _check_score_range(self):
        for record in self:
            scores = [
                ('Discipline', record.discipline_score),
                ('Teamwork', record.teamwork_score),
                ('Initiative', record.initiative_score),
                ('Communication', record.communication_score),  # PERBAIKAN: typo diperbaiki
                ('Learning', record.learning_score)
            ]
            
            for field_name, score in scores:
                if score < 1 or score > 5:
                    raise ValidationError(
                        f"{field_name} score must be between 1 and 5. Current value: {score}"
                    )

    @api.constrains('mentor_id', 'participant_id', 'evaluation_date')
    def _check_unique_evaluation(self):
        for record in self:
            existing = self.search([
                ('mentor_id', '=', record.mentor_id.id),
                ('participant_id', '=', record.participant_id.id),
                ('evaluation_date', '=', record.evaluation_date),
                ('id', '!=', record.id)
            ])
            if existing:
                raise ValidationError(
                    "An evaluation for this participant by this mentor already exists for this date!"
                )

    def action_submit(self):
        """Submit evaluation dengan validation state"""
        for evaluation in self:
            if evaluation.state != 'draft':
                raise ValidationError("Hanya evaluation dalam state draft yang bisa disubmit!")
            
            # Update participant's mentor score (convert 1-5 scale to 0-100 scale)
            if evaluation.participant_id:
                # Convert scale 1-5 to 0-100 (1=0, 5=100)
                mentor_score_percentage = (evaluation.total_score - 1) * 25.0
                evaluation.participant_id.mentor_score = mentor_score_percentage
            
            evaluation.state = 'submitted'

    def action_approve(self):
        """Approve evaluation dengan validation state"""
        for evaluation in self:
            if evaluation.state != 'submitted':
                raise ValidationError("Hanya evaluation dalam state submitted yang bisa diapprove!")
            evaluation.state = 'approved'

    def action_draft(self):
        """Set to draft dengan validation state"""
        for evaluation in self:
            if evaluation.state not in ['submitted', 'approved']:
                raise ValidationError("Hanya evaluation dalam state submitted atau approved yang bisa dikembalikan ke draft!")
            evaluation.state = 'draft'