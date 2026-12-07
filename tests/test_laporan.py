"""Unit dan integration tests untuk laporan penjualan periode dan export PDF."""
import time
import pytest
import app as app_module
from pdf_service import PdfGenerator
from repositories import LaporanRepository
from services import AuthService
from tests.test_auth import FakeUserRepo


class _FakeCursor:
    def __init__(self, responses):
        self.responses = list(responses)
        self.queries = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql, params=None):
        self.queries.append((sql, params))

    def fetchone(self):
        return self.responses.pop(0)

    def fetchall(self):
        return self.responses.pop(0)


class _FakeConn:
    def __init__(self, cursor):
        self._cursor = cursor
        self.closed = False

    def cursor(self):
        return self._cursor

    def close(self):
        self.closed = True


class _FakeDb:
    def __init__(self, cursor):
        self.conn = _FakeConn(cursor)

    def connect(self):
        return self.conn


def test_laporan_repository_filter_harian_bulanan_tahunan_dan_error():
    # Harian
    cur_h = _FakeCursor([
        {'total_transaksi': 2, 'omzet': 50000, 'total_diskon': 5000, 'total_ppn': 4500},
        {'hpp': 32000},
        [{'metode_bayar': 'Tunai', 'jumlah_transaksi': 2, 'total_nominal': 50000}],
        [
            {
                'id': 1,
                'no_faktur': 'INV-001',
                'tanggal': '2026-12-07 09:00:00',
                'nama_pelanggan': 'Umum',
                'nama_kasir': 'Kasir',
                'metode_bayar': 'Tunai',
                'subtotal': 50000,
                'diskon_nominal': 0,
                'ppn_nominal': 0,
                'grand_total': 50000,
                'hpp': 32000,
            }
        ],
    ])
    repo_h = LaporanRepository(_FakeDb(cur_h))
    res_h = repo_h.laporan_penjualan('harian', tanggal_ref='2026-12-07')
    assert res_h['ringkasan'] == {
        'total_transaksi': 2,
        'omzet': 50000,
        'total_diskon': 5000,
        'total_ppn': 4500,
        'hpp': 32000,
        'laba_kotor': 18000,
    }
    assert res_h['transaksi'][0]['laba_kotor'] == 18000
    assert 'DATE(p.tanggal) = %s' in cur_h.queries[0][0]
    assert cur_h.queries[0][1] == ('2026-12-07',)

    # Bulanan
    cur_b = _FakeCursor([
        {'total_transaksi': 0, 'omzet': 0, 'total_diskon': 0, 'total_ppn': 0},
        {'hpp': 0},
        [],
        [],
    ])
    repo_b = LaporanRepository(_FakeDb(cur_b))
    res_b = repo_b.laporan_penjualan('bulanan', bulan_ref='2026-12')
    assert res_b['label_periode'] == 'Bulanan (2026-12)'
    assert 'YEAR(p.tanggal) = %s AND MONTH(p.tanggal) = %s' in cur_b.queries[0][0]
    assert cur_b.queries[0][1] == (2026, 12)

    # Tahunan
    cur_t = _FakeCursor([
        {'total_transaksi': 1, 'omzet': 100000, 'total_diskon': 0, 'total_ppn': 10000},
        {'hpp': 70000},
        [{'metode_bayar': 'QRIS', 'jumlah_transaksi': 1, 'total_nominal': 100000}],
        [],
    ])
    repo_t = LaporanRepository(_FakeDb(cur_t))
    res_t = repo_t.laporan_penjualan('tahunan', tahun_ref='2026')
    assert res_t['label_periode'] == 'Tahunan (2026)'
    assert 'YEAR(p.tanggal) = %s' in cur_t.queries[0][0]
    assert cur_t.queries[0][1] == (2026,)

    # Kasus gagal
    with pytest.raises(ValueError):
        repo_h.laporan_penjualan('mingguan')
    with pytest.raises(ValueError):
        repo_h.laporan_penjualan('harian', tanggal_ref='2026-99-99')
    with pytest.raises(ValueError):
        repo_h.laporan_penjualan('bulanan', bulan_ref='2026-13')
    with pytest.raises(ValueError):
        repo_h.laporan_penjualan('tahunan', tahun_ref='abc')


def test_laporan_penjualan_pdf_dan_performa():
    gen = PdfGenerator()
    laporan_isi = {
        'periode': 'harian',
        'label_periode': 'Harian (2026-12-07)',
        'ringkasan': {
            'total_transaksi': 1,
            'omzet': 50000,
            'total_diskon': 2000,
            'total_ppn': 5000,
            'hpp': 30000,
            'laba_kotor': 20000,
        },
        'breakdown_metode': [{'metode_bayar': 'Tunai', 'jumlah_transaksi': 1, 'total_nominal': 50000}],
        'transaksi': [
            {
                'no_faktur': 'INV-20261207-0001',
                'tanggal': '2026-12-07 10:00:00',
                'nama_pelanggan': 'Budi <VIP>',
                'metode_bayar': 'Tunai',
                'grand_total': 50000,
                'hpp': 30000,
                'laba_kotor': 20000,
            }
        ],
    }
    t0 = time.perf_counter()
    pdf_bytes = gen.laporan_penjualan_pdf(laporan_isi, toko={'nama_toko': 'Toko & Mart'})
    durasi = time.perf_counter() - t0
    assert pdf_bytes.startswith(b'%PDF-')
    assert len(pdf_bytes) > 1000
    assert durasi < 3.0

    # Empty state PDF juga tetap valid tanpa error
    laporan_kosong = {
        'periode': 'harian',
        'label_periode': 'Harian (2026-12-08)',
        'ringkasan': {'total_transaksi': 0, 'omzet': 0, 'hpp': 0, 'laba_kotor': 0},
        'breakdown_metode': [],
        'transaksi': [],
    }
    assert gen.laporan_penjualan_pdf(laporan_kosong).startswith(b'%PDF-')


