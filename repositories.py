"""Semua akses baca/tulis master data disimpan dalam repository, bukan route Flask."""
from datetime import date, datetime
from decimal import Decimal
from database import Database
from models import Barang, Pelanggan, PengaturanToko, Supplier, User


def _hitung_paginasi(total: int, page: int, per_page: int) -> tuple[int, int, int, int]:
    per_page = max(1, min(100, int(per_page)))
    total_pages = max(1, (int(total) + per_page - 1) // per_page)
    page_aman = min(max(1, int(page)), total_pages)
    offset = (page_aman - 1) * per_page
    return page_aman, per_page, total_pages, offset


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

    def semua_halaman(self, query: str = '', page: int = 1, per_page: int = 25) -> dict:
        """Ambil daftar barang terpaginasi dengan pencarian kode/nama/merk."""
        q = query.strip()
        where_sql = ''
        params: tuple = ()
        if q:
            pola = f'%{q}%'
            where_sql = 'WHERE kode_barang LIKE %s OR nama LIKE %s OR merk LIKE %s'
            params = (pola, pola, pola)

        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(f'SELECT COUNT(*) AS total FROM masterbarang {where_sql}', params)
                total = int(cur.fetchone()['total'])
                page_aman, per_page_aman, total_pages, offset = _hitung_paginasi(total, page, per_page)
                cur.execute(
                    f"""SELECT * FROM masterbarang {where_sql}
                        ORDER BY id DESC LIMIT %s OFFSET %s""",
                    params + (per_page_aman, offset),
                )
                items = cur.fetchall()
            return {
                'items': items,
                'total': total,
                'page': page_aman,
                'per_page': per_page_aman,
                'total_pages': total_pages,
                'q': q,
            }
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

    def semua_halaman(self, query: str = '', page: int = 1, per_page: int = 25) -> dict:
        """Ambil daftar kontak (pelanggan/supplier) terpaginasi dengan pencarian."""
        q = query.strip()
        where_sql = ''
        params: tuple = ()
        if q:
            pola = f'%{q}%'
            where_sql = 'WHERE nama LIKE %s OR telepon LIKE %s'
            params = (pola, pola)

        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(f'SELECT COUNT(*) AS total FROM {self.NAMA_TABEL} {where_sql}', params)
                total = int(cur.fetchone()['total'])
                page_aman, per_page_aman, total_pages, offset = _hitung_paginasi(total, page, per_page)
                cur.execute(
                    f'SELECT * FROM {self.NAMA_TABEL} {where_sql} ORDER BY id DESC LIMIT %s OFFSET %s',
                    params + (per_page_aman, offset),
                )
                items = cur.fetchall()
            return {
                'items': items,
                'total': total,
                'page': page_aman,
                'per_page': per_page_aman,
                'total_pages': total_pages,
                'q': q,
            }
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
        is_def = 1 if getattr(kontak, 'is_default', False) else 0
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                if is_def:
                    cur.execute(f'UPDATE {self.NAMA_TABEL} SET is_default=0')
                cur.execute(
                    f'INSERT INTO {self.NAMA_TABEL} (nama, telepon, alamat, is_default) VALUES (%s, %s, %s, %s)',
                    (kontak.nama, kontak.telepon, kontak.alamat, is_def),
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
        is_def = 1 if getattr(kontak, 'is_default', False) else 0
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                if is_def:
                    cur.execute(f'UPDATE {self.NAMA_TABEL} SET is_default=0')
                cur.execute(
                    f'UPDATE {self.NAMA_TABEL} SET nama=%s, telepon=%s, alamat=%s, is_default=%s WHERE id=%s',
                    (kontak.nama, kontak.telepon, kontak.alamat, is_def, id_kontak),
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
                    """(SELECT 'penjualan' AS jenis, p.id, p.no_faktur, p.tanggal,
                               pl.nama AS nama_orang,
                               COALESCE((SELECT SUM(pd.jumlah) FROM penjualan_detail pd WHERE pd.penjualan_id = p.id), 0) AS jumlah,
                               p.grand_total AS total
                        FROM penjualan p
                        JOIN masterpelanggan pl ON pl.id = p.pelanggan_id
                        ORDER BY p.tanggal DESC, p.id DESC
                        LIMIT 10)
                       UNION ALL
                       (SELECT 'pembelian' AS jenis, pb.id, pb.no_faktur, pb.tanggal,
                               s.nama AS nama_orang,
                               COALESCE((SELECT SUM(pbd.jumlah) FROM pembelian_detail pbd WHERE pbd.pembelian_id = pb.id), 0) AS jumlah,
                               pb.grand_total AS total
                        FROM pembelian pb
                        JOIN mastersupplier s ON s.id = pb.supplier_id
                        ORDER BY pb.tanggal DESC, pb.id DESC
                        LIMIT 10)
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

    def riwayat_halaman(
        self,
        jenis: str,
        q: str = '',
        page: int = 1,
        per_page: int = 25,
    ) -> dict:
        """Ambil riwayat transaksi terpaginasi dengan pencarian faktur/kontak yang optimal."""
        if jenis == 'penjualan':
            tbl, tbl_det, fk_det = 'penjualan', 'penjualan_detail', 'penjualan_id'
            tbl_kontak, fk_kontak = 'masterpelanggan', 'pelanggan_id'
        elif jenis == 'pembelian':
            tbl, tbl_det, fk_det = 'pembelian', 'pembelian_detail', 'pembelian_id'
            tbl_kontak, fk_kontak = 'mastersupplier', 'supplier_id'
        else:
            raise ValueError('Jenis transaksi tidak valid')

        q_bersih = q.strip()
        page = max(1, int(page))
        per_page = max(1, min(100, int(per_page)))

        where_sql = ''
        params: tuple = ()
        if q_bersih:
            pola = f'%{q_bersih}%'
            where_sql = 'WHERE p.no_faktur LIKE %s OR k.nama LIKE %s'
            params = (pola, pola)

        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"""SELECT COUNT(*) AS total
                        FROM {tbl} p
                        JOIN {tbl_kontak} k ON k.id = p.{fk_kontak}
                        {where_sql}""",
                    params,
                )
                total = int(cur.fetchone()['total'])
                total_pages = max(1, (total + per_page - 1) // per_page)
                page = min(page, total_pages)
                offset = (page - 1) * per_page

                cur.execute(
                    f"""SELECT p.id, p.no_faktur, p.tanggal, k.nama AS nama_orang,
                               u.nama_lengkap AS nama_kasir,
                               COALESCE((SELECT SUM(d.jumlah) FROM {tbl_det} d WHERE d.{fk_det} = p.id), 0) AS total_item,
                               p.subtotal, p.diskon_nominal, p.ppn_nominal,
                               p.grand_total, p.metode_bayar, p.bayar, p.kembalian
                        FROM {tbl} p
                        JOIN {tbl_kontak} k ON k.id = p.{fk_kontak}
                        JOIN users u ON u.id = p.user_id
                        {where_sql}
                        ORDER BY p.id DESC
                        LIMIT %s OFFSET %s""",
                    params + (per_page, offset),
                )
                items = cur.fetchall()

            return {
                'items': items,
                'total': total,
                'page': page,
                'per_page': per_page,
                'total_pages': total_pages,
                'q': q_bersih,
            }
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
                    'nama_toko': 'KasirKu',
                    'alamat': '-',
                    'telepon': '-',
                    'ppn_default': 11.0,
                    'footer_struk': 'Terima kasih telah berbelanja',
                }
        finally:
            conn.close()

    @staticmethod
    def _resolusi_filter_periode(
        periode: str,
        tanggal_ref: str | None = None,
        bulan_ref: str | None = None,
        tahun_ref: int | str | None = None,
    ) -> tuple[str, str, tuple, str, str, int, str]:
        """Validasi dan normalisasi filter periode laporan penjualan."""
        periode_norm = (periode or 'harian').strip().lower()
        hari_ini = date.today()
        tanggal_val = (tanggal_ref or hari_ini.isoformat()).strip()
        bulan_val = (bulan_ref or hari_ini.strftime('%Y-%m')).strip()
        tahun_raw = str(tahun_ref).strip() if tahun_ref not in (None, '') else str(hari_ini.year)

        try:
            date.fromisoformat(tanggal_val)
        except ValueError as err:
            raise ValueError('Format tanggal/periode tidak valid. Pilih ulang periode.') from err

        try:
            bagian_bulan = bulan_val.split('-')
            if len(bagian_bulan) != 2 or len(bagian_bulan[0]) != 4:
                raise ValueError
            tahun_b, bulan_b = int(bagian_bulan[0]), int(bagian_bulan[1])
            if not (1900 <= tahun_b <= 2100 and 1 <= bulan_b <= 12):
                raise ValueError
        except ValueError as err:
            raise ValueError('Format tanggal/periode tidak valid. Pilih ulang periode.') from err

        try:
            tahun_val = int(tahun_raw)
            if not (1900 <= tahun_val <= 2100):
                raise ValueError
        except ValueError as err:
            raise ValueError('Format tanggal/periode tidak valid. Pilih ulang periode.') from err

        if periode_norm == 'harian':
            return (
                periode_norm,
                'DATE(p.tanggal) = %s',
                (tanggal_val,),
                tanggal_val,
                bulan_val,
                tahun_val,
                f'Harian ({tanggal_val})',
            )
        if periode_norm == 'bulanan':
            return (
                periode_norm,
                'YEAR(p.tanggal) = %s AND MONTH(p.tanggal) = %s',
                (tahun_b, bulan_b),
                tanggal_val,
                bulan_val,
                tahun_val,
                f'Bulanan ({bulan_val})',
            )
        if periode_norm == 'tahunan':
            return (
                periode_norm,
                'YEAR(p.tanggal) = %s',
                (tahun_val,),
                tanggal_val,
                bulan_val,
                tahun_val,
                f'Tahunan ({tahun_val})',
            )
        raise ValueError('Periode laporan harus harian, bulanan, atau tahunan')

    def laporan_penjualan(
        self,
        periode: str = 'harian',
        tanggal_ref: str | None = None,
        bulan_ref: str | None = None,
        tahun_ref: int | str | None = None,
        page: int | None = None,
        per_page: int = 25,
    ) -> dict:
        """Hitung ringkasan KPI, HPP, laba kotor, breakdown metode bayar, dan daftar penjualan."""
        (
            periode_norm,
            where_sql,
            params,
            tanggal_val,
            bulan_val,
            tahun_val,
            label_periode,
        ) = self._resolusi_filter_periode(periode, tanggal_ref, bulan_ref, tahun_ref)

        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"""SELECT COUNT(*) AS total_transaksi,
                               COALESCE(SUM(p.grand_total), 0) AS omzet,
                               COALESCE(SUM(p.diskon_nominal), 0) AS total_diskon,
                               COALESCE(SUM(p.ppn_nominal), 0) AS total_ppn
                        FROM penjualan p
                        WHERE {where_sql}""",
                    params,
                )
                stat = cur.fetchone()
                total_transaksi = int(stat['total_transaksi'])
                omzet = int(stat['omzet'])
                total_diskon = int(stat['total_diskon'])
                total_ppn = int(stat['total_ppn'])

                cur.execute(
                    f"""SELECT COALESCE(SUM(pd.harga_beli * pd.jumlah), 0) AS hpp
                        FROM penjualan p
                        JOIN penjualan_detail pd ON pd.penjualan_id = p.id
                        WHERE {where_sql}""",
                    params,
                )
                hpp_row = cur.fetchone()
                hpp = int(hpp_row['hpp'])

                cur.execute(
                    f"""SELECT p.metode_bayar,
                               COUNT(*) AS jumlah_transaksi,
                               COALESCE(SUM(p.grand_total), 0) AS total_nominal
                        FROM penjualan p
                        WHERE {where_sql}
                        GROUP BY p.metode_bayar
                        ORDER BY total_nominal DESC""",
                    params,
                )
                breakdown_metode = [
                    {
                        'metode_bayar': r['metode_bayar'],
                        'jumlah_transaksi': int(r['jumlah_transaksi']),
                        'total_nominal': int(r['total_nominal']),
                    }
                    for r in cur.fetchall()
                ]

                limit_sql = ''
                trx_params = params
                paginasi_meta = None
                if page is not None:
                    page_aman, per_page_aman, total_pages, offset = _hitung_paginasi(
                        total_transaksi, page, per_page
                    )
                    limit_sql = ' LIMIT %s OFFSET %s'
                    trx_params = params + (per_page_aman, offset)
                    paginasi_meta = {
                        'total': total_transaksi,
                        'page': page_aman,
                        'per_page': per_page_aman,
                        'total_pages': total_pages,
                    }

                cur.execute(
                    f"""SELECT p.id, p.no_faktur, p.tanggal, pl.nama AS nama_pelanggan,
                               u.nama_lengkap AS nama_kasir, p.metode_bayar,
                               p.subtotal, p.diskon_nominal, p.ppn_nominal, p.grand_total,
                               COALESCE((SELECT SUM(pd.harga_beli * pd.jumlah)
                                         FROM penjualan_detail pd WHERE pd.penjualan_id = p.id), 0) AS hpp
                        FROM penjualan p
                        JOIN masterpelanggan pl ON pl.id = p.pelanggan_id
                        JOIN users u ON u.id = p.user_id
                        WHERE {where_sql}
                        ORDER BY p.tanggal DESC, p.id DESC{limit_sql}""",
                    trx_params,
                )
                transaksi_list = []
                for row in cur.fetchall():
                    item = dict(row)
                    item['grand_total'] = int(item['grand_total'])
                    item['hpp'] = int(item['hpp'])
                    item['laba_kotor'] = item['grand_total'] - item['hpp']
                    transaksi_list.append(item)

            hasil = {
                'periode': periode_norm,
                'tanggal_ref': tanggal_val,
                'bulan_ref': bulan_val,
                'tahun_ref': str(tahun_val),
                'label_periode': label_periode,
                'ringkasan': {
                    'total_transaksi': total_transaksi,
                    'omzet': omzet,
                    'total_diskon': total_diskon,
                    'total_ppn': total_ppn,
                    'hpp': hpp,
                    'laba_kotor': omzet - hpp,
                },
                'breakdown_metode': breakdown_metode,
                'transaksi': transaksi_list,
            }
            if paginasi_meta is not None:
                hasil['paginasi'] = paginasi_meta
            return hasil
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

    def transaksi_per_shift(self, shift_ids: list[int]) -> dict[int, list[dict]]:
        """Ambil daftar transaksi penjualan yang diproses untuk sekumpulan shift_id."""
        ids_bersih = [int(sid) for sid in shift_ids if int(sid) > 0]
        if not ids_bersih:
            return {}
        placeholders = ', '.join(['%s'] * len(ids_bersih))
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"""SELECT p.id, p.shift_id, p.no_faktur, p.tanggal,
                               pl.nama AS nama_pelanggan, p.metode_bayar, p.grand_total
                        FROM penjualan p
                        JOIN masterpelanggan pl ON pl.id = p.pelanggan_id
                        WHERE p.shift_id IN ({placeholders})
                        ORDER BY p.id DESC""",
                    tuple(ids_bersih),
                )
                hasil: dict[int, list[dict]] = {}
                for row in cur.fetchall():
                    sid = int(row['shift_id'])
                    hasil.setdefault(sid, []).append({
                        'id': int(row['id']),
                        'no_faktur': row['no_faktur'],
                        'tanggal': str(row['tanggal']),
                        'nama_pelanggan': row['nama_pelanggan'],
                        'metode_bayar': row['metode_bayar'],
                        'grand_total': int(row['grand_total']),
                    })
                return hasil
        finally:
            conn.close()

    def riwayat_halaman(
        self,
        user_id: int | None = None,
        page: int = 1,
        per_page: int = 20,
    ) -> dict:
        """Ambil riwayat shift kasir terpaginasi."""
        page = max(1, int(page))
        per_page = max(1, min(100, int(per_page)))
        where_sql = 'WHERE s.user_id=%s' if user_id is not None else ''
        params: tuple = (user_id,) if user_id is not None else ()

        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(f'SELECT COUNT(*) AS total FROM shift_kasir s {where_sql}', params)
                total = int(cur.fetchone()['total'])
                total_pages = max(1, (total + per_page - 1) // per_page)
                page = min(page, total_pages)
                offset = (page - 1) * per_page

                cur.execute(
                    f"""SELECT s.*, u.nama_lengkap, u.username
                        FROM shift_kasir s
                        JOIN users u ON u.id = s.user_id
                        {where_sql}
                        ORDER BY s.id DESC LIMIT %s OFFSET %s""",
                    params + (per_page, offset),
                )
                items = cur.fetchall()

            return {
                'items': items,
                'total': total,
                'page': page,
                'per_page': per_page,
                'total_pages': total_pages,
            }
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

    def daftar_halaman(self, page: int = 1, per_page: int = 25) -> dict:
        """Ambil daftar audit_logs terpaginasi."""
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute('SELECT COUNT(*) AS total FROM audit_logs')
                total = int(cur.fetchone()['total'])
                page_aman, per_page_aman, total_pages, offset = _hitung_paginasi(
                    total, page, per_page
                )
                cur.execute(
                    """SELECT a.*, u.username, u.nama_lengkap
                       FROM audit_logs a
                       LEFT JOIN users u ON u.id = a.user_id
                       ORDER BY a.id DESC LIMIT %s OFFSET %s""",
                    (per_page_aman, offset),
                )
                items = cur.fetchall()
            return {
                'items': items,
                'total': total,
                'page': page_aman,
                'per_page': per_page_aman,
                'total_pages': total_pages,
            }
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
        'transaksi_hold',
        'transaksi_hold_detail',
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
                    'nama_toko': 'KasirKu',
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
                f"-- Backup Database KasirKu ({datetime.now().strftime('%Y-%m-%d %H:%M:%S')})",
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

    def ringkasan_data_terkini(self) -> dict:
        """Ambil ringkasan jumlah transaksi dan waktu transaksi terakhir untuk pembanding pemulihan."""
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    'SELECT COUNT(*) AS total_transaksi, MAX(tanggal) AS transaksi_terakhir FROM penjualan'
                )
                row = cur.fetchone() or {}
                return {
                    'total_transaksi': int(row.get('total_transaksi') or 0),
                    'transaksi_terakhir': row.get('transaksi_terakhir'),
                }
        finally:
            conn.close()


class TransaksiHoldRepository:
    """Repository baca/hapus untuk antrean transaksi penjualan yang ditahan."""

    def __init__(self, db: Database):
        self.db = db

    def daftar(self) -> list[dict]:
        """Ambil seluruh transaksi tertahan beserta estimasi total dari harga terkini."""
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT
                           th.id,
                           th.user_id,
                           th.pelanggan_id,
                           th.label,
                           th.diskon_tipe,
                           th.diskon_nilai,
                           th.catatan,
                           th.created_at,
                           p.nama AS nama_pelanggan,
                           u.nama_lengkap AS nama_kasir,
                           COALESCE(SUM(d.qty), 0) AS total_qty,
                           COUNT(d.id) AS jumlah_item,
                           COALESCE(SUM(d.qty * b.harga_jual), 0) AS estimasi_subtotal
                       FROM transaksi_hold th
                       INNER JOIN masterpelanggan p ON p.id = th.pelanggan_id
                       INNER JOIN users u ON u.id = th.user_id
                       LEFT JOIN transaksi_hold_detail d ON d.hold_id = th.id
                       LEFT JOIN masterbarang b ON b.id = d.barang_id
                       GROUP BY th.id, th.user_id, th.pelanggan_id, th.label, th.diskon_tipe,
                                th.diskon_nilai, th.catatan, th.created_at, p.nama, u.nama_lengkap
                       ORDER BY th.created_at DESC, th.id DESC"""
                )
                return cur.fetchall()
        finally:
            conn.close()

    def hitung(self) -> int:
        """Hitung jumlah transaksi tertahan saat ini."""
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute('SELECT COUNT(*) AS total FROM transaksi_hold')
                row = cur.fetchone()
                return int(row['total']) if row else 0
        finally:
            conn.close()

    def hapus(self, hold_id: int) -> bool:
        """Hapus transaksi tertahan berdasarkan ID."""
        if type(hold_id) is not int or hold_id <= 0:
            raise ValueError('ID transaksi tertahan tidak valid')
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute('DELETE FROM transaksi_hold WHERE id=%s', (hold_id,))
                terhapus = cur.rowcount > 0
            conn.commit()
            return terhapus
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
