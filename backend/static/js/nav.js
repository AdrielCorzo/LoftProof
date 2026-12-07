/* Menú de la cuenta: se cierra al tocar fuera o con Escape. Sin esto el menú sigue funcionando (es un <details>). */
(function () {
  var menu = document.querySelector("details.acct");
  if (!menu) return;
  document.addEventListener("click", function (e) {
    if (menu.open && !menu.contains(e.target)) menu.open = false;
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && menu.open) {
      menu.open = false;
      var s = menu.querySelector("summary");
      if (s) s.focus();
    }
  });
})();
