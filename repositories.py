"""Semua akses baca/tulis master data disimpan dalam repository, bukan route Flask."""
from database import Database
from models import Barang, Pelanggan, Supplier, User


class BarangRepository:
    def __init__(self, db: Database):
        self.db = db

    def semua(self, query: str = ''):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                q = query.strip()
                if q:
                    pola = f'%{q}%'
                    cur.execute(
                        """SELECT * FROM masterbarang
                           WHERE kode_barang LIKE %s OR nama LIKE %s OR merk LIKE %s
                           ORDER BY id DESC""",
                        (pola, pola, pola),
                    )
                else:
                    cur.execute('SELECT * FROM masterbarang ORDER BY id DESC')
                return cur.fetchall()
        finally:
            conn.close()

    def stok_menipis(self):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT * FROM masterbarang
                       WHERE stok <= stok_min
                       ORDER BY stok ASC, id ASC"""
                )
                return cur.fetchall()
        finally:
            conn.close()

    def cari(self, id_barang: int):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute('SELECT * FROM masterbarang WHERE id=%s', (id_barang,))
                return cur.fetchone()
        finally:
            conn.close()

    def simpan(self, barang: Barang):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO masterbarang
                       (kode_barang, nama, merk, harga_beli, harga_jual, stok, stok_min)
                       VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                    (
                        barang.kode_barang,
                        barang.nama,
                        barang.merk,
                        barang.harga_beli,
                        barang.harga_jual,
                        barang.stok,
                        barang.stok_min,
                    ),
                )
                id_baru = cur.lastrowid
            conn.commit()
            return id_baru
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def ubah(self, id_barang: int, barang: Barang):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """UPDATE masterbarang
                       SET kode_barang=%s, nama=%s, merk=%s,
                           harga_beli=%s, harga_jual=%s, stok=%s, stok_min=%s
                       WHERE id=%s""",
                    (
                        barang.kode_barang,
                        barang.nama,
                        barang.merk,
                        barang.harga_beli,
                        barang.harga_jual,
                        barang.stok,
                        barang.stok_min,
                        id_barang,
                    ),
                )
                if cur.rowcount == 0:
                    cur.execute('SELECT id FROM masterbarang WHERE id=%s', (id_barang,))
                    if cur.fetchone() is None:
                        raise ValueError('Barang tidak ditemukan')
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def hapus(self, id_barang: int):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute('DELETE FROM masterbarang WHERE id=%s', (id_barang,))
                if cur.rowcount == 0:
                    raise ValueError('Barang tidak ditemukan')
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class KontakRepository:
    """Perilaku CRUD umum; nama tabel tetap (tidak berasal dari input pengguna)."""
    NAMA_TABEL = None
    MODEL = None

    def __init__(self, db: Database):
        self.db = db
        if self.NAMA_TABEL not in ('masterpelanggan', 'mastersupplier'):
            raise ValueError('Repository kontak tidak valid')

    def semua(self, query: str = ''):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                q = query.strip()
                if q:
                    pola = f'%{q}%'
                    cur.execute(
                        f'SELECT * FROM {self.NAMA_TABEL} WHERE nama LIKE %s OR telepon LIKE %s ORDER BY id DESC',
                        (pola, pola),
                    )
                else:
                    cur.execute(f'SELECT * FROM {self.NAMA_TABEL} ORDER BY id DESC')
                return cur.fetchall()
        finally:
            conn.close()

    def cari(self, id_kontak: int):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(f'SELECT * FROM {self.NAMA_TABEL} WHERE id=%s', (id_kontak,))
                return cur.fetchone()
        finally:
            conn.close()

    def simpan(self, kontak):
        if not isinstance(kontak, self.MODEL):
            raise TypeError(f'Data harus berupa objek {self.MODEL.__name__}')
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f'INSERT INTO {self.NAMA_TABEL} (nama, telepon, alamat) VALUES (%s, %s, %s)',
                    (kontak.nama, kontak.telepon, kontak.alamat),
                )
                id_baru = cur.lastrowid
            conn.commit()
            return id_baru
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def ubah(self, id_kontak: int, kontak):
        if not isinstance(kontak, self.MODEL):
            raise TypeError(f'Data harus berupa objek {self.MODEL.__name__}')
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f'UPDATE {self.NAMA_TABEL} SET nama=%s, telepon=%s, alamat=%s WHERE id=%s',
                    (kontak.nama, kontak.telepon, kontak.alamat, id_kontak),
                )
                if cur.rowcount == 0 and self.cari_terkoneksi(cur, id_kontak) is None:
                    raise ValueError('Data tidak ditemukan')
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def cari_terkoneksi(self, cur, id_kontak):
        cur.execute(f'SELECT id FROM {self.NAMA_TABEL} WHERE id=%s', (id_kontak,))
        return cur.fetchone()

    def hapus(self, id_kontak: int):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(f'DELETE FROM {self.NAMA_TABEL} WHERE id=%s', (id_kontak,))
                if cur.rowcount == 0:
                    raise ValueError('Data tidak ditemukan')
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class PelangganRepository(KontakRepository):
    NAMA_TABEL = 'masterpelanggan'
    MODEL = Pelanggan


class SupplierRepository(KontakRepository):
    NAMA_TABEL = 'mastersupplier'
    MODEL = Supplier


class LaporanRepository:
    """Repository untuk ringkasan dashboard dan riwayat transaksi."""

    def __init__(self, db: Database):
        self.db = db

    def dashboard(self) -> dict:
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT COUNT(*) AS total_barang,
                              COALESCE(SUM(stok), 0) AS total_stok,
                              COALESCE(SUM(harga_beli * stok), 0) AS nilai_persediaan
                       FROM masterbarang"""
                )
                stat_barang = cur.fetchone()

                cur.execute('SELECT COUNT(*) AS total_pelanggan FROM masterpelanggan')
                stat_pelanggan = cur.fetchone()

                cur.execute('SELECT COUNT(*) AS total_supplier FROM mastersupplier')
                stat_supplier = cur.fetchone()

                cur.execute(
                    """SELECT COUNT(*) AS total_penjualan,
                              COALESCE(SUM(total), 0) AS omzet_penjualan
                       FROM penjualan"""
                )
                stat_penjualan = cur.fetchone()

                cur.execute(
                    """SELECT COUNT(*) AS total_pembelian,
                              COALESCE(SUM(total), 0) AS total_belanja
                       FROM pembelian"""
                )
                stat_pembelian = cur.fetchone()

                cur.execute(
                    """SELECT 'penjualan' AS jenis, p.id, p.tanggal, b.nama AS nama_barang,
                              pl.nama AS nama_orang, p.jumlah, p.total
                       FROM penjualan p
                       JOIN masterbarang b ON b.id = p.barang_id
                       JOIN masterpelanggan pl ON pl.id = p.pelanggan_id
                       UNION ALL
                       SELECT 'pembelian' AS jenis, pb.id, pb.tanggal, b.nama AS nama_barang,
                              s.nama AS nama_orang, pb.jumlah, pb.total
                       FROM pembelian pb
                       JOIN masterbarang b ON b.id = pb.barang_id
                       JOIN mastersupplier s ON s.id = pb.supplier_id
                       ORDER BY tanggal DESC, id DESC
                       LIMIT 10"""
                )
                riwayat_terbaru = cur.fetchall()

            return {
                'total_barang': int(stat_barang['total_barang']),
                'total_stok': int(stat_barang['total_stok']),
                'nilai_persediaan': int(stat_barang['nilai_persediaan']),
                'total_pelanggan': int(stat_pelanggan['total_pelanggan']),
                'total_supplier': int(stat_supplier['total_supplier']),
                'total_penjualan': int(stat_penjualan['total_penjualan']),
                'omzet_penjualan': int(stat_penjualan['omzet_penjualan']),
                'total_pembelian': int(stat_pembelian['total_pembelian']),
                'total_belanja': int(stat_pembelian['total_belanja']),
                'riwayat_terbaru': riwayat_terbaru,
            }
        finally:
            conn.close()

    def riwayat(self, jenis: str):
        if jenis == 'penjualan':
            query = """
                SELECT p.id, p.tanggal, b.kode_barang, b.nama AS nama_barang,
                       pl.nama AS nama_orang, p.jumlah, p.harga_satuan,
                       p.total, p.bayar, p.kembalian
                FROM penjualan p
                JOIN masterbarang b ON b.id = p.barang_id
                JOIN masterpelanggan pl ON pl.id = p.pelanggan_id
                ORDER BY p.id DESC
            """
        elif jenis == 'pembelian':
            query = """
                SELECT pb.id, pb.tanggal, b.kode_barang, b.nama AS nama_barang,
                       s.nama AS nama_orang, pb.jumlah, pb.harga_satuan,
                       pb.total, pb.bayar, pb.kembalian
                FROM pembelian pb
                JOIN masterbarang b ON b.id = pb.barang_id
                JOIN mastersupplier s ON s.id = pb.supplier_id
                ORDER BY pb.id DESC
            """
        else:
            raise ValueError('Jenis transaksi tidak valid')

        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(query)
                return cur.fetchall()
        finally:
            conn.close()


