"""Unit tests untuk TransaksiService multi-item atomik, retur, dan POS endpoint."""
from datetime import datetime
import app as app_module
from repositories import LaporanRepository
from services import AuthService, TransaksiService
from tests.test_auth import FakeUserRepo


class FakeTransaksiCursor:
    def __init__(self, state: dict):
        self.state = state
        self.lastrowid = 0
        self._result = None

    def execute(self, sql: str, params=None):
        sql_norm = ' '.join(sql.split())
        self.state['queries'].append((sql_norm, params))

        if sql_norm.startswith('SELECT id FROM masterpelanggan'):
            self._result = [{'id': params[0]}] if params[0] in self.state['pelanggan'] else []
        elif sql_norm.startswith('SELECT id FROM mastersupplier'):
            self._result = [{'id': params[0]}] if params[0] in self.state['supplier'] else []
        elif sql_norm.startswith('SELECT * FROM masterbarang WHERE id=%s FOR UPDATE'):
            bid = params[0]
            self.state['lock_order'].append(bid)
            row = self.state['barang'].get(bid)
            self._result = [dict(row)] if row else []
        elif sql_norm.startswith('SELECT no_faktur FROM penjualan'):
            self._result = list(self.state['last_inv'])
        elif sql_norm.startswith('SELECT no_faktur FROM pembelian'):
            self._result = list(self.state['last_po'])
        elif sql_norm.startswith('INSERT INTO penjualan ('):
            self.state['next_header_id'] += 1
            self.lastrowid = self.state['next_header_id']
            self.state['penjualan_headers'].append((self.lastrowid, params))
        elif sql_norm.startswith('INSERT INTO pembelian ('):
            self.state['next_header_id'] += 1
            self.lastrowid = self.state['next_header_id']
            self.state['pembelian_headers'].append((self.lastrowid, params))
        elif sql_norm.startswith('INSERT INTO penjualan_detail'):
            self.state['penjualan_details'].append(params)
        elif sql_norm.startswith('INSERT INTO pembelian_detail'):
            self.state['pembelian_details'].append(params)
        elif sql_norm.startswith('UPDATE masterbarang SET stok=%s WHERE id=%s'):
            stok_baru, bid = params
            self.state['pending_stok'][bid] = stok_baru
        elif sql_norm.startswith('UPDATE shift_kasir SET total_penjualan_tunai'):
            self.state['shift_updates'].append(params)
        elif sql_norm.startswith('SELECT id FROM penjualan WHERE id=%s'):
            self._result = [{'id': params[0]}] if params[0] == 1 else []
        elif 'FROM penjualan_detail WHERE penjualan_id=%s AND barang_id=%s' in sql_norm:
            bid = params[1]
            qty = 3 if bid == 1 else 0
            self._result = [{'qty_transaksi': qty, 'harga_satuan': 3500}] if qty else [{'qty_transaksi': 0, 'harga_satuan': 0}]
        elif 'FROM retur WHERE jenis=%s AND referensi_id=%s AND barang_id=%s' in sql_norm:
            sudah = sum(r['jumlah'] for r in self.state['retur'] if r['barang_id'] == params[2])
            self._result = [{'sudah_retur': sudah}]
        elif sql_norm.startswith('INSERT INTO retur'):
            self.lastrowid = len(self.state['retur']) + 1
            self.state['retur'].append({
                'id': self.lastrowid,
                'jenis': params[0],
                'referensi_id': params[1],
                'barang_id': params[2],
                'user_id': params[3],
                'jumlah': params[4],
                'nominal_retur': params[5],
                'alasan': params[6],
            })

    def fetchone(self):
        return self._result[0] if self._result else None

    def fetchall(self):
        return list(self._result) if self._result else []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class FakeTransaksiConn:
    def __init__(self, state: dict):
        self.state = state
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def cursor(self):
        return FakeTransaksiCursor(self.state)

    def commit(self):
        for bid, stok_baru in self.state['pending_stok'].items():
            self.state['barang'][bid]['stok'] = stok_baru
        self.state['pending_stok'].clear()
        self.committed = True

    def rollback(self):
        self.state['pending_stok'].clear()
        self.state['penjualan_headers'].clear()
        self.state['penjualan_details'].clear()
        self.state['pembelian_headers'].clear()
        self.state['pembelian_details'].clear()
        self.rolled_back = True

    def close(self):
        self.closed = True


