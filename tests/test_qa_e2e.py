"""Pengujian regresi E2E, keamanan (CSRF & RBAC), offline-ready (0 CDN), dan performa PDF."""
import time
import app as app_module
from pdf_service import PdfGenerator
from repositories import LaporanRepository
from services import AuthService
from tests.test_auth import FakeBarangRepo, FakeUserRepo


def _setup_fake_app(monkeypatch):
    class _FakeKontakRepo:
        def semua(self, q=''):
            return [{'id': 1, 'nama': 'Umum', 'telepon': '-', 'alamat': '-'}]

    class _FakeShiftRepo:
        def shift_aktif(self, user_id):
            return None

        def riwayat(self, user_id=None, limit=50):
            return []

    class _FakeAuditRepo:
        def daftar(self, limit=100):
            return []

    class _FakePengaturanRepo:
        def ambil(self):
            return {
                'id': 1,
                'nama_toko': 'KasirKu',
                'alamat': 'Jl. Contoh No. 1',
                'telepon': '081234567890',
                'ppn_default': 11.0,
                'footer_struk': 'Terima kasih telah berbelanja',
            }

    class _FakeLaporanRepo:
        def dashboard(self):
            return {
                'total_barang': 1,
                'total_stok': 10,
                'nilai_persediaan': 50000,
                'total_pelanggan': 1,
                'total_supplier': 1,
                'total_penjualan': 1,
                'omzet_penjualan': 25000,
                'total_pembelian': 0,
                'total_belanja': 0,
                'omzet_hari_ini': 25000,
                'transaksi_hari_ini': 1,
                'jumlah_stok_menipis': 0,
                'daftar_stok_menipis': [],
                'riwayat_terbaru': [],
            }

        def laporan_penjualan(self, periode='harian', tanggal_ref=None, bulan_ref=None, tahun_ref=None):
            return {
                'periode': periode,
                'tanggal_ref': '2026-12-07',
                'bulan_ref': '2026-12',
                'tahun_ref': '2026',
                'label_periode': 'Harian (2026-12-07)',
                'ringkasan': {
                    'total_transaksi': 1,
                    'omzet': 25000,
                    'total_diskon': 0,
                    'total_ppn': 2500,
                    'hpp': 15000,
                    'laba_kotor': 10000,
                },
                'breakdown_metode': [{'metode_bayar': 'Tunai', 'jumlah_transaksi': 1, 'total_nominal': 25000}],
                'transaksi': [],
            }

        def profil_toko(self):
            return _FakePengaturanRepo().ambil()

    users = FakeUserRepo()
    monkeypatch.setattr(app_module, 'user_repo', users)
    monkeypatch.setattr(app_module, 'auth_service', AuthService(users))
    monkeypatch.setattr(app_module, 'barang_repo', FakeBarangRepo())
    monkeypatch.setattr(app_module, 'pelanggan_repo', _FakeKontakRepo())
    monkeypatch.setattr(app_module, 'supplier_repo', _FakeKontakRepo())
    monkeypatch.setattr(app_module, 'shift_repo', _FakeShiftRepo())
    monkeypatch.setattr(app_module, 'audit_repo', _FakeAuditRepo())
    monkeypatch.setattr(app_module, 'pengaturan_repo', _FakePengaturanRepo())
    monkeypatch.setattr(app_module, 'laporan_repo', _FakeLaporanRepo())


def test_semua_halaman_offline_tanpa_cdn_tanpa_gradasi_dan_script_termuat(monkeypatch):
    _setup_fake_app(monkeypatch)
    client = app_module.app.test_client()

    # Login page
    login_resp = client.get('/login')
    assert login_resp.status_code == 200
    login_html = login_resp.get_data(as_text=True)
    assert 'http://' not in login_html and 'https://' not in login_html
    assert 'bg-gradient-' not in login_html

    # Login sebagai admin
    with client.session_transaction() as sess:
        sess['user_id'] = 1
        sess['username'] = 'admin'
        sess['nama_lengkap'] = 'Administrator'
        sess['role'] = 'admin'
        sess['_csrf_token'] = 'qa-csrf'

    routes = (
        '/',
        '/masterbarang',
        '/masterpelanggan',
        '/mastersupplier',
        '/transaksi/penjualan',
        '/transaksi/pembelian',
        '/shift',
        '/laporan',
        '/users',
        '/pengaturan',
    )
    for path in routes:
        resp = client.get(path)
        assert resp.status_code == 200, f'{path} mengembalikan {resp.status_code}'
        html = resp.get_data(as_text=True)
        assert 'http://' not in html and 'https://' not in html, f'{path} memuat URL eksternal'
        assert 'bg-gradient-' not in html, f'{path} memakai gradasi'
        assert 'KasirKu' in html

    assert 'form-filter-laporan' in client.get('/laporan').get_data(as_text=True)
    assert 'tab-btn-audit' in client.get('/users').get_data(as_text=True)
    assert 'pilihTab' in client.get('/users').get_data(as_text=True)


