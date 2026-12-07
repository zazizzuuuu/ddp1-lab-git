# Eat at Pacil

Website pemesanan makanan kantin berbasis **Python (Flask)**. Pembeli memesan menu, membayar dengan QRIS, lalu memantau waktu tunggu dan jam pengambilan. Penjual melihat pesanan yang masuk, memberi estimasi waktu masak, dan menentukan pukul berapa makanan bisa diambil.

## Menjalankan di komputer sendiri

Butuh Python 3.9 atau lebih baru. Buka terminal di folder proyek ini, lalu:

```bash
python -m venv venv
# Windows: venv\Scripts\activate   |   macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Buka <http://127.0.0.1:5000>. Halaman penjual ada di <http://127.0.0.1:5000/penjual> (PIN `kantin123`).
Database SQLite dibuat otomatis di folder `instance/`. Hentikan server dengan `Ctrl + C`.

## Fitur

**Bagian pembeli**
- **Pesan menu** — daftar menu per kategori (Makanan, Minuman, Camilan) lengkap dengan harga dan perkiraan waktu masak.
- **Tambah pesanan** — keranjang: tambah, kurangi, hapus item, isi nama dan catatan untuk dapur.
- **Bayar QRIS** — kode QRIS + nominal + hitung mundur batas bayar (10 menit, lewat dari itu pesanan batal otomatis).
- **Waktu menunggu & pick up** — halaman status berisi kode pengambilan, posisi antrean, estimasi masak, jam ambil, dan hitung mundur. Halaman diperbarui otomatis saat penjual mengubah status.
- **Lacak pesanan** — cari pesanan dengan kode `KT-XXXX`.

**Bagian penjual** (`/penjual`, PIN bawaan `kantin123`)
- **Papan dapur** tiga kolom: Pesanan Baru → Sedang Dimasak → Siap Diambil.
- **Estimasi masak** — penjual mengisi menit, sistem menghitung jam ambil otomatis (bisa diubah bila molor).
- Tandai *siap diambil* dan *sudah diambil*, atau tolak pesanan.
- **Kelola menu** — ubah harga & waktu masak, tandai habis/tersedia, tambah menu baru.
- Ringkasan pesanan & omzet hari ini; dasbor memuat ulang otomatis bila ada pesanan baru.

## Alur status pesanan

```
menunggu_pembayaran ──(bayar QRIS)──▶ dibayar ──(penjual isi estimasi)──▶ dimasak
        │                                │                                  │
   (lewat 10 menit / batal)          (ditolak)                       (tandai siap)
        ▼                                ▼                                  ▼
    dibatalkan                       dibatalkan            siap ──(diambil)──▶ selesai
```

## Struktur folder

```
eat-at-pacil/
├── app.py              # membuat aplikasi Flask & mendaftarkan blueprint
├── db.py               # SQLite: skema tabel, data menu awal, helper waktu WIB
├── qris.py             # pembuat gambar QRIS simulasi (SVG)
├── pembeli.py          # blueprint pembeli: menu, keranjang, checkout, bayar, status
├── penjual.py          # blueprint penjual: dasbor dapur, estimasi, kelola menu
├── templates/
│   ├── base.html, beranda.html, 404.html
│   ├── pembeli/        # menu, keranjang, bayar, status, lacak
│   └── penjual/        # masuk, dasbor, menu
└── static/
    ├── css/style.css   # tema classic & elegan
    └── js/             # status.js (pembeli), dapur.js (penjual)
```

## Pengaturan

| Variabel lingkungan | Bawaan | Kegunaan |
|---|---|---|
| `SECRET_KEY` | `ganti-kunci-rahasia-ini` | kunci session Flask (ganti saat deploy) |
| `PENJUAL_PIN` | `kantin123` | PIN masuk halaman penjual |

Untuk mengulang data dari awal, hapus file `instance/kantin.sqlite3` lalu jalankan ulang aplikasi.

## Catatan tentang QRIS

QRIS di aplikasi ini adalah **simulasi** untuk keperluan tugas: gambar QR dibuat dari data pesanan dan tombol *Saya Sudah Bayar* menandai pesanan lunas. Untuk pembayaran sungguhan, fungsi `qris.buat_svg` dan rute `/bayar/<kode>/konfirmasi` diganti dengan QRIS dinamis dari payment gateway resmi (misalnya Midtrans atau Xendit) beserta webhook notifikasi pembayaran.

## Anggota kelompok

| Nama | NPM | Bagian |
|---|---|---|
| Victoria Michaela Halim| 2606860265 | Kerangka proyek Flask & skema database<br>Checkout pesanan & pembayaran QRIS<br>Estimasi waktu masak & jam pengambilan (sisi penjual) |
| Syazani Rasyifa | 2606860233 | Tema desain classic-elegan & data menu awal<br>Halaman status, waktu tunggu, pick up, & lacak pesanan<br>Kelola menu & auto-refresh dasbor penjual<br>Dokumentasi README, halaman 404, & tampilan responsif |
| Azkasya Muthia Ulya | 2606858992 |Halaman menu & keranjang pesanan<br>Login penjual & dasbor pesanan masuk |
