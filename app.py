"""Controller Flask. Semua query master/riwayat diserahkan ke repository."""
from datetime import datetime
from functools import wraps
import inspect
import json
import os
import secrets
from urllib.parse import urlparse
from flask import Flask, Response, abort, flash, jsonify, redirect, render_template, request, session, url_for
from dotenv import load_dotenv
from pymysql.err import IntegrityError
from database import Database
from models import Barang, Pelanggan, PengaturanToko, Supplier, User
from repositories import (
    AuditLogRepository,
    BarangRepository,
    LaporanRepository,
    PelangganRepository,
    PengaturanRepository,
    ShiftRepository,
    SupplierRepository,
    TransaksiHoldRepository,
    UserRepository,
)
from services import AuthService, BackupService, ShiftService, TransaksiHoldService, TransaksiService
from pdf_service import PdfGenerator

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv('FLASK_SECRET_KEY', 'khusus-lokal-ganti-dengan-kunci-acak')
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

db = Database()
barang_repo = BarangRepository(db)
pelanggan_repo = PelangganRepository(db)
supplier_repo = SupplierRepository(db)
laporan_repo = LaporanRepository(db)
user_repo = UserRepository(db)
shift_repo = ShiftRepository(db)
audit_repo = AuditLogRepository(db)
pengaturan_repo = PengaturanRepository(db)
auth_service = AuthService(user_repo)
transaksi = TransaksiService(db)
shift_service = ShiftService(db)
backup_service = BackupService(db, pengaturan_repo)
hold_repo = TransaksiHoldRepository(db)
hold_service = TransaksiHoldService(db)
pdf_gen = PdfGenerator()


def _catat_audit(aksi: str, tabel: str, record_id: int | None, detail: str) -> None:
    """Catat aktivitas penting ke audit_logs."""
    audit_repo.catat(session.get('user_id'), aksi, tabel, record_id, detail)


def _shift_aktif_aman() -> dict | None:
    """Ambil shift aktif pengguna saat ini secara aman untuk konteks UI."""
    if 'user_id' not in session:
        return None
    try:
        shift = shift_repo.shift_aktif(int(session['user_id']))
        if shift:
            if session.get('shift_id') != shift['id']:
                session['shift_id'] = shift['id']
        else:
            session.pop('shift_id', None)
        return shift
    except Exception:
        return None


def _ambil_pengaturan_aman() -> dict:
    """Ambil pengaturan toko dengan fallback aman jika DB belum tersedia."""
    try:
        return pengaturan_repo.ambil()
    except Exception:
        return {
            'id': 1,
            'nama_toko': 'KasirKu',
            'alamat': '-',
            'telepon': '-',
            'ppn_default': 11.0,
            'footer_struk': 'Terima kasih telah berbelanja',
        }


@app.before_request
def periksa_csrf():
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_hex(32)
    if request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
        token = request.form.get('_csrf_token') or request.headers.get('X-CSRF-Token', '')
        if not secrets.compare_digest(token, session['_csrf_token']):
            abort(400, description='Token formulir tidak valid. Muat ulang halaman.')


@app.context_processor
def helper_template():
    pengaturan = _ambil_pengaturan_aman()
    nama_toko = str(pengaturan.get('nama_toko') or '').strip() or 'KasirKu'
    return {
        'csrf_token': lambda: session['_csrf_token'],
        'current_user': {
            'id': session.get('user_id'),
            'username': session.get('username'),
            'nama_lengkap': session.get('nama_lengkap'),
            'role': session.get('role'),
        } if 'user_id' in session else None,
        'active_shift': _shift_aktif_aman(),
        'nama_toko': nama_toko,
    }


def _safe_next_url(target: str | None) -> str:
    if target and target.startswith('/') and not target.startswith(('//', '/\\')):
        parsed = urlparse(target)
        if not parsed.scheme and not parsed.netloc:
            return target
    return url_for('index')


def login_required(view_func):
    """Wajibkan pengguna sudah login sebelum mengakses route."""
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login', next=request.path))
        return view_func(*args, **kwargs)

    return wrapper


def role_required(*roles):
    """Batasi akses route hanya untuk role yang diizinkan."""
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(*args, **kwargs):
            if 'user_id' not in session:
                return redirect(url_for('login', next=request.path))
            if session.get('role') not in roles:
                abort(403, description='Anda tidak memiliki izin untuk mengakses halaman ini.')
            return view_func(*args, **kwargs)

        return wrapper

    return decorator


