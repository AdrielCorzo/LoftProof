/* Buscador de la página «Regiones»: esconde los países que no coinciden. Sin JavaScript se ven todos. */
(function () {
  var input = document.querySelector("[data-region-filter]");
  if (!input) return;
  var items = document.querySelectorAll("[data-region-name]");
  var groups = document.querySelectorAll("[data-region-group]");
  var empty = document.querySelector("[data-region-empty]");
  function plain(text) {
    return text.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }
  input.addEventListener("input", function () {
    var wanted = plain(input.value.trim());
    var shown = 0;
    items.forEach(function (li) {
      var match = !wanted || plain(li.getAttribute("data-region-name")).indexOf(wanted) !== -1;
      li.hidden = !match;
      if (match) shown += 1;
    });
    groups.forEach(function (group) {
      group.hidden = !group.querySelector("[data-region-name]:not([hidden])");
    });
    if (empty) empty.hidden = shown > 0;
  });
})();
