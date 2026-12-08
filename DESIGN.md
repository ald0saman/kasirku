# DESIGN.md — Sistem Kasir (POS) Universal OOP

## 0. Ringkasan Strategi
Produk ini adalah sistem kasir (POS) web *offline-ready* untuk toko ritel UMKM (1 outlet) yang digunakan setiap hari oleh **Kasir** di meja depan dan **Pemilik Toko (Admin)** di belakang layar. Masalah utama yang diselesaikan adalah transaksi multi-item yang lambat, selisih stok akibat pencatatan manual, ketiadaan jejak audit, serta lamanya pembuatan kwitansi dan rekap penjualan PDF. Janji produk ini adalah *checkout* multi-item di bawah 20 detik dengan stok atomik, hak akses jelas, dan cetak PDF instan tanpa biaya langganan atau ketergantungan internet. Taruhan desain terbesar adalah memprioritaskan antarmuka kasir berbasis *keyboard-first* dan struktur padat yang datar (tanpa gradasi/dekorasi berlebihan) agar kasir tidak pernah salah tekan saat antrean ramai.

---

## 1. Design Principles

1. **Kecepatan Kasir di Atas Dekorasi (*Speed Over Ornament*)**
   - *Penjelasan*: Setiap elemen di layar transaksi harus mempercepat *scan*, hitung, dan bayar tanpa animasi lambat atau efek visual yang mengganggu fokus angka.
   - *Lakukan*: Tampilkan katalog cepat, keranjang aktif, dan total/kembalian dalam satu layar terbelah (*split-pane*) tanpa pindah halaman.
   - *Jangan*: Menyembunyikan ringkasan pembayaran di balik banyak tab atau memakai gradasi/efek kaca (*glassmorphism*) yang menurunkan kontras angka.
   - *Cara uji*: Simulasikan input 5 barang + diskon + pembayaran tunai hanya dengan keyboard dan mouse; jika butuh lebih dari 1 kali pindah halaman atau lebih dari 20 detik, screen melanggar prinsip ini.

2. **Angka Jujur & Dapat Diaudit (*Explicit & Auditable Numbers*)**
   - *Penjelasan*: Seluruh nominal uang, stok, diskon, PPN, dan status transaksi harus tampil sejajar, eksplisit, dan memiliki umpan balik status yang jelas.
   - *Lakukan*: Gunakan angka *tabular* (`tabular-nums`), format `Rp` konsisten, dan tampilkan rincian `Subtotal - Diskon + PPN = Grand Total` sebelum tombol bayar ditekan.
   - *Jangan*: Memotong angka di kolom tabel atau menampilkan perubahan stok tanpa jejak siapa pelakunya.
   - *Cara uji*: Periksa setiap tabel dan panel checkout; jika nominal Rupiah tidak rata kanan atau tidak sejajar vertikal antar baris, screen melanggar prinsip ini.

3. **Tegas pada Hak Akses & Pencegahan Kesalahan (*Guardrails by Design*)**
   - *Penjelasan*: Antarmuka membedakan dengan jelas antara area kerja Kasir dan kontrol Admin, serta mencegah aksi destruktif secara tidak sengaja.
   - *Lakukan*: Sembunyikan menu khusus Admin dari sidebar Kasir dan wajibkan modal konfirmasi pada aksi hapus data, tutup shift, atau batal transaksi.
   - *Jangan*: Menampilkan tombol hapus/ubah harga di layar kasir atau membiarkan error validasi hanya ditandai warna merah tanpa teks penjelasan.
   - *Cara uji*: Login sebagai Kasir dan periksa seluruh navigasi; jika ada kontrol ubah master/laporan/hapus yang tampak atau tombol destruktif tanpa konfirmasi, screen melanggar prinsip ini.

---

## 2. Visual Direction
- **Mood**: **Tegas, Bersih, Terpercaya, Cepat, Ramah Mata** — mencerminkan alat kerja kasir harian yang dipakai berjam-jam di bawah lampu toko tanpa membuat mata lelah.
- **Referensi**:
  1. *Square POS*: Diambil pola *split-pane* kasir (katalog kiri, keranjang kanan yang selalu terlihat).
  2. *Linear / Stripe Dashboard*: Diambil kepadatan informasi yang rapi, batas tipis (`1px solid`), dan hierarki tipografi angka yang kuat.
  3. *Moka POS (aspek tata letak kasir)*: Diambil kemudahan tombol pecahan uang cepat (`Uang Pas`, `50.000`, `100.000`) untuk mempercepat transaksi tunai.