def buat_barang(form):
    return Barang(
        form['kode_barang'].strip(),
        form['nama'].strip(),
        form['merk'].strip(),
        int(form['harga_beli']),
        int(form['harga_jual']),
        int(form['stok']),
        int(form.get('stok_min', 5)),
    )


def buat_kontak(form, model):
    return model(
        form.get('nama', '').strip(),
        form.get('telepon', '').strip(),
        form.get('alamat', '').strip(),
        is_default=(form.get('is_default') == '1'),
    )


@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('index'))
    if request.method == 'POST':
        try:
            user = auth_service.autentikasi(
                request.form.get('username', ''),
                request.form.get('password', ''),
            )
            session.clear()
            session['_csrf_token'] = secrets.token_hex(32)
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['nama_lengkap'] = user['nama_lengkap']
            session['role'] = user['role']
            return redirect(_safe_next_url(request.form.get('next') or request.args.get('next')))
        except ValueError as error:
            flash(str(error), 'danger')
            return render_template('login.html', next_url=request.args.get('next', '')), 401
    return render_template('login.html', next_url=request.args.get('next', ''))


@app.post('/logout')
@login_required
def logout():
    session.clear()
    session['_csrf_token'] = secrets.token_hex(32)
    flash('Anda telah keluar dari sistem.', 'success')
    return redirect(url_for('login'))


@app.route('/users', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def users_page():
    if request.method == 'POST':
        try:
            user = User(
                request.form.get('username', '').strip(),
                request.form.get('nama_lengkap', '').strip(),
                role=request.form.get('role', 'kasir').strip(),
                is_active=True,
            )
            id_baru = auth_service.buat_user(user, request.form.get('password', ''))
            _catat_audit('TAMBAH_USER', 'users', id_baru, f'Tambah pengguna {user.username} ({user.role})')
            flash('Pengguna berhasil ditambahkan', 'success')
        except (ValueError, IntegrityError, KeyError) as error:
            flash(f'Gagal menambah pengguna: {error}', 'danger')
        return redirect(url_for('users_page'))
    log_page = request.args.get('log_page', 1, type=int) or 1
    active_tab = 'audit' if 'log_page' in request.args else 'users'
    try:
        if hasattr(audit_repo, 'daftar_halaman'):
            paginasi_log = audit_repo.daftar_halaman(page=log_page, per_page=25)
            logs = paginasi_log['items']
        else:
            logs = audit_repo.daftar(limit=100)
            paginasi_log = {'items': logs, 'total': len(logs), 'page': 1, 'per_page': 25, 'total_pages': 1}
    except Exception:
        logs = []
        paginasi_log = {'items': [], 'total': 0, 'page': 1, 'per_page': 25, 'total_pages': 1}
    return render_template(
        'users.html',
        users=user_repo.semua(),
        audit_logs=logs,
        paginasi_log=paginasi_log,
        active_tab=active_tab,
    )


@app.post('/users/<int:id_user>/ubah')
@login_required
@role_required('admin')
def ubah_user(id_user):
    try:
        is_active = request.form.get('is_active', '1') == '1'
        if id_user == session.get('user_id') and not is_active:
            raise ValueError('Tidak dapat menonaktifkan akun yang sedang digunakan.')
        user = User(
            request.form.get('username', '').strip(),
            request.form.get('nama_lengkap', '').strip(),
            role=request.form.get('role', 'kasir').strip(),
            is_active=is_active,
        )
        password_baru = request.form.get('password', '').strip() or None
        auth_service.ubah_user(id_user, user, password_baru)
        _catat_audit('UBAH_USER', 'users', id_user, f'Ubah pengguna {user.username} ({user.role}, aktif={is_active})')
        flash('Pengguna berhasil diperbarui', 'success')
    except (ValueError, IntegrityError, KeyError) as error:
        flash(f'Gagal mengubah pengguna: {error}', 'danger')
    return redirect(url_for('users_page'))


@app.post('/users/<int:id_user>/status')
@login_required
@role_required('admin')
def status_user(id_user):
    try:
        is_active = request.form.get('is_active', '1') == '1'
        if id_user == session.get('user_id') and not is_active:
            raise ValueError('Tidak dapat menonaktifkan akun yang sedang digunakan.')
        user_repo.set_aktif(id_user, is_active)
        _catat_audit('STATUS_USER', 'users', id_user, f"Ubah status pengguna id={id_user} menjadi {'aktif' if is_active else 'nonaktif'}")
        flash('Status pengguna berhasil diperbarui', 'success')
    except ValueError as error:
        flash(str(error), 'danger')
    return redirect(url_for('users_page'))


@app.get('/')
@login_required
def index():
    return render_template('index.html', **laporan_repo.dashboard())


@app.get('/api/barang')
@login_required
def api_barang():
    q = request.args.get('q', '').strip()
    daftar = [
        {
            'id': item['id'],
            'kode_barang': item['kode_barang'],
            'nama': item['nama'],
            'merk': item.get('merk', ''),
            'harga_beli': item['harga_beli'],
            'harga_jual': item['harga_jual'],
            'stok': item['stok'],
            'stok_min': item.get('stok_min', 5),
        }
        for item in (barang_repo.semua(q) if q else barang_repo.semua())
    ]
    return jsonify(daftar)


@app.route('/masterbarang', methods=['GET', 'POST'])
@login_required
def masterbarang():
    if request.method == 'POST':
        if session.get('role') != 'admin':
            abort(403, description='Anda tidak memiliki izin untuk mengubah master barang.')
        try:
            barang_baru = buat_barang(request.form)
            barang_repo.simpan(barang_baru)
            _catat_audit('TAMBAH_BARANG', 'masterbarang', None, f'Tambah barang {barang_baru.kode_barang} - {barang_baru.nama}')
            flash('Barang berhasil ditambahkan', 'success')
        except (ValueError, IntegrityError, KeyError) as error:
            flash(f'Gagal menambah barang: {error}', 'danger')
        return redirect(url_for('masterbarang'))
    q = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int) or 1
    if hasattr(barang_repo, 'semua_halaman'):
        paginasi = barang_repo.semua_halaman(q, page=page, per_page=25)
        data_barang = paginasi['items']
    else:
        data_barang = barang_repo.semua(q) if q else barang_repo.semua()
        paginasi = {'items': data_barang, 'total': len(data_barang), 'page': 1, 'per_page': 25, 'total_pages': 1, 'q': q}
    return render_template('barang.html', barang=data_barang, paginasi=paginasi, q=q)


