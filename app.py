"""
Eat at Pacil — aplikasi pemesanan makanan kantin.

Jalankan:
    pip install -r requirements.txt
    python app.py
Lalu buka http://127.0.0.1:5000
"""
import os

from flask import Flask, render_template

import db


def create_app():
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "ganti-kunci-rahasia-ini"),
        DATABASE=os.path.join(app.instance_path, "kantin.sqlite3"),
        PENJUAL_PIN=os.environ.get("PENJUAL_PIN", "kantin123"),
        NAMA_KANTIN="Eat at Pacil",
        BATAS_BAYAR_MENIT=10,
    )
    os.makedirs(app.instance_path, exist_ok=True)
    db.init_app(app)

    from pembeli import bp as pembeli_bp
    app.register_blueprint(pembeli_bp)
    from penjual import bp as penjual_bp
    app.register_blueprint(penjual_bp)

    @app.template_filter("rupiah")
    def rupiah(nilai):
        return "Rp" + f"{int(nilai or 0):,}".replace(",", ".")

    @app.context_processor
    def data_umum():
        return {"nama_kantin": app.config["NAMA_KANTIN"]}

    @app.route("/")
    def beranda():
        return render_template("beranda.html")

    @app.errorhandler(404)
    def tidak_ditemukan(e):
        return render_template("404.html"), 404

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
