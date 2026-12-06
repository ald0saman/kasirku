"""Controller Flask. Semua query master/riwayat diserahkan ke repository."""
from functools import wraps
import os
import secrets
from urllib.parse import urlparse
from flask import Flask, abort, flash, jsonify, redirect, render_template, request, session, url_for
from dotenv import load_dotenv
from pymysql.err import IntegrityError
from database import Database
from models import Barang, Pelanggan, Supplier, User
from repositories import (
    BarangRepository,
    LaporanRepository,
    PelangganRepository,
    SupplierRepository,
    UserRepository,
)
from services import AuthService, TransaksiService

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
auth_service = AuthService(user_repo)
transaksi = TransaksiService(db)


@app.before_request
def periksa_csrf():
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_hex(32)
    if request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
        token = request.form.get('_csrf_token', '')
        if not secrets.compare_digest(token, session['_csrf_token']):
            abort(400, description='Token formulir tidak valid. Muat ulang halaman.')


@app.context_processor
def helper_template():
    return {
        'csrf_token': lambda: session['_csrf_token'],
        'current_user': {
            'id': session.get('user_id'),
            'username': session.get('username'),
            'nama_lengkap': session.get('nama_lengkap'),
            'role': session.get('role'),
        } if 'user_id' in session else None,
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
            auth_service.buat_user(user, request.form.get('password', ''))
            flash('Pengguna berhasil ditambahkan', 'success')
        except (ValueError, IntegrityError, KeyError) as error:
            flash(f'Gagal menambah pengguna: {error}', 'danger')
        return redirect(url_for('users_page'))
    return render_template('users.html', users=user_repo.semua())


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
            barang_repo.simpan(buat_barang(request.form))
            flash('Barang berhasil ditambahkan', 'success')
        except (ValueError, IntegrityError, KeyError) as error:
            flash(f'Gagal menambah barang: {error}', 'danger')
        return redirect(url_for('masterbarang'))
    q = request.args.get('q', '').strip()
    data_barang = barang_repo.semua(q) if q else barang_repo.semua()
    return render_template('barang.html', barang=data_barang, q=q)


@app.post('/masterbarang/<int:id_barang>/ubah')
@login_required
@role_required('admin')
def ubah_barang(id_barang):
    try:
        barang_repo.ubah(id_barang, buat_barang(request.form))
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
    data_kontak = repo.semua(q) if q else repo.semua()
    return render_template('kontak.html', data=data_kontak, label=jenis, q=q)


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
        try:
            hasil = getattr(transaksi, jenis)(
                int(request.form['orang_id']),
                int(request.form['barang_id']),
                int(request.form['jumlah']),
                int(request.form['bayar']),
            )
            flash(
                f"Berhasil. Total Rp {hasil['total']:,}, "
                f"Kembalian Rp {hasil['kembalian']:,}",
                'success',
            )
        except (ValueError, IntegrityError, KeyError) as error:
            flash(f'Gagal transaksi: {error}', 'danger')
        return redirect(url_for('transaksi_page', jenis=jenis))
    repo_orang = pelanggan_repo if jenis == 'penjualan' else supplier_repo
    return render_template(
        'transaksi.html',
        jenis=jenis,
        orang=repo_orang.semua(),
        barang=barang_repo.semua(),
        riwayat=laporan_repo.riwayat(jenis),
    )


if __name__ == '__main__':
    app.run(debug=os.getenv('FLASK_DEBUG', '0') == '1')
