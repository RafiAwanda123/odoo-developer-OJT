from odoo import http
from odoo.http import request
import logging

_logger = logging.getLogger(__name__)

class OJTRegistrationController(http.Controller):

    @http.route(['/ojt/register'], type='http', auth="public", website=True)
    def ojt_register(self, **kw):
        """Render halaman form pendaftaran OJT."""
        try:
            # GUNAKAN SUDO untuk semua operasi database
            batches = request.env['ojt.batch'].sudo().search([('state', '=', 'recruitment')])
            return request.render('solvera_ojt.ojt_registration_form', {
                'batches': batches,
                'status': None
            })
        except Exception as e:
            _logger.error(f"Gagal memuat form pendaftaran: {e}")
            return request.not_found()

    @http.route(['/ojt/register/submit'], type='http', auth="public", website=True, csrf=False)
    def ojt_register_submit(self, **post):
        """Handle submit form pendaftaran."""
        try:
            name = (post.get('name') or '').strip()
            email = (post.get('email') or '').strip().lower()
            phone = (post.get('phone') or '').strip()
            cv_link = (post.get('cv_link') or '').strip()
            portfolio_url = (post.get('portfolio_url') or '').strip()
            batch_id = post.get('batch_id')

            # Validasi field wajib
            if not (name and email and phone and batch_id):
                raise ValueError("Semua field wajib diisi.")

            try:
                batch_id = int(batch_id)
            except ValueError:
                raise ValueError("Batch tidak valid.")

            # GUNAKAN SUDO untuk semua operasi database
            env_sudo = request.env['ojt.participant'].sudo()

            # Cek apakah email sudah terdaftar di batch tersebut
            existing = env_sudo.search([
                ('email', '=', email),
                ('batch_id', '=', batch_id)
            ], limit=1)
            if existing:
                raise ValueError("Email ini sudah terdaftar pada batch yang sama.")

            # Cek apakah user/partner sudah ada
            Partner = request.env['res.partner'].sudo()
            partner = Partner.search([('email', '=', email)], limit=1)
            
            if not partner:
                partner = Partner.create({
                    'name': name,
                    'email': email,
                    'phone': phone,
                })
            else:
                # Jika partner sudah ada, update data jika perlu
                partner.write({
                    'name': name,
                    'phone': phone,
                })

            # Buat participant baru
            batch_obj = request.env['ojt.batch'].sudo().browse(batch_id)
            participant = env_sudo.create({
                'name': f"{name} - {batch_obj.name or 'Unknown Batch'}",
                'email': email,
                'phone': phone,
                'cv_link': cv_link,
                'portfolio_url': portfolio_url,
                'partner_id': partner.id,
                'batch_id': batch_id,
                'state': 'pending',
            })

            # Kirim email notifikasi pendaftaran - GUNAKAN SUDO
            try:
                template = request.env.ref('solvera_ojt.email_template_ojt_registration_pending', raise_if_not_found=False)
                if template and participant.email:
                    # GUNAKAN SUDO untuk send_mail
                    template.sudo().send_mail(participant.id, force_send=True)
                    _logger.info(f"Email konfirmasi pendaftaran dikirim ke {participant.email}")
            except Exception as mail_err:
                _logger.warning(f"Email gagal dikirim ke {participant.email}: {mail_err}")

            return request.render('solvera_ojt.ojt_registration_form', {
                'status': 'success',
                'message': "Pendaftaran berhasil! Silakan tunggu konfirmasi dari admin melalui email.",
                'batches': request.env['ojt.batch'].sudo().search([('state', '=', 'recruitment')])
            })

        except Exception as e:
            _logger.error(f" Gagal mendaftar OJT: {e}")
            return request.render('solvera_ojt.ojt_registration_form', {
                'status': 'error',
                'error': str(e),
                'batches': request.env['ojt.batch'].sudo().search([('state', '=', 'recruitment')])
            })