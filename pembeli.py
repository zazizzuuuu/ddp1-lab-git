"""Bagian PEMBELI: lihat menu, keranjang, checkout, bayar QRIS, pantau pesanan."""

from flask import (Blueprint, current_app, flash, jsonify, redirect,
                   render_template, request, session, url_for)

import db

bp = Blueprint("pembeli", __name__)

URUTAN_KATEGORI = ["Makanan", "Minuman", "Camilan"]


# ---------------------------------------------------------------- keranjang
def ambil_keranjang():
    """Keranjang disimpan di session: {"id_menu": jumlah}."""
    return session.setdefault("keranjang", {})


def simpan_keranjang(keranjang):
    session["keranjang"] = keranjang
    session.modified = True


def isi_keranjang():
    """Kembalikan (daftar item, total) dari keranjang yang sedang aktif."""
    keranjang = ambil_keranjang()
    if not keranjang:
        return [], 0
    tanda = ",".join("?" * len(keranjang))
    baris = db.get_db().execute(
        f"SELECT * FROM menu WHERE id IN ({tanda})", list(keranjang.keys())
    ).fetchall()
    item, total = [], 0
    for m in baris:
        jumlah = keranjang[str(m["id"])]
        subtotal = m["harga"] * jumlah
        total += subtotal
        item.append({"menu": m, "jumlah": jumlah, "subtotal": subtotal})
    return item, total


@bp.app_context_processor
def data_keranjang():
    return {"jumlah_keranjang": sum(session.get("keranjang", {}).values())}


# --------------------------------------------------------------------- menu
@bp.route("/menu")
def menu():
    baris = db.get_db().execute("SELECT * FROM menu ORDER BY nama").fetchall()
    per_kategori = {k: [] for k in URUTAN_KATEGORI}
    for m in baris:
        per_kategori.setdefault(m["kategori"], []).append(m)
    per_kategori = {k: v for k, v in per_kategori.items() if v}
    return render_template("pembeli/menu.html", per_kategori=per_kategori)


@bp.post("/keranjang/tambah/<int:menu_id>")
def tambah(menu_id):
    m = db.get_db().execute("SELECT * FROM menu WHERE id = ?", (menu_id,)).fetchone()
    if m is None or not m["tersedia"]:
        flash("Maaf, menu itu sedang tidak tersedia.", "galat")
        return redirect(url_for("pembeli.menu"))
    jumlah = max(1, min(20, request.form.get("jumlah", 1, type=int) or 1))
    keranjang = ambil_keranjang()
    keranjang[str(menu_id)] = min(20, keranjang.get(str(menu_id), 0) + jumlah)
    simpan_keranjang(keranjang)
    flash(f"{m['nama']} ditambahkan ke pesanan.", "sukses")
    return redirect(url_for("pembeli.menu") + f"#menu-{menu_id}")


@bp.route("/keranjang")
def keranjang():
    item, total = isi_keranjang()
    return render_template("pembeli/keranjang.html", item=item, total=total)


@bp.post("/keranjang/ubah/<int:menu_id>")
def ubah(menu_id):
    keranjang = ambil_keranjang()
    kunci = str(menu_id)
    aksi = request.form.get("aksi")
    if kunci in keranjang:
        if aksi == "tambah":
            keranjang[kunci] = min(20, keranjang[kunci] + 1)
        elif aksi == "kurang":
            keranjang[kunci] -= 1
        elif aksi == "hapus":
            keranjang[kunci] = 0
        if keranjang[kunci] <= 0:
            del keranjang[kunci]
    simpan_keranjang(keranjang)
    return redirect(url_for("pembeli.keranjang"))


