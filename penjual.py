"""Bagian PENJUAL: lihat pesanan masuk, beri estimasi masak & jam ambil, kelola menu."""
from datetime import timedelta
from functools import wraps

from flask import (Blueprint, current_app, flash, jsonify, redirect,
                   render_template, request, session, url_for)

import db

bp = Blueprint("penjual", __name__, url_prefix="/penjual")


def wajib_masuk(fungsi):
    @wraps(fungsi)
    def pembungkus(*args, **kwargs):
        if not session.get("penjual"):
            return redirect(url_for("penjual.masuk", lanjut=request.path))
        return fungsi(*args, **kwargs)
    return pembungkus


@bp.route("/masuk", methods=["GET", "POST"])
def masuk():
    if request.method == "POST":
        if request.form.get("pin") == current_app.config["PENJUAL_PIN"]:
            session["penjual"] = True
            lanjut = request.args.get("lanjut", "")
            return redirect(lanjut if lanjut.startswith("/penjual") else url_for("penjual.dasbor"))
        flash("PIN salah.", "galat")
    return render_template("penjual/masuk.html")


@bp.route("/keluar")
def keluar():
    session.pop("penjual", None)
    flash("Kamu sudah keluar dari halaman penjual.", "info")
    return redirect(url_for("beranda"))


def pesanan_dengan_item(status, urut="dibayar_pada"):
    koneksi = db.get_db()
    hasil = []
    for p in koneksi.execute(f"SELECT * FROM pesanan WHERE status = ? ORDER BY {urut}", (status,)):
        item = koneksi.execute(
            "SELECT i.*, m.waktu_masak FROM item_pesanan i JOIN menu m ON m.id = i.menu_id "
            "WHERE i.pesanan_id = ?",
            (p["id"],),
        ).fetchall()
        saran = max((i["waktu_masak"] for i in item), default=10)
        jam_siap = db.ke_waktu(p["jam_siap"])
        dibayar = db.ke_waktu(p["dibayar_pada"])
        hasil.append({
            "p": p,
            "item": item,
            "saran_menit": saran,
            "jam_siap": jam_siap.strftime("%H:%M") if jam_siap else None,
            "terlambat": bool(jam_siap and db.sekarang() > jam_siap),
            "jam_bayar": dibayar.strftime("%H:%M") if dibayar else None,
        })
    return hasil


@bp.route("/")
@wajib_masuk
def dasbor():
    koneksi = db.get_db()
    awal_hari = db.sekarang().replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
    ringkas = koneksi.execute(
        "SELECT COUNT(*) AS jumlah, COALESCE(SUM(total), 0) AS omzet FROM pesanan "
        "WHERE status = 'selesai' AND diambil_pada >= ?",
        (awal_hari,),
    ).fetchone()
    menunggu_bayar = koneksi.execute(
        "SELECT COUNT(*) FROM pesanan WHERE status = 'menunggu_pembayaran'"
    ).fetchone()[0]
    return render_template(
        "penjual/dasbor.html",
        baru=pesanan_dengan_item("dibayar"),
        dimasak=pesanan_dengan_item("dimasak", "jam_siap"),
        siap=pesanan_dengan_item("siap", "siap_pada"),
        ringkas=ringkas,
        menunggu_bayar=menunggu_bayar,
        jam_sekarang=db.sekarang().strftime("%H:%M"),
    )


def ambil(pesanan_id, status_wajib):
    p = db.get_db().execute("SELECT * FROM pesanan WHERE id = ?", (pesanan_id,)).fetchone()
    if p is None or p["status"] not in status_wajib:
        flash("Status pesanan sudah berubah, halaman dimuat ulang.", "info")
        return None
    return p


def baca_menit():
    menit = request.form.get("menit", type=int)
    if not menit or not 1 <= menit <= 180:
        flash("Estimasi harus antara 1 sampai 180 menit.", "galat")
        return None
    return menit


@bp.post("/pesanan/<int:pesanan_id>/mulai")
@wajib_masuk
def mulai_masak(pesanan_id):
    """Terima pesanan, tentukan estimasi masak -> jam ambil dihitung otomatis."""
    p = ambil(pesanan_id, ("dibayar",))
    menit = baca_menit()
    if p and menit:
        kini = db.sekarang()
        jam_siap = kini + timedelta(minutes=menit)
        koneksi = db.get_db()
        koneksi.execute(
            "UPDATE pesanan SET status = 'dimasak', mulai_masak = ?, estimasi_menit = ?, jam_siap = ? "
            "WHERE id = ?",
            (kini.isoformat(), menit, jam_siap.isoformat(), p["id"]),
        )
        koneksi.commit()
        flash(f"{p['kode']} mulai dimasak — bisa diambil pukul {jam_siap:%H:%M}.", "sukses")
    return redirect(url_for("penjual.dasbor"))