- **Yang Dihindari**:
  1. **Warna gradasi** (sesuai arahan pemilik produk dan menjaga kontras teks tetap konsisten).
  2. **Kartu putih melayang dengan bayangan tebal (*heavy drop shadow*)** karena terasa generik dan membuat layar penuh kotak terasa berat.
  3. **Font dekoratif atau ukuran font terlalu kecil (< 12px)** karena sulit dibaca kasir saat berdiri di depan monitor.
  4. **Ikon multi-warna / ilustrasi kartun besar** yang memakan ruang vertikal meja kasir.
  5. **Animasi transisi panjang (> 250ms)** yang menghambat ritme klik cepat kasir.
- **Gaya Ikon, Ilustrasi, Foto, & Motion**:
  - **Ikon**: *Lucide Icons* (stroke `1.75px`, monokrom mengikuti warna teks/aksi, disimpan lokal di `static/js/lucide.min.js`). Keputusan ini dipilih dibanding *Heroicons* karena variasi ikon ritel/POS (struk, paket, dompet, kalkulator) lebih lengkap; *FontAwesome* ditolak karena ukuran aset lebih besar dan gaya kurang seragam.
  - **Ilustrasi & Foto**: Tidak memakai foto produk/ilustrasi berat di MVP agar daftar barang tetap ringkas, cepat dimuat offline, dan fokus ke `kode_barang`, `nama`, `harga`, dan `stok`.
  - **Motion**: Mikro-interaksi fungsional saja — durasi `150ms` (`cubic-bezier(0.2, 0, 0, 1)`) untuk hover/fokus, `200ms` untuk buka/tutup modal dan toast.

---

## 3. Design Tokens

**Keputusan Warna & Tipografi:**
- **Warna Primer (`#0F766E` / Biru-Tosca Pekat)**: Dipilih karena memenuhi preferensi biru-tosca yang menenangkan mata untuk pemakaian lama sekaligus lolos rasio kontras WCAG AA (`5.47:1` dengan teks putih). Alternatif `#0D9488` ditolak sebagai warna tombol utama karena kontrasnya dengan teks putih hanya `3.74:1` (gagal AA untuk teks normal).
- **Tipografi (`system-ui` + `tabular-nums`)**: Dipilih agar 100% *offline-ready* tanpa mengunduh font eksternal dan menjaga kecepatan muat < 1 detik. Alternatif *Google Fonts Inter* ditolak karena berisiko gagal muat saat internet toko mati.
- **Mode Tampilan**: Light mode saja untuk MVP (ruang toko umumnya terang dan layar kasir membutuhkan keterbacaan struk/tabel maksimal; dark mode ditunda ke fase berikutnya).

### Tabel Token Warna
| Token | Hex | Peran | Alasan |
| :--- | :--- | :--- | :--- |
| `--color-primary-600` | `#0F766E` | Tombol utama, item navigasi aktif, tautan utama | Biru-tosca solid, kontras `5.47:1` di atas putih |
| `--color-primary-700` | `#115E59` | State hover tombol utama & fokus tegas | Memberi umpan balik tekan jelas tanpa ubah hue |
| `--color-primary-50` | `#F0FDFA` | Latar item menu aktif & highlight baris terpilih | Aksen biru-tosca lembut tanpa mengganggu keterbacaan |
| `--color-secondary-600` | `#0E7490` | Aksen sekunder (pembelian, info faktur, grafik) | Cyan-biru solid serasi dengan tosca tanpa gradasi |
| `--color-bg-canvas` | `#F8FAFC` | Latar belakang utama halaman | Mengurangi silau dibanding putih murni |
| `--color-bg-surface` | `#FFFFFF` | Permukaan card, tabel, modal, sidebar | Kontras bersih terhadap canvas `#F8FAFC` |
| `--color-border` | `#E2E8F0` | Garis tepi card, tabel, dan input | Memisahkan area secara tegas tanpa shadow berat |
| `--color-text-primary` | `#0F172A` | Judul, angka utama, teks tabel | Kontras tinggi `17.4:1` di atas `#FFFFFF` |
| `--color-text-secondary` | `#475569` | Label form, subjudul, metadata | Kontras `7.58:1`, jelas namun tidak menyaingi angka utama |
| `--color-success` | `#15803D` | Status lunas, transaksi berhasil, stok aman | Hijau tegas (`5.14:1` dengan putih) |
| `--color-warning` | `#B45309` | Peringatan stok menipis (`stok <= stok_min`) | Amber gelap (`5.02:1` dengan putih) |
| `--color-error` | `#B91C1C` | Validasi gagal, stok habis, aksi hapus | Merah gelap (`6.47:1` dengan putih) |
| `--color-info` | `#0369A1` | Notifikasi informasional & status QRIS/Transfer | Biru solid (`5.9:1` dengan putih) |

