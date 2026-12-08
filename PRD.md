---
type: prd
for: product-requirements-document
usage: Blueprint utama proyek POS Universal sebelum dan selama proses pengembangan
---

# PRD — Sistem Kasir (POS) Universal OOP

> **Status:** Approved | **Author:** Aldo Saman | **Last updated:** 2026-12-06

## Purpose

PRD ini mendefinisikan **apa** yang dibangun, **untuk siapa**, dan **kenapa** itu penting. Dokumen ini menjadi sumber kebenaran tunggal (*single source of truth*) antara pemilik proyek dan tim pengembang/AI selama merancang, membangun, dan menguji sistem kasir siap pakai hingga siap di-deploy lokal maupun ke cloud.

## Function

### 1. Problem Statement
- **Akar Masalah**: Pengelolaan transaksi toko ritel skala kecil–menengah (1 outlet) masih sering dilakukan secara manual (nota kertas/spreadsheet) atau menggunakan sistem sederhana yang hanya mencatat 1 barang per transaksi, tanpa kontrol hak akses, audit log, dan laporan keuangan otomatis.
- **Kondisi Saat Ini (Pain Points)**: Kasir kesulitan menghitung banyak barang sekaligus dengan diskon/PPN, stok barang sering selisih karena tidak terpotong otomatis, pembuatan kwitansi masih manual, dan pemilik toko harus merekap omzet harian/bulanan/tahunan secara terpisah. Sementara aplikasi POS komersial berbayar membebankan biaya langganan bulanan dan bergantung pada koneksi internet.
- **Dampak Masalah**: Waktu antrean kasir lambat, risiko human-error dan kecurangan internal tinggi (tidak ada jejak audit siapa mengubah harga/stok), kehilangan potensi laba akibat stok kosong tidak terdeteksi, serta laporan keuangan terlambat tersedia.

### 2. Goals & Success Metrics
- **Tujuan Utama Produk**: Menghadirkan aplikasi Point of Sale (POS) web berbasis OOP yang berjalan 100% *offline-ready* di lingkungan lokal (dan siap di-deploy ke VPS), mendukung transaksi keranjang multi-item, kontrol akses Admin/Kasir, audit log, serta ekspor PDF kwitansi dan laporan penjualan secara instan.
- **Metrik Keberhasilan (Terukur)**:
  - **Kecepatan Transaksi (Checkout Efficiency)**: Waktu proses 1 transaksi penjualan multi-item (5 item + diskon/PPN + cetak PDF) **≤ 20 detik**.
  - **Throughput Transaksi**: Sistem mampu menangani minimal **30–50 transaksi/menit** pada 1–5 terminal kasir aktif bersamaan tanpa *race condition* stok.
  - **Integritas Data & Audit**: **0% selisih stok** akibat transaksi gagal (100% transaksi dilindungi *atomic rollback*) dan **100% aksi sensitif** (ubah harga/stok, hapus data, tutup shift) tercatat di audit log.
  - **Keandalan PDF & Laporan**: Waktu generate PDF kwitansi (Thermal 80mm / A4) **≤ 1 detik** dan laporan penjualan bulanan/tahunan **≤ 3 detik**.

### 3. Target Users
- **End User (Kasir)**: Petugas kasir di meja depan yang setiap hari melayani pembeli, memindai/mencari barang, menghitung diskon/PPN, menerima pembayaran (Tunai, QRIS, Transfer, Debit), membuka/menutup shift kas, serta mencetak struk.
- **Admin / Stakeholder (Pemilik Toko)**: Pemilik UMKM ritel yang mengelola master barang, harga pokok/jual, pelanggan, supplier, akun kasir, pengaturan toko, memantau stok menipis, audit log, serta mengunduh laporan penjualan PDF harian, bulanan, dan tahunan.
- **Developer**: Aldo Saman (solo developer) yang membangun, menguji (`pytest`), dan memelihara arsitektur OOP (Repository + Service + PDF Generator) agar mudah dikembangkan dari lokal ke cloud.

### 4. User Stories & Acceptance Criteria