@app.post('/masterbarang/<int:id_barang>/ubah')
@login_required
@role_required('admin')
def ubah_barang(id_barang):
    try:
        barang_ubah = buat_barang(request.form)
        barang_repo.ubah(id_barang, barang_ubah)
        _catat_audit(
            'UBAH_BARANG',
            'masterbarang',
            id_barang,
            f'Ubah barang {barang_ubah.kode_barang} (harga_jual={barang_ubah.harga_jual}, stok={barang_ubah.stok})',
        )
        flash('Barang berhasil diperbarui', 'success')
    except (ValueError, IntegrityError, KeyError) as error:
        flash(f'Gagal mengubah barang: {error}', 'danger')
    return redirect(url_for('masterbarang'))


@app.post('/masterbarang/<int:id_barang>/hapus')
@login_required
@role_required('admin')
def hapus_barang(id_barang):
    try:
        barang_repo.hapus(id_barang)
        _catat_audit('HAPUS_BARANG', 'masterbarang', id_barang, f'Hapus barang id={id_barang}')
        flash('Barang berhasil dihapus', 'success')
    except (ValueError, IntegrityError) as error:
        flash(f'Gagal menghapus barang: {error}', 'danger')
    return redirect(url_for('masterbarang'))


KONTAK = {
    'pelanggan': (pelanggan_repo, Pelanggan),
    'supplier': (supplier_repo, Supplier),
}


def halaman_kontak(jenis):
    repo, model = KONTAK[jenis]
    if request.method == 'POST':
        try:
            repo.simpan(buat_kontak(request.form, model))
            flash(f'{jenis.title()} berhasil ditambahkan', 'success')
        except (ValueError, IntegrityError, KeyError) as error:
            flash(f'Gagal menambah {jenis}: {error}', 'danger')
        return redirect(url_for(f'master{jenis}'))
    q = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int) or 1
    if hasattr(repo, 'semua_halaman'):
        paginasi = repo.semua_halaman(q, page=page, per_page=25)
        data_kontak = paginasi['items']
    else:
        data_kontak = repo.semua(q) if q else repo.semua()
        paginasi = {'items': data_kontak, 'total': len(data_kontak), 'page': 1, 'per_page': 25, 'total_pages': 1, 'q': q}
    return render_template('kontak.html', data=data_kontak, paginasi=paginasi, label=jenis, q=q)


@app.route('/masterpelanggan', methods=['GET', 'POST'])
@login_required
def masterpelanggan():
    return halaman_kontak('pelanggan')


@app.route('/mastersupplier', methods=['GET', 'POST'])
@login_required
def mastersupplier():
    return halaman_kontak('supplier')