### Skala Netral, Tipografi, Spacing, Radius, Shadow, Breakpoint, Z-Index
```css
:root {
  /* Netral (Slate) */
  --neutral-50: #F8FAFC; --neutral-100: #F1F5F9; --neutral-200: #E2E8F0;
  --neutral-300: #CBD5E1; --neutral-400: #94A3B8; --neutral-500: #64748B;
  --neutral-600: #475569; --neutral-700: #334155; --neutral-800: #1E293B; --neutral-900: #0F172A;

  /* Tipografi */
  --font-sans: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  --font-mono: ui-monospace, "Cascadia Mono", "SFMono-Regular", monospace;
  --text-display: 1.5rem;    /* 24px / lh 32px / 700 / ls -0.02em */
  --text-h1: 1.25rem;        /* 20px / lh 28px / 700 / ls -0.01em */
  --text-h2: 1.0625rem;      /* 17px / lh 24px / 600 */
  --text-body: 0.875rem;     /* 14px / lh 20px / 400 */
  --text-caption: 0.75rem;   /* 12px / lh 16px / 500 */

  /* Spacing (Basis 4px) */
  --space-1: 4px; --space-2: 8px; --space-3: 12px; --space-4: 16px;
  --space-5: 20px; --space-6: 24px; --space-8: 32px;

  /* Radius (Modern Rounded Konsisten) */
  --radius-sm: 8px;   /* Badge, tag kecil */
  --radius-md: 12px;  /* Button, input, select */
  --radius-lg: 16px;  /* Card, tabel wrapper */
  --radius-xl: 20px;  /* Modal, drawer */

  /* Shadow (Flat-first, 3 level ringan) */
  --shadow-none: none;
  --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.05);   /* Card default */
  --shadow-md: 0 6px 16px rgba(15, 23, 42, 0.08);  /* Dropdown, toast */
  --shadow-lg: 0 12px 28px rgba(15, 23, 42, 0.14); /* Modal */

  /* Breakpoint & Z-Index & Motion */
  --bp-tablet: 768px; --bp-desktop: 1024px; --bp-wide: 1280px;
  --z-sidebar: 20; --z-header: 30; --z-modal: 50; --z-toast: 60;
  --ease-standard: cubic-bezier(0.2, 0, 0, 1);
  --dur-fast: 150ms; --dur-normal: 200ms;
}
```

---

## 4. Screen Inventory

| Nama Screen | Tujuan | Pengguna | Entry Point | Prioritas |
| :--- | :--- | :--- | :--- | :--- |
| **Login** | Autentikasi username & password | Admin, Kasir | URL `/login` / redirect sesi habis | MVP |
| **Dashboard** | Ringkasan KPI, stok menipis, transaksi terbaru | Admin, Kasir (terbatas) | Pasca-login / menu `Dashboard` | MVP |
| **POS Penjualan** | Kasir multi-item, diskon, PPN, bayar, cetak struk | Admin, Kasir | Menu `Kasir / Penjualan` | MVP |
| **Transaksi Pembelian** | Input kulakan barang dari supplier + tambah stok | Admin, Kasir | Menu `Pembelian` | MVP |
| **Detail & Kwitansi Transaksi** | Lihat detail faktur & unduh PDF Thermal 80mm / A4 | Admin, Kasir | Pasca-checkout / klik baris riwayat | MVP |
| **Master Barang** | Daftar barang, cari, badge stok, CRUD (Admin) | Admin (CRUD), Kasir (Baca) | Menu `Barang` | MVP |
| **Master Pelanggan & Supplier** | Daftar & CRUD data kontak transaksi | Admin, Kasir (lihat/tambah cepat) | Menu `Pelanggan` / `Supplier` | MVP |
| **Laporan Penjualan & PDF** | Filter Harian/Bulanan/Tahunan, laba kotor, Export PDF | Admin | Menu `Laporan` | MVP |
| **Shift Kasir** | Buka shift (modal awal) & tutup shift (rekonsiliasi) | Admin, Kasir | Menu `Shift Kasir` / status bar atas | MVP |
| **Manajemen User & Audit Log** | Kelola akun Admin/Kasir & pantau log aktivitas | Admin | Menu `Pengguna & Log` | MVP |
| **Pengaturan Toko & Cadangan Data** | Profil toko, tarif PPN default, unduh & pulihkan data cadangan | Admin | Menu `Pengaturan` | MVP |

