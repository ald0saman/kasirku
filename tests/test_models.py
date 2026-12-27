"""Unit tests untuk domain models dan validasi input di models.py."""
import unittest
from models import (
    Barang,
    ItemKeranjang,
    Pelanggan,
    PengaturanToko,
    ShiftKasir,
    Supplier,
    User,
)


class TestModels(unittest.TestCase):
    def test_barang_valid(self):
        b = Barang('BRG01', 'Pulpen', 'Snowman', 2000, 3500, 10)
        self.assertEqual(b.nilai_persediaan(), 20000)
        self.assertEqual(b.stok_min, 5)
        self.assertFalse(b.is_stok_menipis())

    def test_barang_harga_jual_minimal_harga_beli(self):
        with self.assertRaisesRegex(ValueError, 'Harga jual tidak boleh lebih rendah'):
            Barang('BRG01', 'Pulpen', 'Snowman', 2000, 1999, 10)
        self.assertEqual(Barang('BRG01', 'Pulpen', 'Snowman', 2000, 2000, 10).harga_jual, 2000)

    def test_barang_stok_menipis(self):
        b = Barang('BRG02', 'Pensil', 'Faber', 1500, 2500, 3, stok_min=5)
        self.assertTrue(b.is_stok_menipis())

    def test_barang_kosong_gagal(self):
        with self.assertRaises(ValueError):
            Barang('', 'Pulpen', 'Snowman', 2000, 3500, 10)

    def test_barang_negatif_dan_stok_min_negatif_gagal(self):
        with self.assertRaises(ValueError):
            Barang('BRG01', 'Pulpen', 'Snowman', -1, 3500, 10)
        with self.assertRaises(ValueError):
            Barang('BRG01', 'Pulpen', 'Snowman', 2000, 3500, 10, stok_min=-1)

    def test_barang_tipe_salah_gagal(self):
        with self.assertRaises(ValueError):
            Barang(123, 'Pulpen', 'Snowman', 2000, 3500, 10)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            Barang('BRG01', 'Pulpen', 'Snowman', 2000, 3500, 10, stok_min=True)

    def test_kontak_valid(self):
        p = Pelanggan('Budi', '08123456789', 'Jl. Merdeka')
        s = Supplier('PT Sumber Jaya', '021555000', 'Kawasan Industri')
        self.assertEqual(p.nama, 'Budi')
        self.assertEqual(s.nama, 'PT Sumber Jaya')

    def test_kontak_nama_kosong_dan_tipe_salah_gagal(self):
        with self.assertRaises(ValueError):
            Pelanggan('   ', '08123', 'Alamat')
        with self.assertRaises(ValueError):
            Supplier(None, '08123', 'Alamat')  # type: ignore[arg-type]

    def test_user_valid(self):
        u = User('kasir1', 'Siti Aminah', role='kasir', is_active=True)
        self.assertEqual(u.role, 'kasir')

    def test_user_tidak_valid_gagal(self):
        with self.assertRaises(ValueError):
            User('', 'Siti', role='kasir')
        with self.assertRaises(ValueError):
            User('kasir1', 'Siti', role='superadmin')
        with self.assertRaises(ValueError):
            User('kasir1', 'Siti', is_active='ya')  # type: ignore[arg-type]

    def test_item_keranjang_valid(self):
        item = ItemKeranjang(1, 'BRG01', 'Pulpen', 3500, 3, harga_beli=2000)
        self.assertEqual(item.subtotal(), 10500)

    def test_item_keranjang_tidak_valid_gagal(self):
        with self.assertRaises(ValueError):
            ItemKeranjang(0, 'BRG01', 'Pulpen', 3500, 1)
        with self.assertRaises(ValueError):
            ItemKeranjang(1, 'BRG01', 'Pulpen', 3500, 0)
        with self.assertRaises(ValueError):
            ItemKeranjang(1, 'BRG01', 'Pulpen', -100, 1)
        with self.assertRaises(ValueError):
            ItemKeranjang(1, 'BRG01', '', 3500, 1)

    def test_pengaturan_toko_valid(self):
        toko = PengaturanToko('Toko Maju', 'Jl. Raya 1', '08123', 11.0, 'Terima kasih')
        self.assertEqual(toko.ppn_default, 11.0)

    def test_pengaturan_toko_tidak_valid_gagal(self):
        with self.assertRaises(ValueError):
            PengaturanToko('   ')
        with self.assertRaises(ValueError):
            PengaturanToko('Toko Maju', ppn_default=-1)
        with self.assertRaises(ValueError):
            PengaturanToko('Toko Maju', ppn_default=101)
        with self.assertRaises(ValueError):
            PengaturanToko('Toko Maju', ppn_default=float('nan'))
        with self.assertRaises(ValueError):
            PengaturanToko('Toko Maju', ppn_default=True)

    def test_shift_kasir_valid(self):
        shift_buka = ShiftKasir(user_id=2, modal_awal=200000)
        self.assertIsNone(shift_buka.selisih_kas())

        shift_tutup = ShiftKasir(
            user_id=2,
            modal_awal=200000,
            total_penjualan_tunai=150000,
            uang_fisik=345000,
            catatan='Selisih uang receh',
            status='tutup',
        )
        self.assertEqual(shift_tutup.selisih_kas(), -5000)

    def test_shift_kasir_tidak_valid_gagal(self):
        with self.assertRaises(ValueError):
            ShiftKasir(user_id=0, modal_awal=100000)
        with self.assertRaises(ValueError):
            ShiftKasir(user_id=2, modal_awal=-1)
        with self.assertRaises(ValueError):
            ShiftKasir(user_id=2, modal_awal=100000, uang_fisik=-500)
        with self.assertRaises(ValueError):
            ShiftKasir(user_id=2, modal_awal=100000, status='selesai')


if __name__ == '__main__':
    unittest.main()
