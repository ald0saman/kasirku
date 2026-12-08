"""Service layer untuk logika autentikasi dan transaksi pembelian/penjualan."""
from datetime import datetime
import os
import re
from werkzeug.security import check_password_hash, generate_password_hash
from database import Database
from models import ItemHold, ItemKeranjang, ShiftKasir, TransaksiHold, User
from repositories import PengaturanRepository, UserRepository

METODE_BAYAR = ('Tunai', 'QRIS', 'Transfer', 'Debit')
DISKON_TIPE = ('nominal', 'persen')


class AuthService:
    """Menangani autentikasi pengguna dan manajemen akun dengan hashing aman."""

    def __init__(self, user_repo: UserRepository):
        self.user_repo = user_repo

    def autentikasi(self, username: str, password: str) -> dict:
        """Validasi kredensial login dan kembalikan profil user tanpa password_hash."""
        username_bersih = username.strip() if isinstance(username, str) else ''
        if not username_bersih or not isinstance(password, str) or not password:
            raise ValueError('Username dan password wajib diisi')

        user = self.user_repo.cari_by_username(username_bersih)
        if user is None or not check_password_hash(user['password_hash'], password):
            raise ValueError('Username atau password salah. Periksa kembali akun Anda.')
        if not bool(user['is_active']):
            raise ValueError('Akun pengguna sedang nonaktif. Hubungi Admin.')

        return {
            'id': user['id'],
            'username': user['username'],
            'nama_lengkap': user['nama_lengkap'],
            'role': user['role'],
            'is_active': bool(user['is_active']),
        }

    def buat_user(self, user: User, password: str) -> int:
        """Validasi password baru, hash dengan pbkdf2:sha256, dan simpan user."""
        if not isinstance(password, str) or len(password) < 6:
            raise ValueError('Password minimal 6 karakter')
        password_hash = generate_password_hash(password, method='pbkdf2:sha256')
        return self.user_repo.simpan(user, password_hash)

    def ubah_user(self, id_user: int, user: User, password_baru: str | None = None) -> None:
        """Perbarui data user dan opsional password baru jika diisi."""
        password_hash = None
        if password_baru:
            if not isinstance(password_baru, str) or len(password_baru) < 6:
                raise ValueError('Password baru minimal 6 karakter')
            password_hash = generate_password_hash(password_baru, method='pbkdf2:sha256')
        self.user_repo.ubah(id_user, user, password_hash)


