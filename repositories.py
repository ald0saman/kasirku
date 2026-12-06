"""Semua akses baca/tulis master data disimpan dalam repository, bukan route Flask."""
from datetime import date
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

                cur.execute(
                    f"""SELECT p.id, p.no_faktur, p.tanggal, pl.nama AS nama_pelanggan,
                               u.nama_lengkap AS nama_kasir, p.metode_bayar,
                               p.subtotal, p.diskon_nominal, p.ppn_nominal, p.grand_total,
                               COALESCE(SUM(pd.harga_beli * pd.jumlah), 0) AS hpp
                        FROM penjualan p
                        JOIN masterpelanggan pl ON pl.id = p.pelanggan_id
                        JOIN users u ON u.id = p.user_id
                        LEFT JOIN penjualan_detail pd ON pd.penjualan_id = p.id
                        WHERE {where_sql}
                        GROUP BY p.id, p.no_faktur, p.tanggal, pl.nama, u.nama_lengkap,
                                 p.metode_bayar, p.subtotal, p.diskon_nominal,
                                 p.ppn_nominal, p.grand_total
                        ORDER BY p.tanggal DESC, p.id DESC""",
                    params,
                )
                transaksi_list = []
                for row in cur.fetchall():
                    item = dict(row)
                    item['grand_total'] = int(item['grand_total'])
                    item['hpp'] = int(item['hpp'])
                    item['laba_kotor'] = item['grand_total'] - item['hpp']
                    transaksi_list.append(item)

            return {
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
