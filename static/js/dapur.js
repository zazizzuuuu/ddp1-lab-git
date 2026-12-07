// Dasbor penjual: muat ulang otomatis bila ada pesanan baru / berubah.
(function () {
  var papan = document.getElementById("papan-dapur");
  if (!papan || !papan.dataset.api) return;
  var tandaAwal = null;

  function cek() {
    // jangan muat ulang saat penjual sedang mengetik estimasi
    var aktif = document.activeElement;
    if (aktif && aktif.tagName === "INPUT") return;
    fetch(papan.dataset.api, { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (tandaAwal === null) tandaAwal = data.tanda;
        else if (data.tanda !== tandaAwal) location.reload();
      })
      .catch(function () {});
  }
  cek();
  setInterval(cek, 10000);
})();