class TransaksiService:
    """Menangani transaksi atomik multi-item: validasi, penguncian stok, dan header-detail."""

    _KONFIG = {
        'penjualan': {
            'prefix': 'INV',
            'tabel_orang': 'masterpelanggan',
            'label_orang': 'Pelanggan',
            'tabel_header': 'penjualan',
            'tabel_detail': 'penjualan_detail',
            'kolom_header_fk': 'penjualan_id',
            'kolom_orang': 'pelanggan_id',
            'kolom_harga': 'harga_jual',
        },
        'pembelian': {
            'prefix': 'PO',
            'tabel_orang': 'mastersupplier',
            'label_orang': 'Supplier',
            'tabel_header': 'pembelian',
            'tabel_detail': 'pembelian_detail',
            'kolom_header_fk': 'pembelian_id',
            'kolom_orang': 'supplier_id',
            'kolom_harga': 'harga_beli',
        },
    }

    def __init__(self, db: Database):
        self.db = db

    def penjualan(
        self,
        pelanggan_id: int,
        items: list,
        bayar: int,
        user_id: int,
        diskon_tipe: str = 'nominal',
        diskon_nilai: int = 0,
        ppn_persen: float = 0.0,
        metode_bayar: str = 'Tunai',
        shift_id: int | None = None,
        catatan: str = '',
    ) -> dict:
        """Catat transaksi penjualan multi-item dan kurangi stok barang secara atomik."""
        return self._proses(
            jenis='penjualan',
            orang_id=pelanggan_id,
            items=items,
            bayar=bayar,
            user_id=user_id,
            diskon_tipe=diskon_tipe,
            diskon_nilai=diskon_nilai,
            ppn_persen=ppn_persen,
            metode_bayar=metode_bayar,
            shift_id=shift_id,
            catatan=catatan,
        )

    def pembelian(
        self,
        supplier_id: int,
        items: list,
        bayar: int,
        user_id: int,
        diskon_nominal: int = 0,
        ppn_nominal: int = 0,
        metode_bayar: str = 'Tunai',
        catatan: str = '',
    ) -> dict:
        """Catat transaksi pembelian multi-item dan tambah stok barang secara atomik."""
        return self._proses(
            jenis='pembelian',
            orang_id=supplier_id,
            items=items,
            bayar=bayar,
            user_id=user_id,
            diskon_tipe='nominal',
            diskon_nilai=diskon_nominal,
            ppn_persen=0.0,
            ppn_nominal_tetap=ppn_nominal,
            metode_bayar=metode_bayar,
            shift_id=None,
            catatan=catatan,
        )

    @staticmethod
    def _agregasi_items(items: list) -> dict[int, int]:
        """Validasi daftar item dan gabungkan jumlah berdasarkan barang_id."""
        if not isinstance(items, list) or not items:
            raise ValueError('Keranjang tidak boleh kosong')
        qty_map: dict[int, int] = {}
        for item in items:
            if isinstance(item, ItemKeranjang):
                barang_id = item.barang_id
                jumlah = item.jumlah
            elif isinstance(item, dict):
                barang_id = item.get('barang_id')
                jumlah = item.get('jumlah')
            else:
                raise ValueError('Format item keranjang tidak valid')
            if type(barang_id) is not int or barang_id <= 0:
                raise ValueError('ID barang tidak valid')
            if type(jumlah) is not int or jumlah <= 0:
                raise ValueError('Jumlah barang harus bilangan bulat lebih dari 0')
            qty_map[barang_id] = qty_map.get(barang_id, 0) + jumlah
        return qty_map

    @staticmethod
    def _hitung_ringkasan(
        subtotal: int,
        diskon_tipe: str,
        diskon_nilai: int,
        ppn_persen: float,
        ppn_nominal_tetap: int | None,
        bayar: int,
    ) -> tuple[int, int, int]:
        """Hitung diskon, PPN, grand total, dan kembalian di server."""
        if diskon_tipe not in DISKON_TIPE:
            raise ValueError('Tipe diskon harus nominal atau persen')
        if type(diskon_nilai) is not int or diskon_nilai < 0:
            raise ValueError('Nilai diskon harus bilangan bulat tidak negatif')
        if diskon_tipe == 'persen':
            if diskon_nilai > 100:
                raise ValueError('Diskon persen maksimal 100%')
            diskon_nominal = (subtotal * diskon_nilai) // 100
        else:
            if diskon_nilai > subtotal:
                raise ValueError('Diskon nominal tidak boleh melebihi subtotal')
            diskon_nominal = diskon_nilai

        dpp = subtotal - diskon_nominal
        if ppn_nominal_tetap is not None:
            if type(ppn_nominal_tetap) is not int or ppn_nominal_tetap < 0:
                raise ValueError('PPN nominal tidak boleh negatif')
            ppn_nominal = ppn_nominal_tetap
        else:
            if type(ppn_persen) not in (int, float) or ppn_persen < 0 or ppn_persen > 100:
                raise ValueError('Tarif PPN harus antara 0 dan 100')
            ppn_nominal = round(dpp * ppn_persen / 100)

        grand_total = dpp + ppn_nominal
        if type(bayar) is not int or bayar < 0:
            raise ValueError('Nominal bayar harus bilangan bulat tidak negatif')
        if bayar < grand_total:
            kurang = grand_total - bayar
            raise ValueError(f'Pembayaran kurang Rp {kurang:,} dari total.')
        return diskon_nominal, ppn_nominal, grand_total

    @staticmethod
    def _generate_no_faktur(cur, prefix: str, tabel_header: str) -> str:
        """Generate nomor faktur unik berurutan per hari: PREFIX-YYYYMMDD-XXXX."""
        tanggal_str = datetime.now().strftime('%Y%m%d')
        awalan = f'{prefix}-{tanggal_str}-'
        cur.execute(
            f'SELECT no_faktur FROM {tabel_header} WHERE no_faktur LIKE %s ORDER BY id DESC LIMIT 1 FOR UPDATE',
            (f'{awalan}%',),
        )
        terakhir = cur.fetchone()
        urutan = 1
        if terakhir and terakhir.get('no_faktur'):
            try:
                urutan = int(str(terakhir['no_faktur']).rsplit('-', 1)[-1]) + 1
            except ValueError:
                urutan = 1
        return f'{awalan}{urutan:04d}'

    def _proses(
        self,
        jenis: str,
        orang_id: int,
        items: list,
        bayar: int,
        user_id: int,
        diskon_tipe: str,
        diskon_nilai: int,
        ppn_persen: float,
        metode_bayar: str,
        shift_id: int | None,
        catatan: str,
        ppn_nominal_tetap: int | None = None,
    ) -> dict:
        if jenis not in self._KONFIG:
            raise ValueError('Jenis transaksi tidak valid')
        if metode_bayar not in METODE_BAYAR:
            raise ValueError('Metode bayar tidak valid')
        if type(user_id) is not int or user_id <= 0:
            raise ValueError('ID pengguna tidak valid')
        if type(catatan) is not str or len(catatan) > 255:
            raise ValueError('Catatan harus berupa teks maksimal 255 karakter')

        qty_map = self._agregasi_items(items)
        cfg = self._KONFIG[jenis]
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT id FROM {cfg['tabel_orang']} WHERE id=%s",
                    (orang_id,),
                )
                if cur.fetchone() is None:
                    raise ValueError(f"{cfg['label_orang']} tidak ditemukan")

                detail_siap = []
                subtotal = 0
                # Kunci baris barang urut barang_id untuk mencegah deadlock
                for barang_id in sorted(qty_map.keys()):
                    jumlah = qty_map[barang_id]
                    cur.execute(
                        'SELECT * FROM masterbarang WHERE id=%s FOR UPDATE',
                        (barang_id,),
                    )
                    barang = cur.fetchone()
                    if barang is None:
                        raise ValueError(f'Barang ID {barang_id} tidak ditemukan')

                    stok_sekarang = int(barang['stok'])
                    if jenis == 'penjualan':
                        if stok_sekarang < jumlah:
                            raise ValueError(
                                f"Stok {barang['nama']} tidak mencukupi (tersedia: {stok_sekarang})"
                            )
                        stok_baru = stok_sekarang - jumlah
                    else:
                        stok_baru = stok_sekarang + jumlah

                    harga_satuan = int(barang[cfg['kolom_harga']])
                    harga_beli = int(barang['harga_beli'])
                    subtotal_item = harga_satuan * jumlah
                    subtotal += subtotal_item
                    detail_siap.append({
                        'barang_id': barang_id,
                        'jumlah': jumlah,
                        'harga_beli': harga_beli,
                        'harga_satuan': harga_satuan,
                        'subtotal': subtotal_item,
                        'stok_baru': stok_baru,
                    })

                diskon_nominal, ppn_nominal, grand_total = self._hitung_ringkasan(
                    subtotal=subtotal,
                    diskon_tipe=diskon_tipe,
                    diskon_nilai=diskon_nilai,
                    ppn_persen=ppn_persen,
                    ppn_nominal_tetap=ppn_nominal_tetap,
                    bayar=bayar,
                )
                kembalian = bayar - grand_total
                no_faktur = self._generate_no_faktur(cur, cfg['prefix'], cfg['tabel_header'])

                if jenis == 'penjualan':
                    cur.execute(
                        """INSERT INTO penjualan
                           (no_faktur, pelanggan_id, user_id, shift_id, subtotal,
                            diskon_tipe, diskon_nilai, diskon_nominal,
                            ppn_persen, ppn_nominal, grand_total,
                            metode_bayar, bayar, kembalian, catatan)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                        (
                            no_faktur, orang_id, user_id, shift_id, subtotal,
                            diskon_tipe, diskon_nilai, diskon_nominal,
                            ppn_persen, ppn_nominal, grand_total,
                            metode_bayar, bayar, kembalian, catatan,
                        ),
                    )
                else:
                    cur.execute(
                        """INSERT INTO pembelian
                           (no_faktur, supplier_id, user_id, subtotal,
                            diskon_nominal, ppn_nominal, grand_total,
                            metode_bayar, bayar, kembalian, catatan)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                        (
                            no_faktur, orang_id, user_id, subtotal,
                            diskon_nominal, ppn_nominal, grand_total,
                            metode_bayar, bayar, kembalian, catatan,
                        ),
                    )
                id_header = cur.lastrowid

                for d in detail_siap:
                    if jenis == 'penjualan':
                        cur.execute(
                            """INSERT INTO penjualan_detail
                               (penjualan_id, barang_id, jumlah, harga_beli, harga_satuan, subtotal)
                               VALUES (%s, %s, %s, %s, %s, %s)""",
                            (id_header, d['barang_id'], d['jumlah'], d['harga_beli'], d['harga_satuan'], d['subtotal']),
                        )
                    else:
                        cur.execute(
                            """INSERT INTO pembelian_detail
                               (pembelian_id, barang_id, jumlah, harga_satuan, subtotal)
                               VALUES (%s, %s, %s, %s, %s)""",
                            (id_header, d['barang_id'], d['jumlah'], d['harga_satuan'], d['subtotal']),
                        )
                    cur.execute(
                        'UPDATE masterbarang SET stok=%s WHERE id=%s',
                        (d['stok_baru'], d['barang_id']),
                    )

                if jenis == 'penjualan' and shift_id is not None and metode_bayar == 'Tunai':
                    cur.execute(
                        'UPDATE shift_kasir SET total_penjualan_tunai = total_penjualan_tunai + %s WHERE id=%s',
                        (grand_total, shift_id),
                    )

            conn.commit()
            return {
                'id': id_header,
                'no_faktur': no_faktur,
                'subtotal': subtotal,
                'diskon_nominal': diskon_nominal,
                'ppn_nominal': ppn_nominal,
                'grand_total': grand_total,
                'total': grand_total,
                'bayar': bayar,
                'kembalian': kembalian,
                'metode_bayar': metode_bayar,
                'items': detail_siap,
            }
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def retur_barang(
        self,
        jenis: str,
        referensi_id: int,
        barang_id: int,
        jumlah: int,
        user_id: int,
        alasan: str = '',
    ) -> dict:
        """Catat retur per item dan kembalikan/sesuaikan stok barang secara atomik."""
        if jenis not in self._KONFIG:
            raise ValueError('Jenis transaksi retur tidak valid')
        for val, label in (
            (referensi_id, 'ID transaksi'),
            (barang_id, 'ID barang'),
            (jumlah, 'Jumlah retur'),
            (user_id, 'ID pengguna'),
        ):
            if type(val) is not int or val <= 0:
                raise ValueError(f'{label} harus bilangan bulat lebih dari 0')
        if type(alasan) is not str or len(alasan) > 255:
            raise ValueError('Alasan retur harus berupa teks maksimal 255 karakter')

        cfg = self._KONFIG[jenis]
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT id FROM {cfg['tabel_header']} WHERE id=%s",
                    (referensi_id,),
                )
                if cur.fetchone() is None:
                    raise ValueError('Transaksi referensi tidak ditemukan')

                cur.execute(
                    f"""SELECT COALESCE(SUM(jumlah), 0) AS qty_transaksi,
                               COALESCE(MAX(harga_satuan), 0) AS harga_satuan
                        FROM {cfg['tabel_detail']}
                        WHERE {cfg['kolom_header_fk']}=%s AND barang_id=%s""",
                    (referensi_id, barang_id),
                )
                row_detail = cur.fetchone()
                qty_transaksi = int(row_detail['qty_transaksi']) if row_detail else 0
                if qty_transaksi <= 0:
                    raise ValueError('Barang tidak ditemukan pada transaksi ini')

                cur.execute(
                    """SELECT COALESCE(SUM(jumlah), 0) AS sudah_retur
                       FROM retur
                       WHERE jenis=%s AND referensi_id=%s AND barang_id=%s
                       FOR UPDATE""",
                    (jenis, referensi_id, barang_id),
                )
                row_retur = cur.fetchone()
                sudah_retur = int(row_retur['sudah_retur']) if row_retur else 0
                maks_retur = qty_transaksi - sudah_retur
                if jumlah > maks_retur:
                    raise ValueError(
                        f'Jumlah retur melebihi sisa item yang dapat diretur (maks: {maks_retur})'
                    )

                cur.execute(
                    'SELECT * FROM masterbarang WHERE id=%s FOR UPDATE',
                    (barang_id,),
                )
                barang = cur.fetchone()
                if barang is None:
                    raise ValueError('Barang tidak ditemukan')

                stok_sekarang = int(barang['stok'])
                if jenis == 'penjualan':
                    stok_baru = stok_sekarang + jumlah
                else:
                    if stok_sekarang < jumlah:
                        raise ValueError(
                            f"Stok {barang['nama']} tidak mencukupi untuk retur pembelian (tersedia: {stok_sekarang})"
                        )
                    stok_baru = stok_sekarang - jumlah

                harga_satuan = int(row_detail['harga_satuan'])
                nominal_retur = harga_satuan * jumlah

                cur.execute(
                    'UPDATE masterbarang SET stok=%s WHERE id=%s',
                    (stok_baru, barang_id),
                )
                cur.execute(
                    """INSERT INTO retur
                       (jenis, referensi_id, barang_id, user_id, jumlah, nominal_retur, alasan)
                       VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                    (jenis, referensi_id, barang_id, user_id, jumlah, nominal_retur, alasan.strip()),
                )
                id_retur = cur.lastrowid

            conn.commit()
            return {
                'id': id_retur,
                'nominal_retur': nominal_retur,
                'stok_baru': stok_baru,
            }
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class ShiftService:
    """Menangani alur buka dan tutup shift kasir serta pencatatan audit log atomik."""

    def __init__(self, db: Database):
        self.db = db

    def buka_shift(self, user_id: int, modal_awal: int) -> dict:
        """Buka shift kasir baru untuk user jika belum ada shift aktif."""
        ShiftKasir(user_id=user_id, modal_awal=modal_awal, status='aktif')
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT id FROM shift_kasir
                       WHERE user_id=%s AND status='aktif'
                       LIMIT 1 FOR UPDATE""",
                    (user_id,),
                )
                if cur.fetchone() is not None:
                    raise ValueError('Anda masih memiliki shift kasir yang aktif')

                cur.execute(
                    """INSERT INTO shift_kasir (user_id, modal_awal, status)
                       VALUES (%s, %s, 'aktif')""",
                    (user_id, modal_awal),
                )
                shift_id = cur.lastrowid

                cur.execute(
                    """INSERT INTO audit_logs (user_id, aksi, tabel, record_id, detail)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (
                        user_id,
                        'BUKA_SHIFT',
                        'shift_kasir',
                        shift_id,
                        f'Buka shift dengan modal awal Rp {modal_awal:,}',
                    ),
                )
            conn.commit()
            return {'id': shift_id, 'modal_awal': modal_awal}
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def tutup_shift(self, user_id: int, uang_fisik: int, catatan: str = '') -> dict:
        """Tutup shift aktif, hitung selisih kas, dan catat ke audit_logs."""
        if type(user_id) is not int or user_id <= 0:
            raise ValueError('ID pengguna tidak valid')
        if type(uang_fisik) is not int or uang_fisik < 0:
            raise ValueError('Uang fisik harus bilangan bulat tidak negatif')
        if type(catatan) is not str or len(catatan) > 255:
            raise ValueError('Catatan shift harus berupa teks maksimal 255 karakter')

        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT * FROM shift_kasir
                       WHERE user_id=%s AND status='aktif'
                       ORDER BY id DESC LIMIT 1 FOR UPDATE""",
                    (user_id,),
                )
                shift = cur.fetchone()
                if shift is None:
                    raise ValueError('Tidak ada shift aktif untuk ditutup')

                modal_awal = int(shift['modal_awal'])
                penjualan_tunai = int(shift['total_penjualan_tunai'])
                ekspektasi = modal_awal + penjualan_tunai
                selisih = uang_fisik - ekspektasi

                if selisih != 0 and not catatan.strip():
                    raise ValueError('Catatan wajib diisi karena terdapat selisih kas')

                cur.execute(
                    """UPDATE shift_kasir
                       SET uang_fisik=%s, selisih=%s, catatan=%s,
                           status='tutup', waktu_tutup=NOW()
                       WHERE id=%s""",
                    (uang_fisik, selisih, catatan.strip(), shift['id']),
                )
                cur.execute(
                    """INSERT INTO audit_logs (user_id, aksi, tabel, record_id, detail)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (
                        user_id,
                        'TUTUP_SHIFT',
                        'shift_kasir',
                        shift['id'],
                        f'Tutup shift (ekspektasi Rp {ekspektasi:,}, fisik Rp {uang_fisik:,}, selisih Rp {selisih:,})',
                    ),
                )
            conn.commit()
            return {
                'id': shift['id'],
                'ekspektasi': ekspektasi,
                'uang_fisik': uang_fisik,
                'selisih': selisih,
            }
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class TransaksiHoldService:
    """Service untuk menahan dan melanjutkan transaksi penjualan (Quick-Hold & Auto-Swap)."""

    def __init__(self, db: Database):
        self.db = db

    @staticmethod
    def _parse_items(items_raw: list) -> list[ItemHold]:
        if not isinstance(items_raw, list) or not items_raw:
            raise ValueError('Keranjang tidak boleh kosong untuk ditahan')
        agregat: dict[int, int] = {}
        for item in items_raw:
            if not isinstance(item, dict):
                raise ValueError('Format item keranjang tidak valid')
            try:
                barang_id = int(item.get('barang_id', 0))
                qty = int(item.get('qty', item.get('jumlah', 0)))
            except (TypeError, ValueError) as exc:
                raise ValueError('ID barang dan jumlah harus berupa angka') from exc
            if barang_id <= 0 or qty <= 0:
                raise ValueError('ID barang dan jumlah minimal 1')
            agregat[barang_id] = agregat.get(barang_id, 0) + qty
        return [ItemHold(barang_id=bid, qty=qty) for bid, qty in agregat.items()]

    @staticmethod
    def _simpan_dalam_trx(cur, hold: TransaksiHold) -> dict:
        cur.execute('SELECT id FROM masterpelanggan WHERE id=%s', (hold.pelanggan_id,))
        if cur.fetchone() is None:
            raise ValueError('Pelanggan tidak ditemukan')

        barang_ids = [item.barang_id for item in hold.items]
        placeholders = ','.join(['%s'] * len(barang_ids))
        cur.execute(
            f'SELECT id FROM masterbarang WHERE id IN ({placeholders})',
            tuple(barang_ids),
        )
        ditemukan = {int(row['id']) for row in cur.fetchall()}
        if len(ditemukan) != len(barang_ids):
            raise ValueError('Sebagian barang di keranjang tidak ditemukan')

        shift_id = hold.shift_id
        if shift_id is None:
            cur.execute(
                """SELECT id FROM shift_kasir
                   WHERE user_id=%s AND status='aktif'
                   ORDER BY id DESC LIMIT 1""",
                (hold.user_id,),
            )
            shift_row = cur.fetchone()
            shift_id = int(shift_row['id']) if shift_row else None

        label_final = hold.label.strip() or f"Antrean • {datetime.now().strftime('%H:%M')}"
        cur.execute(
            """INSERT INTO transaksi_hold
                   (user_id, shift_id, pelanggan_id, label, diskon_tipe, diskon_nilai, catatan)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (
                hold.user_id,
                shift_id,
                hold.pelanggan_id,
                label_final[:80],
                hold.diskon_tipe,
                hold.diskon_nilai,
                hold.catatan.strip(),
            ),
        )
        hold_id = int(cur.lastrowid)
        for item in hold.items:
            cur.execute(
                """INSERT INTO transaksi_hold_detail (hold_id, barang_id, qty)
                   VALUES (%s, %s, %s)""",
                (hold_id, item.barang_id, item.qty),
            )
        return {
            'id': hold_id,
            'label': label_final[:80],
            'jumlah_item': len(hold.items),
            'total_qty': sum(item.qty for item in hold.items),
        }

    def tahan(
        self,
        user_id: int,
        pelanggan_id: int,
        items_raw: list,
        label: str = '',
        diskon_tipe: str = 'nominal',
        diskon_nilai: int = 0,
        catatan: str = '',
    ) -> dict:
        """Simpan keranjang aktif ke antrean tertahan tanpa memotong stok."""
        items = self._parse_items(items_raw)
        hold = TransaksiHold(
            user_id=user_id,
            pelanggan_id=pelanggan_id,
            items=items,
            label=label,
            diskon_tipe=diskon_tipe,
            diskon_nilai=diskon_nilai,
            catatan=catatan,
        )
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                hasil = self._simpan_dalam_trx(cur, hold)
            conn.commit()
            return hasil
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def lanjutkan(
        self,
        hold_id: int,
        user_id: int,
        keranjang_aktif: dict | None = None,
    ) -> dict:
        """Muat ulang transaksi tertahan dengan harga & stok terkini; auto-swap jika keranjang aktif terisi."""
        if type(hold_id) is not int or hold_id <= 0:
            raise ValueError('ID transaksi tertahan tidak valid')
        if type(user_id) is not int or user_id <= 0:
            raise ValueError('ID pengguna tidak valid')

        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT * FROM transaksi_hold
                       WHERE id=%s FOR UPDATE""",
                    (hold_id,),
                )
                header = cur.fetchone()
                if header is None:
                    raise ValueError('Transaksi tertahan tidak ditemukan atau sudah diproses')

                cur.execute(
                    """SELECT d.barang_id, d.qty, b.kode_barang, b.nama, b.merk, b.harga_jual, b.stok
                       FROM transaksi_hold_detail d
                       INNER JOIN masterbarang b ON b.id = d.barang_id
                       WHERE d.hold_id=%s
                       ORDER BY d.id ASC""",
                    (hold_id,),
                )
                detail_rows = cur.fetchall()

                swapped = None
                if isinstance(keranjang_aktif, dict) and keranjang_aktif.get('items'):
                    items_swap = self._parse_items(keranjang_aktif['items'])
                    hold_swap = TransaksiHold(
                        user_id=user_id,
                        pelanggan_id=int(keranjang_aktif.get('pelanggan_id') or 1),
                        items=items_swap,
                        label=str(keranjang_aktif.get('label') or ''),
                        diskon_tipe=str(keranjang_aktif.get('diskon_tipe') or 'nominal'),
                        diskon_nilai=int(keranjang_aktif.get('diskon_nilai') or 0),
                        catatan=str(keranjang_aktif.get('catatan') or ''),
                    )
                    swapped = self._simpan_dalam_trx(cur, hold_swap)

                cur.execute('DELETE FROM transaksi_hold WHERE id=%s', (hold_id,))

                items_dimuat = []
                peringatan = []
                for row in detail_rows:
                    stok = int(row['stok'])
                    qty_diminta = int(row['qty'])
                    if stok <= 0:
                        peringatan.append(f"{row['nama']} stok habis (0), tidak dapat dimuat")
                        continue
                    qty_final = qty_diminta
                    if qty_diminta > stok:
                        qty_final = stok
                        peringatan.append(
                            f"Stok {row['nama']} tersisa {stok} (sebelumnya {qty_diminta})"
                        )
                    items_dimuat.append(
                        {
                            'id': int(row['barang_id']),
                            'kode_barang': row['kode_barang'],
                            'nama': row['nama'],
                            'merk': row['merk'],
                            'harga': int(row['harga_jual']),
                            'stok': stok,
                            'qty': qty_final,
                        }
                    )

            conn.commit()
            return {
                'pelanggan_id': int(header['pelanggan_id']),
                'diskon_tipe': header['diskon_tipe'],
                'diskon_nilai': int(header['diskon_nilai']),
                'catatan': header['catatan'] or '',
                'label': header['label'] or '',
                'items': items_dimuat,
                'peringatan': peringatan,
                'swapped': swapped,
            }
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class BackupService:
    """Service pemulihan data cadangan dengan validasi ketat dan auto-backup darurat."""

    MAX_BYTES = 15 * 1024 * 1024
    _HEADER_RE = re.compile(r'^--\s*Backup Database KasirKu\s*\(([^)]+)\)\s*$')
    _RE_SET_FK = re.compile(r'^SET\s+FOREIGN_KEY_CHECKS\s*=\s*[01]$', re.IGNORECASE)
    _RE_DROP = re.compile(r'^DROP\s+TABLE\s+IF\s+EXISTS\s+`([a-z_]+)`$', re.IGNORECASE)
    _RE_CREATE = re.compile(r'^CREATE\s+TABLE\s+`([a-z_]+)`\s*\(', re.IGNORECASE | re.DOTALL)
    _RE_INSERT = re.compile(
        r'^INSERT\s+INTO\s+`([a-z_]+)`\s*\([^)]+\)\s+VALUES\s*\(.+\)$',
        re.IGNORECASE | re.DOTALL,
    )
    _KATA_TERLARANG = ('INTO OUTFILE', 'INTO DUMPFILE', 'LOAD_FILE', 'LOAD DATA', 'GRANT ', 'CREATE USER', 'DROP DATABASE')

    @staticmethod
    def _hapus_literal_string(stmt: str) -> str:
        """Ganti literal string '...' menjadi '' agar kata di dalam data teks tidak salah diblokir."""
        return re.sub(r"'(?:\\.|[^'\\])*'", "''", stmt)

    def __init__(self, db: Database, pengaturan_repo: PengaturanRepository, backup_dir: str = 'backups'):
        self.db = db
        self.pengaturan_repo = pengaturan_repo
        self.backup_dir = backup_dir
        self._tabel_diizinkan = set(PengaturanRepository._TABEL_BACKUP)

    @staticmethod
    def _pecah_perintah(sql_text: str) -> list[str]:
        """Pecah perintah SQL berdasarkan titik koma di luar literal string."""
        perintah = []
        buf = []
        dalam_kutip = False
        escape = False
        for baris in sql_text.splitlines():
            if not dalam_kutip and baris.strip().startswith('--'):
                continue
            for ch in baris + '\n':
                if escape:
                    buf.append(ch)
                    escape = False
                    continue
                if ch == '\\' and dalam_kutip:
                    buf.append(ch)
                    escape = True
                    continue
                if ch == "'":
                    dalam_kutip = not dalam_kutip
                    buf.append(ch)
                    continue
                if ch == ';' and not dalam_kutip:
                    stmt = ''.join(buf).strip()
                    if stmt:
                        perintah.append(stmt)
                    buf = []
                    continue
                buf.append(ch)
        sisa = ''.join(buf).strip()
        if sisa:
            perintah.append(sisa)
        return perintah

    def validasi_dan_parsing(self, sql_text: str) -> tuple[str, list[str]]:
        """Validasi header, ukuran, dan daftar perintah file cadangan KasirKu."""
        if not isinstance(sql_text, str) or not sql_text.strip():
            raise ValueError('File cadangan kosong atau tidak dapat dibaca')
        if len(sql_text.encode('utf-8')) > self.MAX_BYTES:
            raise ValueError('Ukuran file cadangan melebihi batas maksimal 15 MB')

        baris_awal = ''
        for baris in sql_text.splitlines():
            if baris.strip():
                baris_awal = baris.strip()
                break
        cocok_header = self._HEADER_RE.match(baris_awal)
        if not cocok_header:
            raise ValueError('File bukan merupakan file cadangan resmi dari KasirKu')
        tanggal_cadangan = cocok_header.group(1).strip()

        perintah = self._pecah_perintah(sql_text)
        if not perintah:
            raise ValueError('File cadangan tidak berisi data untuk dipulihkan')

        for stmt in perintah:
            tanpa_string = self._hapus_literal_string(stmt).upper()
            for kata in self._KATA_TERLARANG:
                if kata in tanpa_string:
                    raise ValueError('File cadangan mengandung perintah yang tidak diizinkan')

            if self._RE_SET_FK.match(stmt):
                continue

            m_drop = self._RE_DROP.match(stmt)
            if m_drop:
                if m_drop.group(1) not in self._tabel_diizinkan:
                    raise ValueError(f"Tabel '{m_drop.group(1)}' tidak dikenali oleh KasirKu")
                continue

            m_create = self._RE_CREATE.match(stmt)
            if m_create:
                if m_create.group(1) not in self._tabel_diizinkan:
                    raise ValueError(f"Tabel '{m_create.group(1)}' tidak dikenali oleh KasirKu")
                continue

            m_insert = self._RE_INSERT.match(stmt)
            if m_insert:
                if m_insert.group(1) not in self._tabel_diizinkan:
                    raise ValueError(f"Tabel '{m_insert.group(1)}' tidak dikenali oleh KasirKu")
                continue

            raise ValueError('File cadangan mengandung struktur yang tidak dikenali')

        return tanggal_cadangan, perintah

    def _eksekusi_perintah(self, daftar_perintah: list[str]) -> None:
        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute('SET FOREIGN_KEY_CHECKS=0')
                for stmt in daftar_perintah:
                    cur.execute(stmt)
                cur.execute('SET FOREIGN_KEY_CHECKS=1')
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def pulihkan(self, sql_text: str, user_id: int) -> dict:
        """Buat cadangan darurat otomatis lalu pulihkan data dari file cadangan tervalidasi."""
        if type(user_id) is not int or user_id <= 0:
            raise ValueError('ID pengguna tidak valid')

        tanggal_cadangan, perintah = self.validasi_dan_parsing(sql_text)

        os.makedirs(self.backup_dir, exist_ok=True)
        cadangan_darurat = self.pengaturan_repo.ekspor_sql()
        nama_file_darurat = f"auto_sebelum_pulihkan_{datetime.now().strftime('%Y%m%d_%H%M%S')}.sql"
        path_darurat = os.path.join(self.backup_dir, nama_file_darurat)
        with open(path_darurat, 'w', encoding='utf-8') as f:
            f.write(cadangan_darurat)

        try:
            self._eksekusi_perintah(perintah)
        except Exception as exc:
            berhasil_kembalikan = False
            try:
                _, perintah_darurat = self.validasi_dan_parsing(cadangan_darurat)
                self._eksekusi_perintah(perintah_darurat)
                berhasil_kembalikan = True
            except Exception:
                berhasil_kembalikan = False
            if berhasil_kembalikan:
                raise ValueError(
                    'Pemulihan gagal karena isi file cadangan bermasalah; data sebelumnya telah dikembalikan otomatis'
                ) from exc
            raise ValueError(
                'Pemulihan gagal dan pengembalian otomatis mengalami kendala. Gunakan salinan darurat untuk memulihkan data'
            ) from exc

        conn = self.db.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO audit_logs (user_id, aksi, tabel, record_id, detail)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (
                        user_id,
                        'RESTORE_DATA',
                        'pengaturan_toko',
                        1,
                        f'Pulihkan data toko dari cadangan tertanggal {tanggal_cadangan}',
                    ),
                )
            conn.commit()
        except Exception:
            conn.rollback()
        finally:
            conn.close()

        return {
            'tanggal_cadangan': tanggal_cadangan,
            'jumlah_perintah': len(perintah),
            'file_darurat': nama_file_darurat,
        }
