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

