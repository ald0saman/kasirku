"""Integration tests untuk AppShell, Login UI, RBAC sidebar, dan aset offline."""
import app as app_module
from repositories import LaporanRepository
from services import AuthService
from tests.test_auth import FakeBarangRepo, FakeUserRepo


def _login_as(client, username: str, password: str) -> None:
    client.get('/login')
    with client.session_transaction() as sess:
        csrf = sess['_csrf_token']
    client.post(
        '/login',
        data={'_csrf_token': csrf, 'username': username, 'password': password},
    )


def test_login_page_offline_assets_dan_aksesibilitas():
    client = app_module.app.test_client()
    resp = client.get('/login')
    html = resp.get_data(as_text=True)

    assert resp.status_code == 200
    assert '/static/css/app.css' in html
    assert '/static/js/lucide.min.js' in html
    assert 'https://' not in html and 'http://' not in html
    assert 'for="username"' in html
    assert 'for="password"' in html


def test_appshell_sidebar_berbasis_role_dan_tanpa_cdn(monkeypatch):
    repo = FakeUserRepo()
    monkeypatch.setattr(app_module, 'user_repo', repo)
    monkeypatch.setattr(app_module, 'auth_service', AuthService(repo))  # type: ignore[arg-type]
    monkeypatch.setattr(app_module, 'barang_repo', FakeBarangRepo())

    # Uji tampilan Kasir: tidak boleh melihat menu Admin (/users)
    client_kasir = app_module.app.test_client()
    _login_as(client_kasir, 'kasir', 'kasir123')
    resp_kasir = client_kasir.get('/masterbarang')
    html_kasir = resp_kasir.get_data(as_text=True)
    assert resp_kasir.status_code == 200
    assert '/static/css/app.css' in html_kasir
    assert '/static/js/lucide.min.js' in html_kasir
    assert 'https://' not in html_kasir and 'http://' not in html_kasir
    assert 'aria-live="polite"' in html_kasir
    assert 'aria-controls="app-sidebar"' in html_kasir
    assert 'href="/users"' not in html_kasir

    # Uji tampilan Admin: harus melihat menu Admin (/users)
    client_admin = app_module.app.test_client()
    _login_as(client_admin, 'admin', 'admin123')
    resp_admin = client_admin.get('/masterbarang')
    html_admin = resp_admin.get_data(as_text=True)
    assert resp_admin.status_code == 200
    assert 'href="/users"' in html_admin


def test_laporan_repository_dashboard_kpi_dan_stok_menipis():
    class _FakeCursor:
        def __init__(self, responses):
            self._responses = list(responses)
            self.queries = []

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def execute(self, sql, params=None):
            self.queries.append((sql, params))

        def fetchone(self):
            return self._responses.pop(0)

        def fetchall(self):
            return self._responses.pop(0)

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

    cur = _FakeCursor([
        {'total_barang': 12, 'total_stok': 140, 'nilai_persediaan': 500000},
        {'total_pelanggan': 5},
        {'total_supplier': 3},
        {'total_penjualan': 10, 'omzet_penjualan': 250000},
        {'total_pembelian': 4, 'total_belanja': 120000},
        {'transaksi_hari_ini': 3, 'omzet_hari_ini': 75000},
        {'jumlah_stok_menipis': 1},
        [{'id': 9, 'kode_barang': 'BRG09', 'nama': 'Pulpen Biru', 'merk': 'Std', 'stok': 2, 'stok_min': 5}],
        [{'jenis': 'penjualan', 'id': 12, 'no_faktur': 'INV-012', 'tanggal': '2026-12-07 10:00:00',
          'nama_orang': 'Umum', 'jumlah': 2, 'total': 25000}],
    ])
    db = _FakeDb(cur)
    hasil = LaporanRepository(db).dashboard()

    assert db.conn.closed is True
    assert hasil['omzet_hari_ini'] == 75000
    assert hasil['transaksi_hari_ini'] == 3
    assert hasil['jumlah_stok_menipis'] == 1
    assert len(hasil['daftar_stok_menipis']) == 1
    assert hasil['riwayat_terbaru'][0]['no_faktur'] == 'INV-012'