@bp.post("/pesanan/<int:pesanan_id>/ubah-estimasi")
@wajib_masuk
def ubah_estimasi(pesanan_id):
    """Ubah sisa waktu masak, dihitung dari sekarang."""
    p = ambil(pesanan_id, ("dimasak",))
    menit = baca_menit()
    if p and menit:
        kini = db.sekarang()
        jam_siap = kini + timedelta(minutes=menit)
        total_menit = round((jam_siap - db.ke_waktu(p["mulai_masak"])).total_seconds() / 60)
        koneksi = db.get_db()
        koneksi.execute(
            "UPDATE pesanan SET estimasi_menit = ?, jam_siap = ? WHERE id = ?",
            (total_menit, jam_siap.isoformat(), p["id"]),
        )
        koneksi.commit()
        flash(f"Jam ambil {p['kode']} diubah menjadi pukul {jam_siap:%H:%M}.", "info")
    return redirect(url_for("penjual.dasbor"))


@bp.post("/pesanan/<int:pesanan_id>/siap")
@wajib_masuk
def tandai_siap(pesanan_id):
    p = ambil(pesanan_id, ("dimasak",))
    if p:
        koneksi = db.get_db()
        koneksi.execute(
            "UPDATE pesanan SET status = 'siap', siap_pada = ? WHERE id = ?",
            (db.sekarang().isoformat(), p["id"]),
        )
        koneksi.commit()
        flash(f"{p['kode']} siap diambil.", "sukses")
    return redirect(url_for("penjual.dasbor"))


@bp.post("/pesanan/<int:pesanan_id>/diambil")
@wajib_masuk
def tandai_diambil(pesanan_id):
    p = ambil(pesanan_id, ("siap",))
    if p:
        koneksi = db.get_db()
        koneksi.execute(
            "UPDATE pesanan SET status = 'selesai', diambil_pada = ? WHERE id = ?",
            (db.sekarang().isoformat(), p["id"]),
        )
        koneksi.commit()
        flash(f"{p['kode']} sudah diambil {p['nama_pemesan']}.", "sukses")
    return redirect(url_for("penjual.dasbor"))


@bp.post("/pesanan/<int:pesanan_id>/tolak")
@wajib_masuk
def tolak(pesanan_id):
    p = ambil(pesanan_id, ("dibayar",))
    if p:
        koneksi = db.get_db()
        koneksi.execute("UPDATE pesanan SET status = 'dibatalkan' WHERE id = ?", (p["id"],))
        koneksi.commit()
        flash(f"{p['kode']} ditolak. Jangan lupa kembalikan dana ke pembeli.", "info")
    return redirect(url_for("penjual.dasbor"))


@bp.route("/menu")
@wajib_masuk
def kelola_menu():
    daftar = db.get_db().execute("SELECT * FROM menu ORDER BY kategori, nama").fetchall()
    return render_template("penjual/menu.html", daftar=daftar)


@bp.post("/menu/<int:menu_id>/ketersediaan")
@wajib_masuk
def ubah_ketersediaan(menu_id):
    koneksi = db.get_db()
    koneksi.execute("UPDATE menu SET tersedia = 1 - tersedia WHERE id = ?", (menu_id,))
    koneksi.commit()
    return redirect(url_for("penjual.kelola_menu"))


@bp.post("/menu/<int:menu_id>/ubah")
@wajib_masuk
def ubah_menu(menu_id):
    harga = request.form.get("harga", type=int)
    waktu = request.form.get("waktu_masak", type=int)
    if not harga or harga < 0 or not waktu or not 1 <= waktu <= 180:
        flash("Harga dan waktu masak harus diisi dengan benar.", "galat")
    else:
        koneksi = db.get_db()
        koneksi.execute("UPDATE menu SET harga = ?, waktu_masak = ? WHERE id = ?", (harga, waktu, menu_id))
        koneksi.commit()
        flash("Menu diperbarui.", "sukses")
    return redirect(url_for("penjual.kelola_menu"))


@bp.post("/menu/tambah")
@wajib_masuk
def tambah_menu():
    nama = request.form.get("nama", "").strip()
    kategori = request.form.get("kategori", "Makanan")
    deskripsi = request.form.get("deskripsi", "").strip()
    harga = request.form.get("harga", type=int)
    waktu = request.form.get("waktu_masak", type=int) or 10
    if not nama or not harga or harga < 0:
        flash("Nama dan harga menu wajib diisi.", "galat")
    else:
        koneksi = db.get_db()
        koneksi.execute(
            "INSERT INTO menu (nama, kategori, deskripsi, harga, waktu_masak) VALUES (?, ?, ?, ?, ?)",
            (nama[:60], kategori, deskripsi[:160], harga, max(1, min(180, waktu))),
        )
        koneksi.commit()
        flash(f"{nama} ditambahkan ke menu.", "sukses")
    return redirect(url_for("penjual.kelola_menu"))


@bp.route("/api/ringkasan")
@wajib_masuk
def api_ringkasan():
    """Dipakai dasbor untuk memuat ulang otomatis bila ada pesanan baru."""
    baris = db.get_db().execute(
        "SELECT COUNT(*), COALESCE(MAX(id), 0) FROM pesanan WHERE status IN ('dibayar', 'dimasak', 'siap')"
    ).fetchone()
    terakhir_bayar = db.get_db().execute(
        "SELECT COALESCE(MAX(dibayar_pada), '') FROM pesanan"
    ).fetchone()[0]
    return jsonify({"tanda": f"{baris[0]}-{baris[1]}-{terakhir_bayar}"})
