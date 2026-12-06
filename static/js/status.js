// Halaman status pembeli: hitung mundur waktu masak & cek perubahan status otomatis.
(function () {
  var halaman = document.getElementById("halaman-status");
  if (!halaman) return;

  var sisaEl = document.getElementById("sisa-masak");
  if (sisaEl) {
    var selesai = Date.now() + Number(sisaEl.dataset.detik || 0) * 1000;
    (function tik() {
      var sisa = Math.max(0, Math.floor((selesai - Date.now()) / 1000));
      sisaEl.textContent = sisa === 0
        ? "sebentar lagi"
        : String(Math.floor(sisa / 60)).padStart(2, "0") + ":" + String(sisa % 60).padStart(2, "0");
      if (sisa > 0) setTimeout(tik, 1000);
    })();
  }

  var aktif = ["dibayar", "dimasak", "siap"];
  if (aktif.indexOf(halaman.dataset.status) === -1) return;

  setInterval(function () {
    fetch(halaman.dataset.api, { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (data.status !== halaman.dataset.status || (data.jam_siap || "") !== halaman.dataset.jam) {
          location.reload();
        }
      })
      .catch(function () { /* coba lagi pada putaran berikutnya */ });
  }, 8000);
})();