@app.post('/master<jenis>/<int:id_kontak>/ubah')
@login_required
@role_required('admin')
def ubah_kontak(jenis, id_kontak):
    if jenis not in KONTAK:
        abort(404)
    repo, model = KONTAK[jenis]
    try:
        repo.ubah(id_kontak, buat_kontak(request.form, model))
        flash(f'{jenis.title()} berhasil diperbarui', 'success')
    except (ValueError, IntegrityError) as error:
        flash(f'Gagal mengubah {jenis}: {error}', 'danger')
    return redirect(url_for(f'master{jenis}'))


@app.post('/master<jenis>/<int:id_kontak>/hapus')
@login_required
@role_required('admin')
def hapus_kontak(jenis, id_kontak):
    if jenis not in KONTAK:
        abort(404)
    repo, _ = KONTAK[jenis]
    try:
        repo.hapus(id_kontak)
        _catat_audit(f'HAPUS_{jenis.upper()}', f'master{jenis}', id_kontak, f'Hapus {jenis} id={id_kontak}')
        flash(f'{jenis.title()} berhasil dihapus', 'success')
    except IntegrityError:
        flash(f'{jenis.title()} masih dipakai dalam transaksi dan tidak dapat dihapus', 'danger')
    except ValueError as error:
        flash(str(error), 'danger')
    return redirect(url_for(f'master{jenis}'))


@app.route('/transaksi/<jenis>', methods=['GET', 'POST'])
@login_required
def transaksi_page(jenis):
    if jenis not in ('pembelian', 'penjualan'):
        abort(404)
    if request.method == 'POST':
        payload = request.get_json(silent=True) if request.is_json else None
        sumber = payload if isinstance(payload, dict) else request.form
        try:
            orang_id = int(sumber['orang_id'])
            bayar = int(sumber['bayar'])
            if isinstance(payload, dict):
                raw_items = payload.get('items', [])
            else:
                raw_items = json.loads(sumber.get('items_json', '[]'))
            items = [
                {'barang_id': int(it['barang_id']), 'jumlah': int(it['jumlah'])}
                for it in raw_items
            ]
            metode_bayar = str(sumber.get('metode_bayar', 'Tunai')).strip() or 'Tunai'
            catatan = str(sumber.get('catatan', '')).strip()
            user_id = int(session['user_id'])

            if jenis == 'penjualan':
                diskon_tipe = str(sumber.get('diskon_tipe', 'nominal')).strip() or 'nominal'
                diskon_nilai = int(sumber.get('diskon_nilai', 0) or 0)
                ppn_aktif = str(sumber.get('ppn_aktif', '0')).lower() in ('1', 'true', 'on', 'yes')
                ppn_persen = float(sumber.get('ppn_persen', 11.0 if ppn_aktif else 0.0) or 0.0)
                if not ppn_aktif and 'ppn_persen' not in sumber:
                    ppn_persen = 0.0
                aktif = _shift_aktif_aman()
                shift_id = aktif['id'] if aktif else None
                hasil = transaksi.penjualan(
                    pelanggan_id=orang_id,
                    items=items,
                    bayar=bayar,
                    user_id=user_id,
                    diskon_tipe=diskon_tipe,
                    diskon_nilai=diskon_nilai,
                    ppn_persen=ppn_persen,
                    metode_bayar=metode_bayar,
                    shift_id=shift_id,
                    catatan=catatan,
                )
            else:
                diskon_nominal = int(sumber.get('diskon_nominal', 0) or 0)
                ppn_nominal = int(sumber.get('ppn_nominal', 0) or 0)
                hasil = transaksi.pembelian(
                    supplier_id=orang_id,
                    items=items,
                    bayar=bayar,
                    user_id=user_id,
                    diskon_nominal=diskon_nominal,
                    ppn_nominal=ppn_nominal,
                    metode_bayar=metode_bayar,
                    catatan=catatan,
                )

            if request.is_json:
                return jsonify({
                    'ok': True,
                    'transaksi': hasil,
                    'detail_url': url_for('transaksi_detail', jenis=jenis, id_transaksi=hasil['id']),
                    'pdf_thermal_url': url_for('transaksi_pdf', jenis=jenis, id_transaksi=hasil['id'], format='thermal'),
                    'pdf_a4_url': url_for('transaksi_pdf', jenis=jenis, id_transaksi=hasil['id'], format='a4'),
                })
            flash(
                f"Transaksi {hasil['no_faktur']} berhasil disimpan. "
                f"Total Rp {hasil['grand_total']:,}, Kembalian Rp {hasil['kembalian']:,}",
                'success',
            )
            return redirect(url_for('transaksi_detail', jenis=jenis, id_transaksi=hasil['id']))
        except (ValueError, IntegrityError, KeyError, TypeError, json.JSONDecodeError) as error:
            if request.is_json:
                return jsonify({'ok': False, 'error': str(error)}), 400
            flash(f'Gagal transaksi: {error}', 'danger')
            return redirect(url_for('transaksi_page', jenis=jenis))

    repo_orang = pelanggan_repo if jenis == 'penjualan' else supplier_repo
    daftar_barang = [
        {
            'id': b['id'],
            'kode_barang': b['kode_barang'],
            'nama': b['nama'],
            'merk': b.get('merk', ''),
            'harga_beli': int(b['harga_beli']),
            'harga_jual': int(b['harga_jual']),
            'stok': int(b['stok']),
            'stok_min': int(b.get('stok_min', 5)),
        }
        for b in barang_repo.semua()
    ]
    return render_template(
        'transaksi.html',
        jenis=jenis,
        orang=repo_orang.semua(),
        barang=daftar_barang,
        ppn_default=float(_ambil_pengaturan_aman().get('ppn_default', 11.0)),
        jumlah_hold=_hitung_hold_aman() if jenis == 'penjualan' else 0,
    )


