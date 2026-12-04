"""
QRIS SIMULASI.

Modul ini membuat gambar mirip kode QR (SVG) dari data pesanan, khusus untuk
keperluan tugas/demo. Gambar ini BUKAN QRIS sungguhan dan tidak bisa dipindai
untuk membayar. Untuk pembayaran asli, sambungkan ke payment gateway resmi
(misalnya Midtrans atau Xendit) yang menyediakan QRIS dinamis.
"""
import hashlib

UKURAN = 29  # jumlah modul per sisi


def buat_payload(kode, total, nama_kantin):
    return f"SIMULASI-QRIS|{nama_kantin}|{kode}|{total}"


def _bit_acak(payload):
    """Deretan bit yang selalu sama untuk payload yang sama."""
    bit = []
    blok = payload.encode()
    while len(bit) < UKURAN * UKURAN:
        blok = hashlib.sha256(blok).digest()
        for byte in blok:
            bit.extend((byte >> i) & 1 for i in range(8))
    return bit


def _di_penanda(x, y):
    """Apakah (x, y) berada di area tiga kotak penanda di sudut."""
    for ox, oy in ((0, 0), (UKURAN - 7, 0), (0, UKURAN - 7)):
        if ox - 1 <= x <= ox + 7 and oy - 1 <= y <= oy + 7:
            return True
    return False


def _penanda(ox, oy):
    return (
        f'<rect x="{ox}" y="{oy}" width="7" height="7" fill="#1f1b18"/>'
        f'<rect x="{ox + 1}" y="{oy + 1}" width="5" height="5" fill="#fffdf8"/>'
        f'<rect x="{ox + 2}" y="{oy + 2}" width="3" height="3" fill="#1f1b18"/>'
    )


def buat_svg(payload):
    bit = _bit_acak(payload)
    kotak = []
    for y in range(UKURAN):
        for x in range(UKURAN):
            if _di_penanda(x, y):
                continue
            if bit[y * UKURAN + x]:
                kotak.append(f'<rect x="{x}" y="{y}" width="1" height="1"/>')
    penanda = "".join(_penanda(ox, oy) for ox, oy in ((0, 0), (UKURAN - 7, 0), (0, UKURAN - 7)))
    tepi = 2
    sisi = UKURAN + tepi * 2
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-tepi} {-tepi} {sisi} {sisi}" '
        f'shape-rendering="crispEdges" role="img" aria-label="QRIS simulasi">'
        f'<rect x="{-tepi}" y="{-tepi}" width="{sisi}" height="{sisi}" fill="#fffdf8"/>'
        f'<g fill="#1f1b18">{"".join(kotak)}</g>{penanda}</svg>'
    )
