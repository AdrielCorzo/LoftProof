// Buscador instantáneo de la portada del panel. «/» enfoca, Esc limpia, Enter abre el primer resultado.
(function () {
  const q = document.getElementById('lp-q');
  if (!q) return;
  const rows = [...document.querySelectorAll('.lp-row')];
  const cards = [...document.querySelectorAll('#lp-cards .lp-card')];
  const none = document.getElementById('lp-none');
  const fold = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  function apply() {
    const terms = fold(q.value).split(/\s+/).filter(Boolean);
    let shown = 0;
    rows.forEach(r => {
      const hit = terms.every(t => fold(r.dataset.name).includes(t));
      r.hidden = !hit;
      if (hit) shown++;
    });
    cards.forEach(c => { c.hidden = terms.length > 0 && !c.querySelector('.lp-row:not([hidden])'); });
    none.hidden = shown > 0;
  }
  q.addEventListener('input', apply);
  q.addEventListener('keydown', e => {
    if (e.key === 'Escape') { q.value = ''; apply(); q.blur(); }
    if (e.key === 'Enter') { const first = rows.find(r => !r.hidden); if (first) location.href = first.querySelector('a').href; }
  });
  document.addEventListener('keydown', e => {
    if (e.key === '/' && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) { e.preventDefault(); q.focus(); }
  });
})();
