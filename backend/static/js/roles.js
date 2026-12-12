/* Portada: vista según quién eres (palomero, dueño de one loft u organizador de club).
   Las pestañas funcionan sin esto (radios + CSS). Aquí solo: abrir la de ?soy=one-loft|club y recordar la elegida. */
(function () {
  var radios = document.querySelectorAll('input[name="soy"]');
  if (!radios.length) return;
  var KEY = "lp-soy";
  function pick(value) {
    for (var i = 0; i < radios.length; i++) {
      if (radios[i].value === value) { radios[i].checked = true; return true; }
    }
    return false;
  }
  var wanted = null;
  try { wanted = new URLSearchParams(window.location.search).get("soy"); } catch (e) { /* navegador antiguo */ }
  if (!wanted || !pick(wanted)) {
    try { var saved = window.localStorage.getItem(KEY); if (saved) pick(saved); } catch (e) { /* sin almacenamiento */ }
  }
  for (var j = 0; j < radios.length; j++) {
    radios[j].addEventListener("change", function (e) {
      try { window.localStorage.setItem(KEY, e.target.value); } catch (err) { /* modo privado */ }
    });
  }
})();