def test_csrf_wajib_pada_semua_endpoint_post(monkeypatch):
    _setup_fake_app(monkeypatch)
    client = app_module.app.test_client()

    with client.session_transaction() as sess:
        sess['user_id'] = 1
        sess['username'] = 'admin'
        sess['nama_lengkap'] = 'Administrator'
        sess['role'] = 'admin'

    for endpoint in ('/login', '/logout', '/masterbarang', '/shift/buka', '/shift/tutup', '/pengaturan', '/users'):
        resp = client.post(endpoint, data={})
        assert resp.status_code == 400, f'POST {endpoint} tanpa CSRF harus ditolak 400'


def test_rbac_kasir_ditolak_di_semua_endpoint_admin(monkeypatch):
    _setup_fake_app(monkeypatch)
    client = app_module.app.test_client()

    with client.session_transaction() as sess:
        sess['user_id'] = 2
        sess['username'] = 'kasir'
        sess['nama_lengkap'] = 'Kasir Toko'
        sess['role'] = 'kasir'
        sess['_csrf_token'] = 'qa-csrf-kasir'

    for path in ('/laporan', '/laporan/pdf', '/users', '/pengaturan', '/pengaturan/backup'):
        assert client.get(path).status_code == 403

    assert client.post('/masterbarang', data={'_csrf_token': 'qa-csrf-kasir'}).status_code == 403


def test_performa_seluruh_pdf_di_bawah_target():
    gen = PdfGenerator()
    toko = {'nama_toko': 'KasirKu', 'alamat': 'Jl. Contoh', 'telepon': '081234', 'footer_struk': 'Terima kasih'}
    header = {
        'no_faktur': 'INV-001',
        'tanggal': '2026-12-07 10:00:00',
        'nama_kasir': 'KasirKu',
        'nama_orang': 'Pelanggan Umum',
        'metode_bayar': 'Tunai',
        'subtotal': 10000,
        'diskon_nominal': 0,
        'ppn_nominal': 1100,
        'grand_total': 11100,
        'bayar': 15000,
        'kembalian': 3900,
    }
    items = [{'kode_barang': 'B01', 'nama_barang': 'Pulpen', 'jumlah': 2, 'harga_satuan': 5000, 'subtotal': 10000}]
    laporan = {
        'periode': 'harian',
        'label_periode': 'Harian (2026-12-07)',
        'ringkasan': {'total_transaksi': 1, 'omzet': 11100, 'total_diskon': 0, 'total_ppn': 1100, 'hpp': 6000, 'laba_kotor': 5100},
        'breakdown_metode': [{'metode_bayar': 'Tunai', 'jumlah_transaksi': 1, 'total_nominal': 11100}],
        'transaksi': [{'no_faktur': 'INV-001', 'tanggal': '2026-12-07', 'nama_pelanggan': 'Umum', 'metode_bayar': 'Tunai', 'grand_total': 11100, 'hpp': 6000, 'laba_kotor': 5100}],
    }

    t0 = time.perf_counter()
    p1 = gen.kwitansi_thermal_80mm('penjualan', header, items, toko=toko)
    p2 = gen.kwitansi_a4('penjualan', header, items, toko=toko)
    p3 = gen.laporan_penjualan_pdf(laporan, toko=toko)
    durasi = time.perf_counter() - t0

    assert p1.startswith(b'%PDF-')
    assert p2.startswith(b'%PDF-')
    assert p3.startswith(b'%PDF-')
    assert durasi < 1.5


def test_riwayat_halaman_paginasi_dan_pencarian():
    class _FakeCursor:
        def __init__(self):
            self.queries = []

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def execute(self, sql, params=None):
            self.queries.append((sql, params))

        def fetchone(self):
            return {'total': 60}

        def fetchall(self):
            return [
                {
                    'id': 35,
                    'no_faktur': 'INV-035',
                    'tanggal': '2026-12-07 10:00:00',
                    'nama_orang': 'Umum',
                    'nama_kasir': 'Kasir',
                    'total_item': 2,
                    'subtotal': 10000,
                    'diskon_nominal': 0,
                    'ppn_nominal': 0,
                    'grand_total': 10000,
                    'metode_bayar': 'Tunai',
                    'bayar': 10000,
                    'kembalian': 0,
                }
            ]

    class _FakeConn:
        def __init__(self, cursor):
            self._c = cursor

        def cursor(self):
            return self._c

        def close(self):
            pass

    class _FakeDb:
        def __init__(self, cursor):
            self._conn = _FakeConn(cursor)

        def connect(self):
            return self._conn

    cur = _FakeCursor()
    res = LaporanRepository(_FakeDb(cur)).riwayat_halaman('penjualan', q='INV-035', page=2, per_page=25)
    assert res['total'] == 60
    assert res['total_pages'] == 3
    assert res['page'] == 2
    assert res['items'][0]['no_faktur'] == 'INV-035'
    assert cur.queries[1][1] == ('%INV-035%', '%INV-035%', 25, 25)