def _hitung_hold_aman() -> int:
    """Ambil jumlah transaksi tertahan secara aman untuk badge UI."""
    try:
        return int(hold_repo.hitung())
    except Exception:
        return 0


@app.get('/api/transaksi/hold')
@login_required
def api_hold_list():
    items = hold_repo.daftar()
    hasil = []
    for row in items:
        created = row.get('created_at')
        waktu_str = created.strftime('%H:%M') if hasattr(created, 'strftime') else str(created or '')
        hasil.append({
            'id': int(row['id']),
            'label': row.get('label') or f"Antrean #{row['id']}",
            'pelanggan_id': int(row['pelanggan_id']),
            'nama_pelanggan': row.get('nama_pelanggan') or 'Pelanggan Umum',
            'nama_kasir': row.get('nama_kasir') or '',
            'jumlah_item': int(row.get('jumlah_item') or 0),
            'total_qty': int(row.get('total_qty') or 0),
            'estimasi_subtotal': int(row.get('estimasi_subtotal') or 0),
            'diskon_tipe': row.get('diskon_tipe') or 'nominal',
            'diskon_nilai': int(row.get('diskon_nilai') or 0),
            'waktu': waktu_str,
        })
    return jsonify({'ok': True, 'items': hasil, 'total': len(hasil)})


@app.post('/api/transaksi/hold')
@login_required
def api_hold_simpan():
    payload = request.get_json(silent=True) or {}
    try:
        hasil = hold_service.tahan(
            user_id=int(session['user_id']),
            pelanggan_id=int(payload.get('pelanggan_id') or 1),
            items_raw=payload.get('items', []),
            label=str(payload.get('label') or '').strip(),
            diskon_tipe=str(payload.get('diskon_tipe') or 'nominal').strip() or 'nominal',
            diskon_nilai=int(payload.get('diskon_nilai') or 0),
            catatan=str(payload.get('catatan') or '').strip(),
        )
        return jsonify({'ok': True, 'hold': hasil, 'total': _hitung_hold_aman()})
    except (ValueError, IntegrityError, KeyError, TypeError) as error:
        return jsonify({'ok': False, 'error': str(error)}), 400


@app.post('/api/transaksi/hold/<int:hold_id>/lanjut')
@login_required
def api_hold_lanjut(hold_id):
    payload = request.get_json(silent=True) or {}
    keranjang_aktif = payload.get('keranjang_aktif')
    try:
        hasil = hold_service.lanjutkan(
            hold_id=hold_id,
            user_id=int(session['user_id']),
            keranjang_aktif=keranjang_aktif if isinstance(keranjang_aktif, dict) else None,
        )
        return jsonify({'ok': True, 'data': hasil, 'total': _hitung_hold_aman()})
    except (ValueError, IntegrityError, KeyError, TypeError) as error:
        return jsonify({'ok': False, 'error': str(error)}), 400


@app.delete('/api/transaksi/hold/<int:hold_id>')
@login_required
def api_hold_hapus(hold_id):
    try:
        terhapus = hold_repo.hapus(hold_id)
        if not terhapus:
            return jsonify({'ok': False, 'error': 'Transaksi tertahan tidak ditemukan'}), 404
        return jsonify({'ok': True, 'total': _hitung_hold_aman()})
    except ValueError as error:
        return jsonify({'ok': False, 'error': str(error)}), 400


