from odoo import http
from odoo.http import request
from odoo import fields
import logging
from datetime import datetime, timedelta

_logger = logging.getLogger(__name__)

class OJTQRAttendanceController(http.Controller):

    @http.route('/ojt/attend/qr/<string:qr_token>', type='http', auth="user", website=True)
    def qr_attendance(self, qr_token, **kw):
        """Handle QR code attendance - DIPERBAIKI DENGAN IMPORT"""
        try:
            # Validasi format token
            if not qr_token or len(qr_token) < 10:
                return request.render('solvera_ojt.qr_attendance_error', {
                    'error': 'QR Code tidak valid!'
                })

            # Find event by QR token
            event_link = request.env['ojt.event.link'].sudo().search([
                ('qr_token', '=', qr_token)
            ], limit=1)
            
            if not event_link:
                return request.render('solvera_ojt.qr_attendance_error', {
                    'error': 'Event tidak ditemukan atau QR code sudah kedaluwarsa!'
                })
            
            # Find participant
            participant = request.env['ojt.participant'].sudo().search([
                ('partner_id', '=', request.env.user.partner_id.id),
                ('batch_id', '=', event_link.batch_id.id)
            ], limit=1)
            
            if not participant:
                return request.render('solvera_ojt.qr_attendance_error', {
                    'error': 'Anda bukan peserta OJT yang valid untuk batch ini!'
                })
            
            # Check if event is within acceptable time range
            current_time = fields.Datetime.now()
            time_buffer = 30  # 30 minutes buffer
            
            # Allow check-in 30 minutes before and 60 minutes after start
            check_in_start = event_link.date_begin - timedelta(minutes=time_buffer)
            check_in_end = event_link.date_begin + timedelta(minutes=60)
            
            # Allow check-out after check-in and until 30 minutes after event end
            check_out_end = event_link.date_end + timedelta(minutes=30)
            
            # Find existing attendance
            attendance = request.env['ojt.attendance'].sudo().search([
                ('participant_id', '=', participant.id),
                ('event_link_id', '=', event_link.id)
            ], limit=1)
            
            action_taken = ""
            message = ""
            
            if not attendance:
                # Check if within check-in time
                if current_time < check_in_start:
                    return request.render('solvera_ojt.qr_attendance_error', {
                        'error': f'Check-in belum dibuka. Buka pada: {check_in_start}'
                    })
                elif current_time > check_in_end:
                    return request.render('solvera_ojt.qr_attendance_error', {
                        'error': 'Waktu check-in sudah habis!'
                    })
                
                # Create new attendance with check-in
                attendance = request.env['ojt.attendance'].sudo().create({
                    'batch_id': event_link.batch_id.id,
                    'event_link_id': event_link.id,
                    'participant_id': participant.id,
                    'check_in': current_time,
                    'presence': 'present',
                    'method': 'qr',
                })
                action_taken = "check_in"
                message = "Check-in berhasil! Selamat datang di event."
                
            elif attendance and not attendance.check_out:
                # Check if within check-out time
                if current_time < attendance.check_in:
                    return request.render('solvera_ojt.qr_attendance_error', {
                        'error': 'Tidak bisa check-out sebelum check-in!'
                    })
                elif current_time > check_out_end:
                    return request.render('solvera_ojt.qr_attendance_error', {
                        'error': 'Waktu check-out sudah habis!'
                    })
                
                # Check-out
                attendance.write({
                    'check_out': current_time,
                    'method': 'qr'
                })
                action_taken = "check_out"
                # Calculate duration
                duration = (current_time - attendance.check_in).total_seconds() / 60.0
                message = f"Check-out berhasil! Durasi kehadiran: {duration:.1f} menit."
                
            else:
                # Already checked out
                action_taken = "already_checked_out"
                duration = (attendance.check_out - attendance.check_in).total_seconds() / 60.0
                message = f"Anda sudah check-out sebelumnya. Durasi kehadiran: {duration:.1f} menit."
            
            return request.render('solvera_ojt.qr_attendance_success', {
                'event': event_link,
                'attendance': attendance,  
                'action_taken': action_taken,  
                'message': message,
                'current_time': current_time,
                'participant': participant, 
            })
            
        except Exception as e:
            _logger.error(f"QR Attendance Error: {str(e)}", exc_info=True)
            return request.render('solvera_ojt.qr_attendance_error', {
                'error': f'Terjadi error sistem: {str(e)}'
            })