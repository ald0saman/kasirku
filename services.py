"""Service layer untuk logika autentikasi dan transaksi pembelian/penjualan."""
from werkzeug.security import check_password_hash, generate_password_hash
from database import Database
from models import User
from repositories import UserRepository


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
    """Menangani transaksi atomik: validasi, update stok, dan pencatatan riwayat."""

    _KONFIG = {
        'penjualan': {
            'tabel_orang': 'masterpelanggan',
            'label_orang': 'Pelanggan',
            'tabel_transaksi': 'penjualan',
            'kolom_orang': 'pelanggan_id',
            'kolom_harga': 'harga_jual',
        },
        'pembelian': {
            'tabel_orang': 'mastersupplier',
            'label_orang': 'Supplier',
            'tabel_transaksi': 'pembelian',
            'kolom_orang': 'supplier_id',
            'kolom_harga': 'harga_beli',
        },
    }

    def __init__(self, db: Database):
        self.db = db

    def penjualan(self, pelanggan_id: int, barang_id: int, jumlah: int, bayar: int) -> dict:
        """Catat transaksi penjualan dan kurangi stok barang."""
        return self._proses('penjualan', pelanggan_id, barang_id, jumlah, bayar)

    def pembelian(self, supplier_id: int, barang_id: int, jumlah: int, bayar: int) -> dict:
        """Catat transaksi pembelian dan tambah stok barang."""
        return self._proses('pembelian', supplier_id, barang_id, jumlah, bayar)

    def _proses(self, jenis: str, orang_id: int, barang_id: int, jumlah: int, bayar: int) -> dict:
        if jumlah <= 0:
            raise ValueError('Jumlah barang harus lebih dari 0')
        if bayar < 0:
            raise ValueError('Nominal bayar tidak boleh negatif')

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

                cur.execute(
                    'SELECT * FROM masterbarang WHERE id=%s FOR UPDATE',
                    (barang_id,),
                )
                barang = cur.fetchone()
                if barang is None:
                    raise ValueError('Barang tidak ditemukan')

                stok_sekarang = int(barang['stok'])
                if jenis == 'penjualan':
                    if stok_sekarang < jumlah:
                        raise ValueError(f'Stok tidak mencukupi (tersedia: {stok_sekarang})')
                    stok_baru = stok_sekarang - jumlah
                else:
                    stok_baru = stok_sekarang + jumlah

                harga_satuan = int(barang[cfg['kolom_harga']])
                total = harga_satuan * jumlah
                if bayar < total:
                    raise ValueError(f'Pembayaran kurang dari total (Rp {total:,})')
                kembalian = bayar - total

                cur.execute(
                    'UPDATE masterbarang SET stok=%s WHERE id=%s',
                    (stok_baru, barang_id),
                )
                cur.execute(
                    f"""INSERT INTO {cfg['tabel_transaksi']}
                        ({cfg['kolom_orang']}, barang_id, jumlah, harga_satuan, total, bayar, kembalian)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                    (orang_id, barang_id, jumlah, harga_satuan, total, bayar, kembalian),
                )
                id_baru = cur.lastrowid

            conn.commit()
            return {'id': id_baru, 'total': total, 'kembalian': kembalian}
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
