# Changelog

Semua perubahan penting pada proyek **KasirKu** dicatat di file ini.
Format mengacu pada [Keep a Changelog](https://keepachangelog.com/id-ID/1.1.0/) dan penomoran versi mengikuti [Semantic Versioning (SemVer)](https://semver.org/): `MAJOR.MINOR.PATCH`.

## [1.0.0] - 2026-12-08

### Added
- **Autentikasi & RBAC (`US-01`)**: Login/logout berbasis session cookie `HttpOnly` & `SameSite=Lax`, hashing password `pbkdf2:sha256`, proteksi CSRF pada seluruh request tulis, serta pembatasan peran `admin` dan `kasir`.
- **Master Data & Stok Menipis (`US-02`)**: CRUD master barang, pelanggan, dan supplier dengan pencarian, pagination server-side, serta indikator stok menipis (`stok <= stok_min`).
- **Transaksi POS Penjualan & Pembelian (`US-03`)**: Split-pane katalog & keranjang real-time, transaksi database atomik (`FOR UPDATE`, `commit`/`rollback`), diskon nominal/persen, PPN, multi-metode bayar, detail faktur, dan retur barang.
- **Quick-Hold Antrean Kasir**: Tahan & lanjutkan keranjang penjualan tanpa memotong stok saat ditahan, lengkap dengan *Auto-Swap* keranjang aktif dan validasi ulang stok/harga terkini.
- **Generator PDF Struk & Laporan (`US-04`)**: Cetak kwitansi thermal 80mm, invoice A4, dan ekspor laporan penjualan A4 menggunakan `ReportLab` secara offline.
- **Laporan Penjualan & Margin (`US-05`)**: Filter periode harian/bulanan/tahunan, ringkasan omzet, HPP, laba kotor, breakdown metode bayar, dan pagination riwayat transaksi.
- **Shift Kasir, Audit Log, Pengaturan & Cadangan Data (`US-06`/`US-07`)**: Buka/tutup shift kasir dengan perhitungan selisih kas, catatan audit aktivitas, pengaturan profil toko & PPN default, serta fitur **Cadangkan & Pulihkan Data Toko** langsung dari UI (dengan pratinjau tanggal cadangan, konfirmasi password Admin, validasi file ketat, dan auto-backup darurat).
- **Dashboard KPI (`US-07`)**: Ringkasan KPI harian/inventori, daftar stok menipis, dan transaksi terbaru dengan tema biru-tosca (`teal`), sudut *rounded*, tanpa gradasi, dan 100% *offline-ready*.