---

## 5. User Flow

### Flow 1: Transaksi Penjualan Multi-Item hingga Cetak PDF
- **Pemicu**: Kasir menekan menu `Kasir / Penjualan` atau langsung mulai mengetik di kolom pencarian barang.
1. Sistem menampilkan daftar barang di panel kiri dan keranjang kosong di panel kanan.
2. Kasir mengetik kode/nama barang → sistem menyaring barang secara instan → kasir klik barang atau tekan `Enter` (jika cocok persis kode).
3. Sistem menambahkan barang ke keranjang dengan `qty = 1` dan menghitung subtotal.
   - *Titik Keputusan*: Jika stok barang `<= 0`, sistem menonaktifkan tombol tambah dan menampilkan badge `Stok Habis`.
4. Kasir memilih pelanggan (default: `Pelanggan Umum`), mengisi diskon (opsional), mengaktifkan/menonaktifkan PPN, memilih metode bayar (`Tunai`/`QRIS`/`Transfer`/`Debit`), dan mengisi nominal bayar.
5. Kasir klik `Proses Pembayaran`.
   - *Jalur Gagal*: Jika nominal bayar < grand total atau stok berubah tidak mencukupi saat *lock* `FOR UPDATE`, transaksi di-*rollback*, keranjang tetap utuh, dan muncul toast error penyebabnya.
   - *Kondisi Sukses*: Stok berkurang atomik, faktur `INV-...` tersimpan, muncul modal ringkasan sukses dengan 2 tombol langsung: **Cetak Struk 80mm (PDF)** dan **Cetak Invoice A4 (PDF)**.

### Flow 2: Cetak Laporan Penjualan Periode (Admin)
- **Pemicu**: Admin membuka menu `Laporan`.
1. Sistem memuat laporan Harian tanggal hari ini secara default.
2. Admin memilih tipe periode (`Harian` / `Bulanan` / `Tahunan`) dan tanggal/bulan/tahun target → klik `Terapkan Filter`.
3. Sistem menampilkan ringkasan KPI (Jumlah Transaksi, Omzet, HPP, Laba Kotor) dan tabel transaksi.
   - *Titik Keputusan*: Jika tidak ada transaksi pada periode tersebut, tampil *Empty State* dan tombol `Export PDF` dinonaktifkan dengan keterangan `"Tidak ada data untuk diekspor"`.
4. Admin klik `Export Laporan PDF` → sistem menghasilkan file PDF A4 dan mengunduh otomatis.

### Flow 3: Buka & Tutup Shift Kasir
- **Pemicu**: Kasir membuka menu `Shift Kasir` sebelum memulai transaksi.
1. Jika belum ada shift aktif, sistem menampilkan form `Buka Shift` (input `Modal Awal Tunai`).
2. Kasir mengisi modal awal → klik `Mulai Shift` → status di topbar berubah menjadi `Shift Aktif`.
3. Di akhir jam kerja, kasir klik `Tutup Shift` → sistem menampilkan total penjualan tunai sistem dan meminta input `Uang Fisik di Laci`.
   - *Titik Keputusan*: Jika ada selisih (`Uang Fisik != Modal Awal + Penjualan Tunai`), sistem menyorot nominal selisih dengan warna warning/error dan wajib mengisi catatan sebelum konfirmasi.
   - *Kondisi Sukses*: Shift ditutup, selisih tercatat di database dan `audit_logs`.

---

## 6. Layout per Screen

*Catatan: Semua screen pasca-login menggunakan kerangka `AppShell` (Sidebar kiri `240px` + Topbar `56px` + Area Konten utama).*