class FakeTransaksiDB:
    def __init__(self):
        self.state = {
            'pelanggan': {1},
            'supplier': {1},
            'barang': {
                1: {'id': 1, 'nama': 'Pulpen', 'harga_beli': 2000, 'harga_jual': 3500, 'stok': 10},
                2: {'id': 2, 'nama': 'Buku', 'harga_beli': 4000, 'harga_jual': 6000, 'stok': 5},
            },
            'last_inv': [],
            'last_po': [],
            'next_header_id': 0,
            'penjualan_headers': [],
            'penjualan_details': [],
            'pembelian_headers': [],
            'pembelian_details': [],
            'pending_stok': {},
            'shift_updates': [],
            'retur': [],
            'lock_order': [],
            'queries': [],
        }
        self.last_conn = None

    def connect(self):
        self.last_conn = FakeTransaksiConn(self.state)
        return self.last_conn


def test_penjualan_multi_item_sukses_dan_urutan_lock():
    db = FakeTransaksiDB()
    service = TransaksiService(db)  # type: ignore[arg-type]

    # Kirim barang_id tidak berurutan (2 lalu 1) untuk menguji pencegahan deadlock
    hasil = service.penjualan(
        pelanggan_id=1,
        items=[
            {'barang_id': 2, 'jumlah': 2},
            {'barang_id': 1, 'jumlah': 3},
        ],
        bayar=25000,
        user_id=2,
    )

    tgl = datetime.now().strftime('%Y%m%d')
    assert hasil['no_faktur'] == f'INV-{tgl}-0001'
    assert hasil['subtotal'] == 22500  # (2*6000) + (3*3500)
    assert hasil['grand_total'] == 22500
    assert hasil['kembalian'] == 2500
    assert db.state['lock_order'] == [1, 2]
    assert db.state['barang'][1]['stok'] == 7
    assert db.state['barang'][2]['stok'] == 3
    assert len(db.state['penjualan_details']) == 2
    # Snapshot harga_beli tersimpan di penjualan_detail
    assert db.state['penjualan_details'][0][3] == 2000
    assert db.last_conn.committed and db.last_conn.closed


def test_penjualan_diskon_persen_ppn_dan_shift():
    db = FakeTransaksiDB()
    service = TransaksiService(db)  # type: ignore[arg-type]

    hasil = service.penjualan(
        pelanggan_id=1,
        items=[{'barang_id': 1, 'jumlah': 4}],  # subtotal = 14000
        bayar=15000,
        user_id=2,
        diskon_tipe='persen',
        diskon_nilai=10,  # diskon = 1400, dpp = 12600
        ppn_persen=10.0,  # ppn = 1260, grand_total = 13860
        metode_bayar='Tunai',
        shift_id=7,
    )

    assert hasil['subtotal'] == 14000
    assert hasil['diskon_nominal'] == 1400
    assert hasil['ppn_nominal'] == 1260
    assert hasil['grand_total'] == 13860
    assert hasil['kembalian'] == 1140
    assert db.state['shift_updates'] == [(13860, 7)]


def test_penjualan_stok_kurang_rollback():
    db = FakeTransaksiDB()
    service = TransaksiService(db)  # type: ignore[arg-type]

    try:
        service.penjualan(
            pelanggan_id=1,
            items=[
                {'barang_id': 1, 'jumlah': 2},   # cukup
                {'barang_id': 2, 'jumlah': 99},  # kurang (tersedia 5)
            ],
            bayar=1000000,
            user_id=2,
        )
        raise AssertionError('Seharusnya gagal karena stok item 2 kurang')
    except ValueError as err:
        assert 'tidak mencukupi' in str(err)

    assert db.last_conn.rolled_back
    assert not db.last_conn.committed
    assert db.last_conn.closed
    assert db.state['barang'][1]['stok'] == 10
    assert db.state['barang'][2]['stok'] == 5
    assert db.state['penjualan_headers'] == []


def test_penjualan_bayar_kurang_rollback():
    db = FakeTransaksiDB()
    service = TransaksiService(db)  # type: ignore[arg-type]

    try:
        service.penjualan(
            pelanggan_id=1,
            items=[{'barang_id': 1, 'jumlah': 2}],  # total 7000
            bayar=5000,
            user_id=2,
        )
        raise AssertionError('Seharusnya gagal karena pembayaran kurang')
    except ValueError as err:
        assert 'Pembayaran kurang' in str(err)

    assert db.last_conn.rolled_back
    assert not db.last_conn.committed
    assert db.state['barang'][1]['stok'] == 10

    try:
        service.penjualan(
            pelanggan_id=1,
            items=[{'barang_id': 1, 'jumlah': 1}],
            bayar=5000,
            user_id=2,
            catatan=None,  # type: ignore[arg-type]
        )
        raise AssertionError('Seharusnya gagal karena catatan bukan teks')
    except ValueError as err:
        assert 'Catatan' in str(err)


