"""Unit tests untuk TransaksiService multi-item atomik dan LaporanRepository."""
from datetime import datetime
from repositories import LaporanRepository
from services import TransaksiService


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
            return [{'id': 1, 'kode_barang': 'BRG01', 'jumlah': 2}]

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