1. **Login**:
   - *Urutan*: Card terpusat vertikal-horizontal (`max-w 400px`) → Logo/Nama Toko → Input Username → Input Password → Tombol `Masuk`.
   - *Hierarki*: 1. Judul & Identitas Toko, 2. Form Login, 3. Pesan error (jika gagal).
   - *Primary Action*: `Masuk` (Button Primary). *Sekunder*: Tidak ada. *Disembunyikan*: Menu navigasi dan link registrasi publik (akun dibuat oleh Admin).
   - *Komponen*: `Card`, `Input`, `Button`, `Toast`.

2. **Dashboard**:
   - *Urutan*: Header halaman + shortcut aksi → Grid 4 KPI Card (`Omzet Hari Ini`, `Transaksi Hari Ini`, `Nilai Persediaan`, `Stok Menipis`) → 2 kolom: Tabel `Transaksi Terbaru` (kiri) + Daftar `Peringatan Stok Menipis` (kanan).
   - *Hierarki*: 1. Angka KPI utama, 2. Daftar stok menipis & transaksi terbaru, 3. Tombol pintas.
   - *Primary Action*: `+ Buka Kasir` (Button Primary). *Sekunder*: `+ Catat Pembelian`. *Disembunyikan*: Grafik analitik kompleks (cukup ringkas agar fokus).
   - *Komponen*: `Navigasi`, `Card`, `Button`, `Tabel/List`, `Badge`.

3. **POS Penjualan & Transaksi Pembelian**:
   - *Urutan*: Layout 2 kolom (`60%` Kiri / `40%` Kanan di desktop):
     - Kiri: Search bar + filter kode/nama → Grid/List barang cepat dengan tombol `+`.
     - Kanan: Pilih Pelanggan/Supplier → Daftar item keranjang (`qty +/-`, hapus) → Ringkasan (Subtotal, Diskon, Toggle PPN, Grand Total) → Metode bayar + Nominal bayar + Pecahan cepat + Kembalian → Tombol Checkout.
     - Bawah (atau tab ringkas): Riwayat transaksi terbaru + link ke Detail/PDF.
   - *Hierarki*: 1. Grand Total & Kembalian, 2. Item Keranjang & Pencarian Barang, 3. Pelanggan & Catatan.
   - *Primary Action*: `Proses Pembayaran` (Button Primary). *Sekunder*: `Reset Keranjang`. *Disembunyikan*: Edit harga pokok barang (mencegah manipulasi kasir).
   - *Komponen*: `Navigasi`, `Input`, `Select`, `Card`, `Button`, `Badge`, `Modal/Sheet`, `Toast`, `Empty State`.

4. **Detail & Kwitansi Transaksi**:
   - *Urutan*: Header nomor faktur & status → Info Toko, Kasir, Pelanggan/Supplier → Tabel rincian item → Ringkasan total → Riwayat retur (jika ada).
   - *Primary Action*: `Cetak Struk 80mm (PDF)`. *Sekunder*: `Unduh Invoice A4 (PDF)`, `Catat Retur` (Admin/Kasir).
   - *Komponen*: `Navigasi`, `Card`, `Button`, `Tabel/List`, `Badge`, `Modal/Sheet`.

5. **Master Barang / Pelanggan / Supplier**:
   - *Urutan*: Header halaman + Search bar → Tabel data dengan kolom aksi → Modal Tambah/Ubah.
   - *Primary Action*: `+ Tambah Barang / Kontak` (khusus Admin untuk Barang). *Sekunder*: `Ubah`, `Hapus` (dengan konfirmasi modal). *Disembunyikan*: Timestamp teknis `created_at` dari kolom utama tabel.
   - *Komponen*: `Navigasi`, `Input`, `Button`, `Tabel/List`, `Badge`, `Modal/Sheet`, `Toast`, `Empty State`.

6. **Laporan Penjualan & PDF**:
   - *Urutan*: Header → Filter bar (Periode Harian/Bulanan/Tahunan + pemilih tanggal) → 4 KPI Ringkasan (Transaksi, Omzet, HPP, Laba Kotor) → Tabel Rincian Transaksi.
   - *Primary Action*: `Export Laporan PDF`. *Sekunder*: `Terapkan Filter`.
   - *Komponen*: `Navigasi`, `Select`, `Input`, `Button`, `Card`, `Tabel/List`, `Badge`, `Empty State`.

