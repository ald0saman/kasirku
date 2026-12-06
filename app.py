"""Controller Flask. Semua query master/riwayat diserahkan ke repository."""
import os
import secrets
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from dotenv import load_dotenv
from pymysql.err import IntegrityError
from database import Database
from models import Barang, Pelanggan, Supplier
from repositories import (
    BarangRepository,
    LaporanRepository,
    PelangganRepository,
    SupplierRepository,
)
from services import TransaksiService

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv('FLASK_SECRET_KEY', 'khusus-lokal-ganti-dengan-kunci-acak')
db = Database()
barang_repo = BarangRepository(db)
pelanggan_repo = PelangganRepository(db)
supplier_repo = SupplierRepository(db)
laporan_repo = LaporanRepository(db)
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
    return {'csrf_token': lambda: session['_csrf_token']}


def buat_barang(form):
    return Barang(
        form['kode_barang'].strip(),
        form['nama'].strip(),
        form['merk'].strip(),
        int(form['harga_beli']),
        int(form['harga_jual']),
        int(form['stok']),
    )


def buat_kontak(form, model):
    return model(
        form.get('nama', '').strip(),
        form.get('telepon', '').strip(),
        form.get('alamat', '').strip(),
    )


@app.get('/')
def index():
    return render_template('index.html', **laporan_repo.dashboard())


@app.route('/masterbarang', methods=['GET', 'POST'])
def masterbarang():
    if request.method == 'POST':
        try:
            barang_repo.simpan(buat_barang(request.form))
            flash('Barang berhasil ditambahkan', 'success')
        except (ValueError, IntegrityError, KeyError) as error:
            flash(f'Gagal menambah barang: {error}', 'danger')
        return redirect(url_for('masterbarang'))
    return render_template('barang.html', barang=barang_repo.semua())


@app.post('/masterbarang/<int:id_barang>/ubah')
def ubah_barang(id_barang):
    try:
        barang_repo.ubah(id_barang, buat_barang(request.form))
        flash('Barang berhasil diperbarui', 'success')
    except (ValueError, IntegrityError, KeyError) as error:
        flash(f'Gagal mengubah barang: {error}', 'danger')
    return redirect(url_for('masterbarang'))


@app.post('/masterbarang/<int:id_barang>/hapus')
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
    return render_template('kontak.html', data=repo.semua(), label=jenis)


@app.route('/masterpelanggan', methods=['GET', 'POST'])
def masterpelanggan():
    return halaman_kontak('pelanggan')


@app.route('/mastersupplier', methods=['GET', 'POST'])
def mastersupplier():
    return halaman_kontak('supplier')


@app.post('/master<jenis>/<int:id_kontak>/ubah')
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
