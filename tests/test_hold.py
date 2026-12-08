"""Pengujian unit dan integrasi untuk fitur Quick-Hold (transaksi tertahan)."""
import pytest
import app as app_module
from models import ItemHold, TransaksiHold
from repositories import TransaksiHoldRepository
from services import TransaksiHoldService


class _FakeHoldCursor:
    def __init__(self, state: dict):
        self.state = state
        self._last = None
        self._rows = []
        self.lastrowid = 0
        self.rowcount = 0

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql: str, params=None):
        q = ' '.join(sql.split())
        params = params or ()
        self._last = None
        self._rows = []
        self.rowcount = 0

        if q.startswith('SELECT id FROM masterpelanggan WHERE id=%s'):
            pid = int(params[0])
            self._last = {'id': pid} if pid in self.state['pelanggan'] else None
        elif q.startswith('SELECT id FROM masterbarang WHERE id IN'):
            self._rows = [{'id': int(bid)} for bid in params if int(bid) in self.state['barang']]
        elif q.startswith('SELECT id FROM shift_kasir'):
            self._last = {'id': 1}
        elif q.startswith('INSERT INTO transaksi_hold ('):
            self.state['next_hold_id'] += 1
            hid = self.state['next_hold_id']
            self.lastrowid = hid
            self.state['holds'][hid] = {
                'id': hid,
                'user_id': params[0],
                'shift_id': params[1],
                'pelanggan_id': params[2],
                'label': params[3],
                'diskon_tipe': params[4],
                'diskon_nilai': params[5],
                'catatan': params[6],
                'created_at': '2026-12-08 14:30:00',
            }
            self.state['details'][hid] = []
        elif q.startswith('INSERT INTO transaksi_hold_detail'):
            hid, bid, qty = int(params[0]), int(params[1]), int(params[2])
            self.state['details'][hid].append({'barang_id': bid, 'qty': qty})
        elif q.startswith('SELECT * FROM transaksi_hold WHERE id=%s FOR UPDATE'):
            hid = int(params[0])
            self._last = self.state['holds'].get(hid)
        elif 'FROM transaksi_hold_detail d' in q:
            hid = int(params[0])
            rows = []
            for d in self.state['details'].get(hid, []):
                b = self.state['barang'][d['barang_id']]
                rows.append({
                    'barang_id': d['barang_id'],
                    'qty': d['qty'],
                    'kode_barang': b['kode_barang'],
                    'nama': b['nama'],
                    'merk': b['merk'],
                    'harga_jual': b['harga_jual'],
                    'stok': b['stok'],
                })
            self._rows = rows
        elif q.startswith('DELETE FROM transaksi_hold WHERE id=%s'):
            hid = int(params[0])
            if hid in self.state['holds']:
                del self.state['holds'][hid]
                self.state['details'].pop(hid, None)
                self.rowcount = 1
        elif q.startswith('SELECT COUNT(*) AS total FROM transaksi_hold'):
            self._last = {'total': len(self.state['holds'])}
        elif 'FROM transaksi_hold th' in q:
            rows = []
            for hid, h in sorted(self.state['holds'].items(), reverse=True):
                dets = self.state['details'].get(hid, [])
                subtotal = sum(d['qty'] * self.state['barang'][d['barang_id']]['harga_jual'] for d in dets)
                rows.append({
                    'id': hid,
                    'user_id': h['user_id'],
                    'pelanggan_id': h['pelanggan_id'],
                    'label': h['label'],
                    'diskon_tipe': h['diskon_tipe'],
                    'diskon_nilai': h['diskon_nilai'],
                    'catatan': h['catatan'],
                    'created_at': h['created_at'],
                    'nama_pelanggan': self.state['pelanggan'][h['pelanggan_id']]['nama'],
                    'nama_kasir': 'Kasir Toko',
                    'total_qty': sum(d['qty'] for d in dets),
                    'jumlah_item': len(dets),
                    'estimasi_subtotal': subtotal,
                })
            self._rows = rows

    def fetchone(self):
        return self._last

    def fetchall(self):
        return list(self._rows)


class _FakeHoldConn:
    def __init__(self, state: dict):
        self.state = state
        self.committed = False
        self.rolled_back = False

    def cursor(self):
        return _FakeHoldCursor(self.state)

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        pass


class _FakeHoldDb:
    def __init__(self):
        self.state = {
            'next_hold_id': 0,
            'holds': {},
            'details': {},
            'pelanggan': {1: {'id': 1, 'nama': 'Pelanggan Umum'}},
            'barang': {
                10: {'kode_barang': 'BRG010', 'nama': 'Kopi Susu', 'merk': 'Kapal Api', 'harga_jual': 15000, 'stok': 10},
                11: {'kode_barang': 'BRG011', 'nama': 'Roti Bakar', 'merk': 'Sari Roti', 'harga_jual': 12000, 'stok': 2},
                12: {'kode_barang': 'BRG012', 'nama': 'Teh Tarik', 'merk': 'MaxTea', 'harga_jual': 10000, 'stok': 0},
            },
        }

    def connect(self):
        return _FakeHoldConn(self.state)


