"""Unit dan integration tests untuk AuthService, session, dan RBAC."""
from werkzeug.security import generate_password_hash
import app as app_module
from models import User
from services import AuthService


class FakeUserRepo:
    """Repository tiruan di memori untuk menguji AuthService tanpa mutasi DB."""

    def __init__(self):
        self.users = {
            1: {
                'id': 1,
                'username': 'admin',
                'password_hash': generate_password_hash('admin123', method='pbkdf2:sha256'),
                'nama_lengkap': 'Administrator',
                'role': 'admin',
                'is_active': 1,
            },
            2: {
                'id': 2,
                'username': 'kasir',
                'password_hash': generate_password_hash('kasir123', method='pbkdf2:sha256'),
                'nama_lengkap': 'Kasir Toko',
                'role': 'kasir',
                'is_active': 1,
            },
            3: {
                'id': 3,
                'username': 'nonaktif',
                'password_hash': generate_password_hash('rahasia123', method='pbkdf2:sha256'),
                'nama_lengkap': 'Akun Nonaktif',
                'role': 'kasir',
                'is_active': 0,
            },
        }
        self.next_id = 4

    def semua(self):
        return [
            {k: v for k, v in u.items() if k != 'password_hash'}
            for u in self.users.values()
        ]

    def cari_by_username(self, username: str):
        for u in self.users.values():
            if u['username'] == username:
                return dict(u)
        return None

    def simpan(self, user: User, password_hash: str) -> int:
        uid = self.next_id
        self.next_id += 1
        self.users[uid] = {
            'id': uid,
            'username': user.username,
            'password_hash': password_hash,
            'nama_lengkap': user.nama_lengkap,
            'role': user.role,
            'is_active': 1 if user.is_active else 0,
        }
        return uid

    def ubah(self, id_user: int, user: User, password_hash: str | None = None) -> None:
        if id_user not in self.users:
            raise ValueError('Pengguna tidak ditemukan')
        self.users[id_user]['username'] = user.username
        self.users[id_user]['nama_lengkap'] = user.nama_lengkap
        self.users[id_user]['role'] = user.role
        self.users[id_user]['is_active'] = 1 if user.is_active else 0
        if password_hash is not None:
            self.users[id_user]['password_hash'] = password_hash

    def set_aktif(self, id_user: int, is_active: bool) -> None:
        if id_user not in self.users:
            raise ValueError('Pengguna tidak ditemukan')
        self.users[id_user]['is_active'] = 1 if is_active else 0


class FakeBarangRepo:
    def semua(self):
        return []


def _ambil_csrf(client) -> str:
    client.get('/login')
    with client.session_transaction() as sess:
        return sess['_csrf_token']


def test_auth_service_login_sukses():
    service = AuthService(FakeUserRepo())  # type: ignore[arg-type]
    hasil = service.autentikasi('admin', 'admin123')
    assert hasil['username'] == 'admin'
    assert hasil['role'] == 'admin'
    assert 'password_hash' not in hasil


def test_auth_service_login_gagal():
    service = AuthService(FakeUserRepo())  # type: ignore[arg-type]
    for username, password in [
        ('', 'admin123'),
        ('admin', ''),
        ('tidakada', 'admin123'),
        ('admin', 'salah'),
        ('nonaktif', 'rahasia123'),
    ]:
        try:
            service.autentikasi(username, password)
            raise AssertionError('Seharusnya melempar ValueError')
        except ValueError:
            pass


def test_auth_service_buat_dan_ubah_user():
    repo = FakeUserRepo()
    service = AuthService(repo)  # type: ignore[arg-type]
    uid = service.buat_user(User('kasir2', 'Budi Santoso', role='kasir'), 'rahasia123')
    assert uid == 4
    assert repo.users[uid]['password_hash'].startswith('pbkdf2:sha256:')

    try:
        service.buat_user(User('kasir3', 'Andi', role='kasir'), '123')
        raise AssertionError('Password pendek harus ditolak')
    except ValueError:
        pass

    service.ubah_user(uid, User('kasir2', 'Budi Baru', role='admin'), password_baru='barubaru1')
    assert repo.users[uid]['role'] == 'admin'
    assert service.autentikasi('kasir2', 'barubaru1')['nama_lengkap'] == 'Budi Baru'


def test_route_butuh_login_redirect(monkeypatch):
    monkeypatch.setattr(app_module, 'user_repo', FakeUserRepo())
    client = app_module.app.test_client()
    for path in ['/', '/masterbarang', '/users', '/transaksi/penjualan']:
        resp = client.get(path)
        assert resp.status_code == 302
        assert '/login' in resp.headers['Location']


