from odoo import http, fields
from odoo.http import request
import logging
import base64
from datetime import datetime

_logger = logging.getLogger(__name__)

class OJTCertificateController(http.Controller):

    @http.route('/ojt/certificate/download/<int:certificate_id>', type='http', auth="user", website=True)
    def download_certificate(self, certificate_id, **kw):
        """Download sertifikat OJT - VERSI DIPERBAIKI"""
        try:
            certificate = request.env['ojt.certificate'].sudo().browse(certificate_id)
            
            # Cari participant berdasarkan user yang login
            participant = request.env['ojt.participant'].sudo().search([
                ('partner_id', '=', request.env.user.partner_id.id)
            ], limit=1)
            
            # Validasi: hanya pemilik sertifikat yang bisa download
            if not certificate or not participant or certificate.participant_id.id != participant.id:
                return request.redirect('/my/ojt/certificates?error=unauthorized')
            
            return self._generate_simple_pdf(certificate)
            
        except Exception as e:
            _logger.error(f"Error downloading certificate: {str(e)}")
            return request.redirect('/my/ojt/certificates?error=download_failed')

    def _generate_simple_pdf(self, certificate):
        """Generate simple PDF certificate - VERSI DIPERBAIKI"""
        try:
            # Generate HTML content
            html_content = self._generate_certificate_html(certificate)
            
            # Convert ke PDF menggunakan report service
            pdf = request.env['ir.actions.report'].sudo()._run_wkhtmltopdf(
                [html_content],
                landscape=False,
                specific_paperformat_args={
                    'data-report-margin-top': 10,
                    'data-report-margin-bottom': 10,
                    'data-report-margin-left': 10,
                    'data-report-margin-right': 10
                }
            )
            
            if pdf:
                filename = f"Sertifikat_OJT_{certificate.serial}.pdf"
                return request.make_response(
                    pdf,
                    headers=[
                        ('Content-Type', 'application/pdf'),
                        ('Content-Disposition', f'attachment; filename="{filename}"')
                    ]
                )
            else:
                return self._generate_html_fallback(certificate)
                
        except Exception as e:
            _logger.error(f"Simple PDF generation failed: {str(e)}")
            return self._generate_html_fallback(certificate)

    def _generate_certificate_html(self, certificate):
        """Generate HTML content untuk certificate - VERSI DIPERBAIKI"""
        current_year = datetime.now().year
        company_name = certificate.batch_id.company_id.name or 'Solvera Indonesia'
        base_url = request.env['ir.config_parameter'].sudo().get_param('web.base.url')
        verification_url = f"{base_url}/ojt/certificate/verify/{certificate.serial}"
        
        # Generate QR code
        qr_code_html = ""
        if certificate.qr_code:
            try:
                qr_code_src = f"data:image/png;base64,{base64.b64encode(certificate.qr_code).decode()}"
                qr_code_html = f'<img src="{qr_code_src}" style="width: 120px; height: 120px; margin: 10px auto; display: block; border: 1px solid #ddd;"/>'
            except Exception as e:
                _logger.error(f"Error generating QR code image: {str(e)}")
                qr_code_html = '<p style="color: #666; font-style: italic;">QR Code tidak tersedia</p>'
        else:
            qr_code_html = '<p style="color: #666; font-style: italic;">QR Code tidak tersedia</p>'
        
        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <title>Sertifikat OJT - {certificate.serial}</title>
            <style>
                body {{
                    font-family: 'Arial', sans-serif;
                    margin: 0;
                    padding: 40px;
                    background: #f5f5f5;
                    min-height: 100vh;
                }}
                .certificate-container {{
                    background: white;
                    padding: 50px;
                    border-radius: 15px;
                    box-shadow: 0 5px 15px rgba(0,0,0,0.1);
                    text-align: center;
                    max-width: 800px;
                    margin: 0 auto;
                    border: 15px solid #f8f9fa;
                    position: relative;
                }}
                .watermark {{
                    position: absolute;
                    top: 50%;
                    left: 50%;
                    transform: translate(-50%, -50%) rotate(-45deg);
                    font-size: 80px;
                    color: rgba(0,0,0,0.05);
                    font-weight: bold;
                    z-index: 1;
                }}
                .content {{
                    position: relative;
                    z-index: 2;
                }}
                .header h1 {{
                    font-size: 32px;
                    color: #2c3e50;
                    margin: 0 0 10px 0;
                    text-transform: uppercase;
                }}
                .header h2 {{
                    font-size: 20px;
                    color: #3498db;
                    margin: 0 0 30px 0;
                }}
                .participant-name {{
                    font-size: 28px;
                    color: #2c3e50;
                    margin: 30px 0;
                    font-weight: bold;
                    text-transform: uppercase;
                }}
                .details {{
                    display: grid;
                    grid-template-columns: 1fr 1fr;
                    gap: 15px;
                    margin: 30px 0;
                    text-align: left;
                }}
                .detail-item {{
                    padding: 12px;
                    background: #f8f9fa;
                    border-radius: 6px;
                    border-left: 4px solid #3498db;
                }}
                .grade {{
                    font-size: 36px;
                    color: #e74c3c;
                    font-weight: bold;
                    margin: 20px 0;
                }}
                .footer {{
                    margin-top: 30px;
                    padding-top: 20px;
                    border-top: 1px solid #eee;
                    color: #7f8c8d;
                    font-size: 12px;
                }}
                .qr-section {{
                    margin: 20px 0;
                    padding: 15px;
                    background: #f8f9fa;
                    border-radius: 8px;
                }}
            </style>
        </head>
        <body>
            <div class="certificate-container">
                <div class="watermark">SERTIFIKAT</div>
                
                <div class="content">
                    <div class="header">
                        <h1>SERTIFIKAT OJT</h1>
                        <h2>{certificate.batch_id.name or 'Program OJT'}</h2>
                    </div>
                    
                    <div class="participant-name">
                        {certificate.participant_id.name or 'Peserta'}
                    </div>
                    
                    <p style="font-size: 16px; color: #666; margin: 20px 0;">
                        Telah menyelesaikan program On-the-Job Training dengan hasil sebagai berikut:
                    </p>
                    
                    <div class="details">
                        <div class="detail-item">
                            <strong>Nilai Akhir:</strong><br>
                            <span style="font-size: 20px; color: #2c3e50;">{certificate.final_score}</span>
                        </div>
                        <div class="detail-item">
                            <strong>Kehadiran:</strong><br>
                            <span style="font-size: 20px; color: #2c3e50;">{certificate.attendance_rate}%</span>
                        </div>
                        <div class="detail-item">
                            <strong>Tanggal Terbit:</strong><br>
                            {certificate.issued_on or 'Tidak tersedia'}
                        </div>
                        <div class="detail-item">
                            <strong>Nomor Sertifikat:</strong><br>
                            {certificate.serial or 'Tidak tersedia'}
                        </div>
                    </div>
                    
                    <div class="grade">
                        Grade: {certificate.grade or 'Tidak tersedia'}
                    </div>

                    <div class="qr-section">
                        <h3 style="margin: 0 0 10px 0;">Validasi Sertifikat</h3>
                        <p style="margin: 0 0 15px 0; font-size: 14px;">Scan QR code untuk verifikasi keaslian sertifikat</p>
                        {qr_code_html}
                        <p style="font-size: 12px; color: #666; margin: 10px 0 0 0;">
                            Atau kunjungi: {verification_url}
                        </p>
                    </div>
                </div>
                
                <div class="footer">
                    <p>Sertifikat ini diterbitkan secara digital dan dapat diverifikasi online</p>
                    <p>© {current_year} {company_name}</p>
                </div>
            </div>
        </body>
        </html>
        """

    @http.route('/ojt/certificate/verify/<string:serial>', type='http', auth="public", website=True)
    def verify_certificate(self, serial, **kw):
        """Verifikasi sertifikat oleh publik - VERSI DIPERBAIKI"""
        try:
            certificate = request.env['ojt.certificate'].sudo().search([
                ('serial', '=', serial),
                ('state', '=', 'issued')
            ], limit=1)
            
            if not certificate:
                return request.render('solvera_ojt.certificate_verification_error', {
                    'error': 'Sertifikat tidak ditemukan atau tidak valid!'
                })
            
            base_url = request.env['ir.config_parameter'].sudo().get_param('web.base.url')
            verification_url = f"{base_url}/ojt/certificate/verify/{certificate.serial}"
            
            return request.render('solvera_ojt.certificate_verification_success', {
                'certificate': certificate,
                'participant': certificate.participant_id,
                'batch': certificate.batch_id,
                'verification_url': verification_url,
                'current_year': datetime.now().year
            })
            
        except Exception as e:
            _logger.error(f"Error verifying certificate: {str(e)}")
            return request.render('solvera_ojt.certificate_verification_error', {
                'error': f'Terjadi error: {str(e)}'
            })