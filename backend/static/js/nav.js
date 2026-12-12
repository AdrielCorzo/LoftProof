/* Menús de la barra (cuenta y menú general): se cierran al tocar fuera o con Escape, y al abrir uno se cierra el otro.
   Sin esto siguen funcionando (son <details>). */
(function () {
  var menus = Array.prototype.slice.call(document.querySelectorAll("details.acct, details.gmenu"));
  if (!menus.length) return;
  menus.forEach(function (menu) {
    menu.addEventListener("toggle", function () {
      if (!menu.open) return;
      menus.forEach(function (other) { if (other !== menu) other.open = false; });
    });
  });
  document.addEventListener("click", function (e) {
    menus.forEach(function (menu) { if (menu.open && !menu.contains(e.target)) menu.open = false; });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    menus.forEach(function (menu) {
      if (!menu.open) return;
      menu.open = false;
      var s = menu.querySelector("summary");
      if (s) s.focus();
    });
  });
})();
