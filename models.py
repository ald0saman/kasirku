"""Domain models dan validasi input untuk sistem POS KasirKu."""
import math
from dataclasses import dataclass

ROLE_PENGGUNA = ('admin', 'kasir')
STATUS_SHIFT = ('aktif', 'tutup')


def _wajib_str(nilai: object, nama_field: str, maks: int, wajib_isi: bool = True) -> None:
    """Validasi bahwa nilai bertipe str, tidak kosong bila wajib, dan tidak melebihi batas."""
    if type(nilai) is not str:
        raise ValueError(f'{nama_field} harus berupa teks')
    if wajib_isi and not nilai.strip():
        raise ValueError(f'{nama_field} wajib diisi')
    if len(nilai) > maks:
        raise ValueError(f'{nama_field} melebihi batas {maks} karakter')


def _wajib_int_non_negatif(nilai: object, nama_field: str, minimal: int = 0) -> None:
    """Validasi bahwa nilai adalah int murni (bukan bool) dan >= minimal."""
    if type(nilai) is not int or nilai < minimal:
        raise ValueError(f'{nama_field} harus bilangan bulat minimal {minimal}')


@dataclass
class Barang:
    """Entitas master barang beserta batas stok minimum."""

    kode_barang: str
    nama: str
    merk: str
    harga_beli: int
    harga_jual: int
    stok: int
    stok_min: int = 5

    def __post_init__(self) -> None:
        _wajib_str(self.kode_barang, 'Kode barang', 15)
        _wajib_str(self.nama, 'Nama barang', 100)
        _wajib_str(self.merk, 'Merk barang', 100, wajib_isi=False)
        for nilai, label in (
            (self.harga_beli, 'Harga beli'),
            (self.harga_jual, 'Harga jual'),
            (self.stok, 'Stok'),
            (self.stok_min, 'Stok minimum'),
        ):
            _wajib_int_non_negatif(nilai, label)
        if self.harga_jual < self.harga_beli:
            raise ValueError('Harga jual tidak boleh lebih rendah dari harga beli')

    def nilai_persediaan(self) -> int:
        """Hitung total nilai persediaan berdasarkan harga beli."""
        return self.harga_beli * self.stok

    def is_stok_menipis(self) -> bool:
        """Periksa apakah stok saat ini berada di batas atau di bawah stok minimum."""
        return self.stok <= self.stok_min


@dataclass
class Kontak:
    """Entitas dasar kontak untuk pelanggan dan supplier."""

    nama: str
    telepon: str = ''
    alamat: str = ''
    is_default: bool = False

    def __post_init__(self) -> None:
        _wajib_str(self.nama, 'Nama', 100)
        _wajib_str(self.telepon, 'Telepon', 25, wajib_isi=False)
        _wajib_str(self.alamat, 'Alamat', 255, wajib_isi=False)
        if type(self.is_default) is not bool:
            raise ValueError('Status kontak default harus boolean')


@dataclass
class Pelanggan(Kontak):
    """Entitas pelanggan toko."""

    pass


@dataclass
class Supplier(Kontak):
    """Entitas supplier toko."""

    pass


@dataclass
class User:
    """Entitas pengguna sistem (Admin atau Kasir)."""

    username: str
    nama_lengkap: str
    role: str = 'kasir'
    is_active: bool = True

    def __post_init__(self) -> None:
        _wajib_str(self.username, 'Username', 50)
        _wajib_str(self.nama_lengkap, 'Nama lengkap', 100)
        if type(self.role) is not str or self.role not in ROLE_PENGGUNA:
            raise ValueError('Role pengguna harus admin atau kasir')
        if type(self.is_active) is not bool:
            raise ValueError('Status aktif pengguna harus boolean')


@dataclass
class ItemKeranjang:
    """Entitas item barang dalam keranjang transaksi POS."""

    barang_id: int
    kode_barang: str
    nama: str
    harga_satuan: int
    jumlah: int
    harga_beli: int = 0

    def __post_init__(self) -> None:
        _wajib_int_non_negatif(self.barang_id, 'ID barang', minimal=1)
        _wajib_str(self.kode_barang, 'Kode barang', 15)
        _wajib_str(self.nama, 'Nama barang', 100)
        _wajib_int_non_negatif(self.harga_satuan, 'Harga satuan')
        _wajib_int_non_negatif(self.jumlah, 'Jumlah', minimal=1)
        _wajib_int_non_negatif(self.harga_beli, 'Harga beli')

    def subtotal(self) -> int:
        """Hitung subtotal harga item keranjang."""
        return self.harga_satuan * self.jumlah


