/* ---------- Avisos FUSK: seguir algo y recibirlo por correo, en cualquier plataforma de la Fundación ----------
   Pieza común, sin dependencias. La persona marca lo que le interesa (queda en su equipo) y deja solo su correo; el
   formulario va a fundacionkent.org (complemento seguimiento/sitio/fusk-avisos-plataformas.php).
   No publicar antes de que ese complemento esté instalado: sin él, el alta no guarda nada.

   Uso:  const avisos = AvisosFUSK({plataforma: 'siwa' | 'femonoe' | 'ysyry', nombre: 'SIWA', contenedor})
   Para que algo se pueda seguir, alcanza con poner en la página:
         <button data-seguir="pais:jamaica" data-rotulo="Jamaica"></button>      (la pieza le pone el texto)
   Claves: pais:<slug> (SIWA) o pais:<ISO3 en minúscula> (FEMÓNOE, Ysyry); tema:<g|s|i> (FEMÓNOE),
   tema:<fenómeno en minúscula> (Ysyry), tema:<categoría con guiones> (SIWA).
   Si la plataforma tiene reglas de contenido (CSP), sumar https://fundacionkent.org a form-action. */
window.AvisosFUSK = cfg => {
  const ALTA = cfg.alta || 'https://fundacionkent.org/wp-admin/admin-ajax.php?action=fusk_avisos_alta';
  const esc = t => String(t ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const CLAVE = 'avisos-fusk:' + cfg.plataforma;
  let marcas = [];
  try { marcas = (JSON.parse(localStorage.getItem(CLAVE)) || []).filter(x => x && x.k && x.t).slice(0, 10); } catch { /* sin almacenamiento, vale la visita */ }
  const guardar = () => { try { localStorage.setItem(CLAVE, JSON.stringify(marcas)); } catch { /* idem */ } };
  const sigue = k => marcas.some(x => x.k === k);

  const estilo = document.createElement('style');
  estilo.textContent = `.av-boton{position:fixed;left:14px;bottom:14px;z-index:60;font:800 12.5px Inter,sans-serif;color:#fff;background:#00121E;border:1px solid #BA66EC;border-radius:99px;padding:9px 15px;cursor:pointer;box-shadow:0 6px 24px rgba(0,0,0,.35)}
.av-caja{position:fixed;left:14px;bottom:62px;z-index:61;width:min(360px,calc(100vw - 28px));max-height:calc(100vh - 90px);overflow-y:auto;box-sizing:border-box;padding:14px;border-radius:16px;border:1px solid rgba(186,102,236,.55);background:#07131E;color:#F9F9F7;font:500 12.5px/1.5 Inter,sans-serif;box-shadow:0 14px 50px rgba(0,0,0,.55)}
.av-caja[hidden],.av-boton[hidden]{display:none}.av-caja h2{margin:0 0 8px;font-size:14px;color:#F9F9F7}.av-caja a{color:#BA66EC}.av-caja p{margin:0 0 9px}
.av-caja input[type=email]{box-sizing:border-box;width:100%;font:500 13px Inter,sans-serif;color:#F9F9F7;background:#00121E;border:1px solid rgba(102,123,137,.75);border-radius:99px;padding:9px 13px;margin:0 0 9px}
.av-caja button{font:700 11.5px Inter,sans-serif;color:#F9F9F7;background:transparent;border:1px solid rgba(186,102,236,.6);border-radius:99px;padding:5px 10px;cursor:pointer}
.av-caja button[type=submit]{background:#8C00E0;border:0;padding:9px 18px;font-size:12.5px}.av-caja .av-nota{font-size:11px;color:#C6C6C5}
[data-seguir]{cursor:pointer}[data-seguir][aria-pressed=true]{background:#8C00E0;color:#fff;border-color:#8C00E0}`;
  document.head.append(estilo);
  const donde = cfg.contenedor || document.body;
  const boton = document.createElement('button');
  boton.type = 'button'; boton.className = 'av-boton';
  const caja = document.createElement('section');
  caja.className = 'av-caja'; caja.hidden = true; caja.setAttribute('role', 'dialog'); caja.setAttribute('aria-label', 'Avisos por correo');
  donde.append(boton, caja);

  function pintar() {
    document.querySelectorAll('[data-seguir]').forEach(b => {
      const esta = sigue(b.dataset.seguir), texto = esta ? `Siguiendo ✓` : `Seguir${b.dataset.rotulo ? ' ' + b.dataset.rotulo : ''}`;
      if (b.textContent !== texto) b.textContent = texto;
      if (b.getAttribute('aria-pressed') !== String(esta)) b.setAttribute('aria-pressed', String(esta));
    });
    const texto = marcas.length ? `✉ Avisos (${marcas.length})` : '✉ Recibir avisos';
    if (boton.textContent !== texto) boton.textContent = texto;
  }
  function dibujar() {
    caja.innerHTML = `<h2>Avisos de ${esc(cfg.nombre)} por correo</h2>
      <p>${marcas.length ? 'Le avisamos cuando haya algo nuevo de:' : 'Toque <b>Seguir</b> en lo que le interese, o pida todas las novedades.'}</p>
      <p>${marcas.map(x => `<button type="button" data-quitar="${esc(x.k)}" aria-label="Dejar de seguir ${esc(x.t)}">${esc(x.t)} ✕</button>`).join(' ')}</p>
      <form method="post" action="${esc(ALTA)}" target="_blank" rel="noopener">
        <input type="hidden" name="plataforma" value="${esc(cfg.plataforma)}"><input type="hidden" name="marcas" value="${esc(JSON.stringify(marcas))}">
        <input name="sitio" hidden tabindex="-1" autocomplete="off" aria-hidden="true">
        <p><label><input type="checkbox" name="todo" value="1"${marcas.length ? '' : ' checked'}> Todas las novedades</label></p>
        <input type="email" name="correo" required placeholder="Su correo" aria-label="Su correo">
        <p><button type="submit">Recibir avisos</button> <button type="button" data-cerrar>Cerrar</button></p></form>
      <p class="av-nota">Gratis, solo pedimos su correo y queda activo en el acto. Lo guardamos para enviarle estos avisos y queda también en el boletín de la Fundación. Puede darse de baja desde cualquier envío. <a href="https://fundacionkent.org/politica-de-privacidad/" target="_blank" rel="noopener">Política de privacidad</a>.</p>`;
  }
  const abrir = () => { dibujar(); caja.hidden = false; boton.hidden = true; };
  const cerrar = () => { caja.hidden = true; boton.hidden = false; };
  function alternar(k, t) {
    if (sigue(k)) marcas = marcas.filter(x => x.k !== k);
    else if (marcas.length < 10) marcas.push({k, t: String(t || k.split(':')[1]).slice(0, 40)});
    else return abrir();
    guardar(); pintar(); if (!caja.hidden) dibujar();
  }
  boton.onclick = abrir;
  caja.addEventListener('click', e => {
    const q = e.target.closest('[data-quitar]');
    if (q) { e.stopPropagation(); alternar(q.dataset.quitar); } else if (e.target.closest('[data-cerrar]')) cerrar();
  });
  document.addEventListener('click', e => {
    const b = e.target.closest?.('[data-seguir]');
    if (b) { e.preventDefault(); alternar(b.dataset.seguir, b.dataset.rotulo); }
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && !caja.hidden) cerrar(); });
  new MutationObserver(pintar).observe(document.body, {childList: true, subtree: true});
  pintar();
  return {abrir, cerrar, alternar, sigue, marcas: () => marcas.slice()};
};
