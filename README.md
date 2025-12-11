# 🎓 Solvera OJT Management System

![Odoo Version](https://img.shields.io/badge/Odoo-18.0%2B-purple?style=flat-square&logo=odoo)
![Python](https://img.shields.io/badge/Python-3.8%2B-blue?style=flat-square&logo=python)
![License](https://img.shields.io/badge/License-LGPL--3-green?style=flat-square)

## 📋 Tentang Modul
**Solvera OJT Management** adalah sistem manajemen pelatihan *end-to-end* yang dibangun sebagai Custom Add-on Odoo. Modul ini mendigitalkan seluruh siklus program magang (On-the-Job Training), mulai dari pembukaan batch, pelacakan absensi, penilaian tugas, evaluasi mentor, hingga penerbitan sertifikat digital yang terverifikasi secara otomatis.

Modul ini dirancang untuk menggantikan pengelolaan manual (spreadsheet), memberikan transparansi progres peserta, dan mengotomatisasi tugas-tugas administratif HR/Trainer.

## ✨ Fitur Unggulan

### 1. Manajemen Batch & Peserta
* **Batch Program:** Pengelolaan peserta berdasarkan angkatan (Batch) dengan status *Recruitment, Ongoing, Done*.
* **Participant Tracking:** Monitor status peserta (*Active, Completed, Failed*) secara *real-time*.
* **Portal Access:** Integrasi dengan Website Portal Odoo agar peserta bisa melihat tugas dan nilai mereka sendiri.

### 2. Smart Scoring System (KPI)
Nilai akhir peserta dihitung secara otomatis oleh sistem dengan formula:
* **70%** Rata-rata Nilai Tugas (*Assignment Score*).
* **30%** Evaluasi Mentor (*Soft Skill Score*).
* **Attendance Rate:** Persentase kehadiran dihitung otomatis dari data absensi.

### 3. Absensi QR Code
* **QR Generator:** Setiap sesi event memiliki QR Code unik.
* **Scan & Go:** Peserta melakukan absensi dengan memindai QR Code via HP.
* **Email Reminder:** Notifikasi otomatis H-1 sebelum event dimulai, saat mulai, dan saat selesai.

### 4. Penugasan & Evaluasi
* **Assignments:** Mentor dapat membuat tugas (Task, Quiz, Presentation).
* **Mentor Evaluation:** Form penilaian khusus untuk mentor menilai aspek non-teknis (Disiplin, Kerjasama, Inisiatif, Komunikasi).

### 5. Sertifikat Otomatis & Terverifikasi
* **Auto-Issue:** Sertifikat diterbitkan otomatis hanya jika peserta memenuhi syarat kelulusan (Min. Nilai & Min. Absensi).
* **QR Validation:** Setiap sertifikat memiliki QR Code unik untuk memverifikasi keaslian dokumen secara online.

---

## ⚙️ Instalasi

Ikuti langkah-langkah berikut untuk memasang modul ini di server Odoo Anda:

### 1. Prasyarat System
Modul ini membutuhkan library Python `qrcode` untuk fitur generate kode QR pada sertifikat dan absensi.

pip install qrcode[pil]

### 2. Clone Repository
Masuk ke direktori `custom-addons` Odoo Anda:

cd /path/to/your/odoo/custom-addons
git clone https://github.com/RafiAwanda123/odoo-developer-OJT.git solvera_ojt

### 3. Install di Odoo
1. Masuk ke Odoo sebagai **Administrator**.
2. Aktifkan **Developer Mode** (*Settings* -> Scroll ke bawah -> *Activate the developer mode*).
3. Pergi ke menu **Apps**, klik **Update Apps List** di menu atas.
4. Cari **"Solvera OJT Management"** di kolom pencarian.
5. Klik tombol **Activate**.

---

## 📖 Cara Pemakaian (User Guide)

Berikut adalah alur kerja (*workflow*) standar penggunaan sistem:

### 1️⃣ Membuat Batch Baru
1. Buka menu **OJT Management** > **Batches**.
2. Klik **New**, isi data Batch (Nama, Tanggal Mulai/Selesai, Mentor).
3. Tentukan aturan kelulusan di tab *Settings* (Contoh: Min Attendance 80%, Min Score 70).
4. Ubah status menjadi **Ongoing** saat program dimulai.

### 2️⃣ Manajemen Jadwal & Absensi
1. Buka menu **Event Links**.
2. Buat jadwal pertemuan baru.
3. Klik tombol **Generate QR** untuk membuat kode absensi sesi tersebut.
4. Tampilkan QR Code kepada peserta saat sesi dimulai untuk mereka scan.

### 3️⃣ Penugasan (Assignments)
1. Mentor membuat tugas di menu **Assignments**.
2. Peserta mengumpulkan tugas via Portal atau dikumpulkan manual oleh Admin.
3. Mentor memberikan **Score** dan **Feedback**.
4. Sistem otomatis mengupdate rata-rata nilai peserta.

### 4️⃣ Evaluasi Akhir & Sertifikat
1. Menjelang akhir program, Mentor mengisi **Mentor Evaluation** untuk setiap peserta.
2. Buka data peserta, pastikan *Final Score* dan *Attendance Rate* sudah terhitung.
3. Klik tombol **Mark as Completed**.
4. Jika memenuhi syarat, status peserta berubah menjadi *Completed* dan **Sertifikat** (PDF) otomatis terkirim ke email peserta.

---

## 👨‍💻 Author

**Rafi Satria Dwi Awanda**
* **GitHub:** [@RafiAwanda123](https://github.com/RafiAwanda123)

---
*Dibuat dengan ❤️ menggunakan Odoo Framework.*
