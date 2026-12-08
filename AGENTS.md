# AGENTS.md

## 1. Ringkasan Tech Stack
Aplikasi ini adalah sistem kasir (POS) universal 1 outlet berbasis Python 3.12 dan Flask (`>=3.0.0`) dengan arsitektur OOP berlapis (*Models, Repositories, Services*) dan Jinja2 SSR. Database menggunakan MySQL 8.0 (`InnoDB`) melalui `PyMySQL` (`>=1.1.0`), PDF generator menggunakan `ReportLab` (`>=4.2.0`), serta pengujian menggunakan `pytest` (`>=8.0.0`). Frontend menggunakan Tailwind CSS (compiled lokal), Lucide Icons (lokal), dan Vanilla JS agar berjalan 100% *offline-ready*.

## 2. Struktur Folder
```text
pos_oop/
├── app.py                  # Entry point & controller route Flask (auth, POS, master, laporan, PDF)
├── database.py             # Koneksi MySQL via PyMySQL dengan konfigurasi .env
├── models.py               # Dataclass domain & validasi input (Barang, Pelanggan, Supplier)
├── repositories.py         # Data access layer (CRUD & query laporan; tidak boleh ada SQL di route)
├── services.py             # Business logic & transaksi database atomik (FOR UPDATE + rollback)
├── pdf_service.py          # Generator PDF struk thermal 80mm, invoice A4, dan laporan A4
├── sql/                    # Skema & seed database MySQL
│   └── schema.sql          # Definisi tabel relasional InnoDB & seed awal
├── static/                 # Aset lokal offline (Tailwind CSS & Lucide Icons)
├── templates/              # Template Jinja2 SSR (base, dashboard, master, transaksi, shift, laporan)
├── tests/                  # Automated unit & integration tests (pytest)
├── CHANGELOG.md            # Catatan rilis versi SemVer
├── DESIGN.md               # Design tokens, spesifikasi komponen, dan aksesibilitas
├── PRD.md                  # Single source of truth spesifikasi produk & arsitektur
└── requirements.txt        # Daftar dependensi Python
```

## 3. Konvensi Kode
- **Naming**: Gunakan `snake_case` untuk nama file Python, variabel, fungsi, dan kolom SQL; gunakan `PascalCase` untuk class (`BarangRepository`, `TransaksiService`); gunakan nama domain Bahasa Indonesia yang konsisten dengan skema DB.
- **Style**: Ikuti standar PEP 8 (indentasi 4 spasi, koma berspasi, argumen panjang multi-baris). Simpan docstring singkat pada modul, class, dan method publik.
- **Pola Wajib (Arsitektur & Keamanan)**:
  - Pisahkan layer secara tegas: route di `app.py` hanya menangani HTTP/session/CSRF, query SQL hanya di `repositories.py` atau `services.py`, validasi domain di `models.py`.
  - Bungkus seluruh operasi tulis multi-tabel dan update stok dalam transaksi atomik (`FOR UPDATE`, `commit()`, `rollback()`, `close()`).
  - Gunakan parameterized query (`%s`) untuk semua nilai input pengguna; jangan pernah menggabungkan input pengguna ke string SQL.
  - Wajibkan CSRF token pada seluruh request `POST`/`PUT`/`PATCH`/`DELETE` dan hash password dengan `werkzeug.security`.
  - Gunakan warna solid tema biru-tosca (`teal`) dengan sudut *rounded* tanpa gradasi pada seluruh komponen UI.

## 4. Perintah

| Aksi | Perintah |
| :--- | :--- |
| **Install** | `.venv/bin/pip install -r requirements.txt` |
| **Run (Dev)** | `.venv/bin/python app.py` |
| **Test (Semua)** | `.venv/bin/python -m pytest -v` |
| **Test (Satu File)** | `.venv/bin/python -m pytest tests/test_models.py -v` |
| **Lint / Format** | `Belum dikonfigurasi (cek sintaks: .venv/bin/python -m py_compile app.py models.py repositories.py services.py pdf_service.py)` |
| **Build (CSS)** | `npm exec --yes --package=tailwindcss@3 -- tailwindcss -i static/css/input.css -o static/css/app.css --minify` |

## 5. Yang TIDAK Boleh Dilakukan
- **Jangan gunakan CDN eksternal** untuk CSS atau ikon (aplikasi wajib 100% *offline-ready*).
- **Jangan menulis query SQL di `app.py` atau template** (semua akses DB wajib lewat repository/service).
- **Jangan menggunakan warna gradasi** pada UI (gunakan warna solid tema biru-tosca).
- **Jangan membangun fitur Out of Scope PRD**: multi-outlet/SaaS, payment gateway real-time (QRIS dinamis/EDC), printer ESC/POS direct USB/Bluetooth, modul custom manufaktur/percetakan, dan akuntansi General Ledger/e-Faktur.
- **Jangan menambah dependency baru** ke `requirements.txt` tanpa persetujuan pemilik proyek.
- **Jangan mengubah skema tabel MySQL** tanpa memperbarui `sql/schema.sql` terlebih dahulu.
- **Jangan commit file `.env`** atau menuliskan kredensial database/secret key secara hardcode di kode sumber.