class UserRepository:
    """Repository untuk manajemen data akun pengguna (users)."""

    def __init__(self, db: Database):
        self.db = db

    def semua(self):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT id, username, nama_lengkap, role, is_active, created_at
                       FROM users ORDER BY id DESC"""
                )
                return cur.fetchall()
        finally:
            conn.close()

    def cari(self, id_user: int):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT id, username, nama_lengkap, role, is_active, created_at
                       FROM users WHERE id=%s""",
                    (id_user,),
                )
                return cur.fetchone()
        finally:
            conn.close()

    def cari_by_username(self, username: str):
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT id, username, password_hash, nama_lengkap, role, is_active
                       FROM users WHERE username=%s""",
                    (username,),
                )
                return cur.fetchone()
        finally:
            conn.close()

    def simpan(self, user: User, password_hash: str) -> int:
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO users
                       (username, password_hash, nama_lengkap, role, is_active)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (
                        user.username,
                        password_hash,
                        user.nama_lengkap,
                        user.role,
                        1 if user.is_active else 0,
                    ),
                )
                id_baru = cur.lastrowid
            conn.commit()
            return id_baru
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def ubah(self, id_user: int, user: User, password_hash: str | None = None) -> None:
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                if password_hash is not None:
                    cur.execute(
                        """UPDATE users
                           SET username=%s, nama_lengkap=%s, role=%s, is_active=%s, password_hash=%s
                           WHERE id=%s""",
                        (
                            user.username,
                            user.nama_lengkap,
                            user.role,
                            1 if user.is_active else 0,
                            password_hash,
                            id_user,
                        ),
                    )
                else:
                    cur.execute(
                        """UPDATE users
                           SET username=%s, nama_lengkap=%s, role=%s, is_active=%s
                           WHERE id=%s""",
                        (
                            user.username,
                            user.nama_lengkap,
                            user.role,
                            1 if user.is_active else 0,
                            id_user,
                        ),
                    )
                if cur.rowcount == 0:
                    raise ValueError('Pengguna tidak ditemukan')
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def set_aktif(self, id_user: int, is_active: bool) -> None:
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    'UPDATE users SET is_active=%s WHERE id=%s',
                    (1 if is_active else 0, id_user),
                )
                if cur.rowcount == 0:
                    raise ValueError('Pengguna tidak ditemukan')
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