@app.get('/transaksi/<jenis>/riwayat')
@login_required
def riwayat_transaksi(jenis):
    if jenis not in ('pembelian', 'penjualan'):
        abort(404)
    q = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int) or 1
    if hasattr(laporan_repo, 'riwayat_halaman'):
        data = laporan_repo.riwayat_halaman(jenis, q=q, page=page, per_page=25)
    else:
        items = laporan_repo.riwayat(jenis)
        data = {
            'items': items,
            'total': len(items),
            'page': 1,
            'per_page': 25,
            'total_pages': 1,
            'q': q,
        }
    return render_template(
        'transaksi_riwayat.html',
        jenis=jenis,
        riwayat=data['items'],
        paginasi=data,
        q=data['q'],
    )


@app.get('/transaksi/<jenis>/<int:id_transaksi>')
@login_required
def transaksi_detail(jenis, id_transaksi):
    if jenis not in ('pembelian', 'penjualan'):
        abort(404)
    detail = laporan_repo.detail_transaksi(jenis, id_transaksi)
    if detail is None:
        abort(404)
    return render_template(
        'transaksi_detail.html',
        jenis=jenis,
        header=detail['header'],
        items=detail['items'],
        retur_list=detail.get('retur', []),
    )


@app.get('/transaksi/<jenis>/<int:id_transaksi>/pdf')
@login_required
def transaksi_pdf(jenis, id_transaksi):
    if jenis not in ('pembelian', 'penjualan'):
        abort(404)
    fmt = request.args.get('format', 'thermal').lower()
    if fmt not in ('thermal', 'a4'):
        abort(400, description='Format PDF harus thermal atau a4.')
    detail = laporan_repo.detail_transaksi(jenis, id_transaksi)
    if detail is None:
        abort(404)

    toko = laporan_repo.profil_toko() if hasattr(laporan_repo, 'profil_toko') else None
    header = detail['header']
    items = detail['items']
    if fmt == 'a4':
        pdf_bytes = pdf_gen.kwitansi_a4(jenis, header, items, toko=toko)
    else:
        pdf_bytes = pdf_gen.kwitansi_thermal_80mm(jenis, header, items, toko=toko)

    no_faktur = str(header.get('no_faktur') or f'{jenis}-{id_transaksi}')
    return Response(
        pdf_bytes,
        mimetype='application/pdf',
        headers={'Content-Disposition': f'inline; filename="{no_faktur}-{fmt}.pdf"'},
    )


@app.post('/transaksi/<jenis>/<int:id_transaksi>/retur')
@login_required
def retur_transaksi(jenis, id_transaksi):
    if jenis not in ('pembelian', 'penjualan'):
        abort(404)
    try:
        barang_id = int(request.form['barang_id'])
        jumlah = int(request.form['jumlah'])
        alasan = request.form.get('alasan', '').strip()
        hasil = transaksi.retur_barang(
            jenis=jenis,
            referensi_id=id_transaksi,
            barang_id=barang_id,
            jumlah=jumlah,
            user_id=int(session['user_id']),
            alasan=alasan,
        )
        flash(
            f"Retur berhasil dicatat (Nominal Rp {hasil['nominal_retur']:,}). Stok diperbarui.",
            'success',
        )
    except (ValueError, IntegrityError, KeyError, TypeError) as error:
        flash(f'Gagal mencatat retur: {error}', 'danger')
    return redirect(url_for('transaksi_detail', jenis=jenis, id_transaksi=id_transaksi))


@app.get('/shift')
@login_required
def shift_page():
    user_id = int(session['user_id'])
    aktif = shift_repo.shift_aktif(user_id)
    if aktif:
        session['shift_id'] = aktif['id']
    else:
        session.pop('shift_id', None)
    riwayat_user = None if session.get('role') == 'admin' else user_id
    page = request.args.get('page', 1, type=int) or 1
    if hasattr(shift_repo, 'riwayat_halaman'):
        paginasi_shift = shift_repo.riwayat_halaman(user_id=riwayat_user, page=page, per_page=20)
        riwayat = paginasi_shift['items']
    else:
        riwayat = shift_repo.riwayat(user_id=riwayat_user)
        paginasi_shift = {
            'items': riwayat,
            'total': len(riwayat),
            'page': 1,
            'per_page': 20,
            'total_pages': 1,
        }
    shift_ids = [int(s['id']) for s in riwayat]
    transaksi_shift = (
        shift_repo.transaksi_per_shift(shift_ids)
        if hasattr(shift_repo, 'transaksi_per_shift')
        else {}
    )
    return render_template(
        'shift.html',
        shift_aktif=aktif,
        riwayat_shift=riwayat,
        paginasi_shift=paginasi_shift,
        transaksi_shift=transaksi_shift,
        jumlah_hold=_hitung_hold_aman(),
    )