def test_login_logout_dan_open_redirect_protection(monkeypatch):
    repo = FakeUserRepo()
    monkeypatch.setattr(app_module, 'user_repo', repo)
    monkeypatch.setattr(app_module, 'auth_service', AuthService(repo))  # type: ignore[arg-type]
    client = app_module.app.test_client()

    csrf = _ambil_csrf(client)
    resp_gagal = client.post(
        '/login',
        data={'_csrf_token': csrf, 'username': 'admin', 'password': 'salah'},
    )
    assert resp_gagal.status_code == 401
    with client.session_transaction() as sess:
        assert 'user_id' not in sess

    for bad_next in ('//evil.example.com', '/\\evil.example.com'):
        csrf = _ambil_csrf(client)
        resp_bad = client.post(
            '/login',
            data={
                '_csrf_token': csrf,
                'username': 'admin',
                'password': 'admin123',
                'next': bad_next,
            },
        )
        assert resp_bad.status_code == 302
        assert resp_bad.headers['Location'].endswith('/')
        with client.session_transaction() as sess:
            assert sess['user_id'] == 1
            assert sess['role'] == 'admin'
            csrf_baru = sess['_csrf_token']
        client.post('/logout', data={'_csrf_token': csrf_baru})

    csrf = _ambil_csrf(client)
    resp_sukses = client.post(
        '/login',
        data={
            '_csrf_token': csrf,
            'username': 'admin',
            'password': 'admin123',
            'next': '/users',
        },
    )
    assert resp_sukses.status_code == 302
    assert resp_sukses.headers['Location'].endswith('/users')
    with client.session_transaction() as sess:
        assert sess['user_id'] == 1
        assert sess['role'] == 'admin'
        csrf_baru = sess['_csrf_token']

    resp_logout = client.post('/logout', data={'_csrf_token': csrf_baru})
    assert resp_logout.status_code == 302
    assert '/login' in resp_logout.headers['Location']
    with client.session_transaction() as sess:
        assert 'user_id' not in sess


def test_rbac_kasir_ditolak_403_endpoint_admin(monkeypatch):
    repo = FakeUserRepo()
    monkeypatch.setattr(app_module, 'user_repo', repo)
    monkeypatch.setattr(app_module, 'auth_service', AuthService(repo))  # type: ignore[arg-type]
    monkeypatch.setattr(app_module, 'barang_repo', FakeBarangRepo())
    client = app_module.app.test_client()

    csrf = _ambil_csrf(client)
    client.post('/login', data={'_csrf_token': csrf, 'username': 'kasir', 'password': 'kasir123'})
    with client.session_transaction() as sess:
        csrf = sess['_csrf_token']

    # Kasir boleh baca masterbarang (FR-02)
    assert client.get('/masterbarang').status_code == 200

    # Kasir ditolak 403 pada route khusus Admin
    assert client.get('/users').status_code == 403
    assert client.post('/users', data={'_csrf_token': csrf, 'username': 'x'}).status_code == 403
    assert client.post('/users/1/ubah', data={'_csrf_token': csrf}).status_code == 403
    assert client.post('/users/1/status', data={'_csrf_token': csrf}).status_code == 403
    assert client.post('/masterbarang', data={'_csrf_token': csrf}).status_code == 403
    assert client.post('/masterbarang/1/ubah', data={'_csrf_token': csrf}).status_code == 403
    assert client.post('/masterbarang/1/hapus', data={'_csrf_token': csrf}).status_code == 403
    assert client.post('/masterpelanggan/1/hapus', data={'_csrf_token': csrf}).status_code == 403


def test_admin_akses_users_dan_cegah_nonaktifkan_diri(monkeypatch):
    repo = FakeUserRepo()
    monkeypatch.setattr(app_module, 'user_repo', repo)
    monkeypatch.setattr(app_module, 'auth_service', AuthService(repo))  # type: ignore[arg-type]
    client = app_module.app.test_client()

    csrf = _ambil_csrf(client)
    client.post('/login', data={'_csrf_token': csrf, 'username': 'admin', 'password': 'admin123'})
    with client.session_transaction() as sess:
        csrf = sess['_csrf_token']

    resp_list = client.get('/users')
    assert resp_list.status_code == 200

    resp_add = client.post(
        '/users',
        data={
            '_csrf_token': csrf,
            'username': 'kasirbaru',
            'nama_lengkap': 'Kasir Baru',
            'role': 'kasir',
            'password': 'password123',
        },
    )
    assert resp_add.status_code == 302
    assert repo.cari_by_username('kasirbaru') is not None

    # Admin tidak boleh menonaktifkan akun sendiri
    client.post('/users/1/status', data={'_csrf_token': csrf, 'is_active': '0'})
    assert repo.users[1]['is_active'] == 1