def test_routes_laporan_rbac_empty_state_dan_export_pdf(monkeypatch):
    class _FakeLaporanRepo:
        def __init__(self, ada_data=True):
            self.ada_data = ada_data

        def profil_toko(self):
            return {
                'nama_toko': 'Toko Tes',
                'alamat': 'Jl. Tes',
                'telepon': '081234',
                'footer_struk': 'Terima kasih',
            }

        def laporan_penjualan(self, periode='harian', tanggal_ref=None, bulan_ref=None, tahun_ref=None):
            if periode not in ('harian', 'bulanan', 'tahunan'):
                raise ValueError('Periode laporan tidak valid')
            if not self.ada_data:
                return {
                    'periode': periode,
                    'tanggal_ref': tanggal_ref or '2026-12-07',
                    'bulan_ref': bulan_ref or '2026-12',
                    'tahun_ref': str(tahun_ref or '2026'),
                    'label_periode': f'{periode.title()} (kosong)',
                    'ringkasan': {'total_transaksi': 0, 'omzet': 0, 'hpp': 0, 'laba_kotor': 0},
                    'breakdown_metode': [],
                    'transaksi': [],
                }
            return {
                'periode': periode,
                'tanggal_ref': tanggal_ref or '2026-12-07',
                'bulan_ref': bulan_ref or '2026-12',
                'tahun_ref': str(tahun_ref or '2026'),
                'label_periode': 'Harian (2026-12-07)',
                'ringkasan': {
                    'total_transaksi': 1,
                    'omzet': 50000,
                    'total_diskon': 2000,
                    'total_ppn': 5000,
                    'hpp': 30000,
                    'laba_kotor': 20000,
                },
                'breakdown_metode': [{'metode_bayar': 'Tunai', 'jumlah_transaksi': 1, 'total_nominal': 50000}],
                'transaksi': [
                    {
                        'id': 1,
                        'no_faktur': 'INV-001',
                        'tanggal': '2026-12-07 10:00:00',
                        'nama_pelanggan': 'Umum',
                        'nama_kasir': 'Admin',
                        'metode_bayar': 'Tunai',
                        'grand_total': 50000,
                        'hpp': 30000,
                        'laba_kotor': 20000,
                    }
                ],
            }

    fake_users = FakeUserRepo()
    monkeypatch.setattr(app_module, 'user_repo', fake_users)
    monkeypatch.setattr(app_module, 'auth_service', AuthService(fake_users))

    client = app_module.app.test_client()

    # Kasir ditolak 403
    with client.session_transaction() as sess:
        sess['user_id'] = 2
        sess['username'] = 'kasir'
        sess['nama_lengkap'] = 'Kasir Toko'
        sess['role'] = 'kasir'

    assert client.get('/laporan').status_code == 403
    assert client.get('/laporan/pdf').status_code == 403

    # Admin dengan data
    monkeypatch.setattr(app_module, 'laporan_repo', _FakeLaporanRepo(ada_data=True))
    with client.session_transaction() as sess:
        sess['user_id'] = 1
        sess['username'] = 'admin'
        sess['nama_lengkap'] = 'Administrator'
        sess['role'] = 'admin'

    resp = client.get('/laporan?periode=harian&tanggal_ref=2026-12-07')
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert 'Rp 50,000' in html
    assert 'Rp 30,000' in html
    assert 'Rp 20,000' in html
    assert 'Rp 2,000' in html
    assert 'Rp 5,000' in html
    assert '/laporan/pdf' in html

    pdf_resp = client.get('/laporan/pdf?periode=harian&tanggal_ref=2026-12-07')
    assert pdf_resp.status_code == 200
    assert pdf_resp.mimetype == 'application/pdf'
    assert pdf_resp.data.startswith(b'%PDF-')

    # Admin dengan 0 transaksi -> Empty State & Export PDF 400
    monkeypatch.setattr(app_module, 'laporan_repo', _FakeLaporanRepo(ada_data=False))
    empty_resp = client.get('/laporan?periode=bulanan&bulan_ref=2026-12')
    assert empty_resp.status_code == 200
    empty_html = empty_resp.get_data(as_text=True)
    assert 'Tidak ada transaksi penjualan pada periode yang dipilih.' in empty_html
    assert 'Tidak ada data untuk diekspor' in empty_html
    assert client.get('/laporan/pdf?periode=bulanan&bulan_ref=2026-12').status_code == 400
