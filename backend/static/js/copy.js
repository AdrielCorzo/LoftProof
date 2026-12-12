/* Botones «Copiar»: data-copy es el id del campo que se copia y data-done, el texto del botón después de copiar.
   Sin JavaScript el texto sigue en el campo para seleccionarlo a mano. */
(function () {
  document.addEventListener("click", function (event) {
    var button = event.target.closest("[data-copy]");
    var field = button && document.getElementById(button.dataset.copy);
    if (!field) return;
    field.select();
    var done = function () { if (button.dataset.done) button.textContent = button.dataset.done; };
    var fallback = function () { document.execCommand("copy"); done(); };
    if (navigator.clipboard) navigator.clipboard.writeText(field.value).then(done, fallback);
    else fallback();
  });
})();