| ID | User Story | Acceptance Criteria (Syarat Lulus Uji) |
| :--- | :--- | :--- |
| **US-01** | Sebagai **Admin/Kasir**, saya mau **login dengan username dan password**, supaya **sistem hanya dapat diakses oleh pengguna berwenang sesuai perannya**. | 1. Pengguna valid diarahkan ke Dashboard sesuai role (`admin` atau `kasir`).<br>2. Password salah atau akun nonaktif ditolak dengan pesan error jelas tanpa membuka sesi.<br>3. Kasir yang mengakses URL khusus Admin (mis. kelola user/laporan/hapus master) mendapat respons `403 Forbidden`. |
| **US-02** | Sebagai **Kasir**, saya mau **memproses transaksi penjualan multi-item dengan diskon, PPN opsional, dan pilihan metode bayar**, supaya **pembeli dapat membeli banyak barang dalam satu faktur secara cepat dan akurat**. | 1. Kasir dapat menambah, mengubah jumlah, dan menghapus beberapa barang di keranjang sebelum checkout.<br>2. Sistem menghitung subtotal, diskon (Rp/%), PPN, grand total, dan kembalian secara real-time.<br>3. Stok seluruh barang di keranjang berkurang secara atomik; jika stok salah satu item tidak cukup, seluruh transaksi dibatalkan (*rollback*). |
| **US-03** | Sebagai **Kasir/Admin**, saya mau **mencetak kwitansi pembelian dan penjualan dalam format PDF (Struk Thermal 80mm dan Invoice A4)**, supaya **pelanggan/supplier mendapat bukti transaksi resmi yang rapi**. | 1. Setiap transaksi memiliki nomor faktur unik (`INV-...` / `PO-...`) dan tombol unduh PDF Thermal 80mm serta Invoice A4.<br>2. PDF menampilkan identitas toko, kasir, pelanggan/supplier, rincian item, diskon, PPN, total, bayar, dan kembalian dengan tata letak tidak terpotong. |
| **US-04** | Sebagai **Admin**, saya mau **melihat dan mengekspor laporan penjualan PDF harian, bulanan, dan tahunan**, supaya **saya dapat mengevaluasi omzet, HPP, dan laba kotor dengan cepat**. | 1. Admin dapat memfilter laporan berdasarkan tanggal (harian), bulan/tahun (bulanan), dan tahun (tahunan).<br>2. Halaman dan PDF menampilkan ringkasan jumlah transaksi, total omzet, total HPP/modal, laba kotor, dan rincian per metode bayar. |
| **US-05** | Sebagai **Admin**, saya mau **mengelola master barang, pelanggan, supplier, user kasir, serta memantau stok menipis**, supaya **operasional toko terkendali dan stok tidak mendadak habis**. | 1. Admin dapat CRUD barang, pelanggan, supplier, dan user dengan validasi input ketat.<br>2. Dashboard menampilkan daftar barang dengan stok di bawah `stok_min`.<br>3. Setiap perubahan harga, stok, atau penghapusan data tercatat di `audit_logs`. |
| **US-06** | Sebagai **Kasir**, saya mau **membuka dan menutup shift kas**, supaya **uang fisik di laci kasir dapat dicocokkan dengan total transaksi tunai sistem**. | 1. Kasir mencatat modal awal saat buka shift dan uang fisik akhir saat tutup shift.<br>2. Sistem menghitung otomatis selisih kas (ekspektasi sistem vs uang fisik) dan menyimpannya ke riwayat shift. |
| **US-07** | Sebagai **Admin**, saya mau **mencadangkan/memulihkan data toko dan mengatur profil toko (nama, alamat, PPN default)**, supaya **data aman dan identitas toko pada struk selalu akurat**. | 1. Admin dapat mengubah profil toko dan tarif PPN default dari UI.<br>2. Admin dapat mengunduh data cadangan dan memulihkan data toko dari UI Pengaturan dengan konfirmasi password Admin, validasi file ketat, serta auto-backup darurat. |

### 5. Functional Requirements (MVP)
*Prinsip: Fokus pada fitur wajib terlebih dahulu, hindari over-engineering, jelaskan WHAT bukan HOW, dan pastikan tiap poin dapat diuji satu per satu.*

- **FR-01 (Autentikasi & RBAC)**: Sistem menyediakan login/logout berbasis sesi terenkripsi dengan 2 role (`admin` dan `kasir`), manajemen akun oleh Admin, serta proteksi CSRF pada seluruh aksi ubah data.
- **FR-02 (Master Data & Peringatan Stok)**: CRUD untuk `masterbarang` (termasuk `stok_min`), `masterpelanggan`, dan `mastersupplier` dengan pencarian cepat dan indikator stok menipis. Kasir memiliki akses baca (*read-only*) untuk melihat stok.
- **FR-03 (POS Multi-Item Penjualan & Pembelian)**: Keranjang belanja multi-item dengan pencarian nama/kode barang, input diskon (nominal atau persen), PPN opsional, pilihan metode bayar (`Tunai`, `QRIS`, `Transfer`, `Debit`), penomoran faktur otomatis, dan penguncian stok atomik.
- **FR-04 (Kwitansi PDF Ganda)**: Generator PDF untuk transaksi penjualan dan pembelian dalam 2 format: **Struk Thermal 80mm** dan **Invoice A4**.
- **FR-05 (Laporan Penjualan & PDF)**: Filter laporan Harian, Bulanan, dan Tahunan (tampilan web + ekspor PDF) lengkap dengan total omzet, diskon, PPN, HPP, dan laba kotor.
- **FR-06 (Shift Kasir & Retur Dasar)**: Pencatatan buka/tutup shift kasir (modal awal, kas masuk tunai, uang fisik, selisih) dan pencatatan retur barang yang mengembalikan stok secara teraudit.
- **FR-07 (Audit Log, Pengaturan Toko, & Backup)**: Pencatatan otomatis aktivitas sensitif ke tabel `audit_logs`, halaman pengaturan identitas toko, serta fitur backup database lokal terjadwal/manual.
- **Catatan Batasan Teknis MVP**: Rilis pertama berjalan untuk **1 outlet** secara **on-premise/lokal** (100% *offline-ready* tanpa aset CDN eksternal), namun konfigurasi aplikasi dipisahkan lewat `.env` agar siap di-deploy ke VPS.

