"""Unit dan integration tests untuk shift kasir, audit log, pengaturan toko, dan backup SQL."""
import pytest
import app as app_module
from repositories import PengaturanRepository, ShiftRepository
from services import AuthService, ShiftService
from tests.test_auth import FakeUserRepo


class _FakeShiftCursor:
    def __init__(self, active_row=None):
        self.active_row = active_row
        self.queries = []
        self.lastrowid = 10

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql, params=None):
        self.queries.append((sql, params))

    def fetchone(self):
        return self.active_row


class _FakeConn:
    def __init__(self, cursor):
        self._cursor = cursor
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def cursor(self):
        return self._cursor

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


class _FakeDb:
    def __init__(self, cursor):
        self.conn = _FakeConn(cursor)

    def connect(self):
        return self.conn


def test_shift_service_buka_tutup_dan_selisih():
    # Buka shift sukses
    cur_buka = _FakeShiftCursor(active_row=None)
    db_buka = _FakeDb(cur_buka)
    hasil_buka = ShiftService(db_buka).buka_shift(user_id=2, modal_awal=100000)
    assert hasil_buka == {'id': 10, 'modal_awal': 100000}
    assert db_buka.conn.committed and db_buka.conn.closed
    assert any('BUKA_SHIFT' in str(q[1]) for q in cur_buka.queries)

    # Gagal buka shift ganda
    cur_duplikat = _FakeShiftCursor(active_row={'id': 10})
    db_duplikat = _FakeDb(cur_duplikat)
    with pytest.raises(ValueError, match='masih memiliki shift'):
        ShiftService(db_duplikat).buka_shift(user_id=2, modal_awal=50000)
    assert db_duplikat.conn.rolled_back and db_duplikat.conn.closed

    # Tutup shift dengan selisih tanpa catatan -> gagal
    cur_selisih_err = _FakeShiftCursor(
        active_row={'id': 10, 'modal_awal': 100000, 'total_penjualan_tunai': 50000}
    )
    db_selisih_err = _FakeDb(cur_selisih_err)
    with pytest.raises(ValueError, match='Catatan wajib diisi'):
        ShiftService(db_selisih_err).tutup_shift(user_id=2, uang_fisik=140000, catatan='')
    assert db_selisih_err.conn.rolled_back

    # Tutup shift dengan selisih + catatan -> sukses
    cur_tutup = _FakeShiftCursor(
        active_row={'id': 10, 'modal_awal': 100000, 'total_penjualan_tunai': 50000}
    )
    db_tutup = _FakeDb(cur_tutup)
    hasil_tutup = ShiftService(db_tutup).tutup_shift(user_id=2, uang_fisik=140000, catatan='Uang kembalian kurang')
    assert hasil_tutup == {'id': 10, 'ekspektasi': 150000, 'uang_fisik': 140000, 'selisih': -10000}
    assert db_tutup.conn.committed
    assert any('TUTUP_SHIFT' in str(q[1]) for q in cur_tutup.queries)


def test_ekspor_sql_pengaturan_repo():
    class _SqlCursor:
        def __init__(self):
            self._last_sql = ''

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def execute(self, sql, params=None):
            self._last_sql = sql

        def fetchone(self):
            return {'Create Table': 'CREATE TABLE `dummy` (`id` INT)'}

        def fetchall(self):
            if '`pengaturan_toko`' in self._last_sql:
                return [{'id': 1, 'nama_toko': "Toko 'KasirKu'"}]
            return []

    sql_dump = PengaturanRepository(_FakeDb(_SqlCursor())).ekspor_sql()
    assert 'SET FOREIGN_KEY_CHECKS=0;' in sql_dump
    assert 'DROP TABLE IF EXISTS `pengaturan_toko`;' in sql_dump
    assert "INSERT INTO `pengaturan_toko` (`id`, `nama_toko`) VALUES (1, 'Toko \\'KasirKu\\'');" in sql_dump
    assert 'SET FOREIGN_KEY_CHECKS=1;' in sql_dump


def test_shift_repo_transaksi_per_shift():
    class _TrxCursor:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def execute(self, sql, params=None):
            self.last_sql = sql
            self.last_params = params

        def fetchall(self):
            return [
                {
                    'id': 11,
                    'shift_id': 5,
                    'no_faktur': 'INV-011',
                    'tanggal': '2026-12-07 10:00:00',
                    'nama_pelanggan': 'Umum',
                    'metode_bayar': 'Tunai',
                    'grand_total': 25000,
                }
            ]

    repo = ShiftRepository(_FakeDb(_TrxCursor()))
    assert repo.transaksi_per_shift([]) == {}
    hasil = repo.transaksi_per_shift([5])
    assert 5 in hasil
    assert hasil[5][0]['no_faktur'] == 'INV-011'
    assert hasil[5][0]['grand_total'] == 25000


def test_shift_repo_riwayat_halaman():
    class _PageCursor:
        def __init__(self):
            self.queries = []

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def execute(self, sql, params=None):
            self.queries.append((sql, params))

        def fetchone(self):
            return {'total': 45}

        def fetchall(self):
            return [{'id': 25, 'nama_lengkap': 'Kasir Toko'}]

    cur = _PageCursor()
    res = ShiftRepository(_FakeDb(cur)).riwayat_halaman(user_id=2, page=2, per_page=20)
    assert res['total'] == 45
    assert res['total_pages'] == 3
    assert res['page'] == 2
    assert cur.queries[1][1] == (2, 20, 20)


