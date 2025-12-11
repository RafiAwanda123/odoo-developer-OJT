from odoo import models, fields, api
from odoo.exceptions import ValidationError

class OJTAttendance(models.Model):
    _name = 'ojt.attendance'
    _description = 'OJT Attendance'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    
    batch_id = fields.Many2one('ojt.batch', string='Batch', required=True)
    event_link_id = fields.Many2one('ojt.event.link', string='Event', required=True)
    event_id = fields.Many2one('event.event', string='Event', related='event_link_id.event_id', store=True)
    participant_id = fields.Many2one('ojt.participant', string='Participant', required=True)
    check_in = fields.Datetime(string='Check In')
    check_out = fields.Datetime(string='Check Out')
    presence = fields.Selection([
        ('present', 'Present'),
        ('late', 'Late'),
        ('absent', 'Absent')
    ], string='Presence', default='present')
    method = fields.Selection([
        ('qr', 'QR Scan'),
        ('online', 'Online Join'),
        ('manual', 'Manual')
    ], string='Method', default='manual')
    duration_minutes = fields.Float(string='Duration (minutes)', compute='_compute_duration', store=True)
    notes = fields.Text(string='Notes')
    
    # Status untuk UI
    attendance_status = fields.Selection([
        ('checked_in', 'Checked In'),
        ('checked_out', 'Checked Out'),
        ('not_checked', 'Not Checked')
    ], string='Attendance Status', compute='_compute_attendance_status', store=True)
    
    @api.depends('check_in', 'check_out')
    def _compute_duration(self):
        for record in self:
            if record.check_in and record.check_out:
                delta = record.check_out - record.check_in
                record.duration_minutes = delta.total_seconds() / 60.0
            else:
                record.duration_minutes = 0.0
    
    @api.depends('check_in', 'check_out')
    def _compute_attendance_status(self):
        """Compute attendance status based on check_in and check_out"""
        for record in self:
            if record.check_in and record.check_out:
                record.attendance_status = 'checked_out'
            elif record.check_in:
                record.attendance_status = 'checked_in'
            else:
                record.attendance_status = 'not_checked'
    
    def action_check_in(self):
        """Action untuk check-in participant"""
        for record in self:
            if not record.check_in:
                record.write({
                    'check_in': fields.Datetime.now(),
                    'method': 'manual',
                    'presence': 'present'
                })
    
    def action_check_out(self):
        """Action untuk check-out participant"""
        for record in self:
            if record.check_in and not record.check_out:
                record.write({
                    'check_out': fields.Datetime.now(),
                    'method': 'manual'
                })
    
    _sql_constraints = [
    ('unique_participant_event', 'unique(participant_id, event_link_id)', 'Participant can only have one attendance per event!'),
    ]