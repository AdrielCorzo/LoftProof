/* Directorio: al elegir país, estado o ciudad se va directo a esa página. Al cambiar de país se olvidan el estado y
   la ciudad; al cambiar de estado, la ciudad. Sin JavaScript funciona igual con el botón «Ver». */
(function () {
  var form = document.querySelector("form[data-autosubmit]");
  if (!form) return;
  var order = ["pais", "estado", "ciudad"];
  form.addEventListener("change", function (e) {
    var at = order.indexOf(e.target.name);
    if (at < 0) return;
    order.slice(at + 1).forEach(function (name) {
      if (form.elements[name]) form.elements[name].value = "";
    });
    form.submit();
  });
})();
