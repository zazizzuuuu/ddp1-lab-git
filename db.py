"""Koneksi database SQLite, skema tabel, dan data menu awal."""
import sqlite3
from datetime import datetime, timedelta, timezone

from flask import current_app, g

# Waktu Indonesia Barat (UTC+7). Pakai offset tetap supaya jalan juga di Windows.
WIB = timezone(timedelta(hours=7), "WIB")

STATUS_LABEL = {
    "menunggu_pembayaran": "Menunggu Pembayaran",
    "dibayar": "Menunggu Konfirmasi Penjual",
    "dimasak": "Sedang Dimasak",
    "siap": "Siap Diambil",
    "selesai": "Sudah Diambil",
    "dibatalkan": "Dibatalkan",
}

SKEMA = """
CREATE TABLE IF NOT EXISTS menu (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    nama         TEXT    NOT NULL,
    kategori     TEXT    NOT NULL,
    deskripsi    TEXT    NOT NULL DEFAULT '',
    harga        INTEGER NOT NULL,
    waktu_masak  INTEGER NOT NULL DEFAULT 10,   -- menit
    tersedia     INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS pesanan (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    kode           TEXT    NOT NULL UNIQUE,
    nama_pemesan   TEXT    NOT NULL,
    catatan        TEXT    NOT NULL DEFAULT '',
    total          INTEGER NOT NULL,
    status         TEXT    NOT NULL DEFAULT 'menunggu_pembayaran',
    dibuat_pada    TEXT    NOT NULL,
    dibayar_pada   TEXT,
    mulai_masak    TEXT,
    estimasi_menit INTEGER,
    jam_siap       TEXT,
    siap_pada      TEXT,
    diambil_pada   TEXT
);

CREATE TABLE IF NOT EXISTS item_pesanan (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    pesanan_id  INTEGER NOT NULL REFERENCES pesanan(id),
    menu_id     INTEGER NOT NULL REFERENCES menu(id),
    nama_menu   TEXT    NOT NULL,
    harga       INTEGER NOT NULL,
    jumlah      INTEGER NOT NULL
);
"""

# (nama, kategori, deskripsi, harga, waktu_masak)
MENU_AWAL = [
    ("Nasi Goreng Kampung", "Makanan", "Nasi goreng bumbu terasi, telur mata sapi, kerupuk.", 15000, 10),
    ("Mie Ayam Bakso", "Makanan", "Mie kenyal, ayam kecap manis, dua butir bakso sapi.", 14000, 8),
    ("Ayam Geprek Sambal Bawang", "Makanan", "Ayam krispi digeprek dengan sambal bawang pedas.", 16000, 12),
    ("Soto Ayam Lamongan", "Makanan", "Kuah kuning gurih, koya, suwiran ayam, nasi.", 15000, 7),
    ("Nasi Rames Komplit", "Makanan", "Nasi, sayur, tempe orek, perkedel, dan telur balado.", 13000, 5),
    ("Gado-Gado", "Makanan", "Sayur rebus, lontong, tahu, tempe, saus kacang.", 12000, 8),
    ("Es Teh Manis", "Minuman", "Teh melati diseduh segar.", 4000, 2),
    ("Es Jeruk Peras", "Minuman", "Jeruk peras asli, tanpa sirup.", 6000, 3),
    ("Kopi Susu Gula Aren", "Minuman", "Espresso, susu segar, gula aren cair.", 10000, 4),
    ("Jus Alpukat", "Minuman", "Alpukat mentega dengan susu cokelat.", 12000, 5),
    ("Pisang Goreng", "Camilan", "Lima potong pisang kepok goreng tepung.", 8000, 6),
    ("Tahu Isi", "Camilan", "Empat tahu isi sayur, cabai rawit.", 7000, 5),
    ("Roti Bakar Cokelat Keju", "Camilan", "Roti tebal, mentega, cokelat, keju parut.", 12000, 8),
]


def sekarang():
    """Waktu sekarang dalam WIB."""
    return datetime.now(WIB)


def ke_waktu(teks):
    """Ubah teks ISO dari database menjadi datetime (atau None)."""
    return datetime.fromisoformat(teks) if teks else None


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(e=None):
    koneksi = g.pop("db", None)
    if koneksi is not None:
        koneksi.close()


def init_db():
    koneksi = get_db()
    koneksi.executescript(SKEMA)
    jumlah_menu = koneksi.execute("SELECT COUNT(*) FROM menu").fetchone()[0]
    if jumlah_menu == 0 and MENU_AWAL:
        koneksi.executemany(
            "INSERT INTO menu (nama, kategori, deskripsi, harga, waktu_masak) VALUES (?, ?, ?, ?, ?)",
            MENU_AWAL,
        )
    koneksi.commit()


def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()
