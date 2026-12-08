"""Pengujian keamanan dan fungsionalitas fitur Cadangkan & Pulihkan Data Toko."""
import io
import os
import pytest
import app as app_module
from services import AuthService, BackupService
from tests.test_auth import FakeUserRepo


VALID_BACKUP = """-- Backup Database KasirKu (2026-12-08 20:00:00)
SET FOREIGN_KEY_CHECKS=0;

DROP TABLE IF EXISTS `pengaturan_toko`;
CREATE TABLE `pengaturan_toko` (`id` INT PRIMARY KEY, `nama_toko` VARCHAR(100));
INSERT INTO `pengaturan_toko` (`id`, `nama_toko`) VALUES (1, 'Toko Maju; Jaya');

SET FOREIGN_KEY_CHECKS=1;
"""


class _FakeRestoreCursor:
    def __init__(self, log: list, fail_on_insert: bool = False):
        self.log = log
        self.fail_on_insert = fail_on_insert
        self.failed_once = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql: str, params=None):
        if self.fail_on_insert and sql.startswith('INSERT INTO `pengaturan_toko`') and not self.failed_once:
            self.failed_once = True
            raise RuntimeError('simulasi error tengah jalan')
        self.log.append((sql, params))


class _FakeRestoreConn:
    def __init__(self, log: list, fail_on_insert: bool = False):
        self.log = log
        self.fail_on_insert = fail_on_insert
        self.committed = False
        self.rolled_back = False

    def cursor(self):
        return _FakeRestoreCursor(self.log, fail_on_insert=self.fail_on_insert)

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        pass


class _FakeRestoreDb:
    def __init__(self, fail_first_insert: bool = False):
        self.log = []
        self.fail_first_insert = fail_first_insert
        self._calls = 0

    def connect(self):
        self._calls += 1
        fail = self.fail_first_insert and self._calls == 1
        return _FakeRestoreConn(self.log, fail_on_insert=fail)


class _FakePengaturanRepo:
    def ambil(self):
        return {
            'id': 1,
            'nama_toko': 'KasirKu',
            'alamat': 'Jl. Contoh',
            'telepon': '0812',
            'ppn_default': 11.0,
            'footer_struk': 'Terima kasih',
        }

    def ringkasan_data_terkini(self):
        return {'total_transaksi': 5, 'transaksi_terakhir': '2026-12-08 19:00:00'}

    def ekspor_sql(self):
        return VALID_BACKUP


def test_backup_service_validasi_header_dan_whitelist(tmp_path):
    svc = BackupService(_FakeRestoreDb(), _FakePengaturanRepo(), backup_dir=str(tmp_path))

    tanggal, perintah = svc.validasi_dan_parsing(VALID_BACKUP)
    assert tanggal == '2026-12-08 20:00:00'
    assert len(perintah) == 5

    # Header bukan KasirKu ditolak
    with pytest.raises(ValueError, match='bukan merupakan file cadangan resmi'):
        svc.validasi_dan_parsing('SELECT 1;')

    # Perintah berbahaya ditolak
    berbahaya = "-- Backup Database KasirKu (2026-12-08 20:00:00)\nDROP DATABASE kasirku;\n"
    with pytest.raises(ValueError, match='tidak diizinkan'):
        svc.validasi_dan_parsing(berbahaya)

    # Tabel di luar whitelist ditolak
    tabel_asing = "-- Backup Database KasirKu (2026-12-08 20:00:00)\nDROP TABLE IF EXISTS `tabel_asing`;\n"
    with pytest.raises(ValueError, match='tidak dikenali'):
        svc.validasi_dan_parsing(tabel_asing)

    # F-01: Bypass LOAD_FILE / INTO OUTFILE di dalam INSERT harus ditolak
    injeksi_load_file = (
        "-- Backup Database KasirKu (2026-12-08 20:00:00)\n"
        "INSERT INTO `pengaturan_toko` (`id`, `nama_toko`) VALUES (1, LOAD_FILE('/etc/passwd'));\n"
    )
    with pytest.raises(ValueError, match='tidak diizinkan'):
        svc.validasi_dan_parsing(injeksi_load_file)

    injeksi_select = (
        "-- Backup Database KasirKu (2026-12-08 20:00:00)\n"
        "INSERT INTO `pengaturan_toko` (`id`, `nama_toko`) SELECT 1, 'x' INTO OUTFILE '/tmp/x';\n"
    )
    with pytest.raises(ValueError, match='tidak diizinkan'):
        svc.validasi_dan_parsing(injeksi_select)

    # Data teks normal yang mengandung kata GRANT di dalam string literal tetap diizinkan
    teks_normal = (
        "-- Backup Database KasirKu (2026-12-08 20:00:00)\n"
        "INSERT INTO `pengaturan_toko` (`id`, `nama_toko`) VALUES (1, 'Toko GRANT Jaya');\n"
    )
    _, stmts_ok = svc.validasi_dan_parsing(teks_normal)
    assert len(stmts_ok) == 1


