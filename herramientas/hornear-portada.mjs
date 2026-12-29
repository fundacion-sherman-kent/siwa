// hornear-portada.mjs
// Deja calculado de antemano lo que muestra la vitrina nueva (sitio/index.html),
// para que la portada abra al instante en vez de esperar ~30 s a que el motor
// baje y procese 153 archivos en el navegador de cada visitante.
//
// Qué hace: levanta un servidor estático sobre la raíz del repositorio, abre
// sitio/index.html?hornear=1 en un Chromium headless (que FUERZA el camino del
// motor, sin leer el archivo precalculado), espera a que el motor termine de
// armar window.D, y guarda ese objeto en datos/publico/portada.json.
//
// Es el MISMO cálculo que hace hoy el navegador del visitante: no se reescribe
// ninguna lógica, se reusa la de la propia página. Si este paso fallara, la
// portada sigue andando: cae al camino del motor en vivo (el de antes).
//
// Uso: node herramientas/hornear-portada.mjs
// El robot lo corre en cada pasada; portada.json queda tan fresco como el resto.

import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SALIDA = path.join(RAIZ, 'datos', 'publico', 'portada.json');
const PUERTO = 8799;

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.svg': 'image/svg+xml', '.webp': 'image/webp', '.ico': 'image/x-icon',
  '.woff2': 'font/woff2', '.woff': 'font/woff', '.ttf': 'font/ttf',
  '.xml': 'application/xml; charset=utf-8', '.txt': 'text/plain; charset=utf-8',
};

function servidor() {
  return http.createServer(async (req, res) => {
    try {
      let rel = decodeURIComponent((req.url || '/').split('?')[0]);
      if (rel.endsWith('/')) rel += 'index.html';
      // nunca salir de la raíz
      const abs = path.normalize(path.join(RAIZ, rel));
      if (!abs.startsWith(RAIZ)) { res.writeHead(403); res.end(); return; }
      const buf = await readFile(abs);
      res.writeHead(200, { 'Content-Type': MIME[path.extname(abs).toLowerCase()] || 'application/octet-stream' });
      res.end(buf);
    } catch (e) {
      res.writeHead(404, { 'Content-Type': 'text/plain' });
      res.end('no esta: ' + (req.url || ''));
    }
  });
}

async function main() {
  const srv = servidor();
  await new Promise(r => srv.listen(PUERTO, '127.0.0.1', r));
  const base = `http://127.0.0.1:${PUERTO}`;
  console.log('[hornear] servidor en', base);

  const navegador = await chromium.launch({ args: ['--no-sandbox'] });
  const pagina = await navegador.newPage();
  const errores = [];
  pagina.on('pageerror', e => errores.push(String(e)));

  const t0 = Date.now();
  await pagina.goto(`${base}/sitio/index.html?hornear=1`, { waitUntil: 'commit', timeout: 60000 });

  // el motor baja y procesa ~153 archivos: puede tardar. Se espera a window.D.
  await pagina.waitForFunction(
    () => window.D && Array.isArray(window.D.temas) && window.D.temas.length > 0,
    null, { timeout: 120000, polling: 1000 }
  );

  const D = await pagina.evaluate(() => window.D);
  await navegador.close();
  await new Promise(r => srv.close(r));

  if (!D || !D.temas || !D.temas.length) {
    console.error('[hornear] el motor no entrego datos; no se escribe nada', errores);
    process.exit(1);
  }
  // sello de cuando se horneo, para poder auditarlo
  D._horneado = new Date().toISOString();

  // El titular publico de SIWA es el total del REGISTRO completo (los 103
  // conjuntos): indice.json -> cuantos_portada = 33 Estados, 269 indicadores, 92
  // fuentes. Es distinto del panel que arma esta portada (218 temas, 35 fuentes,
  // los que se comparan pais por pais). Se incrusta aca para que el contador de
  // la home muestre el mismo numero que la tarjeta de compartir y la web, sin un
  // fetch extra al abrir. indice-datos.py ya escribio indice.json antes en el robot.
  try {
    const idx = JSON.parse(await readFile(path.join(RAIZ, 'datos', 'publico', 'indice.json'), 'utf-8'));
    if (idx && idx.cuantos_portada) D.totales = idx.cuantos_portada;
  } catch { /* sin indice.json: el contador cae solo al conteo del panel */ }

  await writeFile(SALIDA, JSON.stringify(D), 'utf-8');
  const kb = Math.round(Buffer.byteLength(JSON.stringify(D)) / 1024);
  console.log(`[hornear] portada.json listo: ${D.temas.length} temas, ${(D.prov||[]).length} tablas, ${(D.paises||[]).length} paises, ${kb} KB, en ${((Date.now()-t0)/1000).toFixed(1)} s`);
}

main().catch(e => { console.error('[hornear] fallo:', e); process.exit(1); });