@dataclass
class PengaturanToko:
    """Entitas profil toko dan tarif PPN default."""

    nama_toko: str
    alamat: str = ''
    telepon: str = ''
    ppn_default: float = 11.0
    footer_struk: str = 'Terima kasih telah berbelanja'

    def __post_init__(self) -> None:
        _wajib_str(self.nama_toko, 'Nama toko', 100)
        _wajib_str(self.alamat, 'Alamat toko', 255, wajib_isi=False)
        _wajib_str(self.telepon, 'Telepon toko', 25, wajib_isi=False)
        _wajib_str(self.footer_struk, 'Footer struk', 255, wajib_isi=False)
        if (
            type(self.ppn_default) not in (int, float)
            or not math.isfinite(self.ppn_default)
            or self.ppn_default < 0
            or self.ppn_default > 100
        ):
            raise ValueError('PPN default harus angka antara 0 dan 100')


@dataclass
class ShiftKasir:
    """Entitas shift buka/tutup laci kasir."""

    user_id: int
    modal_awal: int
    total_penjualan_tunai: int = 0
    uang_fisik: int | None = None
    catatan: str = ''
    status: str = 'aktif'

    def __post_init__(self) -> None:
        _wajib_int_non_negatif(self.user_id, 'ID pengguna', minimal=1)
        _wajib_int_non_negatif(self.modal_awal, 'Modal awal')
        _wajib_int_non_negatif(self.total_penjualan_tunai, 'Total penjualan tunai')
        if self.uang_fisik is not None:
            _wajib_int_non_negatif(self.uang_fisik, 'Uang fisik')
        _wajib_str(self.catatan, 'Catatan shift', 255, wajib_isi=False)
        if type(self.status) is not str or self.status not in STATUS_SHIFT:
            raise ValueError('Status shift harus aktif atau tutup')

    def selisih_kas(self) -> int | None:
        """Hitung selisih antara uang fisik dan ekspektasi kas sistem."""
        if self.uang_fisik is None:
            return None
        return self.uang_fisik - (self.modal_awal + self.total_penjualan_tunai)


@dataclass
class ItemHold:
    """Item barang ringkas untuk transaksi yang ditahan."""

    barang_id: int
    qty: int

    def __post_init__(self) -> None:
        _wajib_int_non_negatif(self.barang_id, 'ID barang', minimal=1)
        _wajib_int_non_negatif(self.qty, 'Jumlah barang', minimal=1)


@dataclass
class TransaksiHold:
    """Entitas transaksi penjualan yang ditahan sementara (parkir keranjang)."""

    user_id: int
    pelanggan_id: int
    items: list[ItemHold]
    label: str = ''
    diskon_tipe: str = 'nominal'
    diskon_nilai: int = 0
    catatan: str = ''
    shift_id: int | None = None

    def __post_init__(self) -> None:
        _wajib_int_non_negatif(self.user_id, 'ID pengguna', minimal=1)
        _wajib_int_non_negatif(self.pelanggan_id, 'ID pelanggan', minimal=1)
        if not isinstance(self.items, list) or not self.items:
            raise ValueError('Keranjang tidak boleh kosong untuk ditahan')
        for item in self.items:
            if not isinstance(item, ItemHold):
                raise ValueError('Format item transaksi hold tidak valid')
        _wajib_str(self.label, 'Label antrean', 80, wajib_isi=False)
        if self.diskon_tipe not in ('nominal', 'persen'):
            raise ValueError('Tipe diskon tidak valid')
        _wajib_int_non_negatif(self.diskon_nilai, 'Nilai diskon')
        if self.diskon_tipe == 'persen' and self.diskon_nilai > 100:
            raise ValueError('Diskon persen maksimal 100')
        _wajib_str(self.catatan, 'Catatan', 255, wajib_isi=False)
        if self.shift_id is not None:
            _wajib_int_non_negatif(self.shift_id, 'ID shift', minimal=1)
