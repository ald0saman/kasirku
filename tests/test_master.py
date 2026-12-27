"""Unit dan integration tests untuk Master Barang, Kontak, /api/barang, dan RBAC."""
import app as app_module
from models import Barang
from repositories import BarangRepository, PelangganRepository
from services import AuthService
from tests.test_auth import FakeUserRepo


class FakeCursor:
    def __init__(self, rows=None):
        self.rows = rows or []
        self.executed = []
        self.lastrowid = 10
        self.rowcount = 1

    def execute(self, sql, params=None):
        self.executed.append((sql, params))

    def fetchall(self):
        return list(self.rows)

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class FakeConn:
    def __init__(self, cursor):
        self._cursor = cursor
        self.committed = False
        self.closed = False

    def cursor(self):
        return self._cursor

    def commit(self):
        self.committed = True

    def rollback(self):
        pass

    def close(self):
        self.closed = True


class FakeDB:
    def __init__(self, rows=None):
        self.cursor_obj = FakeCursor(rows)
        self.conn = FakeConn(self.cursor_obj)

    def connect(self):
        return self.conn


class FakeMasterBarangRepo:
    def __init__(self):
        self.items = [
            {
                'id': 1,
                'kode_barang': 'BRG01',
                'nama': 'Pulpen Biru',
                'merk': 'Snowman',
                'harga_beli': 2000,
                'harga_jual': 3500,
                'stok': 3,
                'stok_min': 5,
            },
            {
                'id': 2,
                'kode_barang': 'BRG02',
                'nama': 'Buku Tulis',
                'merk': 'Sidu',
                'harga_beli': 4000,
                'harga_jual': 6000,
                'stok': 20,
                'stok_min': 5,
            },
        ]

    def semua(self, query: str = ''):
        q = query.strip().lower()
        if not q:
            return list(self.items)
        return [
            i for i in self.items
            if q in i['kode_barang'].lower() or q in i['nama'].lower() or q in i['merk'].lower()
        ]

    def simpan(self, barang: Barang):
        self.items.append({
            'id': len(self.items) + 1,
            'kode_barang': barang.kode_barang,
            'nama': barang.nama,
            'merk': barang.merk,
            'harga_beli': barang.harga_beli,
            'harga_jual': barang.harga_jual,
            'stok': barang.stok,
            'stok_min': barang.stok_min,
        })
        return len(self.items)


class FakeKontakRepo:
    def __init__(self, items=None):
        self.items = items or []

    def semua(self, query: str = ''):
        return list(self.items)


def _login(client, username: str, password: str) -> str:
    client.get('/login')
    with client.session_transaction() as sess:
        csrf = sess['_csrf_token']
    client.post('/login', data={'_csrf_token': csrf, 'username': username, 'password': password})
    with client.session_transaction() as sess:
        return sess['_csrf_token']


def test_barang_repo_query_stok_min_dan_pencarian():
    db = FakeDB(rows=[{'id': 1, 'kode_barang': 'BRG01', 'stok': 2, 'stok_min': 5}])
    repo = BarangRepository(db)  # type: ignore[arg-type]

    hasil_cari = repo.semua('BRG01')
    assert len(hasil_cari) == 1
    sql_cari, params_cari = db.cursor_obj.executed[-1]
    assert 'LIKE %s' in sql_cari
    assert params_cari == ('%BRG01%', '%BRG01%', '%BRG01%')

    hasil_menipis = repo.stok_menipis()
    assert len(hasil_menipis) == 1
    assert 'stok <= stok_min' in db.cursor_obj.executed[-1][0]

    b = Barang('BRG03', 'Spidol', 'Snowman', 5000, 8000, 12, stok_min=4)
    repo.simpan(b)
    sql_ins, params_ins = db.cursor_obj.executed[-1]
    assert 'stok_min' in sql_ins
    assert params_ins[-1] == 4
    assert db.conn.committed


def test_api_barang_butuh_login_dan_filter_query(monkeypatch):
    user_repo = FakeUserRepo()
    monkeypatch.setattr(app_module, 'user_repo', user_repo)
    monkeypatch.setattr(app_module, 'auth_service', AuthService(user_repo))  # type: ignore[arg-type]
    monkeypatch.setattr(app_module, 'barang_repo', FakeMasterBarangRepo())

    client = app_module.app.test_client()
    assert client.get('/api/barang').status_code == 302

    _login(client, 'kasir', 'kasir123')
    resp = client.get('/api/barang?q=Pulpen')
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(data) == 1
    assert data[0]['kode_barang'] == 'BRG01'
    assert data[0]['stok_min'] == 5


