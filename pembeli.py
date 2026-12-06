"""Bagian PEMBELI: lihat menu, keranjang, checkout, bayar QRIS, pantau pesanan."""
import secrets
from datetime import timedelta

from flask import (Blueprint, current_app, flash, jsonify, redirect,
                   render_template, request, session, url_for)

import db
import qris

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


# ----------------------------------------------------------------- checkout
def buat_kode():
    huruf = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # tanpa O/0/I/1 agar tidak tertukar
    while True:
        kode = "KT-" + "".join(secrets.choice(huruf) for _ in range(4))
        ada = db.get_db().execute("SELECT 1 FROM pesanan WHERE kode = ?", (kode,)).fetchone()
        if not ada:
            return kode


def ambil_pesanan(kode):
    return db.get_db().execute("SELECT * FROM pesanan WHERE kode = ?", (kode.upper(),)).fetchone()


def batas_bayar(pesanan):
    menit = current_app.config["BATAS_BAYAR_MENIT"]
    return db.ke_waktu(pesanan["dibuat_pada"]) + timedelta(minutes=menit)


def cek_kedaluwarsa(pesanan):
    """Batalkan otomatis bila pembayaran melewati batas waktu."""
    if pesanan["status"] == "menunggu_pembayaran" and db.sekarang() > batas_bayar(pesanan):
        koneksi = db.get_db()
        koneksi.execute("UPDATE pesanan SET status = 'dibatalkan' WHERE id = ?", (pesanan["id"],))
        koneksi.commit()
        return ambil_pesanan(pesanan["kode"])
    return pesanan


@bp.post("/checkout")
def checkout():
    item, total = isi_keranjang()
    nama = request.form.get("nama", "").strip()
    catatan = request.form.get("catatan", "").strip()[:200]
    if not item:
        flash("Keranjang masih kosong.", "galat")
        return redirect(url_for("pembeli.menu"))
    if not nama:
        flash("Isi nama pemesan dulu, ya.", "galat")
        return redirect(url_for("pembeli.keranjang"))
    habis = [i["menu"]["nama"] for i in item if not i["menu"]["tersedia"]]
    if habis:
        flash("Menu berikut sudah habis: " + ", ".join(habis) + ". Hapus dulu dari keranjang.", "galat")
        return redirect(url_for("pembeli.keranjang"))

    koneksi = db.get_db()
    kode = buat_kode()
    cur = koneksi.execute(
        "INSERT INTO pesanan (kode, nama_pemesan, catatan, total, dibuat_pada) VALUES (?, ?, ?, ?, ?)",
        (kode, nama[:60], catatan, total, db.sekarang().isoformat()),
    )
    koneksi.executemany(
        "INSERT INTO item_pesanan (pesanan_id, menu_id, nama_menu, harga, jumlah) VALUES (?, ?, ?, ?, ?)",
        [(cur.lastrowid, i["menu"]["id"], i["menu"]["nama"], i["menu"]["harga"], i["jumlah"]) for i in item],
    )
    koneksi.commit()
    simpan_keranjang({})
    session.setdefault("pesanan_saya", []).append(kode)
    session.modified = True
    return redirect(url_for("pembeli.bayar", kode=kode))


# ------------------------------------------------------------- bayar QRIS
@bp.route("/bayar/<kode>")
def bayar(kode):
    pesanan = ambil_pesanan(kode)
    if pesanan is None:
        flash("Kode pesanan tidak ditemukan.", "galat")
        return redirect(url_for("beranda"))
    pesanan = cek_kedaluwarsa(pesanan)
    if pesanan["status"] not in ("menunggu_pembayaran", "dibatalkan"):
        return redirect(url_for("pembeli.status", kode=pesanan["kode"]))
    item = db.get_db().execute(
        "SELECT * FROM item_pesanan WHERE pesanan_id = ?", (pesanan["id"],)
    ).fetchall()
    payload = qris.buat_payload(pesanan["kode"], pesanan["total"], current_app.config["NAMA_KANTIN"])
    return render_template(
        "pembeli/bayar.html",
        pesanan=pesanan,
        item=item,
        svg_qris=qris.buat_svg(payload),
        batas=batas_bayar(pesanan),
    )


