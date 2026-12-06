"""Unit dan integration tests untuk PdfGenerator dan route /transaksi/.../pdf."""
import time
import app as app_module
from pdf_service import PdfGenerator
from services import AuthService
from tests.test_auth import FakeUserRepo


def _sample_data():
    toko = {
        'nama_toko': 'Toko Maju & Jaya',
        'alamat': 'Jl. Merdeka No. 10 <Pusat>',
        'telepon': '08123456789',
        'footer_struk': 'Terima kasih & selamat datang kembali',
    }
    header = {
        'id': 1,
        'no_faktur': 'INV-20261207-0001',
        'tanggal': '2026-12-07 10:00:00',
        'nama_kasir': 'Kasir Toko',
        'nama_orang': 'Budi <VIP>',
        'telepon_orang': '0812999888',
        'alamat_orang': 'Jl. Sudirman',
        'metode_bayar': 'Tunai',
        'subtotal': 22500,
        'diskon_nominal': 2500,
        'ppn_nominal': 2200,
        'grand_total': 22200,
        'bayar': 25000,
        'kembalian': 2800,
        'catatan': 'Lunas & dikemas rapi',
    }
    items = [
        {
            'kode_barang': 'BRG01',
            'nama_barang': 'Pulpen Gel Warna Biru & Hitam Edisi Spesial Panjang',
            'jumlah': 3,
            'harga_satuan': 3500,
            'subtotal': 10500,
        },
        {
            'kode_barang': 'BRG02',
            'nama_barang': 'Buku Tulis <58 Lembar>',
            'jumlah': 2,
            'harga_satuan': 6000,
            'subtotal': 12000,
        },
    ]
    return toko, header, items


def test_pdf_thermal_80mm_dan_performa():
    toko, header, items = _sample_data()
    gen = PdfGenerator()

    t0 = time.perf_counter()
    pdf_bytes = gen.kwitansi_thermal_80mm('penjualan', header, items, toko=toko)
    durasi = time.perf_counter() - t0

    assert pdf_bytes.startswith(b'%PDF-')
    assert len(pdf_bytes) > 500
    assert durasi < 1.0


def test_pdf_a4_penjualan_dan_pembelian_serta_performa():
    toko, header, items = _sample_data()
    gen = PdfGenerator()

    t0 = time.perf_counter()
    pdf_jual = gen.kwitansi_a4('penjualan', header, items, toko=toko)
    durasi = time.perf_counter() - t0

    assert pdf_jual.startswith(b'%PDF-')
    assert len(pdf_jual) > 1000
    assert durasi < 1.0

    pdf_beli = gen.kwitansi_a4('pembelian', header, items, toko=toko)
    assert pdf_beli.startswith(b'%PDF-')


def test_pdf_jenis_tidak_valid_gagal():
    _, header, items = _sample_data()
    gen = PdfGenerator()
    try:
        gen.kwitansi_thermal_80mm('retur', header, items)
        raise AssertionError('Seharusnya gagal untuk jenis tidak valid')
    except ValueError:
        pass


def test_route_transaksi_pdf_dan_format(monkeypatch):
    toko, header, items = _sample_data()

    class FakeLapRepo:
        def detail_transaksi(self, jenis, id_transaksi):
            if id_transaksi != 1:
                return None
            return {'header': header, 'items': items, 'retur': []}

        def profil_toko(self):
            return toko

    user_repo = FakeUserRepo()
    monkeypatch.setattr(app_module, 'user_repo', user_repo)
    monkeypatch.setattr(app_module, 'auth_service', AuthService(user_repo))  # type: ignore[arg-type]
    monkeypatch.setattr(app_module, 'laporan_repo', FakeLapRepo())

    client = app_module.app.test_client()
    assert client.get('/transaksi/penjualan/1/pdf').status_code == 302

    client.get('/login')
    with client.session_transaction() as sess:
        csrf = sess['_csrf_token']
    client.post('/login', data={'_csrf_token': csrf, 'username': 'kasir', 'password': 'kasir123'})

    r_thermal = client.get('/transaksi/penjualan/1/pdf?format=thermal')
    assert r_thermal.status_code == 200
    assert r_thermal.mimetype == 'application/pdf'
    assert r_thermal.data.startswith(b'%PDF-')

    r_a4 = client.get('/transaksi/penjualan/1/pdf?format=a4')
    assert r_a4.status_code == 200
    assert r_a4.mimetype == 'application/pdf'
    assert r_a4.data.startswith(b'%PDF-')

    assert client.get('/transaksi/penjualan/1/pdf?format=docx').status_code == 400
    assert client.get('/transaksi/penjualan/999/pdf?format=a4').status_code == 404
