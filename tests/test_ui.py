"""Integration tests untuk AppShell, Login UI, RBAC sidebar, dan aset offline."""
import app as app_module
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
