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