def test_pembelian_multi_item_sukses():
    db = FakeTransaksiDB()
    service = TransaksiService(db)  # type: ignore[arg-type]

    hasil = service.pembelian(
        supplier_id=1,
        items=[
            {'barang_id': 1, 'jumlah': 5},
            {'barang_id': 2, 'jumlah': 4},
        ],
        bayar=30000,
        user_id=1,
        metode_bayar='Transfer',
    )

    tgl = datetime.now().strftime('%Y%m%d')
    assert hasil['no_faktur'] == f'PO-{tgl}-0001'
    assert hasil['grand_total'] == 26000  # (5*2000) + (4*4000)
    assert hasil['kembalian'] == 4000
    assert db.state['barang'][1]['stok'] == 15
    assert db.state['barang'][2]['stok'] == 9
    assert len(db.state['pembelian_details']) == 2
    assert db.last_conn.committed


def test_laporan_repo_riwayat_dan_detail_transaksi():
    class FakeLapCursor:
        def __init__(self):
            self.calls = []
            self.step = 0

        def execute(self, sql, params=None):
            self.calls.append((' '.join(sql.split()), params))

        def fetchall(self):
            return [{'id': 1, 'kode_barang': 'BRG01', 'jumlah': 2}] if len(self.calls) <= 3 else []

        def fetchone(self):
            self.step += 1
            return {'id': 1, 'no_faktur': 'INV-20261207-0001'} if self.step == 1 else None

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    class FakeLapConn:
        def __init__(self, cur):
            self.cur = cur

        def cursor(self):
            return self.cur

        def close(self):
            pass

    class FakeLapDB:
        def __init__(self):
            self.cur = FakeLapCursor()

        def connect(self):
            return FakeLapConn(self.cur)

    db = FakeLapDB()
    repo = LaporanRepository(db)  # type: ignore[arg-type]

    riwayat = repo.riwayat('penjualan')
    assert len(riwayat) == 1
    assert 'penjualan_detail' in db.cur.calls[0][0]

    detail = repo.detail_transaksi('penjualan', 1)
    assert detail is not None
    assert detail['header']['no_faktur'] == 'INV-20261207-0001'
    assert len(detail['items']) == 1

    kosong = repo.detail_transaksi('pembelian', 999)
    assert kosong is None


def test_retur_barang_mengembalikan_stok_dan_validasi_batas():
    db = FakeTransaksiDB()
    service = TransaksiService(db)  # type: ignore[arg-type]

    hasil = service.retur_barang('penjualan', 1, 1, 2, user_id=2, alasan='Rusak')
    assert hasil['nominal_retur'] == 7000
    assert hasil['stok_baru'] == 12
    assert db.state['barang'][1]['stok'] == 12
    assert len(db.state['retur']) == 1

    # Sisa maksimal retur tinggal 1; retur 2 harus ditolak
    try:
        service.retur_barang('penjualan', 1, 1, 2, user_id=2, alasan='Lebih')
        raise AssertionError('Seharusnya gagal melebihi sisa retur')
    except ValueError as err:
        assert 'melebihi sisa' in str(err)


