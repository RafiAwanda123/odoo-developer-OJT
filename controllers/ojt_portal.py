from odoo import http
from odoo.http import request
from odoo import fields
import logging
from datetime import datetime, timedelta

_logger = logging.getLogger(__name__)

class OJTPortalController(http.Controller):

    @http.route('/ojt/login', type='http', auth="public", website=True)
    def ojt_login(self, **kw):
        """Halaman login khusus OJT"""
        return request.render('solvera_ojt.ojt_login_template', {})

    @http.route('/my/ojt', type='http', auth="user", website=True)
    def my_ojt_dashboard(self, **kw):
        """Dashboard OJT - Diperbaiki untuk Handle Participant State"""
        try:
            participant = request.env['ojt.participant'].sudo().search([
                ('partner_id', '=', request.env.user.partner_id.id)
            ], limit=1)
            
            if not participant:
                return request.redirect('/my')
            
            if participant.state == 'completed':
                certificates = request.env['ojt.certificate'].sudo().search([
                    ('participant_id', '=', participant.id)
                ])
                
                return request.render('solvera_ojt.portal_my_ojt_completed', {
                    'participant': participant,
                    'certificates': certificates,
                    'current_time': fields.Datetime.now(),
                })
            
            elif participant.state == 'active':
                participant._compute_kpi()
                
                event_links = []
                if participant.batch_id:
                    event_links = request.env['ojt.event.link'].sudo().search([
                        ('batch_id', '=', participant.batch_id.id)
                    ], order='date_begin ASC')
                
                current_time = fields.Datetime.now()
                buffer_time = timedelta(minutes=10)
                
                upcoming_events = []
                for event_link in event_links:
                    if event_link.date_begin > (current_time + buffer_time):
                        upcoming_events.append(event_link)
                
                upcoming_events = upcoming_events[:5]
                
                assignments = []
                assignment_data = []
                if participant.batch_id:
                    assignments = request.env['ojt.assignment'].sudo().search([
                        ('batch_id', '=', participant.batch_id.id)
                    ], order='deadline ASC')
                    
                    for assignment in assignments:
                        submission = request.env['ojt.assignment.submit'].sudo().search([
                            ('assignment_id', '=', assignment.id),
                            ('participant_id', '=', participant.id)
                        ], limit=1)
                        
                        assignment_dict = {
                            'assignment': assignment,
                            'submission': submission,
                            'has_submitted': bool(submission),
                            'is_scored': False,
                            'score': 0.0
                        }
                        
                        if submission:
                            assignment_dict['is_scored'] = submission.state == 'scored'
                            assignment_dict['score'] = submission.score if submission.score else 0.0
                        
                        assignment_data.append(assignment_dict)
                
                total_events = len(event_links)
                attended_events = len(participant.attendance_ids.filtered(
                    lambda a: a.presence in ['present', 'late']
                ))
                
                total_assignments = len(assignments)
                submitted_assignments = len([a for a in assignment_data if a['has_submitted']])
                
                attendance_progress = (attended_events / total_events * 100) if total_events > 0 else 0
                assignment_progress = (submitted_assignments / total_assignments * 100) if total_assignments > 0 else 0
                ojt_progress = (attendance_progress + assignment_progress) / 2
                
                return request.render('solvera_ojt.portal_my_ojt_dashboard', {
                    'participant': participant,
                    'upcoming_events': upcoming_events,
                    'assignment_data': assignment_data,
                    'ojt_progress': ojt_progress,
                    'attendance_progress': attendance_progress,
                    'assignment_progress': assignment_progress,
                    'current_time': current_time,
                })
            else:
                return request.redirect('/my')
                
        except Exception as e:
            _logger.error(f"Error loading OJT dashboard: {str(e)}", exc_info=True)
            return request.redirect('/my')

    @http.route('/my/ojt/assignments', type='http', auth="user", website=True)
    def my_ojt_assignments(self, **kw):
        """Halaman tugas OJT dengan struktur data yang konsisten"""
        participant = request.env['ojt.participant'].sudo().search([
            ('partner_id', '=', request.env.user.partner_id.id)
        ], limit=1)
        
        if not participant:
            return request.redirect('/my')
            
        assignments = request.env['ojt.assignment'].sudo().search([
            ('batch_id', '=', participant.batch_id.id)
        ])
        
        assignment_data = []
        for assignment in assignments:
            submission = request.env['ojt.assignment.submit'].sudo().search([
                ('assignment_id', '=', assignment.id),
                ('participant_id', '=', participant.id)
            ], limit=1)
            
            assignment_dict = {
                'assignment': assignment,
                'submission': submission,
                'has_submitted': bool(submission),
                'is_scored': False,
                'score': 0.0
            }
            
            if submission:
                assignment_dict['is_scored'] = submission.state == 'scored'
                assignment_dict['score'] = submission.score if submission.score else 0.0
            
            assignment_data.append(assignment_dict)
        
        return request.render('solvera_ojt.portal_my_ojt_assignments', {
            'participant': participant,
            'assignment_data': assignment_data,
            'current_time': fields.Datetime.now(),
        })

    @http.route('/my/ojt/assignment/submit/<int:assignment_id>', type='http', auth="user", website=True)
    def my_ojt_assignment_submit(self, assignment_id, **kw):
        """Halaman submit tugas"""
        participant = request.env['ojt.participant'].sudo().search([
            ('partner_id', '=', request.env.user.partner_id.id)
        ], limit=1)
        
        if not participant:
            return request.redirect('/my')
            
        assignment = request.env['ojt.assignment'].sudo().browse(assignment_id)
        
        # Cek apakah submission sudah ada
        existing_submission = request.env['ojt.assignment.submit'].sudo().search([
            ('assignment_id', '=', assignment_id),
            ('participant_id', '=', participant.id)
        ], limit=1)
        
        return request.render('solvera_ojt.portal_my_ojt_assignment_submit', {
            'participant': participant,
            'assignment': assignment,
            'existing_submission': existing_submission,
        })

    @http.route('/my/ojt/assignment/submit/<int:assignment_id>', type='http', auth="user", website=True, methods=['GET', 'POST'])
    def my_ojt_assignment_submit(self, assignment_id, **kw):
        """Halaman submit tugas - Handle GET dan POST"""
        try:
            participant = request.env['ojt.participant'].sudo().search([
                ('partner_id', '=', request.env.user.partner_id.id)
            ], limit=1)
            
            if not participant:
                return request.redirect('/my')
                
            assignment = request.env['ojt.assignment'].sudo().browse(assignment_id)
            
            if not assignment.exists():
                return request.redirect('/my/ojt/assignments?error=assignment_not_found')
            
            # Handle POST request - form submission
            if request.httprequest.method == 'POST':
                return self._handle_assignment_submission(assignment_id, participant, kw)
            
            # Handle GET request - show form
            existing_submission = request.env['ojt.assignment.submit'].sudo().search([
                ('assignment_id', '=', assignment_id),
                ('participant_id', '=', participant.id)
            ], limit=1)
            
            return request.render('solvera_ojt.portal_my_ojt_assignment_submit', {
                'participant': participant,
                'assignment': assignment,
                'existing_submission': existing_submission,
            })
            
        except Exception as e:
            _logger.error(f"Error in assignment submit page: {str(e)}")
            return request.redirect('/my/ojt/assignments?error=load_failed')

    def _handle_assignment_submission(self, assignment_id, participant, post_data):
        """Handle form submission untuk assignment"""
        try:
            assignment = request.env['ojt.assignment'].sudo().browse(assignment_id)
            submission_url = post_data.get('submission_url', '').strip()
            participant_notes = post_data.get('notes', '').strip()
            
            # Validasi required fields
            if not submission_url:
                return request.redirect(f'/my/ojt/assignment/submit/{assignment_id}?error=url_required')
            
            # Cek apakah submission sudah ada
            existing_submission = request.env['ojt.assignment.submit'].sudo().search([
                ('assignment_id', '=', assignment_id),
                ('participant_id', '=', participant.id)
            ], limit=1)
            
            submission_vals = {
                'url_link': submission_url,
                'participant_notes': participant_notes,
                'submitted_on': fields.Datetime.now(),
            }
            
            if existing_submission:
                # Update existing submission - BOLEH UPDATE!
                existing_submission.write(submission_vals)
                _logger.info(f"Updated submission for {participant.name} - {assignment.name}")
            else:
                # Create new submission
                submission_vals.update({
                    'assignment_id': assignment_id,
                    'participant_id': participant.id,
                    'state': 'submitted',
                })
                request.env['ojt.assignment.submit'].sudo().create(submission_vals)
                _logger.info(f"Created new submission for {participant.name} - {assignment.name}")
            
            return request.redirect('/my/ojt/assignments?success=submission_saved')
            
        except Exception as e:
            _logger.error(f"Error submitting assignment: {str(e)}")
            return request.redirect(f'/my/ojt/assignment/submit/{assignment_id}?error=submission_failed')

    @http.route('/my/ojt/attendance', type='http', auth="user", website=True)
    def my_ojt_attendance(self, **kw):
        """Halaman kehadiran OJT - DIPERBAIKI LOGIKA EVENT"""
        try:
            participant = request.env['ojt.participant'].sudo().search([
                ('partner_id', '=', request.env.user.partner_id.id)
            ], limit=1)
            
            if not participant:
                return request.redirect('/my')
            
            if not participant.batch_id:
                return request.redirect('/my/ojt?error=no_batch')
            
            # Get all events untuk batch participant
            event_links = request.env['ojt.event.link'].sudo().search([
                ('batch_id', '=', participant.batch_id.id)
            ], order='date_begin DESC')
            
            # Filter hanya event yang sedang berlangsung atau sudah dimulai (dalam 10 menit)
            current_time = fields.Datetime.now()
            buffer_time = timedelta(minutes=10)
            
            active_events = []
            for event_link in event_links:
                # Event aktif: sudah mulai atau dalam 10 menit sebelum mulai
                if event_link.date_begin <= (current_time + buffer_time):
                    active_events.append(event_link)
            
            # Get attendance records
            attendance_records = request.env['ojt.attendance'].sudo().search([
                ('participant_id', '=', participant.id)
            ])
            
            # Create attendance map untuk lookup cepat
            attendance_map = {}
            for rec in attendance_records:
                if rec.event_link_id:
                    attendance_map[rec.event_link_id.id] = rec
            
            events_with_attendance = []
            present_count = 0
            ongoing_count = 0
            
            for event_link in active_events:
                if not event_link:
                    continue
                    
                attendance = attendance_map.get(event_link.id)
                
                # Hitung statistik
                if attendance and attendance.check_in:
                    present_count += 1
                    if attendance.check_in and not attendance.check_out:
                        ongoing_count += 1
                
                # Tentukan status kehadiran dengan default values
                has_attendance = bool(attendance)
                has_checked_in = has_attendance and bool(attendance.check_in) if attendance else False
                has_checked_out = has_attendance and bool(attendance.check_out) if attendance else False
                
                can_check_in = not has_checked_in or has_checked_out
                can_check_out = has_checked_in and not has_checked_out
                
                # Tentukan status event berdasarkan waktu
                event_status = "upcoming"
                if event_link.date_begin and event_link.date_begin <= current_time:
                    if event_link.date_end and event_link.date_end >= current_time:
                        event_status = "ongoing"
                    else:
                        event_status = "completed"
                        
                event_data = {
                    'event_link': event_link,
                    'attendance': attendance,
                    'can_check_in': can_check_in,
                    'can_check_out': can_check_out,
                    'has_checked_in': has_checked_in,
                    'has_checked_out': has_checked_out,
                    'event_status': event_status,
                    'duration_minutes': attendance.duration_minutes if attendance else 0.0,
                }
                events_with_attendance.append(event_data)
            
            return request.render('solvera_ojt.portal_my_ojt_attendance', {
                'participant': participant,
                'events_with_attendance': events_with_attendance,
                'total_events': len(active_events),
                'present_events': present_count,
                'ongoing_events': ongoing_count,
                'current_time': current_time,
            })
            
        except Exception as e:
            _logger.error("Error in attendance page: %s", str(e), exc_info=True)
            return request.render('solvera_ojt.qr_attendance_error', {
                'error': f'System Error: {str(e)}'
            })

    @http.route('/my/ojt/certificates', type='http', auth="user", website=True)
    def my_ojt_certificates(self, **kw):
        """Halaman sertifikat OJT"""
        participant = request.env['ojt.participant'].sudo().search([
            ('partner_id', '=', request.env.user.partner_id.id)
        ], limit=1)
        
        if not participant:
            return request.redirect('/my')
        
        certificates = request.env['ojt.certificate'].sudo().search([
            ('participant_id', '=', participant.id)
        ])
        
        return request.render('solvera_ojt.portal_my_ojt_certificates', {
            'participant': participant,
            'certificates': certificates,
        })

    @http.route('/my/ojt/attendance/checkin/<int:event_link_id>', type='http', auth="user", website=True)
    def attendance_checkin(self, event_link_id, **kw):
        """Check-in untuk event tertentu"""
        return self._handle_attendance_action(event_link_id, 'checkin')

    @http.route('/my/ojt/attendance/checkout/<int:event_link_id>', type='http', auth="user", website=True)
    def attendance_checkout(self, event_link_id, **kw):
        """Check-out untuk event tertentu"""
        return self._handle_attendance_action(event_link_id, 'checkout')

    def _handle_attendance_action(self, event_link_id, action):
        """Common method untuk handle check-in/out"""
        try:
            event_link = request.env['ojt.event.link'].sudo().browse(event_link_id)
            participant = request.env['ojt.participant'].sudo().search([
                ('partner_id', '=', request.env.user.partner_id.id)
            ], limit=1)
            
            if not event_link.exists():
                return request.redirect('/my/ojt/attendance?error=event_not_found')
            
            attendance = request.env['ojt.attendance'].sudo().search([
                ('participant_id', '=', participant.id),
                ('event_link_id', '=', event_link.id)
            ], limit=1)
            
            current_time = fields.Datetime.now()
            
            if action == 'checkin':
                if attendance and attendance.check_in:
                    return request.redirect('/my/ojt/attendance?error=already_checked_in')
                
                if not attendance:
                    # Create new attendance
                    request.env['ojt.attendance'].sudo().create({
                        'batch_id': event_link.batch_id.id,
                        'event_link_id': event_link.id,
                        'participant_id': participant.id,
                        'check_in': current_time,
                        'presence': 'present',
                        'method': 'manual',
                    })
                else:
                    # Update existing attendance
                    attendance.write({
                        'check_in': current_time,
                        'method': 'manual'
                    })
                
                return request.redirect('/my/ojt/attendance?success=checkin_success')
            
            elif action == 'checkout':
                if not attendance or not attendance.check_in:
                    return request.redirect('/my/ojt/attendance?error=not_checked_in')
                
                if attendance.check_out:
                    return request.redirect('/my/ojt/attendance?error=already_checked_out')
                
                attendance.write({
                    'check_out': current_time,
                    'method': 'manual'
                })
                
                return request.redirect('/my/ojt/attendance?success=checkout_success')
            
        except Exception as e:
            _logger.error(f"Attendance {action} error: {str(e)}")
            return request.redirect(f'/my/ojt/attendance?error={action}_failed')