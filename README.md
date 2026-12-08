# KasirKu — Sistem Kasir (POS) Universal

Aplikasi Point of Sale (POS) berbasis web untuk toko ritel (1 outlet) yang dibangun dengan Python, Flask, MySQL, dan arsitektur Object-Oriented Programming (OOP) berlapis (*Models, Repositories, Services*).

## Dokumen Proyek
- [PRD.md](PRD.md) — *Product Requirements Document* & rancangan arsitektur sistem
- [DESIGN.md](DESIGN.md) — *Design Brief*, design tokens (tema biru-tosca, *rounded*, tanpa gradasi), komponen, dan *user flow*
- [AGENTS.md](AGENTS.md) — Panduan konvensi kode, perintah, dan batasan proyek
- [CHANGELOG.md](CHANGELOG.md) — Catatan perubahan rilis (SemVer)

## Fitur Utama
- **Autentikasi & RBAC**: Login aman dengan peran `admin` dan `kasir`, proteksi CSRF, serta audit log aktivitas.
- **Kasir POS & Quick-Hold**: Split-pane kasir dengan penomoran faktur otomatis, diskon, PPN, retur barang, dan fitur tahan/lanjutkan transaksi antrean (*Auto-Swap*).
- **Master Data & Stok**: Manajemen barang, pelanggan, dan supplier lengkap dengan pencarian, pagination, dan peringatan stok menipis.
- **Shift Kasir & Cadangan Data**: Buka/tutup shift dengan perhitungan selisih kas, pengaturan toko, serta cadangkan & pulihkan data toko langsung dari UI Pengaturan.
- **Laporan & Cetak PDF Offline**: Laporan penjualan harian/bulanan/tahunan, struk thermal 80mm, dan invoice A4 via `ReportLab`.

## Tech Stack
- **Backend**: Python 3.12, Flask (`>=3.0.0`), `python-dotenv`
- **Database**: MySQL 8.0 (`InnoDB`) via `PyMySQL` (`>=1.1.0`)
- **PDF Generator**: `ReportLab` (`>=4.2.0`)
- **Frontend**: Jinja2 SSR, Tailwind CSS (lokal), Lucide Icons (lokal), Vanilla JS
- **Testing**: `pytest` (`>=8.0.0`)

## Struktur Folder
```text
kasirku/
├── app.py                  # Entry point & controller route Flask
├── database.py             # Koneksi MySQL via PyMySQL (.env)
├── models.py               # Dataclass domain & validasi input
├── repositories.py         # Data access layer (CRUD & query laporan)
├── services.py             # Business logic & transaksi database atomik
├── sql/
│   └── schema.sql          # Skema database MySQL InnoDB
├── templates/              # Template HTML Jinja2
├── tests/                  # Pengujian otomatis (pytest)
├── .env.example            # Contoh konfigurasi environment
└── requirements.txt        # Daftar dependensi Python
```

## Cara Menjalankan (Lokal)

1. **Buat dan aktifkan virtual environment, lalu install dependensi:**
   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```

2. **Siapkan konfigurasi environment:**
   ```bash
   cp .env.example .env
   ```
   Sesuaikan kredensial MySQL (`MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DB`) dan `FLASK_SECRET_KEY` di file `.env`.

3. **Import skema database MySQL:**
   ```bash
   mysql -u root -p < sql/schema.sql
   ```

4. **Jalankan aplikasi:**
   ```bash
   .venv/bin/python app.py
   ```
   Akses melalui browser di `http://127.0.0.1:5000`.

## Akun Demo Default (Seed `sql/schema.sql`)
- **Admin**: username `admin`, password `admin123`
- **Kasir**: username `kasir`, password `kasir123`
> Segera ubah password default melalui menu **Pengguna & Log** sebelum dipakai di lingkungan toko.

## Menjalankan Pengujian
```bash
.venv/bin/python -m pytest -v
```

## Prosedur Backup & Rollback Rilis
1. **Cadangkan data sebelum migrasi/update**:
   - Via UI Admin: buka **Pengaturan** -> **Unduh Data Cadangan** (atau via CLI: `mysqldump -u root -p kasirku > backup_kasirku.sql`).
2. **Pulihkan data / rollback jika bermasalah**:
   - Via UI Admin: buka **Pengaturan** -> **Pulihkan Data Toko**, pilih file cadangan, masukkan password Admin, lalu klik **Pulihkan Data Toko** (sistem otomatis menyimpan salinan data sebelumnya sebagai pengaman).
   - Via CLI (jika aplikasi tidak dapat dibuka):
   ```bash
   git checkout <tag-atau-commit-sebelumnya>
   mysql -u root -p kasirku < backup_kasirku.sql
   .venv/bin/python app.py
   ```