@app.post('/shift/buka')
@login_required
def shift_buka():
    try:
        modal_awal = int(request.form.get('modal_awal', '0') or '0')
        hasil = shift_service.buka_shift(int(session['user_id']), modal_awal)
        session['shift_id'] = hasil['id']
        flash(f"Shift dibuka dengan modal awal Rp {hasil['modal_awal']:,}.", 'success')
    except (ValueError, IntegrityError) as error:
        flash(f'Gagal membuka shift: {error}', 'danger')
    return redirect(url_for('shift_page'))


@app.post('/shift/tutup')
@login_required
def shift_tutup():
    try:
        uang_fisik = int(request.form.get('uang_fisik', '0') or '0')
        catatan = request.form.get('catatan', '').strip()
        hasil = shift_service.tutup_shift(int(session['user_id']), uang_fisik, catatan)
        session.pop('shift_id', None)
        flash(
            f"Shift ditutup. Ekspektasi Rp {hasil['ekspektasi']:,}, Fisik Rp {hasil['uang_fisik']:,}, Selisih Rp {hasil['selisih']:,}.",
            'success' if hasil['selisih'] == 0 else 'warning',
        )
    except (ValueError, IntegrityError) as error:
        flash(f'Gagal menutup shift: {error}', 'danger')
    return redirect(url_for('shift_page'))


