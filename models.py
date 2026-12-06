from dataclasses import dataclass


@dataclass
class Barang:
    kode_barang: str
    nama: str
    merk: str
    harga_beli: int
    harga_jual: int
    stok: int

    def __post_init__(self):
        if not self.kode_barang.strip() or not self.nama.strip():
            raise ValueError('Kode dan nama barang wajib diisi')
        if len(self.kode_barang) > 15 or len(self.nama) > 100 or len(self.merk) > 100:
            raise ValueError('Teks barang melebihi batas kolom database')
        if any(type(n) is not int or n < 0 for n in (self.harga_beli, self.harga_jual, self.stok)):
            raise ValueError('Harga dan stok harus bilangan bulat tidak negatif')

    def nilai_persediaan(self) -> int:
        return self.harga_beli * self.stok


@dataclass
class Kontak:
    nama: str
    telepon: str
    alamat: str

    def __post_init__(self):
        if not self.nama.strip():
            raise ValueError('Nama wajib diisi')
        if len(self.nama) > 100 or len(self.telepon) > 25 or len(self.alamat) > 255:
            raise ValueError('Data kontak melebihi batas panjang database')


@dataclass
class Pelanggan(Kontak):
    pass


@dataclass
class Supplier(Kontak):
    pass