7. **Shift Kasir / Manajemen User & Audit Log / Pengaturan Toko**:
   - *Urutan*: Header → Card Form Utama (Status Shift / Tambah User / Profil Toko) → Tabel Riwayat (Riwayat Shift / Daftar User & Audit Log / Panel Cadangkan & Pulihkan Data Toko).
   - *Primary Action*: `Mulai / Tutup Shift` (Shift), `+ Tambah User` (User), `Simpan Pengaturan` (Pengaturan). *Sekunder*: `Unduh Data Cadangan`, `Pulihkan Data Toko` (konfirmasi password Admin).
   - *Komponen*: `Navigasi`, `Card`, `Input`, `Select`, `Button`, `Tabel/List`, `Badge`, `Modal/Sheet`, `Toast`.

---

## 7. Component Library

| Komponen | Kegunaan | Anatomi | Variant | State | Aturan Pemakaian |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Button** | Memicu aksi utama/sekunder | Ikon kiri (opsional) + label teks | Ukuran: `sm` (`32px`), `md` (`40px`), `lg` (`44px`); Tipe: `Primary` (`#0F766E`), `Secondary` (border `#CBD5E1`), `Danger` (`#B91C1C`), `Ghost` | Default, Hover, Focus ring, Active, Disabled (`opacity 50%`), Loading (spinner + teks nonaktif) | Maksimal 1 tombol `Primary` per area aksi |
| **Input** | Entri teks, angka, kode, search | Label + field (`40px`, radius `12px`) + ikon/prefix (`Rp`) + helper/error text | Text, Number (`tabular-nums`), Search, Password (toggle lihat) | Default, Focus (`border #0F766E` + ring), Error (`border #B91C1C` + teks pesan), Disabled | Wajib ada `<label>` terlihat; hindari placeholder sebagai pengganti label |
| **Select** | Pilih pelanggan, supplier, periode, metode bayar | Label + dropdown (`40px`, radius `12px`) + chevron kanan | Single select standar | Default, Focus, Error, Disabled | Gunakan jika opsi `<= 15`; untuk daftar barang panjang gunakan Input Search |
| **Card** | Wadah KPI, form, dan panel checkout | Header (opsional) + Body (`padding 16-24px`) + Border `1px #E2E8F0` + radius `16px` | `KPI Card`, `Panel Card` | Default, Interactive Hover (khusus item katalog POS) | Jangan menumpuk Card di dalam Card melebihi 2 tingkat |
| **Navigasi** | Perpindahan menu utama & indikator role | Sidebar kiri (`240px`) berisi logo toko, daftar link + ikon Lucide, info user & role di bawah; Topbar mobile (`56px`) | Desktop Sidebar, Mobile Drawer | Default, Hover (`#F1F5F9`), Active (`#F0FDFA` + teks `#0F766E`) | Sembunyikan menu yang tidak diizinkan oleh role pengguna |
| **Modal / Sheet** | Form edit master, konfirmasi hapus, pilihan cetak PDF | Overlay gelap (`rgba(15,23,42,0.45)`) + box radius `20px` + header + body + footer aksi | `Dialog Tengah` (desktop), `Bottom Sheet` (mobile) | Open, Closing, Loading submit | Wajib bisa ditutup dengan tombol `Esc` dan klik tombol Batal |
| **Toast** | Umpan balik singkat pasca-aksi | Ikon semantik + pesan 1 baris + tombol tutup | `Success`, `Error`, `Warning`, `Info` | Muncul (`200ms`), Auto-dismiss (`4 detik` kecuali error) | Jangan dipakai untuk error validasi field form |
| **Tabel / List** | Menampilkan data master, riwayat, laporan | Header kolom (`#F8FAFC`) + baris (`min-height 44px`) + angka rata kanan | `Compact` (POS), `Standard` (Master/Laporan) | Default, Hover baris, Empty (menampilkan `Empty State`) | Kolom nominal uang dan qty wajib rata kanan |
| **Badge** | Status stok, role, metode bayar, jenis transaksi | Pill radius `8px` + teks `12px` tebal | `Primary`, `Success`, `Warning`, `Danger`, `Neutral` | Statis | Gunakan maksimal 1–2 badge per baris agar tidak ramai |
| **Empty State** | Mengisi area tabel/keranjang saat belum ada data | Ikon Lucide (`32px`) + judul singkat + 1 kalimat panduan + tombol CTA opsional | `Keranjang Kosong`, `Data Kosong`, `Hasil Cari Kosong` | Statis | Wajib beri petunjuk langkah berikutnya |