def test_routes_shift_pengaturan_backup_dan_audit(monkeypatch):
    audit_recorded = []

    class _FakeShiftRepo:
        def __init__(self):
            self.aktif = None

        def shift_aktif(self, user_id):
            return self.aktif

        def riwayat(self, user_id=None, limit=50):
            return []

    class _FakeShiftService:
        def __init__(self, repo):
            self.repo = repo

        def buka_shift(self, user_id, modal_awal):
            self.repo.aktif = {
                'id': 5,
                'user_id': user_id,
                'modal_awal': modal_awal,
                'total_penjualan_tunai': 25000,
                'nama_lengkap': 'Kasir Toko',
                'waktu_buka': '2026-12-07 08:00:00',
            }
            return {'id': 5, 'modal_awal': modal_awal}

        def tutup_shift(self, user_id, uang_fisik, catatan=''):
            self.repo.aktif = None
            return {'id': 5, 'ekspektasi': 125000, 'uang_fisik': uang_fisik, 'selisih': uang_fisik - 125000}

    class _FakeAuditRepo:
        def catat(self, user_id, aksi, tabel, record_id, detail):
            audit_recorded.append((user_id, aksi, tabel, record_id, detail))

        def daftar(self, limit=100):
            return [
                {
                    'id': 1,
                    'created_at': '2026-12-07 09:00:00',
                    'nama_lengkap': 'Administrator',
                    'username': 'admin',
                    'aksi': 'UBAH_PENGATURAN',
                    'tabel': 'pengaturan_toko',
                    'record_id': 1,
                    'detail': 'Ubah profil toko',
                }
            ]

    class _FakePengaturanRepo:
        def __init__(self):
            self.data = {
                'id': 1,
                'nama_toko': 'KasirKu',
                'alamat': 'Jl. Contoh 1',
                'telepon': '08123',
                'ppn_default': 11.0,
                'footer_struk': 'Terima kasih',
            }

        def ambil(self):
            return dict(self.data)

        def simpan(self, pengaturan):
            self.data.update({
                'nama_toko': pengaturan.nama_toko,
                'alamat': pengaturan.alamat,
                'telepon': pengaturan.telepon,
                'ppn_default': pengaturan.ppn_default,
                'footer_struk': pengaturan.footer_struk,
            })

        def ekspor_sql(self):
            return 'SET FOREIGN_KEY_CHECKS=0;\nSET FOREIGN_KEY_CHECKS=1;'

    fake_users = FakeUserRepo()
    fake_shift_repo = _FakeShiftRepo()
    monkeypatch.setattr(app_module, 'user_repo', fake_users)
    monkeypatch.setattr(app_module, 'auth_service', AuthService(fake_users))
    monkeypatch.setattr(app_module, 'shift_repo', fake_shift_repo)
    monkeypatch.setattr(app_module, 'shift_service', _FakeShiftService(fake_shift_repo))
    monkeypatch.setattr(app_module, 'audit_repo', _FakeAuditRepo())
    monkeypatch.setattr(app_module, 'pengaturan_repo', _FakePengaturanRepo())

    client = app_module.app.test_client()

    # Login sebagai kasir -> bisa akses /shift, ditolak 403 di /pengaturan & /pengaturan/backup
    with client.session_transaction() as sess:
        sess['user_id'] = 2
        sess['username'] = 'kasir'
        sess['nama_lengkap'] = 'Kasir Toko'
        sess['role'] = 'kasir'
        sess['_csrf_token'] = 'tok-ops'

    assert client.get('/pengaturan').status_code == 403
    assert client.get('/pengaturan/backup').status_code == 403
    assert client.get('/shift').status_code == 200
    assert client.post(
        '/shift/buka',
        data={'_csrf_token': 'tok-ops', 'modal_awal': '100000'},
        follow_redirects=True,
    ).status_code == 200
    assert fake_shift_repo.aktif is not None
    assert client.post(
        '/shift/tutup',
        data={'_csrf_token': 'tok-ops', 'uang_fisik': '125000', 'catatan': 'Pas'},
        follow_redirects=True,
    ).status_code == 200
    assert fake_shift_repo.aktif is None

    # Pastikan session['shift_id'] yang usang dibersihkan saat shift_aktif None
    with client.session_transaction() as sess:
        sess['shift_id'] = 999
    assert client.get('/shift').status_code == 200
    with client.session_transaction() as sess:
        assert 'shift_id' not in sess

    # Login sebagai admin -> ubah pengaturan, unduh backup SQL, cek tab audit log di /users
    with client.session_transaction() as sess:
        sess['user_id'] = 1
        sess['username'] = 'admin'
        sess['nama_lengkap'] = 'Administrator'
        sess['role'] = 'admin'
        sess['_csrf_token'] = 'tok-ops'

    resp_save = client.post(
        '/pengaturan',
        data={
            '_csrf_token': 'tok-ops',
            'nama_toko': 'Toko Baru',
            'alamat': 'Jl. Baru 2',
            'telepon': '08999',
            'ppn_default': '12',
            'footer_struk': 'Sampai jumpa',
        },
        follow_redirects=True,
    )
    assert resp_save.status_code == 200
    assert 'Toko Baru' in resp_save.get_data(as_text=True)

    resp_backup = client.get('/pengaturan/backup')
    assert resp_backup.status_code == 200
    assert resp_backup.mimetype == 'application/sql'
    assert b'SET FOREIGN_KEY_CHECKS=0;' in resp_backup.data
    assert any(a[1] == 'UBAH_PENGATURAN' for a in audit_recorded)
    assert any(a[1] == 'BACKUP_SQL' for a in audit_recorded)

    resp_users = client.get('/users')
    assert resp_users.status_code == 200
    assert 'Audit Log' in resp_users.get_data(as_text=True)
