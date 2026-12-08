CREATE DATABASE IF NOT EXISTS kasirku
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE kasirku;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    nama_lengkap VARCHAR(100) NOT NULL,
    role ENUM('admin', 'kasir') NOT NULL DEFAULT 'kasir',
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS pengaturan_toko (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nama_toko VARCHAR(100) NOT NULL,
    alamat VARCHAR(255) NOT NULL DEFAULT '',
    telepon VARCHAR(25) NOT NULL DEFAULT '',
    ppn_default DECIMAL(5,2) NOT NULL DEFAULT 11.00,
    footer_struk VARCHAR(255) NOT NULL DEFAULT 'Terima kasih telah berbelanja',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS masterbarang (
    id INT AUTO_INCREMENT PRIMARY KEY,
    kode_barang VARCHAR(15) NOT NULL UNIQUE,
    nama VARCHAR(100) NOT NULL,
    merk VARCHAR(100) NOT NULL DEFAULT '',
    harga_beli BIGINT NOT NULL DEFAULT 0,
    harga_jual BIGINT NOT NULL DEFAULT 0,
    stok INT NOT NULL DEFAULT 0,
    stok_min INT NOT NULL DEFAULT 5,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_masterbarang_nama (nama)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS masterpelanggan (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nama VARCHAR(100) NOT NULL,
    telepon VARCHAR(25) NOT NULL DEFAULT '',
    alamat VARCHAR(255) NOT NULL DEFAULT '',
    is_default TINYINT(1) NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS mastersupplier (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nama VARCHAR(100) NOT NULL,
    telepon VARCHAR(25) NOT NULL DEFAULT '',
    alamat VARCHAR(255) NOT NULL DEFAULT '',
    is_default TINYINT(1) NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS shift_kasir (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    modal_awal BIGINT NOT NULL DEFAULT 0,
    total_penjualan_tunai BIGINT NOT NULL DEFAULT 0,
    uang_fisik BIGINT NULL,
    selisih BIGINT NULL,
    catatan VARCHAR(255) NOT NULL DEFAULT '',
    status ENUM('aktif', 'tutup') NOT NULL DEFAULT 'aktif',
    waktu_buka DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    waktu_tutup DATETIME NULL,
    CONSTRAINT fk_shift_user FOREIGN KEY (user_id)
        REFERENCES users(id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS penjualan (
    id INT AUTO_INCREMENT PRIMARY KEY,
    no_faktur VARCHAR(30) NOT NULL UNIQUE,
    pelanggan_id INT NOT NULL,
    user_id INT NOT NULL,
    shift_id INT NULL,
    subtotal BIGINT NOT NULL DEFAULT 0,
    diskon_tipe ENUM('nominal', 'persen') NOT NULL DEFAULT 'nominal',
    diskon_nilai BIGINT NOT NULL DEFAULT 0,
    diskon_nominal BIGINT NOT NULL DEFAULT 0,
    ppn_persen DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    ppn_nominal BIGINT NOT NULL DEFAULT 0,
    grand_total BIGINT NOT NULL DEFAULT 0,
    metode_bayar ENUM('Tunai', 'QRIS', 'Transfer', 'Debit') NOT NULL DEFAULT 'Tunai',
    bayar BIGINT NOT NULL DEFAULT 0,
    kembalian BIGINT NOT NULL DEFAULT 0,
    catatan VARCHAR(255) NOT NULL DEFAULT '',
    tanggal DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_penjualan_tanggal (tanggal),
    CONSTRAINT fk_penjualan_pelanggan FOREIGN KEY (pelanggan_id)
        REFERENCES masterpelanggan(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_penjualan_user FOREIGN KEY (user_id)
        REFERENCES users(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_penjualan_shift FOREIGN KEY (shift_id)
        REFERENCES shift_kasir(id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS penjualan_detail (
    id INT AUTO_INCREMENT PRIMARY KEY,
    penjualan_id INT NOT NULL,
    barang_id INT NOT NULL,
    jumlah INT NOT NULL,
    harga_beli BIGINT NOT NULL DEFAULT 0,
    harga_satuan BIGINT NOT NULL DEFAULT 0,
    subtotal BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT fk_penjualan_detail_header FOREIGN KEY (penjualan_id)
        REFERENCES penjualan(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_penjualan_detail_barang FOREIGN KEY (barang_id)
        REFERENCES masterbarang(id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS pembelian (
    id INT AUTO_INCREMENT PRIMARY KEY,
    no_faktur VARCHAR(30) NOT NULL UNIQUE,
    supplier_id INT NOT NULL,
    user_id INT NOT NULL,
    subtotal BIGINT NOT NULL DEFAULT 0,
    diskon_nominal BIGINT NOT NULL DEFAULT 0,
    ppn_nominal BIGINT NOT NULL DEFAULT 0,
    grand_total BIGINT NOT NULL DEFAULT 0,
    metode_bayar ENUM('Tunai', 'QRIS', 'Transfer', 'Debit') NOT NULL DEFAULT 'Tunai',
    bayar BIGINT NOT NULL DEFAULT 0,
    kembalian BIGINT NOT NULL DEFAULT 0,
    catatan VARCHAR(255) NOT NULL DEFAULT '',
    tanggal DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_pembelian_tanggal (tanggal),
    CONSTRAINT fk_pembelian_supplier FOREIGN KEY (supplier_id)
        REFERENCES mastersupplier(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_pembelian_user FOREIGN KEY (user_id)
        REFERENCES users(id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS pembelian_detail (
    id INT AUTO_INCREMENT PRIMARY KEY,
    pembelian_id INT NOT NULL,
    barang_id INT NOT NULL,
    jumlah INT NOT NULL,
    harga_satuan BIGINT NOT NULL DEFAULT 0,
    subtotal BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT fk_pembelian_detail_header FOREIGN KEY (pembelian_id)
        REFERENCES pembelian(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_pembelian_detail_barang FOREIGN KEY (barang_id)
        REFERENCES masterbarang(id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS retur (
    id INT AUTO_INCREMENT PRIMARY KEY,
    jenis ENUM('penjualan', 'pembelian') NOT NULL,
    referensi_id INT NOT NULL,
    barang_id INT NOT NULL,
    user_id INT NOT NULL,
    jumlah INT NOT NULL,
    nominal_retur BIGINT NOT NULL DEFAULT 0,
    alasan VARCHAR(255) NOT NULL DEFAULT '',
    tanggal DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_retur_jenis_ref (jenis, referensi_id),
    CONSTRAINT fk_retur_barang FOREIGN KEY (barang_id)
        REFERENCES masterbarang(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_retur_user FOREIGN KEY (user_id)
        REFERENCES users(id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS audit_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    aksi VARCHAR(50) NOT NULL,
    tabel VARCHAR(50) NOT NULL,
    record_id INT NULL,
    detail TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_audit_logs_tabel_created (tabel, created_at),
    CONSTRAINT fk_audit_logs_user FOREIGN KEY (user_id)
        REFERENCES users(id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS transaksi_hold (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    shift_id INT NULL,
    pelanggan_id INT NOT NULL,
    label VARCHAR(80) NOT NULL DEFAULT '',
    diskon_tipe ENUM('nominal', 'persen') NOT NULL DEFAULT 'nominal',
    diskon_nilai BIGINT NOT NULL DEFAULT 0,
    catatan VARCHAR(255) NOT NULL DEFAULT '',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_transaksi_hold_created (created_at),
    CONSTRAINT fk_hold_user FOREIGN KEY (user_id)
        REFERENCES users(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_hold_shift FOREIGN KEY (shift_id)
        REFERENCES shift_kasir(id) ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_hold_pelanggan FOREIGN KEY (pelanggan_id)
        REFERENCES masterpelanggan(id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS transaksi_hold_detail (
    id INT AUTO_INCREMENT PRIMARY KEY,
    hold_id INT NOT NULL,
    barang_id INT NOT NULL,
    qty INT NOT NULL,
    UNIQUE KEY uq_hold_barang (hold_id, barang_id),
    CONSTRAINT fk_hold_detail_hold FOREIGN KEY (hold_id)
        REFERENCES transaksi_hold(id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_hold_detail_barang FOREIGN KEY (barang_id)
        REFERENCES masterbarang(id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- Data seed awal (idempoten)
INSERT IGNORE INTO users (id, username, password_hash, nama_lengkap, role, is_active) VALUES
(1, 'admin', 'pbkdf2:sha256:1000000$KWfvppBk5LHCAXpo$c6c740a18311d88a36fdd3849d280e8b4c0cbb43e5fc9066c44dd466fe05c5f6', 'Administrator', 'admin', 1),
(2, 'kasir', 'pbkdf2:sha256:1000000$53zL7DcxjpEaTEZz$23a7f2d25d124ff499891bc5aeec05e2f3b898c545427dfddd8c528eb3a96469', 'Kasir Toko', 'kasir', 1);

INSERT IGNORE INTO pengaturan_toko (id, nama_toko, alamat, telepon, ppn_default, footer_struk) VALUES
(1, 'KasirKu', 'Jl. Contoh No. 1', '081234567890', 11.00, 'Terima kasih telah berbelanja');

INSERT IGNORE INTO masterpelanggan (id, nama, telepon, alamat, is_default) VALUES
(1, 'Pelanggan Umum', '-', '-', 1);

INSERT IGNORE INTO mastersupplier (id, nama, telepon, alamat, is_default) VALUES
(1, 'Supplier Umum', '-', '-', 1);