---

## 8. State per Screen Kunci

| Screen | Empty | Loading | Error | Success | Offline / Koneksi Lambat |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **POS Penjualan** | *"Keranjang masih kosong. Cari atau klik barang di sebelah kiri untuk memulai."* | **Spinner** di tombol `Proses Pembayaran` (keranjang cepat tidak perlu skeleton karena data lokal) | Stok kurang / bayar kurang: *"Pembayaran kurang Rp 15.000 dari total."* (pertahankan isi keranjang) | Modal faktur `INV-...` + *"Transaksi berhasil disimpan."* + tombol PDF | *"Koneksi ke server lokal terputus. Periksa aplikasi server dan coba simpan ulang."* |
| **Master Barang** | *"Belum ada barang terdaftar. Klik + Tambah Barang untuk mulai mengisi stok."* | **Skeleton** 5 baris tabel saat filter/muat ulang data | Kode duplikat: *"Kode barang BRG01 sudah digunakan barang lain."* | Toast: *"Barang berhasil disimpan."* | *"Gagal memuat data terbaru. Muat ulang halaman setelah koneksi stabil."* |
| **Laporan Penjualan** | *"Tidak ada transaksi penjualan pada periode yang dipilih."* | **Skeleton** pada 4 KPI card & tabel saat ganti filter periode | Rentang tanggal tidak valid: *"Format tanggal/periode tidak valid. Pilih ulang periode."* | Ringkasan tampil + Toast saat PDF siap diunduh | *"Proses pembuatan PDF memakan waktu lebih lama. Mohon tunggu..."* |
| **Login** | Tidak relevan | **Spinner** pada tombol `Masuk` | *"Username atau password salah. Periksa kembali akun Anda."* | Redirect ke Dashboard sesuai role | *"Server tidak merespons. Pastikan layanan backend sedang berjalan."* |

---

## 9. Responsive Behavior
- **Desktop (`>= 1024px`)**: Sidebar kiri `240px` tetap terbuka (*fixed*). POS Penjualan tampil *split-pane* 2 kolom berdampingan (katalog `60%`, keranjang `40%`). Tabel menampilkan seluruh kolom.
- **Tablet (`768px – 1023px`)**: Sidebar menyempit menjadi *icon-only* (`72px`) atau *collapsible drawer* agar ruang POS Penjualan tetap nyaman untuk 2 kolom (`55% / 45%`). Tap target tombol minimal `44x44px`.
- **Mobile (`< 768px`)**: Sidebar tersembunyi di balik tombol hamburger pada topbar. POS Penjualan berubah menjadi tab/panel bertumpuk dengan **sticky bar bawah** menampilkan `Total + Jumlah Item + tombol Lihat Keranjang` agar kasir tablet/HP kecil tetap bisa checkout cepat. Kolom tabel non-kritis (seperti `Merk` atau `Catatan`) disembunyikan di mobile dan tetap dapat dilihat di halaman/modal detail.

---

## 10. Accessibility (Target WCAG 2.2 AA)
- **Rasio Kontras Aktual**:
  - Teks utama `#0F172A` di atas `#FFFFFF`: **`17.4:1`** (Lulus AAA).
  - Teks sekunder `#475569` di atas `#FFFFFF`: **`7.58:1`** (Lulus AAA).
  - Tombol primer teks `#FFFFFF` di atas `#0F766E`: **`5.47:1`** (Lulus AA ≥ 4.5:1).
  - Border input `#CBD5E1` / `#94A3B8` saat fokus `#0F766E`: **`5.47:1`** (Lulus UI component ≥ 3:1).