@app.route('/pengaturan', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def pengaturan_page():
    if request.method == 'POST':
        try:
            pengaturan = PengaturanToko(
                nama_toko=request.form.get('nama_toko', '').strip(),
                alamat=request.form.get('alamat', '').strip(),
                telepon=request.form.get('telepon', '').strip(),
                ppn_default=float(request.form.get('ppn_default', '0') or '0'),
                footer_struk=request.form.get('footer_struk', '').strip(),
            )
            pengaturan_repo.simpan(pengaturan)
            _catat_audit(
                'UBAH_PENGATURAN',
                'pengaturan_toko',
                1,
                f'Ubah profil toko {pengaturan.nama_toko} (PPN {pengaturan.ppn_default}%)',
            )
            flash('Pengaturan toko berhasil disimpan', 'success')
        except (ValueError, IntegrityError) as error:
            flash(f'Gagal menyimpan pengaturan: {error}', 'danger')
        return redirect(url_for('pengaturan_page'))
    ringkasan_data = {'total_transaksi': 0, 'transaksi_terakhir': None}
    if hasattr(pengaturan_repo, 'ringkasan_data_terkini'):
        try:
            ringkasan_data = pengaturan_repo.ringkasan_data_terkini()
        except Exception:
            pass
    return render_template(
        'pengaturan.html',
        toko=pengaturan_repo.ambil(),
        ringkasan_data=ringkasan_data,
        cadangan_darurat=session.get('cadangan_darurat_terakhir'),
    )


@app.get('/pengaturan/backup')
@login_required
@role_required('admin')
def pengaturan_backup():
    sql_dump = pengaturan_repo.ekspor_sql()
    _catat_audit('BACKUP_SQL', 'pengaturan_toko', 1, 'Unduh data cadangan toko')
    nama_file = f"cadangan-kasirku-{datetime.now().strftime('%Y-%m-%d_%H-%M')}.sql"
    return Response(
        sql_dump,
        mimetype='application/sql',
        headers={'Content-Disposition': f'attachment; filename="{nama_file}"'},
    )


@app.post('/pengaturan/pulihkan')
@login_required
@role_required('admin')
def pengaturan_pulihkan():
    password = request.form.get('password_konfirmasi', '')
    file_cadangan = request.files.get('file_cadangan')
    try:
        auth_service.autentikasi(session.get('username', ''), password)
    except ValueError:
        flash('Password Admin tidak sesuai. Pemulihan dibatalkan.', 'danger')
        return redirect(url_for('pengaturan_page'))

    if file_cadangan is None or not (file_cadangan.filename or '').strip():
        flash('Pilih file cadangan terlebih dahulu.', 'danger')
        return redirect(url_for('pengaturan_page'))

    if not file_cadangan.filename.lower().endswith('.sql'):
        flash('Format file tidak didukung. Gunakan file cadangan yang diunduh dari KasirKu.', 'danger')
        return redirect(url_for('pengaturan_page'))

    raw_bytes = file_cadangan.read(BackupService.MAX_BYTES + 1)
    if len(raw_bytes) > BackupService.MAX_BYTES:
        flash('Ukuran file cadangan melebihi batas maksimal 15 MB.', 'danger')
        return redirect(url_for('pengaturan_page'))

    try:
        isi_teks = raw_bytes.decode('utf-8')
        hasil = backup_service.pulihkan(isi_teks, int(session['user_id']))
        session['cadangan_darurat_terakhir'] = hasil['file_darurat']
        flash(
            f"Data toko berhasil dipulihkan ke kondisi cadangan ({hasil['tanggal_cadangan']}). "
            'Salinan data sebelumnya telah disimpan otomatis sebagai pengaman.',
            'success',
        )
    except (UnicodeDecodeError, ValueError) as error:
        flash(f'Gagal memulihkan data: {error}', 'danger')
    return redirect(url_for('pengaturan_page'))


@app.get('/pengaturan/cadangan-darurat')
@login_required
@role_required('admin')
def pengaturan_cadangan_darurat():
    nama_file = os.path.basename(str(session.get('cadangan_darurat_terakhir') or ''))
    if not nama_file or not nama_file.startswith('auto_sebelum_pulihkan_') or not nama_file.endswith('.sql'):
        flash('Tidak ada salinan data darurat pada sesi ini.', 'warning')
        return redirect(url_for('pengaturan_page'))
    path_file = os.path.join(backup_service.backup_dir, nama_file)
    if not os.path.isfile(path_file):
        flash('File salinan darurat tidak ditemukan.', 'warning')
        return redirect(url_for('pengaturan_page'))
    with open(path_file, 'r', encoding='utf-8') as f:
        isi = f.read()
    return Response(
        isi,
        mimetype='application/sql',
        headers={'Content-Disposition': f'attachment; filename="{nama_file}"'},
    )


def _ambil_filter_laporan() -> tuple[str, str | None, str | None, str | None]:
    periode = (request.args.get('periode') or 'harian').strip().lower()
    tanggal_ref = (request.args.get('tanggal_ref') or '').strip() or None
    bulan_ref = (request.args.get('bulan_ref') or '').strip() or None
    tahun_ref = (request.args.get('tahun_ref') or '').strip() or None
    return periode, tanggal_ref, bulan_ref, tahun_ref


@app.get('/laporan')
@login_required
@role_required('admin')
def laporan_page():
    periode, tanggal_ref, bulan_ref, tahun_ref = _ambil_filter_laporan()
    page = request.args.get('page', 1, type=int) or 1
    terima_page = 'page' in inspect.signature(laporan_repo.laporan_penjualan).parameters
    kwargs = {'page': page, 'per_page': 25} if terima_page else {}
    try:
        laporan = laporan_repo.laporan_penjualan(
            periode=periode,
            tanggal_ref=tanggal_ref,
            bulan_ref=bulan_ref,
            tahun_ref=tahun_ref,
            **kwargs,
        )
    except ValueError as error:
        flash(str(error), 'danger')
        laporan = laporan_repo.laporan_penjualan('harian', **kwargs)
    return render_template('laporan.html', laporan=laporan)


@app.get('/laporan/pdf')
@login_required
@role_required('admin')
def laporan_pdf():
    periode, tanggal_ref, bulan_ref, tahun_ref = _ambil_filter_laporan()
    try:
        laporan = laporan_repo.laporan_penjualan(
            periode=periode,
            tanggal_ref=tanggal_ref,
            bulan_ref=bulan_ref,
            tahun_ref=tahun_ref,
        )
    except ValueError as error:
        abort(400, description=str(error))

    if laporan['ringkasan']['total_transaksi'] == 0:
        abort(400, description='Tidak ada data untuk diekspor.')

    toko = laporan_repo.profil_toko() if hasattr(laporan_repo, 'profil_toko') else None
    pdf_bytes = pdf_gen.laporan_penjualan_pdf(laporan, toko=toko)
    return Response(
        pdf_bytes,
        mimetype='application/pdf',
        headers={
            'Content-Disposition': f'attachment; filename="laporan-penjualan-{laporan["periode"]}.pdf"'
        },
    )


if __name__ == '__main__':
    app.run(debug=os.getenv('FLASK_DEBUG', '0') == '1')
