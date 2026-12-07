/* Cuenta atrás hasta el cierre de declaraciones. Sin JavaScript se queda el texto con los días que pone el servidor. */
(function () {
  var items = document.querySelectorAll("[data-countdown]");
  if (!items.length) return;
  function paint() {
    var now = Date.now();
    items.forEach(function (el) {
      var left = Date.parse(el.getAttribute("data-countdown")) - now;
      if (isNaN(left)) return;
      if (left <= 0) {
        el.textContent = el.getAttribute("data-done");
        return;
      }
      var minutes = Math.floor(left / 60000);
      var days = Math.floor(minutes / 1440);
      var hours = Math.floor((minutes % 1440) / 60);
      var unit = days === 1 ? el.getAttribute("data-day") : el.getAttribute("data-days");
      el.textContent = days + " " + unit + " · " + hours + " " +
        el.getAttribute("data-hours") + " · " + (minutes % 60) + " " + el.getAttribute("data-minutes");
    });
  }
  paint();
  setInterval(paint, 30000);
})();
