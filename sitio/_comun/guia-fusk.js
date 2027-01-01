/* ---------- Guía FUSK: el ayudante de navegación de las plataformas de la Fundación ----------
   Pieza común, sin dependencias y sin costo: entiende el pedido con reglas, lleva a la pantalla y responde solo con
   los datos que la plataforma le entrega. Nunca inventa: si no entiende, lo dice y ofrece caminos.
   Trae además un reconocedor propio (GuiaFUSKAprender) que entiende pedidos escritos de otra forma o con errores:
   corre en cualquier teléfono y navegador, sin descargar nada, sin clave y sin costo.

   Uso:  GuiaFUSK({nombre, saludo, sugerencias: [texto], contenedor, antesDeAbrir,
                   responder(pedido, orden, recordado) -> {texto, datos: [texto], acciones: [[rótulo, función, clave]], aprender},
                   otras(pedido, orden, todas) -> [[rótulo, función, clave]],  // opciones para "No era lo que buscaba"; todas: la lista entera
                   buzon(pedido) -> promesa})                              // opcional: avisar a la Fundación
   "texto" y "datos" son HTML armado por la plataforma, con lo ajeno ya escapado.
   Aprende en el equipo de cada persona: si elige una opción tras una duda o una corrección, la próxima vez ese pedido
   (o uno casi igual) va a lo que eligió. Nada de esto sale del equipo. */
/* reconocedor propio: compara el pedido con ejemplos, por trozos de palabras, así tolera errores de tipeo.
   Aprende en el momento, pesa nada, corre en cualquier navegador y no inventa: solo elige entre lo que ya existe. */
window.GuiaFUSKAprender = ejemplos => {
  const limpio = t => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9ñ]+/g, ' ').trim();
  const trozos = t => { const c = {}; limpio(t).split(' ').filter(Boolean).forEach(p => { const q = `^${p}$`; c['p:' + p] = (c['p:' + p] || 0) + 2; for (let n = 3; n <= 4; n++) for (let i = 0; i + n <= q.length; i++) { const g = q.slice(i, i + n); c[g] = (c[g] || 0) + 1; } }); return c; };
  const casos = Object.entries(ejemplos).flatMap(([k, l]) => l.map(t => ({k, v: trozos(t)}))), en = {};
  casos.forEach(c => Object.keys(c.v).forEach(g => en[g] = (en[g] || 0) + 1));
  const pesar = v => { let s = 0; const r = {}; for (const g in v) { const w = v[g] * Math.log(1 + casos.length / (1 + (en[g] || 0))); r[g] = w; s += w * w; } const n = Math.sqrt(s) || 1; for (const g in r) r[g] /= n; return r; };
  casos.forEach(c => c.v = pesar(c.v));
  return texto => {
    const q = pesar(trozos(texto)), mejor = {};
    casos.forEach(c => { let s = 0; for (const g in q) if (c.v[g]) s += q[g] * c.v[g]; if (s > (mejor[c.k] || 0)) mejor[c.k] = s; });
    const [k, puntos] = Object.entries(mejor).sort((a, b) => b[1] - a[1])[0] || [null, 0];
    return {k, puntos};
  };
};
/* IA propia: se enciende sola al abrir la guía y se puede apagar. Es un modelo chico y libre (multilingual-e5-small, licencia MIT) que corre en el equipo de quien
   visita. No redacta: entiende el pedido y elige entre lo que la plataforma ya tiene. Nada de lo que se escribe sale del
   equipo. La primera vez baja unos 165 MB y quedan guardados; si el equipo no puede, sigue el ayudante de reglas. */
