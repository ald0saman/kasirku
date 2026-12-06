import unittest
from models import Barang, Pelanggan, Supplier


class TestModels(unittest.TestCase):
    def test_barang_valid(self):
        b = Barang('BRG01', 'Pulpen', 'Snowman', 2000, 3500, 10)
        self.assertEqual(b.nilai_persediaan(), 20000)

    def test_barang_kosong_gagal(self):
        with self.assertRaises(ValueError):
            Barang('', 'Pulpen', 'Snowman', 2000, 3500, 10)

    def test_barang_negatif_gagal(self):
        with self.assertRaises(ValueError):
            Barang('BRG01', 'Pulpen', 'Snowman', -1, 3500, 10)

    def test_kontak_valid(self):
        p = Pelanggan('Budi', '08123456789', 'Jl. Merdeka')
        s = Supplier('PT Sumber Jaya', '021555000', 'Kawasan Industri')
        self.assertEqual(p.nama, 'Budi')
        self.assertEqual(s.nama, 'PT Sumber Jaya')

    def test_kontak_nama_kosong_gagal(self):
        with self.assertRaises(ValueError):
            Pelanggan('   ', '08123', 'Alamat')


if __name__ == '__main__':
    unittest.main()