def test_backup_service_pulihkan_auto_backup_dan_rollback_saat_gagal(tmp_path):
    db_ok = _FakeRestoreDb()
    svc_ok = BackupService(db_ok, _FakePengaturanRepo(), backup_dir=str(tmp_path))
    hasil = svc_ok.pulihkan(VALID_BACKUP, user_id=1)

    assert hasil['tanggal_cadangan'] == '2026-12-08 20:00:00'
    assert os.path.isfile(os.path.join(tmp_path, hasil['file_darurat']))
    assert any('INSERT INTO audit_logs' in sql for sql, _ in db_ok.log)

    # Simulasi gagal di tengah jalan -> otomatis rollback & pulihkan dari cadangan darurat
    db_fail = _FakeRestoreDb(fail_first_insert=True)
    svc_fail = BackupService(db_fail, _FakePengaturanRepo(), backup_dir=str(tmp_path))
    with pytest.raises(ValueError, match='data sebelumnya telah dikembalikan'):
        svc_fail.pulihkan(VALID_BACKUP, user_id=1)
    assert any('INSERT INTO `pengaturan_toko`' in sql for sql, _ in db_fail.log)


def test_routes_pulihkan_rbac_csrf_password_dan_ui_tanpa_sql(monkeypatch, tmp_path):
    fake_repo = _FakePengaturanRepo()
    fake_db = _FakeRestoreDb()
    fake_users = FakeUserRepo()

    monkeypatch.setattr(app_module, 'user_repo', fake_users)
    monkeypatch.setattr(app_module, 'auth_service', AuthService(fake_users))
    monkeypatch.setattr(app_module, 'pengaturan_repo', fake_repo)
    monkeypatch.setattr(
        app_module,
        'backup_service',
        BackupService(fake_db, fake_repo, backup_dir=str(tmp_path)),
    )
    monkeypatch.setattr(app_module, '_shift_aktif_aman', lambda: None)

    app_module.app.config['TESTING'] = True
    client = app_module.app.test_client()

    # Kasir ditolak 403
    with client.session_transaction() as sess:
        sess['user_id'] = 2
        sess['username'] = 'kasir'
        sess['nama_lengkap'] = 'Kasir Toko'
        sess['role'] = 'kasir'
        sess['_csrf_token'] = 'csrf-kasir'

    resp_kasir = client.post('/pengaturan/pulihkan', data={'_csrf_token': 'csrf-kasir'})
    assert resp_kasir.status_code == 403

    # Admin login
    with client.session_transaction() as sess:
        sess['user_id'] = 1
        sess['username'] = 'admin'
        sess['nama_lengkap'] = 'Administrator'
        sess['role'] = 'admin'
        sess['_csrf_token'] = 'csrf-admin'

    # UI Pengaturan ramah awam (tanpa istilah SQL di label terlihat)
    page_html = client.get('/pengaturan').get_data(as_text=True)
    assert 'Cadangkan Data Toko' in page_html
    assert 'Pulihkan Data Toko' in page_html
    assert 'Unduh Data Cadangan' in page_html
    assert 'Backup Database SQL' not in page_html

    # Tanpa CSRF ditolak 400
    assert client.post('/pengaturan/pulihkan', data={}).status_code == 400

    # Password salah ditolak
    resp_wrong = client.post(
        '/pengaturan/pulihkan',
        data={
            '_csrf_token': 'csrf-admin',
            'password_konfirmasi': 'salah',
            'file_cadangan': (io.BytesIO(VALID_BACKUP.encode('utf-8')), 'cadangan.sql'),
        },
        content_type='multipart/form-data',
        follow_redirects=True,
    )
    assert 'Password Admin tidak sesuai' in resp_wrong.get_data(as_text=True)

    # Restore sukses + unduh cadangan darurat
    resp_ok = client.post(
        '/pengaturan/pulihkan',
        data={
            '_csrf_token': 'csrf-admin',
            'password_konfirmasi': 'admin123',
            'file_cadangan': (io.BytesIO(VALID_BACKUP.encode('utf-8')), 'cadangan.sql'),
        },
        content_type='multipart/form-data',
        follow_redirects=True,
    )
    assert 'Data toko berhasil dipulihkan' in resp_ok.get_data(as_text=True)

    resp_darurat = client.get('/pengaturan/cadangan-darurat')
    assert resp_darurat.status_code == 200
    assert b'-- Backup Database KasirKu' in resp_darurat.data