window.GuiaFUSKIA = ({ejemplos, modelo = 'Xenova/multilingual-e5-small', biblioteca = 'https://cdn.jsdelivr.net/npm/@huggingface/transformers@4.4.0/dist/transformers.min.js'}) => {
  let sacar = null, casos = null, cargando = null;
  const leer = () => { try { return localStorage.getItem('gf-ia'); } catch { return null; } };
  const dejar = v => { try { localStorage.setItem('gf-ia', v); } catch { /* sin almacenamiento, se pregunta cada vez */ } };
  const limpio = t => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[¿?¡!.,;:]/g, ' ').replace(/\s+/g, ' ').trim();
  const vector = async t => (await sacar('query: ' + limpio(t), {pooling: 'mean', normalize: true})).data;
  /* deja que la pantalla respire mientras la IA se prepara (no usa temporizadores: en segundo plano se frenan) */
  const respirar = () => new Promise(listo => { const c = new MessageChannel(); c.port1.onmessage = () => { c.port1.close(); listo(); }; c.port2.postMessage(0); });
  let corte = null;
  async function cargar(avance, senal) {
    /* si la carga se corta (se cerró la pestaña o faltó memoria) queda la marca: se reintenta una vez y no más */
    dejar(leer() === 'cargando' ? 'cargando2' : 'cargando');
    try {
      const {pipeline, env} = await import(biblioteca);
      env.allowLocalModels = false;
      env.fetch = (u, o) => fetch(u, {...o, signal: senal});          /* así "Apagar" corta la descarga en el momento */
      const listo = await pipeline('feature-extraction', modelo, {dtype: 'int8', device: 'wasm',
        progress_callback: p => { if (!senal.aborted && p.status === 'progress' && /\.onnx$/.test(p.file)) avance?.(Math.round(p.progress)); }});
      if (senal.aborted) return;
      sacar = listo;
      const listos = [];
      for (const [k, l] of Object.entries(ejemplos)) for (const e of l) { const v = await vector(e); if (senal.aborted) return; listos.push({k, v}); await respirar(); }
      casos = listos; dejar('si');
    } catch (e) { if (senal.aborted) return; sacar = casos = null; dejar('fallo'); throw e; }     /* apagarla no es una falla */
  }
  return {
    puede: () => typeof WebAssembly === 'object' && (navigator.deviceMemory || 8) >= 4,
    lista: () => !!casos,
    antes: leer,
    encender: avance => {
      if (!cargando) { corte = new AbortController(); const esta = cargar(avance, corte.signal).finally(() => { if (cargando === esta) cargando = null; }); cargando = esta; }
      return cargando;
    },
    apagar: () => { corte?.abort(); cargando = sacar = casos = null; dejar('no'); },
    /* sola, salvo que la hayan apagado, que ya haya fallado o que el equipo pida ahorrar datos */
    sola() { const a = leer(); return this.puede() && !casos && (a === 'si' || ((a === null || a === 'cargando') && !navigator.connection?.saveData)); },
    /* los temas, del más parecido al menos parecido */
    async ordenar(texto) {
      const q = await vector(texto), mejor = {};
      for (const c of casos) { let s = 0; for (let i = 0; i < q.length; i++) s += q[i] * c.v[i]; if (s > (mejor[c.k] ?? -1)) mejor[c.k] = s; }
      return Object.entries(mejor).filter(([k]) => k !== 'otro').map(([k, puntos]) => ({k, puntos})).sort((a, b) => b.puntos - a.puntos);
    }
  };
};
window.GuiaFUSK = cfg => {
  const esc = t => String(t ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const estilo = document.createElement('style');
  estilo.textContent = `.gf-boton{position:absolute;right:14px;bottom:96px;z-index:7;display:flex;align-items:center;gap:8px;font:800 12.5px Inter,sans-serif;color:#fff;background:#8C00E0;border:1px solid #BA66EC;border-radius:99px;padding:9px 16px;cursor:pointer;pointer-events:auto;box-shadow:0 6px 24px rgba(0,0,0,.45)}
.gf-caja{position:absolute;right:14px;bottom:74px;z-index:12;display:flex;flex-direction:column;width:360px;height:min(520px,calc(100% - 150px));border-radius:18px;border:1px solid rgba(186,102,236,.55);background:rgba(7,19,30,.98);color:#F9F9F7;font:500 12.5px/1.45 Inter,sans-serif;pointer-events:auto;box-shadow:0 14px 50px rgba(0,0,0,.55)}
.gf-caja[hidden],.gf-boton[hidden]{display:none}
.gf-cab{display:flex;align-items:center;gap:8px;padding:10px 12px;border-bottom:1px solid rgba(198,198,197,.2)}.gf-cab b{flex:1;font-size:13px}
.gf-cab button{font:700 11px Inter,sans-serif;color:#F9F9F7;background:transparent;border:1px solid rgba(102,123,137,.75);border-radius:99px;padding:4px 9px;cursor:pointer}
.gf-hilo{flex:1;overflow-y:auto;padding:12px;scrollbar-width:thin;scrollbar-color:rgba(186,102,236,.55) transparent;user-select:text}
.gf-m{margin:0 0 10px}.gf-m.yo{margin-left:40px;background:#8C00E0;border-radius:12px 12px 2px 12px;padding:7px 11px}
.gf-m ul{margin:6px 0 0;padding:0 0 0 16px}.gf-m li{margin:0 0 4px}.gf-m a{color:#BA66EC}.gf-m small{display:block;color:#C6C6C5;font-size:10.5px;margin-top:5px}
.gf-ac{display:flex;flex-wrap:wrap;gap:5px;margin-top:8px}.gf-ac button{font:700 11px Inter,sans-serif;color:#F9F9F7;background:rgba(0,18,30,.7);border:1px solid rgba(186,102,236,.6);border-radius:99px;padding:5px 10px;cursor:pointer}.gf-ac button:hover{background:rgba(186,102,236,.25)}
.gf-pie{display:flex;gap:6px;padding:10px;border-top:1px solid rgba(198,198,197,.2)}.gf-pie input{flex:1;min-width:0;font:500 13px Inter,sans-serif;color:#F9F9F7;background:#00121E;border:1px solid rgba(102,123,137,.75);border-radius:99px;padding:8px 13px}
.gf-pie button{font:800 13px Inter,sans-serif;color:#fff;background:#8C00E0;border:0;border-radius:99px;padding:0 14px;cursor:pointer}
.gf-ia{display:flex;align-items:center;gap:8px;padding:7px 12px;border-bottom:1px solid rgba(198,198,197,.2);font-size:11px;color:#C6C6C5}.gf-ia[hidden]{display:none}.gf-ia span{flex:1}
.gf-mal{display:block;margin-top:8px;padding:0;font:500 11px Inter,sans-serif;color:#C6C6C5;background:none;border:0;text-decoration:underline;cursor:pointer}
.gf-ia button{font:700 11px Inter,sans-serif;color:#fff;background:#8C00E0;border:0;border-radius:99px;padding:5px 11px;cursor:pointer;white-space:nowrap}
@media (max-width:819px){.gf-boton{right:auto;left:12px;top:178px;bottom:auto;padding:0;width:34px;height:34px;justify-content:center}.gf-boton span{display:none}.gf-caja{left:8px;right:8px;bottom:64px;width:auto;height:min(72%,560px)}}`;
  document.head.append(estilo);
  const donde = cfg.contenedor || document.body;
  const boton = document.createElement('button');
  boton.type = 'button'; boton.className = 'gf-boton'; boton.innerHTML = '?<span>Ayuda para navegar</span>'; boton.setAttribute('aria-label', `Abrir ${cfg.nombre}`);
  const caja = document.createElement('section');
  caja.className = 'gf-caja'; caja.hidden = true; caja.setAttribute('role', 'dialog'); caja.setAttribute('aria-label', cfg.nombre);
  caja.innerHTML = `<div class="gf-cab"><b>${esc(cfg.nombre)}</b><button type="button" data-gf="cerrar">Cerrar</button></div>
    <div class="gf-ia" role="status" hidden><span></span><button type="button" data-gf="ia"></button></div>
    <div class="gf-hilo" aria-live="polite"></div>
    <form class="gf-pie"><input type="text" maxlength="200" placeholder="Escriba lo que busca" aria-label="Su pedido" autocomplete="off"><button type="submit">Ir</button></form>`;
  donde.append(boton, caja);
  const hilo = caja.querySelector('.gf-hilo'), campo = caja.querySelector('input');

  /* memoria propia de cada equipo: pedido -> lo que la persona eligió */
  const CLAVE = 'gf-mem:' + cfg.nombre;
  let memoria = [];
  try { memoria = (JSON.parse(localStorage.getItem(CLAVE)) || []).filter(x => x && x.t && x.k).slice(0, 80); } catch { /* sin almacenamiento, dura la visita */ }
  /* ¿es el mismo pedido? Las mismas palabras que importan, tolerando una letra de más, de menos o cambiada. Se exige
     así para que "puertos en Chile" no herede lo aprendido de "pesca en Chile" */
  const VACIAS = new Set('el la los las un una unos unas de del en al a y o que por para con me mi se lo le su sus'.split(' '));
  const palabras = t => String(t).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().split(/[^a-z0-9]+/).filter(p => p && !VACIAS.has(p));
  const casi = (a, b) => {
    if (a === b) return true;
    if (a.length < 4 || b.length < 4 || Math.abs(a.length - b.length) > 1) return false;
    let i = 0; while (i < a.length && a[i] === b[i]) i++;
    return a.slice(i + 1) === b.slice(i + 1) || a.slice(i + 1) === b.slice(i) || a.slice(i) === b.slice(i + 1);
  };
  const mismo = (a, b) => {
    const x = palabras(a), libres = palabras(b);
    return !!x.length && x.length === libres.length && x.every(p => { const i = libres.findIndex(q => casi(p, q)); if (i < 0) return false; libres.splice(i, 1); return true; });
  };
  function anotar(t, k) {          /* sin clave: olvida lo aprendido para ese pedido */
    memoria = memoria.filter(x => !mismo(x.t, t));
    if (k) memoria.unshift({t: t.slice(0, 200), k});
    memoria = memoria.slice(0, 80);
    try { localStorage.setItem(CLAVE, JSON.stringify(memoria)); } catch { /* idem */ }
  }
  const recordado = t => memoria.find(x => mismo(x.t, t))?.k || null;

  function decir(html, acciones = [], yo = false, alElegir = null) {
    const m = document.createElement('div');
    m.className = 'gf-m' + (yo ? ' yo' : ''); m.innerHTML = html;
    if (acciones.length) {
      const f = document.createElement('div'); f.className = 'gf-ac';
      acciones.forEach(([t, fn, k]) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = t; b.onclick = () => { if (k) alElegir?.(k); cerrar(); fn(); };      /* la conversación queda guardada para volver */ f.append(b); });
      m.append(f);
    }
    hilo.append(m); hilo.scrollTop = yo ? hilo.scrollHeight : Math.max(0, m.offsetTop - hilo.offsetTop - 8);
    return m;
  }
  const chips = () => (cfg.sugerencias || []).map(s => [s, () => preguntar(s)]);

  /* la franja de la IA propia: solo si la plataforma la trae y el equipo puede */
  const franja = caja.querySelector('.gf-ia'), lema = franja.querySelector('span'), llave = franja.querySelector('button');
  const pintar = (texto, boton) => { franja.hidden = false; lema.textContent = texto; llave.hidden = !boton; llave.textContent = boton || ''; };
  function estadoIA() {
    if (!cfg.ia || !cfg.ia.puede()) return;
    if (cfg.ia.lista()) return pintar('IA propia encendida: corre en su equipo.', 'Apagar');
    const a = cfg.ia.antes();
    if (a === 'cargando' || a === 'cargando2' || a === 'fallo') return pintar('La IA no terminó de cargar en este equipo. Sigue el ayudante de reglas.', 'Probar de nuevo');
    pintar('IA propia: entiende mejor. Descarga única de unos 165 MB; conviene wifi.', 'Encender');
  }
  let bajando = false;
  function encender() {
    const primera = cfg.ia.antes() !== 'si';
    const aviso = p => { if (bajando) pintar(`${primera ? 'Encendiendo la IA propia: descarga única de unos 165 MB. Con datos del teléfono, toque Apagar.' : 'Encendiendo la IA propia…'}${p ? ` ${p} %` : ''}`, 'Apagar'); };
    bajando = true; aviso();
    cfg.ia.encender(aviso).then(() => { bajando = false; estadoIA(); },
      () => { bajando = false; pintar('No se pudo encender en este equipo. Sigue el ayudante de reglas.', 'Probar de nuevo'); });
  }
  llave.onclick = () => { if (cfg.ia.lista() || bajando) { bajando = false; cfg.ia.apagar(); estadoIA(); } else encender(); };

  async function preguntar(texto) {
    const t = texto.trim();
    if (!t) return;
    decir(esc(t), [], true);
    let orden = null;
    const antes = recordado(t);
    if (!antes && cfg.ia?.lista()) try { orden = await cfg.ia.ordenar(t); } catch { /* responde con las reglas */ }
    const r = cfg.responder(t, orden, antes) || {noEntendi: true, texto: 'No entendí el pedido. Pruebe con un país, una zona, un barco, un puerto o un tema.', acciones: chips()};
    const m = decir(`${antes ? '<small>Según lo que eligió antes en este equipo.</small>' : ''}${r.texto}${r.datos?.length ? `<ul>${r.datos.map(d => `<li>${d}</li>`).join('')}</ul>` : ''}`,
      r.acciones || [], false, r.aprender ? k => anotar(t, k) : null);
    if (cfg.otras && !r.sinCorreccion) {
      const no = document.createElement('button');
      no.type = 'button'; no.className = 'gf-mal'; no.textContent = r.noEntendi ? 'Muéstreme opciones y lo aprendo' : 'No era lo que buscaba';
      no.onclick = () => { no.remove(); corregir(t, orden); };
      m.append(no);
    }
  }
  /* la corrección: se olvida lo que había, se ofrecen caminos y se aprende el que elija */
  function corregir(t, orden, todas = false) {
    anotar(t, null);
    const m = decir(todas ? 'Todos los temas. Elija uno y la próxima vez le muestro eso primero.' : '¿Qué buscaba? Elija y la próxima vez le muestro eso primero.',
      cfg.otras(t, orden, todas), false, k => anotar(t, k));
    if (!todas) {
      const ver = document.createElement('button');
      ver.type = 'button'; ver.className = 'gf-mal'; ver.textContent = 'Ver todos los temas';
      ver.onclick = () => { ver.remove(); corregir(t, orden, true); };
      m.append(ver);
      return;
    }
    const otra = document.createElement('button');
    otra.type = 'button'; otra.className = 'gf-mal'; otra.textContent = 'Ninguna de estas';
    otra.onclick = () => {
      otra.remove();
      if (!cfg.buzon) return decir('Pruebe escribirlo de otra forma: un país, una zona, un barco, un puerto o un tema.');
      const aviso = decir('Puede avisarnos qué le faltó. Se envía solo el texto de su pedido, sin su nombre.');
      const enviar = document.createElement('button');
      enviar.type = 'button'; enviar.className = 'gf-mal'; enviar.textContent = 'Enviar a la Fundación';
      enviar.onclick = () => { enviar.disabled = true; cfg.buzon(t).then(() => decir('Enviado. Gracias.'), () => { enviar.disabled = false; decir('No se pudo enviar. Pruebe más tarde.'); }); };
      aviso.append(enviar);
    };
    m.append(otra);
  }
  function abrir() {
    cfg.antesDeAbrir?.();
    caja.hidden = false; boton.hidden = true;
    if (!hilo.children.length) decir(esc(cfg.saludo), chips());
    if (!bajando) { estadoIA(); if (cfg.ia?.sola()) encender(); }
    if (!matchMedia('(max-width:819px)').matches) campo.focus();
  }
  function cerrar() { caja.hidden = true; boton.hidden = false; }
  boton.onclick = abrir;
  caja.querySelector('[data-gf="cerrar"]').onclick = cerrar;
  caja.querySelector('form').onsubmit = e => { e.preventDefault(); preguntar(campo.value); campo.value = ''; };
  caja.addEventListener('keydown', e => { e.stopPropagation(); if (e.key === 'Escape') cerrar(); });
  return {abrir, cerrar, preguntar};
};
