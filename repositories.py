"""Semua akses baca/tulis master data disimpan dalam repository, bukan route Flask."""
from datetime import date, datetime
from decimal import Decimal
from database import Database
from models import Barang, Pelanggan, PengaturanToko, Supplier, User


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
                              COALESCE(SUM(grand_total), 0) AS omzet_penjualan
                       FROM penjualan"""
                )
                stat_penjualan = cur.fetchone()

                cur.execute(
                    """SELECT COUNT(*) AS total_pembelian,
                              COALESCE(SUM(grand_total), 0) AS total_belanja
                       FROM pembelian"""
                )
                stat_pembelian = cur.fetchone()

                cur.execute(
                    """SELECT COUNT(*) AS transaksi_hari_ini,
                              COALESCE(SUM(grand_total), 0) AS omzet_hari_ini
                       FROM penjualan
                       WHERE DATE(tanggal) = CURDATE()"""
                )
                stat_hari_ini = cur.fetchone()

                cur.execute(
                    """SELECT COUNT(*) AS jumlah_stok_menipis
                       FROM masterbarang
                       WHERE stok <= stok_min"""
                )
                stat_stok_min = cur.fetchone()

                cur.execute(
                    """SELECT id, kode_barang, nama, merk, stok, stok_min
                       FROM masterbarang
                       WHERE stok <= stok_min
                       ORDER BY stok ASC, id ASC
                       LIMIT 10"""
                )
                daftar_stok_menipis = cur.fetchall()

                cur.execute(
                    """SELECT 'penjualan' AS jenis, p.id, p.no_faktur, p.tanggal,
                              pl.nama AS nama_orang,
                              COALESCE(SUM(pd.jumlah), 0) AS jumlah,
                              p.grand_total AS total
                       FROM penjualan p
                       JOIN masterpelanggan pl ON pl.id = p.pelanggan_id
                       LEFT JOIN penjualan_detail pd ON pd.penjualan_id = p.id
                       GROUP BY p.id, p.no_faktur, p.tanggal, pl.nama, p.grand_total
                       UNION ALL
                       SELECT 'pembelian' AS jenis, pb.id, pb.no_faktur, pb.tanggal,
                              s.nama AS nama_orang,
                              COALESCE(SUM(pbd.jumlah), 0) AS jumlah,
                              pb.grand_total AS total
                       FROM pembelian pb
                       JOIN mastersupplier s ON s.id = pb.supplier_id
                       LEFT JOIN pembelian_detail pbd ON pbd.pembelian_id = pb.id
                       GROUP BY pb.id, pb.no_faktur, pb.tanggal, s.nama, pb.grand_total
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
                'omzet_hari_ini': int(stat_hari_ini['omzet_hari_ini']),
                'transaksi_hari_ini': int(stat_hari_ini['transaksi_hari_ini']),
                'jumlah_stok_menipis': int(stat_stok_min['jumlah_stok_menipis']),
                'daftar_stok_menipis': daftar_stok_menipis,
                'riwayat_terbaru': riwayat_terbaru,
            }
        finally:
            conn.close()

    def riwayat(self, jenis: str):
        if jenis == 'penjualan':
            query = """
                SELECT p.id, p.no_faktur, p.tanggal, pl.nama AS nama_orang,
                       u.nama_lengkap AS nama_kasir,
                       COALESCE(SUM(pd.jumlah), 0) AS total_item,
                       p.subtotal, p.diskon_nominal, p.ppn_nominal,
                       p.grand_total, p.metode_bayar, p.bayar, p.kembalian
                FROM penjualan p
                JOIN masterpelanggan pl ON pl.id = p.pelanggan_id
                JOIN users u ON u.id = p.user_id
                LEFT JOIN penjualan_detail pd ON pd.penjualan_id = p.id
                GROUP BY p.id, p.no_faktur, p.tanggal, pl.nama, u.nama_lengkap,
                         p.subtotal, p.diskon_nominal, p.ppn_nominal,
                         p.grand_total, p.metode_bayar, p.bayar, p.kembalian
                ORDER BY p.id DESC
            """
        elif jenis == 'pembelian':
            query = """
                SELECT pb.id, pb.no_faktur, pb.tanggal, s.nama AS nama_orang,
                       u.nama_lengkap AS nama_kasir,
                       COALESCE(SUM(pbd.jumlah), 0) AS total_item,
                       pb.subtotal, pb.diskon_nominal, pb.ppn_nominal,
                       pb.grand_total, pb.metode_bayar, pb.bayar, pb.kembalian
                FROM pembelian pb
                JOIN mastersupplier s ON s.id = pb.supplier_id
                JOIN users u ON u.id = pb.user_id
                LEFT JOIN pembelian_detail pbd ON pbd.pembelian_id = pb.id
                GROUP BY pb.id, pb.no_faktur, pb.tanggal, s.nama, u.nama_lengkap,
                         pb.subtotal, pb.diskon_nominal, pb.ppn_nominal,
                         pb.grand_total, pb.metode_bayar, pb.bayar, pb.kembalian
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

    def detail_transaksi(self, jenis: str, id_transaksi: int) -> dict | None:
        """Ambil header dan daftar detail item untuk satu transaksi penjualan/pembelian."""
        if jenis == 'penjualan':
            q_header = """
                SELECT p.*, pl.nama AS nama_orang, pl.telepon AS telepon_orang,
                       pl.alamat AS alamat_orang, u.nama_lengkap AS nama_kasir
                FROM penjualan p
                JOIN masterpelanggan pl ON pl.id = p.pelanggan_id
                JOIN users u ON u.id = p.user_id
                WHERE p.id=%s
            """
            q_detail = """
                SELECT pd.*, b.kode_barang, b.nama AS nama_barang, b.merk
                FROM penjualan_detail pd
                JOIN masterbarang b ON b.id = pd.barang_id
                WHERE pd.penjualan_id=%s
                ORDER BY pd.id ASC
            """
        elif jenis == 'pembelian':
            q_header = """
                SELECT pb.*, s.nama AS nama_orang, s.telepon AS telepon_orang,
                       s.alamat AS alamat_orang, u.nama_lengkap AS nama_kasir
                FROM pembelian pb
                JOIN mastersupplier s ON s.id = pb.supplier_id
                JOIN users u ON u.id = pb.user_id
                WHERE pb.id=%s
            """
            q_detail = """
                SELECT pbd.*, b.kode_barang, b.nama AS nama_barang, b.merk
                FROM pembelian_detail pbd
                JOIN masterbarang b ON b.id = pbd.barang_id
                WHERE pbd.pembelian_id=%s
                ORDER BY pbd.id ASC
            """
        else:
            raise ValueError('Jenis transaksi tidak valid')

        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(q_header, (id_transaksi,))
                header = cur.fetchone()
                if header is None:
                    return None
                cur.execute(q_detail, (id_transaksi,))
                items = cur.fetchall()
                cur.execute(
                    """SELECT r.*, b.kode_barang, b.nama AS nama_barang,
                              u.nama_lengkap AS nama_petugas
                       FROM retur r
                       JOIN masterbarang b ON b.id = r.barang_id
                       JOIN users u ON u.id = r.user_id
                       WHERE r.jenis=%s AND r.referensi_id=%s
                       ORDER BY r.id DESC""",
                    (jenis, id_transaksi),
                )
                retur_list = cur.fetchall()
                return {'header': header, 'items': items, 'retur': retur_list}
        finally:
            conn.close()

    def profil_toko(self) -> dict:
        """Ambil profil identitas toko dari pengaturan_toko."""
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    'SELECT nama_toko, alamat, telepon, ppn_default, footer_struk FROM pengaturan_toko WHERE id=1'
                )
                row = cur.fetchone()
                if row:
                    return row
                return {
                    'nama_toko': 'Toko Kasir OOP',
                    'alamat': '-',
                    'telepon': '-',
                    'ppn_default': 11.0,
                    'footer_struk': 'Terima kasih telah berbelanja',
                }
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


class ShiftRepository:
    """Repository untuk pembacaan status dan riwayat shift kasir."""

    def __init__(self, db: Database):
        self.db = db

    def shift_aktif(self, user_id: int) -> dict | None:
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT s.*, u.nama_lengkap
                       FROM shift_kasir s
                       JOIN users u ON u.id = s.user_id
                       WHERE s.user_id=%s AND s.status='aktif'
                       ORDER BY s.id DESC LIMIT 1""",
                    (user_id,),
                )
                return cur.fetchone()
        finally:
            conn.close()

    def riwayat(self, user_id: int | None = None, limit: int = 50) -> list:
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                if user_id is not None:
                    cur.execute(
                        """SELECT s.*, u.nama_lengkap, u.username
                           FROM shift_kasir s
                           JOIN users u ON u.id = s.user_id
                           WHERE s.user_id=%s
                           ORDER BY s.id DESC LIMIT %s""",
                        (user_id, limit),
                    )
                else:
                    cur.execute(
                        """SELECT s.*, u.nama_lengkap, u.username
                           FROM shift_kasir s
                           JOIN users u ON u.id = s.user_id
                           ORDER BY s.id DESC LIMIT %s""",
                        (limit,),
                    )
                return cur.fetchall()
        finally:
            conn.close()


