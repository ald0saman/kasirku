"""Service generator PDF menggunakan ReportLab untuk kwitansi Thermal 80mm dan Invoice A4."""
from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

WARNA_PRIMER = colors.HexColor('#0F766E')
WARNA_TEKS = colors.HexColor('#0F172A')
WARNA_SEKUNDER = colors.HexColor('#475569')
WARNA_BORDER = colors.HexColor('#E2E8F0')
WARNA_LATAR = colors.HexColor('#F8FAFC')

TOKO_DEFAULT = {
    'nama_toko': 'Toko Kasir OOP',
    'alamat': '-',
    'telepon': '-',
    'footer_struk': 'Terima kasih telah berbelanja',
}


def _rp(nominal: int | float) -> str:
    return f"Rp {int(nominal):,}"


def _esc(nilai: object) -> str:
    return escape(str(nilai if nilai is not None else ''))


class PdfGenerator:
    """Menghasilkan file PDF kwitansi penjualan dan pembelian dalam format Thermal 80mm dan A4."""

    @staticmethod
    def _validasi_jenis(jenis: str) -> None:
        if jenis not in ('penjualan', 'pembelian'):
            raise ValueError('Jenis transaksi harus penjualan atau pembelian')

    @staticmethod
    def _toko_aman(toko: dict | None) -> dict:
        if not toko:
            return dict(TOKO_DEFAULT)
        return {
            'nama_toko': toko.get('nama_toko') or TOKO_DEFAULT['nama_toko'],
            'alamat': toko.get('alamat') or '-',
            'telepon': toko.get('telepon') or '-',
            'footer_struk': toko.get('footer_struk') or TOKO_DEFAULT['footer_struk'],
        }

    def kwitansi_thermal_80mm(
        self,
        jenis: str,
        header: dict,
        items: list,
        toko: dict | None = None,
    ) -> bytes:
        """Generate PDF struk thermal lebar 80mm dengan teks terbungkus rapi."""
        self._validasi_jenis(jenis)
        info_toko = self._toko_aman(toko)
        tinggi = max(140 * mm, (125 + len(items) * 22) * mm)

        buf = BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=(80 * mm, tinggi),
            leftMargin=4 * mm,
            rightMargin=4 * mm,
            topMargin=5 * mm,
            bottomMargin=5 * mm,
        )

        styles = getSampleStyleSheet()
        s_center_bold = ParagraphStyle(
            'T_CenterBold', parent=styles['Normal'], fontName='Helvetica-Bold',
            fontSize=10, leading=12, alignment=TA_CENTER, textColor=WARNA_TEKS,
        )
        s_center = ParagraphStyle(
            'T_Center', parent=styles['Normal'], fontName='Helvetica',
            fontSize=7.5, leading=9.5, alignment=TA_CENTER, textColor=WARNA_SEKUNDER,
        )
        s_normal = ParagraphStyle(
            'T_Normal', parent=styles['Normal'], fontName='Helvetica',
            fontSize=8, leading=10, alignment=TA_LEFT, textColor=WARNA_TEKS,
        )
        s_right = ParagraphStyle(
            'T_Right', parent=styles['Normal'], fontName='Helvetica',
            fontSize=8, leading=10, alignment=TA_RIGHT, textColor=WARNA_TEKS,
        )
        s_bold_right = ParagraphStyle(
            'T_BoldRight', parent=styles['Normal'], fontName='Helvetica-Bold',
            fontSize=8.5, leading=11, alignment=TA_RIGHT, textColor=WARNA_TEKS,
        )

        elemen = [
            Paragraph(_esc(info_toko['nama_toko']), s_center_bold),
            Paragraph(_esc(info_toko['alamat']), s_center),
            Paragraph(f"Telp: {_esc(info_toko['telepon'])}", s_center),
            Spacer(1, 3 * mm),
            Paragraph(
                'STRUK PENJUALAN' if jenis == 'penjualan' else 'BUKTI PEMBELIAN',
                s_center_bold,
            ),
            Spacer(1, 2 * mm),
        ]

        label_kontak = 'Pelanggan' if jenis == 'penjualan' else 'Supplier'
        meta_rows = [
            [Paragraph('No Faktur', s_normal), Paragraph(_esc(header.get('no_faktur', '-')), s_right)],
            [Paragraph('Tanggal', s_normal), Paragraph(_esc(header.get('tanggal', '-')), s_right)],
            [Paragraph('Kasir', s_normal), Paragraph(_esc(header.get('nama_kasir', '-')), s_right)],
            [Paragraph(label_kontak, s_normal), Paragraph(_esc(header.get('nama_orang', '-')), s_right)],
            [Paragraph('Metode', s_normal), Paragraph(_esc(header.get('metode_bayar', 'Tunai')), s_right)],
        ]
        t_meta = Table(meta_rows, colWidths=[24 * mm, 48 * mm])
        t_meta.setStyle(TableStyle([
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ('TOPPADDING', (0, 0), (-1, -1), 1),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
            ('LINEBELOW', (0, -1), (-1, -1), 0.5, WARNA_BORDER),
        ]))
        elemen.extend([t_meta, Spacer(1, 2 * mm)])

        item_rows = []
        for it in items:
            nama_item = _esc(it.get('nama_barang') or it.get('nama') or '-')
            qty = int(it.get('jumlah', 0))
            harga = int(it.get('harga_satuan', 0))
            sub = int(it.get('subtotal', qty * harga))
            item_rows.append([
                Paragraph(f"<b>{nama_item}</b><br/>{qty} x {_rp(harga)}", s_normal),
                Paragraph(_rp(sub), s_right),
            ])
        if not item_rows:
            item_rows.append([Paragraph('-', s_normal), Paragraph(_rp(0), s_right)])

        t_items = Table(item_rows, colWidths=[46 * mm, 26 * mm])
        t_items.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
            ('LINEBELOW', (0, -1), (-1, -1), 0.5, WARNA_BORDER),
        ]))
        elemen.extend([t_items, Spacer(1, 2 * mm)])

        ringkasan_rows = [
            [Paragraph('Subtotal', s_normal), Paragraph(_rp(header.get('subtotal', 0)), s_right)],
            [Paragraph('Diskon', s_normal), Paragraph(f"- {_rp(header.get('diskon_nominal', 0))}", s_right)],
            [Paragraph('PPN', s_normal), Paragraph(_rp(header.get('ppn_nominal', 0)), s_right)],
            [Paragraph('<b>Grand Total</b>', s_normal), Paragraph(_rp(header.get('grand_total', 0)), s_bold_right)],
            [Paragraph('Bayar', s_normal), Paragraph(_rp(header.get('bayar', 0)), s_right)],
            [Paragraph('Kembalian', s_normal), Paragraph(_rp(header.get('kembalian', 0)), s_right)],
        ]
        t_sum = Table(ringkasan_rows, colWidths=[34 * mm, 38 * mm])
        t_sum.setStyle(TableStyle([
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ('TOPPADDING', (0, 0), (-1, -1), 1.5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 1.5),
            ('LINEABOVE', (0, 3), (-1, 3), 0.5, WARNA_TEKS),
        ]))
        elemen.extend([
            t_sum,
            Spacer(1, 4 * mm),
            Paragraph(_esc(info_toko['footer_struk']), s_center),
        ])

        doc.build(elemen)
        return buf.getvalue()

    def kwitansi_a4(
        self,
        jenis: str,
        header: dict,
        items: list,
        toko: dict | None = None,
    ) -> bytes:
        """Generate PDF Invoice / Nota resmi ukuran A4."""
        self._validasi_jenis(jenis)
        info_toko = self._toko_aman(toko)

        buf = BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=16 * mm,
            rightMargin=16 * mm,
            topMargin=16 * mm,
            bottomMargin=16 * mm,
        )

        styles = getSampleStyleSheet()
        s_title = ParagraphStyle(
            'A4_Title', parent=styles['Normal'], fontName='Helvetica-Bold',
            fontSize=15, leading=18, textColor=WARNA_PRIMER,
        )
        s_subtitle = ParagraphStyle(
            'A4_Sub', parent=styles['Normal'], fontName='Helvetica',
            fontSize=9, leading=12, textColor=WARNA_SEKUNDER,
        )
        s_normal = ParagraphStyle(
            'A4_Normal', parent=styles['Normal'], fontName='Helvetica',
            fontSize=9.5, leading=13, textColor=WARNA_TEKS,
        )
        s_bold = ParagraphStyle(
            'A4_Bold', parent=styles['Normal'], fontName='Helvetica-Bold',
            fontSize=9.5, leading=13, textColor=WARNA_TEKS,
        )
        s_right = ParagraphStyle(
            'A4_Right', parent=styles['Normal'], fontName='Helvetica',
            fontSize=9.5, leading=13, alignment=TA_RIGHT, textColor=WARNA_TEKS,
        )
        s_bold_right = ParagraphStyle(
            'A4_BoldRight', parent=styles['Normal'], fontName='Helvetica-Bold',
            fontSize=10, leading=14, alignment=TA_RIGHT, textColor=WARNA_PRIMER,
        )
        s_th = ParagraphStyle(
            'A4_TH', parent=styles['Normal'], fontName='Helvetica-Bold',
            fontSize=9, leading=12, textColor=colors.white,
        )
        s_th_right = ParagraphStyle(
            'A4_THRight', parent=styles['Normal'], fontName='Helvetica-Bold',
            fontSize=9, leading=12, alignment=TA_RIGHT, textColor=colors.white,
        )

        judul_dok = 'INVOICE PENJUALAN' if jenis == 'penjualan' else 'NOTA PEMBELIAN'
        header_top = Table(
            [[
                Paragraph(
                    f"<b>{_esc(info_toko['nama_toko'])}</b><br/>"
                    f"<font size='9' color='#475569'>{_esc(info_toko['alamat'])}<br/>"
                    f"Telp: {_esc(info_toko['telepon'])}</font>",
                    s_title,
                ),
                Paragraph(
                    f"<b>{judul_dok}</b><br/>"
                    f"<font size='10' color='#0F172A'>{_esc(header.get('no_faktur', '-'))}</font>",
                    ParagraphStyle('A4_DocRight', parent=s_title, alignment=TA_RIGHT, fontSize=13),
                ),
            ]],
            colWidths=[108 * mm, 70 * mm],
        )
        header_top.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ('LINEBELOW', (0, 0), (-1, 0), 1.5, WARNA_PRIMER),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 4 * mm),
        ]))

        label_kontak = 'Pelanggan' if jenis == 'penjualan' else 'Supplier'
        info_table = Table(
            [
                [
                    Paragraph(f"<b>{label_kontak}:</b> {_esc(header.get('nama_orang', '-'))}", s_normal),
                    Paragraph(f"<b>Tanggal:</b> {_esc(header.get('tanggal', '-'))}", s_normal),
                ],
                [
                    Paragraph(f"<b>Telepon:</b> {_esc(header.get('telepon_orang') or '-')}", s_normal),
                    Paragraph(f"<b>Kasir:</b> {_esc(header.get('nama_kasir', '-'))}", s_normal),
                ],
                [
                    Paragraph(f"<b>Alamat:</b> {_esc(header.get('alamat_orang') or '-')}", s_normal),
                    Paragraph(f"<b>Metode Bayar:</b> {_esc(header.get('metode_bayar', 'Tunai'))}", s_normal),
                ],
            ],
            colWidths=[95 * mm, 83 * mm],
        )
        info_table.setStyle(TableStyle([
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))

        tbl_data = [[
            Paragraph('No', s_th),
            Paragraph('Kode', s_th),
            Paragraph('Nama Barang', s_th),
            Paragraph('Qty', s_th_right),
            Paragraph('Harga Satuan', s_th_right),
            Paragraph('Subtotal', s_th_right),
        ]]
        for idx, it in enumerate(items, start=1):
            qty = int(it.get('jumlah', 0))
            harga = int(it.get('harga_satuan', 0))
            sub = int(it.get('subtotal', qty * harga))
            tbl_data.append([
                Paragraph(str(idx), s_normal),
                Paragraph(_esc(it.get('kode_barang', '-')), s_normal),
                Paragraph(_esc(it.get('nama_barang') or it.get('nama') or '-'), s_normal),
                Paragraph(str(qty), s_right),
                Paragraph(_rp(harga), s_right),
                Paragraph(_rp(sub), s_right),
            ])

        t_items = Table(tbl_data, colWidths=[12 * mm, 26 * mm, 66 * mm, 16 * mm, 28 * mm, 30 * mm], repeatRows=1)
        t_items.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), WARNA_PRIMER),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, WARNA_LATAR]),
            ('GRID', (0, 0), (-1, -1), 0.5, WARNA_BORDER),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('LEFTPADDING', (0, 0), (-1, -1), 6),
            ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ]))

        sum_rows = [
            ['', Paragraph('Subtotal', s_normal), Paragraph(_rp(header.get('subtotal', 0)), s_right)],
            ['', Paragraph('Diskon', s_normal), Paragraph(f"- {_rp(header.get('diskon_nominal', 0))}", s_right)],
            ['', Paragraph('PPN', s_normal), Paragraph(_rp(header.get('ppn_nominal', 0)), s_right)],
            ['', Paragraph('<b>Grand Total</b>', s_bold), Paragraph(_rp(header.get('grand_total', 0)), s_bold_right)],
            ['', Paragraph('Bayar', s_normal), Paragraph(_rp(header.get('bayar', 0)), s_right)],
            ['', Paragraph('Kembalian', s_normal), Paragraph(_rp(header.get('kembalian', 0)), s_right)],
        ]
        t_sum = Table(sum_rows, colWidths=[98 * mm, 40 * mm, 40 * mm])
        t_sum.setStyle(TableStyle([
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ('LINEABOVE', (1, 3), (2, 3), 1, WARNA_PRIMER),
            ('LINEBELOW', (1, 3), (2, 3), 0.5, WARNA_BORDER),
        ]))

        elemen = [
            header_top,
            Spacer(1, 5 * mm),
            info_table,
            Spacer(1, 5 * mm),
            t_items,
            Spacer(1, 4 * mm),
            t_sum,
            Spacer(1, 6 * mm),
        ]
        if header.get('catatan'):
            elemen.append(Paragraph(f"<b>Catatan:</b> {_esc(header.get('catatan'))}", s_subtitle))
            elemen.append(Spacer(1, 3 * mm))
        elemen.append(Paragraph(_esc(info_toko['footer_struk']), s_subtitle))

        doc.build(elemen)
        return buf.getvalue()

    def laporan_penjualan_pdf(self, laporan: dict, toko: dict | None = None) -> bytes:
        """Generate PDF Laporan Penjualan periode (Harian/Bulanan/Tahunan) ukuran A4."""
        info_toko = self._toko_aman(toko)
        ringkasan = laporan.get('ringkasan') or {}
        breakdown = laporan.get('breakdown_metode') or []
        transaksi = laporan.get('transaksi') or []
        label_periode = laporan.get('label_periode') or '-'

        buf = BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=14 * mm,
            rightMargin=14 * mm,
            topMargin=14 * mm,
            bottomMargin=14 * mm,
        )

        styles = getSampleStyleSheet()
        s_title = ParagraphStyle(
            'Lap_Title', parent=styles['Normal'], fontName='Helvetica-Bold',
            fontSize=14, leading=17, textColor=WARNA_PRIMER,
        )
        s_sub = ParagraphStyle(
            'Lap_Sub', parent=styles['Normal'], fontName='Helvetica',
            fontSize=8.5, leading=11, textColor=WARNA_SEKUNDER,
        )
        s_section = ParagraphStyle(
            'Lap_Section', parent=styles['Normal'], fontName='Helvetica-Bold',
            fontSize=10, leading=13, textColor=WARNA_TEKS,
        )
        s_normal = ParagraphStyle(
            'Lap_Normal', parent=styles['Normal'], fontName='Helvetica',
            fontSize=8.5, leading=11.5, textColor=WARNA_TEKS,
        )
        s_right = ParagraphStyle(
            'Lap_Right', parent=styles['Normal'], fontName='Helvetica',
            fontSize=8.5, leading=11.5, alignment=TA_RIGHT, textColor=WARNA_TEKS,
        )
        s_bold_right = ParagraphStyle(
            'Lap_BoldRight', parent=styles['Normal'], fontName='Helvetica-Bold',
            fontSize=9, leading=12, alignment=TA_RIGHT, textColor=WARNA_PRIMER,
        )
        s_th = ParagraphStyle(
            'Lap_TH', parent=styles['Normal'], fontName='Helvetica-Bold',
            fontSize=8.5, leading=11, textColor=colors.white,
        )
        s_th_right = ParagraphStyle(
            'Lap_THRight', parent=styles['Normal'], fontName='Helvetica-Bold',
            fontSize=8.5, leading=11, alignment=TA_RIGHT, textColor=colors.white,
        )

        header_top = Table(
            [[
                Paragraph(
                    f"<b>{_esc(info_toko['nama_toko'])}</b><br/>"
                    f"<font size='8.5' color='#475569'>{_esc(info_toko['alamat'])} | Telp: {_esc(info_toko['telepon'])}</font>",
                    s_title,
                ),
                Paragraph(
                    f"<b>LAPORAN PENJUALAN</b><br/>"
                    f"<font size='9' color='#0F172A'>Periode: {_esc(label_periode)}</font>",
                    ParagraphStyle('Lap_RightTitle', parent=s_title, alignment=TA_RIGHT, fontSize=12),
                ),
            ]],
            colWidths=[106 * mm, 76 * mm],
        )
        header_top.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ('LINEBELOW', (0, 0), (-1, 0), 1.5, WARNA_PRIMER),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 3.5 * mm),
        ]))

        kpi_rows = [
            [
                Paragraph('Transaksi', s_th),
                Paragraph('Omzet', s_th_right),
                Paragraph('Diskon', s_th_right),
                Paragraph('PPN', s_th_right),
                Paragraph('HPP', s_th_right),
                Paragraph('Laba Kotor', s_th_right),
            ],
            [
                Paragraph(f"<b>{int(ringkasan.get('total_transaksi', 0))}</b>", s_normal),
                Paragraph(f"<b>{_rp(ringkasan.get('omzet', 0))}</b>", s_right),
                Paragraph(f"<b>{_rp(ringkasan.get('total_diskon', 0))}</b>", s_right),
                Paragraph(f"<b>{_rp(ringkasan.get('total_ppn', 0))}</b>", s_right),
                Paragraph(f"<b>{_rp(ringkasan.get('hpp', 0))}</b>", s_right),
                Paragraph(f"<b>{_rp(ringkasan.get('laba_kotor', 0))}</b>", s_bold_right),
            ],
        ]
        t_kpi = Table(kpi_rows, colWidths=[22 * mm, 34 * mm, 30 * mm, 30 * mm, 33 * mm, 33 * mm])
        t_kpi.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), WARNA_PRIMER),
            ('BACKGROUND', (0, 1), (-1, 1), WARNA_LATAR),
            ('GRID', (0, 0), (-1, -1), 0.5, WARNA_BORDER),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('LEFTPADDING', (0, 0), (-1, -1), 6),
            ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ]))

        elemen = [header_top, Spacer(1, 5 * mm), t_kpi, Spacer(1, 5 * mm)]

        elemen.append(Paragraph('Ringkasan Metode Bayar', s_section))
        elemen.append(Spacer(1, 2 * mm))
        metode_rows = [[
            Paragraph('Metode Bayar', s_th),
            Paragraph('Jumlah Transaksi', s_th_right),
            Paragraph('Total Nominal', s_th_right),
        ]]
        if breakdown:
            for row in breakdown:
                metode_rows.append([
                    Paragraph(_esc(row.get('metode_bayar', '-')), s_normal),
                    Paragraph(str(int(row.get('jumlah_transaksi', 0))), s_right),
                    Paragraph(_rp(row.get('total_nominal', 0)), s_right),
                ])
        else:
            metode_rows.append([Paragraph('-', s_normal), Paragraph('0', s_right), Paragraph(_rp(0), s_right)])

        t_metode = Table(metode_rows, colWidths=[82 * mm, 44 * mm, 56 * mm], repeatRows=1)
        t_metode.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), WARNA_PRIMER),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, WARNA_LATAR]),
            ('GRID', (0, 0), (-1, -1), 0.5, WARNA_BORDER),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('LEFTPADDING', (0, 0), (-1, -1), 6),
            ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ]))
        elemen.extend([t_metode, Spacer(1, 5 * mm)])

        elemen.append(Paragraph('Rincian Transaksi Penjualan', s_section))
        elemen.append(Spacer(1, 2 * mm))
        trx_rows = [[
            Paragraph('No', s_th),
            Paragraph('No Faktur', s_th),
            Paragraph('Tanggal', s_th),
            Paragraph('Pelanggan', s_th),
            Paragraph('Metode', s_th),
            Paragraph('Omzet', s_th_right),
            Paragraph('HPP', s_th_right),
            Paragraph('Laba Kotor', s_th_right),
        ]]
        if transaksi:
            for idx, tr in enumerate(transaksi, start=1):
                trx_rows.append([
                    Paragraph(str(idx), s_normal),
                    Paragraph(_esc(tr.get('no_faktur', '-')), s_normal),
                    Paragraph(_esc(tr.get('tanggal', '-')), s_normal),
                    Paragraph(_esc(tr.get('nama_pelanggan', '-')), s_normal),
                    Paragraph(_esc(tr.get('metode_bayar', '-')), s_normal),
                    Paragraph(_rp(tr.get('grand_total', 0)), s_right),
                    Paragraph(_rp(tr.get('hpp', 0)), s_right),
                    Paragraph(_rp(tr.get('laba_kotor', 0)), s_right),
                ])
        else:
            trx_rows.append([
                Paragraph('Tidak ada transaksi penjualan pada periode yang dipilih.', s_sub),
                '', '', '', '', '', '', '',
            ])

        t_trx = Table(
            trx_rows,
            colWidths=[9 * mm, 29 * mm, 26 * mm, 30 * mm, 16 * mm, 24 * mm, 24 * mm, 24 * mm],
            repeatRows=1,
        )
        trx_style = [
            ('BACKGROUND', (0, 0), (-1, 0), WARNA_PRIMER),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, WARNA_LATAR]),
            ('GRID', (0, 0), (-1, -1), 0.5, WARNA_BORDER),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('LEFTPADDING', (0, 0), (-1, -1), 4),
            ('RIGHTPADDING', (0, 0), (-1, -1), 4),
        ]
        if not transaksi:
            trx_style.append(('SPAN', (0, 1), (-1, 1)))
        t_trx.setStyle(TableStyle(trx_style))
        elemen.append(t_trx)

        doc.build(elemen)
        return buf.getvalue()