def test_pos_ui_checkout_json_detail_dan_retur_route(monkeypatch):
    class FakeBarangRepo:
        def semua(self, query=''):
            return [{
                'id': 1, 'kode_barang': 'BRG01', 'nama': 'Pulpen',
                'merk': 'Snowman', 'harga_beli': 2000, 'harga_jual': 3500,
                'stok': 10, 'stok_min': 5,
            }]

    class FakeOrangRepo:
        def semua(self, query=''):
            return [{'id': 1, 'nama': 'Pelanggan Umum', 'telepon': '-'}]

    class FakeLapRepo:
        def riwayat(self, jenis):
            return []

        def detail_transaksi(self, jenis, id_transaksi):
            if id_transaksi != 1:
                return None
            return {
                'header': {
                    'id': 1, 'no_faktur': 'INV-20261207-0001', 'tanggal': '2026-12-07',
                    'nama_kasir': 'Kasir Toko', 'nama_orang': 'Pelanggan Umum',
                    'telepon_orang': '-', 'alamat_orang': '-', 'catatan': '',
                    'subtotal': 7000, 'diskon_nominal': 0, 'ppn_nominal': 0,
                    'grand_total': 7000, 'metode_bayar': 'Tunai', 'bayar': 10000, 'kembalian': 3000,
                },
                'items': [{
                    'barang_id': 1, 'kode_barang': 'BRG01', 'nama_barang': 'Pulpen',
                    'jumlah': 2, 'harga_satuan': 3500, 'subtotal': 7000,
                }],
                'retur': [],
            }

    db = FakeTransaksiDB()
    user_repo = FakeUserRepo()
    monkeypatch.setattr(app_module, 'user_repo', user_repo)
    monkeypatch.setattr(app_module, 'auth_service', AuthService(user_repo))  # type: ignore[arg-type]
    monkeypatch.setattr(app_module, 'barang_repo', FakeBarangRepo())
    monkeypatch.setattr(app_module, 'pelanggan_repo', FakeOrangRepo())
    monkeypatch.setattr(app_module, 'supplier_repo', FakeOrangRepo())
    monkeypatch.setattr(app_module, 'laporan_repo', FakeLapRepo())
    monkeypatch.setattr(app_module, 'transaksi', TransaksiService(db))  # type: ignore[arg-type]

    client = app_module.app.test_client()
    client.get('/login')
    with client.session_transaction() as sess:
        csrf = sess['_csrf_token']
    client.post('/login', data={'_csrf_token': csrf, 'username': 'kasir', 'password': 'kasir123'})
    with client.session_transaction() as sess:
        csrf = sess['_csrf_token']

    resp_page = client.get('/transaksi/penjualan')
    html = resp_page.get_data(as_text=True)
    assert resp_page.status_code == 200
    assert 'pos-search' in html
    assert 'pos-mobile-sticky' in html
    assert 'Cetak Struk 80mm (PDF)' in html
    assert 'cartList.innerHTML' not in html
    assert 'Kasir / Penjualan' not in html
    assert 'Riwayat Penjualan Terbaru' not in html
    assert '/transaksi/penjualan/riwayat' in html
    assert 'data-qty-input' in html
    assert 'data-qty-dec' in html
    assert 'data-qty-inc' in html
    assert 'function setQty(' in html
    assert 'window.showToast = function' in html
    assert 'function syncCatalogButtons(' in html
    assert 'function notifyStockAlert(' in html
    assert 'btnInc.disabled = (JENIS === \'penjualan\' && item.jumlah >= item.stok);' in html

    resp_beli = client.get('/transaksi/pembelian')
    html_beli = resp_beli.get_data(as_text=True)
    assert resp_beli.status_code == 200
    assert 'data-qty-input' in html_beli
    assert 'data-qty-dec' in html_beli
    assert 'data-qty-inc' in html_beli

    # Halaman riwayat penjualan & pembelian terpisah
    resp_riwayat_jual = client.get('/transaksi/penjualan/riwayat')
    assert resp_riwayat_jual.status_code == 200
    assert 'Riwayat Penjualan' in resp_riwayat_jual.get_data(as_text=True)

    resp_riwayat_beli = client.get('/transaksi/pembelian/riwayat')
    assert resp_riwayat_beli.status_code == 200
    assert 'Riwayat Pembelian' in resp_riwayat_beli.get_data(as_text=True)

    # Checkout JSON gagal (bayar kurang) -> 400
    resp_fail = client.post(
        '/transaksi/penjualan',
        json={'orang_id': 1, 'items': [{'barang_id': 1, 'jumlah': 2}], 'bayar': 1000},
        headers={'X-CSRF-Token': csrf},
    )
    assert resp_fail.status_code == 400
    assert resp_fail.get_json()['ok'] is False

    # Checkout JSON sukses -> 200
    resp_ok = client.post(
        '/transaksi/penjualan',
        json={'orang_id': 1, 'items': [{'barang_id': 1, 'jumlah': 2}], 'bayar': 10000, 'metode_bayar': 'Tunai'},
        headers={'X-CSRF-Token': csrf},
    )
    assert resp_ok.status_code == 200
    assert resp_ok.get_json()['ok'] is True

    # Detail & retur route
    assert client.get('/transaksi/penjualan/1').status_code == 200
    assert client.get('/transaksi/penjualan/999').status_code == 404
    resp_retur = client.post(
        '/transaksi/penjualan/1/retur',
        data={'_csrf_token': csrf, 'barang_id': '1', 'jumlah': '1', 'alasan': 'Cacat'},
    )
    assert resp_retur.status_code == 302
    assert '/transaksi/penjualan/1' in resp_retur.headers['Location']
