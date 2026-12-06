"""Controller Flask. Semua query master/riwayat diserahkan ke repository."""
from functools import wraps
import json
import os
import secrets
from urllib.parse import urlparse
from flask import Flask, Response, abort, flash, jsonify, redirect, render_template, request, session, url_for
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
auth_service = AuthService(user_repo)
transaksi = TransaksiService(db)
pdf_gen = PdfGenerator()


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
                hasil = transaksi.penjualan(
                    pelanggan_id=orang_id,
                    items=items,
                    bayar=bayar,
                    user_id=user_id,
                    diskon_tipe=diskon_tipe,
                    diskon_nilai=diskon_nilai,
                    ppn_persen=ppn_persen,
                    metode_bayar=metode_bayar,
                    shift_id=session.get('shift_id'),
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
        ppn_default=11.0,
    )


@app.get('/transaksi/<jenis>/riwayat')
@login_required
def riwayat_transaksi(jenis):
    if jenis not in ('pembelian', 'penjualan'):
        abort(404)
    return render_template(
        'transaksi_riwayat.html',
        jenis=jenis,
        riwayat=laporan_repo.riwayat(jenis),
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
    try:
        laporan = laporan_repo.laporan_penjualan(
            periode=periode,
            tanggal_ref=tanggal_ref,
            bulan_ref=bulan_ref,
            tahun_ref=tahun_ref,
        )
    except ValueError as error:
        flash(str(error), 'danger')
        laporan = laporan_repo.laporan_penjualan('harian')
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