def test_model_transaksi_hold_validasi():
    hold = TransaksiHold(
        user_id=2,
        pelanggan_id=1,
        items=[ItemHold(barang_id=10, qty=2)],
        label='Ibu Jaket Biru',
        diskon_tipe='persen',
        diskon_nilai=10,
    )
    assert hold.label == 'Ibu Jaket Biru'

    with pytest.raises(ValueError, match='kosong'):
        TransaksiHold(user_id=2, pelanggan_id=1, items=[])

    with pytest.raises(ValueError, match='maksimal 100'):
        TransaksiHold(
            user_id=2,
            pelanggan_id=1,
            items=[ItemHold(barang_id=10, qty=1)],
            diskon_tipe='persen',
            diskon_nilai=120,
        )


def test_hold_tahan_tidak_potong_stok_dan_lanjutkan_cek_stok():
    db = _FakeHoldDb()
    service = TransaksiHoldService(db)

    res = service.tahan(
        user_id=2,
        pelanggan_id=1,
        items_raw=[
            {'barang_id': 10, 'qty': 2},
            {'barang_id': 11, 'qty': 5},
            {'barang_id': 12, 'qty': 1},
        ],
        label='Antrean Ibu A',
    )
    assert res['id'] == 1
    assert db.state['barang'][10]['stok'] == 10
    assert db.state['barang'][11]['stok'] == 2

    resumed = service.lanjutkan(hold_id=1, user_id=2)
    assert len(resumed['items']) == 2
    assert resumed['items'][0]['qty'] == 2
    assert resumed['items'][1]['qty'] == 2
    assert len(resumed['peringatan']) == 2
    assert 1 not in db.state['holds']


def test_hold_auto_swap_saat_keranjang_aktif_terisi():
    db = _FakeHoldDb()
    service = TransaksiHoldService(db)

    h1 = service.tahan(
        user_id=2,
        pelanggan_id=1,
        items_raw=[{'barang_id': 10, 'qty': 1}],
        label='Pelanggan A',
    )
    resumed = service.lanjutkan(
        hold_id=h1['id'],
        user_id=2,
        keranjang_aktif={
            'pelanggan_id': 1,
            'items': [{'barang_id': 11, 'qty': 1}],
            'label': 'Pelanggan B',
        },
    )
    assert resumed['swapped'] is not None
    assert resumed['swapped']['label'] == 'Pelanggan B'
    assert h1['id'] not in db.state['holds']
    assert resumed['swapped']['id'] in db.state['holds']


def test_api_hold_endpoints_dan_csrf(monkeypatch):
    fake_db = _FakeHoldDb()
    monkeypatch.setattr(app_module, 'hold_repo', TransaksiHoldRepository(fake_db))
    monkeypatch.setattr(app_module, 'hold_service', TransaksiHoldService(fake_db))
    monkeypatch.setattr(app_module, '_shift_aktif_aman', lambda: {'id': 1, 'modal_awal': 100000})

    app_module.app.config['TESTING'] = True
    client = app_module.app.test_client()

    with client.session_transaction() as sess:
        sess['user_id'] = 2
        sess['username'] = 'kasir'
        sess['nama_lengkap'] = 'Kasir Toko'
        sess['role'] = 'kasir'
        sess['_csrf_token'] = 'token-hold-test'

    # Tanpa CSRF harus ditolak 400
    no_csrf = client.post('/api/transaksi/hold', json={'pelanggan_id': 1, 'items': [{'barang_id': 10, 'qty': 1}]})
    assert no_csrf.status_code == 400

    # Tahan transaksi valid
    ok_hold = client.post(
        '/api/transaksi/hold',
        headers={'X-CSRF-Token': 'token-hold-test'},
        json={'pelanggan_id': 1, 'items': [{'barang_id': 10, 'qty': 2}], 'label': 'Ibu B'},
    )
    assert ok_hold.status_code == 200
    data_hold = ok_hold.get_json()
    assert data_hold['ok'] is True
    assert data_hold['total'] == 1

    # List transaksi tertahan
    list_resp = client.get('/api/transaksi/hold')
    assert list_resp.status_code == 200
    assert list_resp.get_json()['total'] == 1

    # Lanjutkan transaksi tertahan
    lanjut_resp = client.post(
        f"/api/transaksi/hold/{data_hold['hold']['id']}/lanjut",
        headers={'X-CSRF-Token': 'token-hold-test'},
        json={},
    )
    assert lanjut_resp.status_code == 200
    assert lanjut_resp.get_json()['total'] == 0

    # Tahan lagi lalu hapus via DELETE
    ok_hold2 = client.post(
        '/api/transaksi/hold',
        headers={'X-CSRF-Token': 'token-hold-test'},
        json={'pelanggan_id': 1, 'items': [{'barang_id': 10, 'qty': 1}]},
    )
    hid2 = ok_hold2.get_json()['hold']['id']
    del_resp = client.delete(
        f'/api/transaksi/hold/{hid2}',
        headers={'X-CSRF-Token': 'token-hold-test'},
    )
    assert del_resp.status_code == 200
    assert del_resp.get_json()['total'] == 0