- **Urutan Fokus & Focus Ring**: Urutan `Tab` mengikuti alur visual kiri-ke-kanan, atas-ke-bawah; di POS Penjualan, fokus awal diarahkan ke kolom `Cari Barang`. Focus ring wajib terlihat jelas: `outline: 2px solid #0F766E; outline-offset: 2px`.
- **Navigasi Keyboard**: `Enter` pada hasil pencarian barang langsung menambah ke keranjang; `Esc` menutup modal/drawer; tombol `Tab` / `Shift+Tab` berpindah antar kontrol; `Arrow Up/Down` dapat digunakan pada dropdown `Select`.
- **Kebutuhan ARIA**: Modal memakai `role="dialog" aria-modal="true" aria-labelledby`; Toast memakai `aria-live="polite"` (`assertive` untuk error); Sidebar mobile drawer memakai `aria-expanded`; tombol ikon saja wajib punya `aria-label`.
- **Target Sentuh, Motion, Zoom, & Error Non-Warna**: Seluruh tombol interaktif di kasir minimal `40x40px` (`44x44px` di tablet/mobile); mendukung `@media (prefers-reduced-motion: reduce)` dengan mematikan durasi transisi; layout tetap utuh tanpa *horizontal overflow* pada zoom `200%`; seluruh pesan error wajib menyertakan ikon + teks keterangan, tidak hanya garis merah.

---

## 11. Asumsi, Risiko, dan Pertanyaan Terbuka
- **Asumsi Eksplisit**:
  1. Monitor kasir minimal beresolusi `1280x720px` (laptop/PC kasir standar) dan tersedia printer atau pembaca PDF untuk struk.
  2. Data contoh awal (`admin`, `kasir`, beberapa barang contoh) disiapkan saat instalasi agar sistem langsung siap uji.
  3. Hanya dibutuhkan Light Mode pada fase MVP agar selaras dengan lingkungan toko yang terang.
- **Risiko Desain Terbesar**:
  - **Kepadatan layar POS Penjualan**: Terlalu banyak fitur (diskon Rp/%, PPN, metode bayar, pelanggan, catatan) berisiko membuat panel kanan penuh dan memaksa kasir *scroll* saat checkout. Mitigasi: jadikan field `Catatan` dan `Diskon` ringkas/collapsible, dan kunci panel ringkasan pembayaran di bagian bawah kolom kanan.
- **Hal yang Perlu Divalidasi via User Testing (5–10 Menit dengan Calon Pengguna)**:
  1. Apakah kasir langsung paham cara beralih antara diskon nominal (`Rp`) dan persen (`%`) tanpa salah input?
  2. Apakah ukuran huruf pada hasil PDF **Struk Thermal 80mm** terbaca jelas saat dicetak fisik?
  3. Apakah alur **Buka/Tutup Shift** terasa membantu atau justru menghambat jika toko hanya punya 1 pemilik yang merangkap kasir?

---

## 12. Serah Terima ke Developer
1. **Urutan Pengerjaan yang Disarankan**:
   - **Tahap 1 — Pondasi**: Setup Tailwind CLI + Lucide lokal (`static/css/app.css`, `static/js/lucide.min.js`) beserta token warna/radius di Bagian 3, lalu update `sql/schema.sql` (`users`, `pengaturan_toko`, `shift_kasir`, `audit_logs`, `penjualan`/`pembelian` header-detail).
   - **Tahap 2 — Komponen & Auth**: Bangun `base.html` (`AppShell`), komponen reusable di Bagian 7 (Button, Input, Card, Modal, Toast, Badge, Tabel), dan halaman `Login`.
   - **Tahap 3 — Inti Operasional**: Bangun `Master Barang/Kontak`, `POS Penjualan & Pembelian` (multi-item + diskon + PPN), `Shift Kasir`, dan `Detail Transaksi`.
   - **Tahap 4 — PDF & Laporan**: Bangun `pdf_service.py` (Struk 80mm, Invoice A4, Laporan Harian/Bulanan/Tahunan) dan halaman `Laporan`, `Manajemen User/Audit Log`, serta `Pengaturan & Backup`.
2. **Checklist Kualitas Sebelum Rilis (UAS & Siap Pakai)**:
   - [ ] Seluruh warna menggunakan token biru-tosca `#0F766E` / slate tanpa gradasi dan seluruh komponen menggunakan radius konsisten.
   - [ ] 0 aset CDN eksternal (diuji dengan mematikan internet/Wi-Fi).
   - [ ] Seluruh alur di Bagian 5 lulus uji end-to-end dan `pytest` lulus tanpa error.
   - [ ] Seluruh PDF (Thermal 80mm, Invoice A4, Laporan Harian/Bulanan/Tahunan) tergenerate < 1,5 detik dan tidak terpotong.
   - [ ] Kontras WCAG AA, fokus keyboard, dan *Empty/Error state* terverifikasi di semua screen MVP.
