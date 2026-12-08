/* Botón «Mostrar / Ocultar» en cada campo de contraseña (entrar, crear cuenta, nueva contraseña).
   Sin JavaScript el campo sigue funcionando igual, solo que sin el botón. */
(function () {
  var en = (document.documentElement.lang || "es").slice(0, 2) === "en";
  var TEXT = en ? { show: "Show password", hide: "Hide password" }
                : { show: "Mostrar contraseña", hide: "Ocultar contraseña" };
  var EYE = '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false" fill="none" ' +
    'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
    '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>';
  var EYE_OFF = '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false" fill="none" ' +
    'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
    '<path d="M3 3l18 18"/><path d="M10.6 5.1A9.9 9.9 0 0 1 12 5c6.4 0 10 7 10 7a17 17 0 0 1-3.2 4.1"/>' +
    '<path d="M6.6 6.6C3.9 8.4 2 12 2 12s3.6 7 10 7c1.8 0 3.4-.5 4.8-1.3"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/></svg>';

  function setState(input, button, visible) {
    input.type = visible ? "text" : "password";
    button.innerHTML = visible ? EYE_OFF : EYE;
    button.setAttribute("aria-label", visible ? TEXT.hide : TEXT.show);
    button.setAttribute("aria-pressed", visible ? "true" : "false");
    button.title = visible ? TEXT.hide : TEXT.show;
  }

  function enhance(input) {
    if (input.dataset.pwToggle) return;
    input.dataset.pwToggle = "1";
    var wrap = document.createElement("span");
    wrap.className = "pw";
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);
    input.classList.add("pw-input");

    var button = document.createElement("button");
    button.type = "button";  // nunca envía el formulario
    button.className = "pw-toggle";
    if (input.id) button.setAttribute("aria-controls", input.id);
    wrap.appendChild(button);
    setState(input, button, false);

    button.addEventListener("click", function (e) {
      e.preventDefault();
      var start = input.selectionStart, end = input.selectionEnd;
      setState(input, button, input.type === "password");
      input.focus();
      try { input.setSelectionRange(start, end); } catch (err) { /* algunos navegadores no lo permiten */ }
    });
  }

  var inputs = document.querySelectorAll('input[type="password"]');
  for (var i = 0; i < inputs.length; i++) enhance(inputs[i]);

  // Al enviar, la contraseña vuelve a ocultarse: el navegador no la guarda en el historial de formularios.
  document.addEventListener("submit", function (e) {
    var shown = e.target.querySelectorAll("input.pw-input");
    for (var j = 0; j < shown.length; j++) {
      var b = shown[j].parentNode.querySelector(".pw-toggle");
      if (b) setState(shown[j], b, false);
    }
  }, true);
})();