@bp.post("/bayar/<kode>/konfirmasi")
def konfirmasi_bayar(kode):
    pesanan = ambil_pesanan(kode)
    if pesanan is None:
        return redirect(url_for("beranda"))
    pesanan = cek_kedaluwarsa(pesanan)
    if pesanan["status"] == "menunggu_pembayaran":
        koneksi = db.get_db()
        koneksi.execute(
            "UPDATE pesanan SET status = 'dibayar', dibayar_pada = ? WHERE id = ?",
            (db.sekarang().isoformat(), pesanan["id"]),
        )
        koneksi.commit()
        flash("Pembayaran QRIS diterima. Pesananmu diteruskan ke penjual.", "sukses")
    elif pesanan["status"] == "dibatalkan":
        flash("Waktu pembayaran sudah habis, pesanan dibatalkan.", "galat")
    return redirect(url_for("pembeli.status", kode=pesanan["kode"]))


@bp.post("/bayar/<kode>/batal")
def batal(kode):
    pesanan = ambil_pesanan(kode)
    if pesanan and pesanan["status"] == "menunggu_pembayaran":
        koneksi = db.get_db()
        koneksi.execute("UPDATE pesanan SET status = 'dibatalkan' WHERE id = ?", (pesanan["id"],))
        koneksi.commit()
        flash("Pesanan dibatalkan.", "info")
    return redirect(url_for("pembeli.menu"))


# ------------------------------------------------- status, tunggu, & ambil
def info_pesanan(pesanan):
    """Ringkasan status yang dipakai halaman status & API (auto-refresh)."""
    koneksi = db.get_db()
    antrean = 0
    perkiraan_awal = None
    if pesanan["status"] in ("dibayar", "dimasak"):
        antrean = koneksi.execute(
            "SELECT COUNT(*) FROM pesanan WHERE status IN ('dibayar', 'dimasak') AND dibayar_pada < ?",
            (pesanan["dibayar_pada"],),
        ).fetchone()[0]
    if pesanan["status"] == "dibayar":
        terlama = koneksi.execute(
            "SELECT MAX(m.waktu_masak) FROM item_pesanan i JOIN menu m ON m.id = i.menu_id "
            "WHERE i.pesanan_id = ?",
            (pesanan["id"],),
        ).fetchone()[0] or 10
        perkiraan_awal = terlama + antrean * 3

    jam_siap = db.ke_waktu(pesanan["jam_siap"])
    sisa_detik = None
    if pesanan["status"] == "dimasak" and jam_siap:
        sisa_detik = max(0, int((jam_siap - db.sekarang()).total_seconds()))
    return {
        "kode": pesanan["kode"],
        "status": pesanan["status"],
        "label": db.STATUS_LABEL[pesanan["status"]],
        "antrean": antrean,
        "perkiraan_awal": perkiraan_awal,
        "estimasi_menit": pesanan["estimasi_menit"],
        "jam_siap": jam_siap.strftime("%H:%M") if jam_siap else None,
        "sisa_detik": sisa_detik,
    }


@bp.route("/pesanan/<kode>")
def status(kode):
    pesanan = ambil_pesanan(kode)
    if pesanan is None:
        flash("Kode pesanan tidak ditemukan.", "galat")
        return redirect(url_for("pembeli.lacak"))
    pesanan = cek_kedaluwarsa(pesanan)
    if pesanan["status"] == "menunggu_pembayaran":
        return redirect(url_for("pembeli.bayar", kode=pesanan["kode"]))
    item = db.get_db().execute(
        "SELECT * FROM item_pesanan WHERE pesanan_id = ?", (pesanan["id"],)
    ).fetchall()
    return render_template("pembeli/status.html", pesanan=pesanan, item=item, info=info_pesanan(pesanan))


@bp.route("/api/pesanan/<kode>")
def api_status(kode):
    pesanan = ambil_pesanan(kode)
    if pesanan is None:
        return jsonify({"galat": "tidak ditemukan"}), 404
    return jsonify(info_pesanan(cek_kedaluwarsa(pesanan)))


@bp.route("/lacak", methods=["GET", "POST"])
def lacak():
    if request.method == "POST":
        kode = request.form.get("kode", "").strip().upper()
        if kode and not kode.startswith("KT-"):
            kode = "KT-" + kode
        if kode and ambil_pesanan(kode):
            return redirect(url_for("pembeli.status", kode=kode))
        flash("Kode pesanan tidak ditemukan. Periksa lagi, ya.", "galat")
    kode_saya = list(reversed(session.get("pesanan_saya", [])))[:5]
    riwayat = [p for p in (ambil_pesanan(k) for k in kode_saya) if p]
    return render_template("pembeli/lacak.html", riwayat=riwayat, label=db.STATUS_LABEL)