def test_masterbarang_kasir_readonly_dan_badge_stok_menipis(monkeypatch):
    user_repo = FakeUserRepo()
    monkeypatch.setattr(app_module, 'user_repo', user_repo)
    monkeypatch.setattr(app_module, 'auth_service', AuthService(user_repo))  # type: ignore[arg-type]
    monkeypatch.setattr(app_module, 'barang_repo', FakeMasterBarangRepo())

    client = app_module.app.test_client()
    csrf = _login(client, 'kasir', 'kasir123')

    resp = client.get('/masterbarang')
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert 'Stok Menipis' in html
    assert 'Tambah Barang' not in html
    assert 'modal-tambah-barang' not in html
    assert client.post('/masterbarang', data={'_csrf_token': csrf}).status_code == 403


def test_masterbarang_admin_crud_dan_kontak_empty_state(monkeypatch):
    user_repo = FakeUserRepo()
    barang_repo = FakeMasterBarangRepo()
    monkeypatch.setattr(app_module, 'user_repo', user_repo)
    monkeypatch.setattr(app_module, 'auth_service', AuthService(user_repo))  # type: ignore[arg-type]
    monkeypatch.setattr(app_module, 'barang_repo', barang_repo)
    monkeypatch.setattr(app_module, 'KONTAK', {
        'pelanggan': (FakeKontakRepo([]), app_module.Pelanggan),
        'supplier': (FakeKontakRepo([]), app_module.Supplier),
    })

    client = app_module.app.test_client()
    csrf = _login(client, 'admin', 'admin123')

    resp = client.get('/masterbarang')
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert 'Tambah Barang' in html
    assert 'modal-hapus-barang-1' in html

    resp_add = client.post(
        '/masterbarang',
        data={
            '_csrf_token': csrf,
            'kode_barang': 'BRG03',
            'nama': 'Penghapus',
            'merk': 'Joyko',
            'harga_beli': '1000',
            'harga_jual': '2000',
            'stok': '15',
            'stok_min': '3',
        },
    )
    assert resp_add.status_code == 302
    assert len(barang_repo.items) == 3
    assert barang_repo.items[-1]['stok_min'] == 3

    resp_kontak = client.get('/masterpelanggan')
    assert resp_kontak.status_code == 200
    assert 'Belum ada data pelanggan' in resp_kontak.get_data(as_text=True)


def test_masterbarang_rejects_sale_below_purchase_price(monkeypatch):
    user_repo = FakeUserRepo()
    barang_repo = FakeMasterBarangRepo()
    monkeypatch.setattr(app_module, 'user_repo', user_repo)
    monkeypatch.setattr(app_module, 'auth_service', AuthService(user_repo))
    monkeypatch.setattr(app_module, 'barang_repo', barang_repo)
    client = app_module.app.test_client()
    csrf = _login(client, 'admin', 'admin123')
    data = {
        '_csrf_token': csrf, 'kode_barang': 'BRG03', 'nama': 'Penghapus',
        'merk': 'Joyko', 'harga_beli': '2000', 'harga_jual': '1999',
        'stok': '1', 'stok_min': '0',
    }
    for path in ('/masterbarang', '/masterbarang/1/ubah'):
        response = client.post(path, data=data, follow_redirects=False)
        assert response.status_code == 302
        with client.session_transaction() as session:
            flashes = session.get('_flashes', [])
            assert any(category == 'danger' and 'Harga jual tidak boleh lebih rendah' in message
                       for category, message in flashes)
            session.pop('_flashes', None)
    assert len(barang_repo.items) == 2


def test_master_semua_halaman_paginasi():
    db = FakeDB(rows=[{'id': 1, 'kode_barang': 'BRG01', 'nama': 'Pulpen', 'total': 55}])
    res_b = BarangRepository(db).semua_halaman('Pulpen', page=2, per_page=25)  # type: ignore[arg-type]
    assert res_b['total'] == 55
    assert res_b['total_pages'] == 3
    assert res_b['page'] == 2
    assert db.cursor_obj.executed[-1][1] == ('%Pulpen%', '%Pulpen%', '%Pulpen%', 25, 25)

    res_p = PelangganRepository(db).semua_halaman('Umum', page=1, per_page=25)  # type: ignore[arg-type]
    assert res_p['total'] == 55
    assert res_p['total_pages'] == 3
    assert db.cursor_obj.executed[-1][1] == ('%Umum%', '%Umum%', 25, 0)