class AuditLogRepository:
    """Repository untuk pencatatan dan pembacaan audit_logs."""

    def __init__(self, db: Database):
        self.db = db

    def catat(
        self,
        user_id: int | None,
        aksi: str,
        tabel: str,
        record_id: int | None,
        detail: str,
    ) -> None:
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO audit_logs (user_id, aksi, tabel, record_id, detail)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (user_id, aksi, tabel, record_id, detail),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def daftar(self, limit: int = 100) -> list:
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT a.*, u.username, u.nama_lengkap
                       FROM audit_logs a
                       LEFT JOIN users u ON u.id = a.user_id
                       ORDER BY a.id DESC LIMIT %s""",
                    (limit,),
                )
                return cur.fetchall()
        finally:
            conn.close()


class PengaturanRepository:
    """Repository untuk profil toko, tarif PPN default, dan ekspor backup SQL."""

    _TABEL_BACKUP = (
        'users',
        'pengaturan_toko',
        'masterbarang',
        'masterpelanggan',
        'mastersupplier',
        'shift_kasir',
        'penjualan',
        'penjualan_detail',
        'pembelian',
        'pembelian_detail',
        'retur',
        'audit_logs',
    )

    def __init__(self, db: Database):
        self.db = db

    def ambil(self) -> dict:
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    'SELECT id, nama_toko, alamat, telepon, ppn_default, footer_struk, updated_at '
                    'FROM pengaturan_toko WHERE id=1'
                )
                row = cur.fetchone()
                if row:
                    return row
                return {
                    'id': 1,
                    'nama_toko': 'Toko Kasir OOP',
                    'alamat': '-',
                    'telepon': '-',
                    'ppn_default': 11.0,
                    'footer_struk': 'Terima kasih telah berbelanja',
                }
        finally:
            conn.close()

    def simpan(self, pengaturan: PengaturanToko) -> None:
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO pengaturan_toko (id, nama_toko, alamat, telepon, ppn_default, footer_struk)
                       VALUES (1, %s, %s, %s, %s, %s)
                       ON DUPLICATE KEY UPDATE
                           nama_toko=VALUES(nama_toko),
                           alamat=VALUES(alamat),
                           telepon=VALUES(telepon),
                           ppn_default=VALUES(ppn_default),
                           footer_struk=VALUES(footer_struk)""",
                    (
                        pengaturan.nama_toko,
                        pengaturan.alamat,
                        pengaturan.telepon,
                        pengaturan.ppn_default,
                        pengaturan.footer_struk,
                    ),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def _format_sql_val(val) -> str:
        if val is None:
            return 'NULL'
        if isinstance(val, bool):
            return '1' if val else '0'
        if isinstance(val, (int, float, Decimal)):
            return str(val)
        if isinstance(val, (datetime, date)):
            return f"'{val.strftime('%Y-%m-%d %H:%M:%S') if isinstance(val, datetime) else val.isoformat()}'"
        teks = (
            str(val)
            .replace('\\', '\\\\')
            .replace("'", "\\'")
            .replace('\n', '\\n')
            .replace('\r', '\\r')
            .replace('\x00', '')
        )
        return f"'{teks}'"

    def ekspor_sql(self) -> str:
        """Hasilkan dump SQL aman (pure Python, tanpa subprocess) untuk seluruh tabel aplikasi."""
        conn = self.db.connect()
        try:
            baris_sql = [
                f"-- Backup Database Kasir OOP ({datetime.now().strftime('%Y-%m-%d %H:%M:%S')})",
                'SET FOREIGN_KEY_CHECKS=0;',
                '',
            ]
            with conn.cursor() as cur:
                for nama_tabel in self._TABEL_BACKUP:
                    cur.execute(f'SHOW CREATE TABLE `{nama_tabel}`')
                    create_row = cur.fetchone()
                    create_stmt = ''
                    if create_row:
                        create_stmt = create_row.get('Create Table') or list(create_row.values())[1]
                    baris_sql.append(f'DROP TABLE IF EXISTS `{nama_tabel}`;')
                    if create_stmt:
                        baris_sql.append(f'{create_stmt};')

                    cur.execute(f'SELECT * FROM `{nama_tabel}`')
                    rows = cur.fetchall()
                    if rows:
                        kolom = list(rows[0].keys())
                        daftar_kolom = ', '.join(f'`{k}`' for k in kolom)
                        for row in rows:
                            nilai = ', '.join(self._format_sql_val(row[k]) for k in kolom)
                            baris_sql.append(
                                f'INSERT INTO `{nama_tabel}` ({daftar_kolom}) VALUES ({nilai});'
                            )
                    baris_sql.append('')
            baris_sql.append('SET FOREIGN_KEY_CHECKS=1;')
            return '\n'.join(baris_sql)
        finally:
            conn.close()