### 6. Non-Functional Requirements
*Prinsip: Standar kecepatan, keamanan, privasi, dan ketahanan agar produk awet digunakan.*

- **Performa & Kecepatan**:
  - Latency API: endpoint baca/cari **p95 ≤ 80 ms** (**p99 ≤ 150 ms**), checkout atomik **p95 ≤ 200 ms** (**p99 ≤ 400 ms**), generate PDF **p95 ≤ 800 ms** (**p99 ≤ 1.500 ms**).
  - Core Web Vitals Frontend: **TTFB ≤ 0,2 dtk** (lokal) / **≤ 0,5 dtk** (VPS), **LCP ≤ 1,2 dtk**, **INP ≤ 100 ms**, **CLS ≤ 0,05**.
- **Penyimpanan, Privasi Data (UU PDP), & Audit**: Password di-hash menggunakan algoritma kuat (`pbkdf2:sha256` / `scrypt`); data pelanggan disimpan minimal sesuai kebutuhan transaksi; tidak ada pengiriman data ke pihak ketiga; seluruh perubahan kritikal masuk `audit_logs`; backup database otomatis/harian tersedia.
- **Kompatibilitas & Responsivitas**: Desain modern *rounded*, tema warna **biru-tosca tanpa gradasi**, menggunakan Tailwind CSS lokal dan Lucide Icons lokal; nyaman di layar desktop/laptop kasir maupun tablet.
- **Keandalan (Reliability & SLA)**: Target ketersediaan **99,9%** selama jam operasional toko (lokal) / **99,5%–99,9%** (VPS); penanganan error ramah pengguna; transaksi database ACID (`FOR UPDATE` + `rollback`).

### 7. Scope & Living Document Log

- **In Scope (Dikerjakan Sekarang — Fase MVP 1 Outlet)**:
  - Login & RBAC (Admin, Kasir)
  - Master Barang, Pelanggan, Supplier + Peringatan Stok Menipis
  - POS Keranjang Multi-Item (Penjualan & Pembelian), Diskon, PPN Opsional, Metode Bayar
  - Kwitansi PDF (Thermal 80mm & Invoice A4)
  - Laporan Penjualan Web & PDF (Harian, Bulanan, Tahunan)
  - Shift Kasir, Retur Dasar, Audit Log, Pengaturan Toko, & Backup DB
  - UI Tailwind + Lucide 100% Offline-Ready (tema biru-tosca, rounded, tanpa gradasi)
- **Out of Scope (Ditunda ke Fase Berikutnya — Cegah *Scope Creep*)**:
  - Multi-Outlet / Multi-Tenant SaaS (sinkronisasi antar cabang)
  - Integrasi Payment Gateway Real-Time (QRIS dinamis otomatis / mesin EDC bank)
  - Integrasi Hardware Printer ESC/POS Direct USB/Bluetooth
  - Modul Custom Manufaktur/Percetakan (kalkulasi luas m², bahan, finishing, status produksi)
  - Akuntansi General Ledger lengkap & e-Faktur pajak
- **Tech Stack Final**:
  - **Frontend**: Jinja2 SSR + Tailwind CSS (compiled lokal) + Lucide Icons (lokal) + Vanilla JS
  - **Backend**: Python 3.12 + Flask (OOP Layered: Models, Repositories, Services) + Waitress/Gunicorn
  - **Database**: MySQL 8.0 (`PyMySQL`, `InnoDB`)
  - **PDF & Testing**: ReportLab + `pytest`
- **Catatan Perubahan (*Living Doc Changelog*)**:
  - `2026-12-06`: Inisialisasi draf final `PRD.md` untuk POS Universal 1 Outlet (Author: Aldo Saman).