def test_dashboard_route_kpi_link_detail_tanpa_cdn_dan_empty_state(monkeypatch):
    class _FakeShiftRepo:
        def shift_aktif(self, user_id):
            return None

    class _FakeLaporanRepo:
        def __init__(self, empty=False):
            self.empty = empty

        def dashboard(self):
            if self.empty:
                return {
                    'total_barang': 0,
                    'total_stok': 0,
                    'nilai_persediaan': 0,
                    'total_pelanggan': 0,
                    'total_supplier': 0,
                    'total_penjualan': 0,
                    'omzet_penjualan': 0,
                    'total_pembelian': 0,
                    'total_belanja': 0,
                    'omzet_hari_ini': 0,
                    'transaksi_hari_ini': 0,
                    'jumlah_stok_menipis': 0,
                    'daftar_stok_menipis': [],
                    'riwayat_terbaru': [],
                }
            return {
                'total_barang': 12,
                'total_stok': 140,
                'nilai_persediaan': 500000,
                'total_pelanggan': 5,
                'total_supplier': 3,
                'total_penjualan': 10,
                'omzet_penjualan': 250000,
                'total_pembelian': 4,
                'total_belanja': 120000,
                'omzet_hari_ini': 75000,
                'transaksi_hari_ini': 3,
                'jumlah_stok_menipis': 1,
                'daftar_stok_menipis': [
                    {'id': 9, 'kode_barang': 'BRG09', 'nama': 'Pulpen Biru', 'merk': 'Std', 'stok': 2, 'stok_min': 5}
                ],
                'riwayat_terbaru': [
                    {
                        'jenis': 'penjualan',
                        'id': 12,
                        'no_faktur': 'INV-012',
                        'tanggal': '2026-12-07 10:00:00',
                        'nama_orang': 'Pelanggan Umum',
                        'jumlah': 2,
                        'total': 25000,
                    }
                ],
            }

    repo = FakeUserRepo()
    monkeypatch.setattr(app_module, 'user_repo', repo)
    monkeypatch.setattr(app_module, 'auth_service', AuthService(repo))  # type: ignore[arg-type]
    monkeypatch.setattr(app_module, 'shift_repo', _FakeShiftRepo())
    monkeypatch.setattr(app_module, 'laporan_repo', _FakeLaporanRepo(empty=False))

    client = app_module.app.test_client()
    _login_as(client, 'kasir', 'kasir123')

    resp = client.get('/')
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert 'https://' not in html and 'http://' not in html
    assert 'Rp 75,000' in html
    assert 'Rp 500,000' in html
    assert 'Pulpen Biru' in html
    assert '/transaksi/penjualan/12' in html
    assert '/transaksi/penjualan/12/pdf' not in html
    assert 'tr[data-href]' in html

    monkeypatch.setattr(app_module, 'laporan_repo', _FakeLaporanRepo(empty=True))
    empty_resp = client.get('/')
    empty_html = empty_resp.get_data(as_text=True)
    assert empty_resp.status_code == 200
    assert 'Belum Ada Transaksi' in empty_html
    assert 'Semua Stok Aman' in empty_html


def test_navbar_brand_dinamis_dan_fallback_aman(monkeypatch):
    class _FakePengaturanRepo:
        def __init__(self, nama_toko=None, error=False):
            self._nama_toko = nama_toko
            self._error = error

        def ambil(self):
            if self._error:
                raise RuntimeError('DB tidak tersedia')
            return {
                'id': 1,
                'nama_toko': self._nama_toko,
                'alamat': '-',
                'telepon': '-',
                'ppn_default': 11.0,
                'footer_struk': 'Terima kasih',
            }

    repo = FakeUserRepo()
    monkeypatch.setattr(app_module, 'user_repo', repo)
    monkeypatch.setattr(app_module, 'auth_service', AuthService(repo))  # type: ignore[arg-type]
    monkeypatch.setattr(app_module, 'barang_repo', FakeBarangRepo())

    client = app_module.app.test_client()
    _login_as(client, 'kasir', 'kasir123')

    # 1. Nama toko kustom tampil di sidebar desktop dan topbar mobile
    monkeypatch.setattr(app_module, 'pengaturan_repo', _FakePengaturanRepo(nama_toko='Toko Sumber Rejeki'))
    resp = client.get('/masterbarang')
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert '<span class="truncate">Toko Sumber Rejeki</span>' in html
    assert '<span class="text-sm font-semibold text-text-primary lg:hidden truncate max-w-[180px]">Toko Sumber Rejeki</span>' in html

    # 2. Fallback ke KasirKu saat DB error atau nama_toko kosong
    monkeypatch.setattr(app_module, 'pengaturan_repo', _FakePengaturanRepo(error=True))
    resp_err = client.get('/masterbarang')
    html_err = resp_err.get_data(as_text=True)
    assert resp_err.status_code == 200
    assert '<span class="truncate">KasirKu</span>' in html_err

    monkeypatch.setattr(app_module, 'pengaturan_repo', _FakePengaturanRepo(nama_toko='   '))
    resp_empty = client.get('/masterbarang')
    html_empty = resp_empty.get_data(as_text=True)
    assert resp_empty.status_code == 200
    assert '<span class="truncate">KasirKu</span>' in html_empty

    # 3. Auto-escaping XSS pada nama toko
    monkeypatch.setattr(app_module, 'pengaturan_repo', _FakePengaturanRepo(nama_toko='<script>alert(1)</script>'))
    resp_xss = client.get('/masterbarang')
    html_xss = resp_xss.get_data(as_text=True)
    assert resp_xss.status_code == 200
    assert '<script>alert(1)</script>' not in html_xss
    assert '&lt;script&gt;alert(1)&lt;/script&gt;' in html_xss
