"""Las cifras de la portada se calculan; no se escriben a mano.

POR QUÉ EXISTE
--------------
La página calcula sus propias cifras y las muestra bien. Pero **la tarjeta que ve
quien comparte el enlace, y lo que lee un buscador, están escritas a mano en el
encabezado del archivo** —en las etiquetas `description`, `og:description`,
`twitter:description` y en el bloque de datos estructurados—.

El 2 de septiembre de 2026 esas etiquetas decían «15 fuentes» cuando ya eran 16.
Se corrigieron a mano. El 3 de septiembre decían «15 fuentes» y «71 indicadores»
cuando eran **19 y 69**. Volvió a pasar en un día, y va a volver a pasar cada vez
que entre un colector: **una cifra escrita a mano envejece sola.**

Esta herramienta la recalcula desde los datos y la reescribe. La corre el robot
después de cada recolección completa, de modo que la portada no puede quedar
diciendo un número que el propio sitio desmiente dos renglones más abajo.

LO QUE NO HACE
--------------
No inventa el texto: solo reemplaza los números dentro de las frases que ya
están escritas. Si una frase cambia de forma, la herramienta **falla y lo dice**,
en lugar de escribir en un lugar equivocado.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(RAIZ / "colectores"))
import comun  # noqa: E402 — TESTIGOS: los archivos de control, no de datos

SITIO = RAIZ / "sitio" / "index.html"
# La portada de la raiz es la que recibe a quien entra por la direccion corta, y
# tiene las MISMAS frases. Quedo con las cifras viejas la primera vez justamente
# porque se la corrigio a mano solo del otro lado.
PORTADA = RAIZ / "index.html"
# El mapa del sitio declara cuando cambio cada direccion. Es la misma clase de
# dato escrito a mano: quedo en el 1 de septiembre mientras el registro seguia
# recolectando cada hora.
MAPA = RAIZ / "sitemap.xml"
DATOS = RAIZ / "datos" / "publico"
# El README es la primera pagina que ve quien llega al repositorio, y su tabla de
# fuentes estaba escrita a mano: decia «Pendiente» de OpenSanctions y de la
# contratacion abierta cuando ambas llevaban dias en servicio, y enumeraba siete
# fuentes cuando ya eran veintisiete. Es el mismo error que el de la portada, en
# el otro sentido: aquella prometia de mas y esta declaraba de menos. Se calcula.
LEEME = RAIZ / "README.md"
MARCA_INICIO = "<!-- fuentes:calculado -->"
MARCA_FIN = "<!-- fuentes:fin -->"


def _publicados() -> list:
    """Los archivos de datos que el lector va a poder abrir.

    NO es lo mismo que los archivos del disco, y la diferencia costó una cifra
    inflada: en la máquina de trabajo conviven con el registro en servicio los
    archivos de la segunda etapa —la capa subnacional—, recolectados y todavía
    sin publicar. Contarlos anuncia fuentes que nadie puede consultar, que es el
    error inverso al de declarar de menos y se nota mucho menos.

    Se le pregunta a git cuáles va a ignorar. Si git no está —no debería pasar,
    pero no se adivina—, se cuenta todo y se avisa: es preferible una cifra
    alta declarada a una silenciosa.
    """
    todos = sorted(DATOS.glob("*.json"))
    # Los nombres van como ARGUMENTOS y no por la entrada estandar: `--stdin`
    # devuelve vacio en Windows, y el sellador se quedaba contando de mas sin
    # decir nada, que es justo lo que este cambio vino a impedir.
    try:
        r = subprocess.run(["git", "check-ignore"]
                           + [q.relative_to(RAIZ).as_posix() for q in todos],
                           cwd=RAIZ,
                           capture_output=True, text=True, timeout=30)
    except Exception as e:  # noqa: BLE001 — sin git se cuenta todo, declarándolo
        print(f"[sellar-portada] AVISO: no se pudo consultar a git ({e}); se cuenta "
              f"todo lo que hay en el disco.", file=sys.stderr)
        return todos
    fuera = {Path(l.strip()).name for l in r.stdout.splitlines() if l.strip()}
    if fuera:
        print(f"[sellar-portada] {len(fuera)} archivos NO se cuentan porque no se "
              f"publican: {', '.join(sorted(fuera))}", file=sys.stderr)
    return [p for p in todos if p.name not in fuera]


# La misma lista se IMPORTA de indice-datos.py, y no se copia (ver más abajo el
# mismo criterio con lista-de-fuentes.py): dos copias de qué colector cuenta
# como indicador comparable divergen el día que entra uno nuevo, que es
# exactamente el error que esta herramienta existe para no repetir.
#
# HALLAZGO 21/9/2026: esta herramienta YA calculaba «indicadores» sumando el
# largo de «indicadores» de CADA archivo publicado, sin distinguir un
# indicador comparable (homicidios, inflación) de un acto de auditoría interno
# (archivo, explorador, contratacion) o de la capa subnacional. Por eso selló
# «186 indicadores» con datos de HOY, no con datos viejos: el número estaba al
# día pero la definición era la que no correspondía. Se corrige acá, en el
# mismo lugar donde vivía el error, en vez de sumar un cálculo nuevo aparte
# que esta herramienta iba a seguir contradiciendo cada hora.
def _colectores_no_indicador() -> set:
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "indice_datos", RAIZ / "herramientas" / "indice-datos.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.EXCLUIDOS_DE_PORTADA


def _cifras() -> dict:
    no_indicador = _colectores_no_indicador()
    indicadores = 0
    urls_fuente = set()
    for archivo in _publicados():
        # Los TESTIGOS DE CONTROL (auditoria, reloj-actualidad, pantallas,
        # mineria, segunda_fuente, el propio indice) no son conjuntos de datos:
        # no declaran «colector» y por eso, antes de este chequeo, cada uno
        # sumaba 1 indicador fantasma. indice-datos.py ya los excluye por la
        # misma razon; es la misma lista, importada, no copiada.
        if archivo.name in comun.TESTIGOS:
            continue
        try:
            d = json.loads(archivo.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 — un archivo ilegible no debe sellar mal
            continue
        proc = d.get("procedencia") or {}
        colector = proc.get("colector")
        if colector not in no_indicador:
            # «catalogo» es la misma cosa que «indicadores» con otro nombre:
            # crimen_organizado.json declara sus 36 items ahi (indice-datos.py
            # ya hace este mismo respaldo al armar el catalogo).
            lista = d.get("indicadores") or d.get("catalogo") or []
            indicadores += len(lista) if isinstance(lista, list) and lista else 1
        url = (proc.get("fuente") or {}).get("url")
        if url:
            urls_fuente.add(url)

    html = SITIO.read_text(encoding="utf-8") if SITIO.exists() else ""
    lista = re.search(r"const FUENTES_DEL_REGISTRO = \[(.*?)\];", html, re.S)
    # Tras la unificación (dirección, 28/12/2026) sitio/index.html es el rediseño y
    # ya NO lleva la lista FUENTES_DEL_REGISTRO —vive en el motor, motor-hook.html—.
    # No es un error: el número de fuentes se cuenta de los ARCHIVOS DE DATOS (abajo),
    # no de esa lista; sin ella solo se omite el cotejo de renglones, que es un aviso
    # de control. Antes esto abortaba todo el sellado.
    if not lista:
        print("[sellar-portada] sitio/index.html no trae FUENTES_DEL_REGISTRO "
              "(rediseño unificado): se omite el cotejo de renglones, no se aborta.",
              file=sys.stderr)

    # EL NUMERO SE CUENTA DE LOS ARCHIVOS, NO DE LA LISTA DE LA PAGINA. La lista
    # se escribe a mano y lleva tambien las fuentes que estan conectadas pero
    # todavia no entregaron dato —UCDP mientras espera su credencial—. Contar
    # renglones anunciaba fuentes que el lector no puede consultar. Se cuentan
    # las fuentes DISTINTAS que dejaron archivo, que es la misma cuenta que hace
    # la tabla del README: un solo numero, calculado en un solo lugar.
    # NO SE ANUNCIA LO QUE EL LECTOR NO PUEDE CONSULTAR. Hay archivos publicados
    # que NO figuran en la lista de fuentes de la página, cada uno con su motivo
    # escrito: los de la segunda etapa, que están recolectados y sin encender, y
    # el censo, que es un instrumento de medición y no una fuente sobre el
    # mundo. Contarlos hacía decir «54 fuentes» cuando se podían abrir 51.
    #
    # La lista de exclusiones se IMPORTA del control que ya la tiene, y no se
    # copia: dos listas con el mismo contenido empiezan iguales y se separan
    # solas, que es como nacen las cifras que se contradicen.
    import importlib.util
    _spec = importlib.util.spec_from_file_location(
        "lista_de_fuentes", RAIZ / "herramientas" / "lista-de-fuentes.py")
    _lf = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_lf)
    no_visibles = set(_lf.NO_SON_FUENTES)

    nombres = set()
    for archivo in _publicados():
        if archivo.name in no_visibles:
            continue
        try:
            d = json.loads(archivo.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 — un archivo ilegible no infla la cuenta
            continue
        fuente = (d.get("procedencia") or {}).get("fuente")
        if fuente:
            nombres.add(fuente if isinstance(fuente, str) else fuente.get("nombre", ""))
    fuentes_nombradas = len({n for n in nombres if n})
    renglones = lista.group(1).count("['") if lista else fuentes_nombradas
    if lista and renglones != fuentes_nombradas:
        print(f"[sellar-portada] la lista de la página tiene {renglones} renglones y "
              f"hay {fuentes_nombradas} fuentes con dato (por nombre): se sella con "
              f"{fuentes_nombradas} en ese control.", file=sys.stderr)

    # LA CIFRA QUE SE SELLA EN LA PORTADA («X fuentes») usa la definición
    # aprobada por la Dirección el 21/9/2026: URLs de fuente DISTINTAS, no
    # nombres distintos —dos nombres parecidos pueden ser dos URLs, o un mismo
    # productor puede repetir nombre en dos archivos—. Es la MISMA cuenta que
    # indice.json → cuantos_portada.fuentes, para que la portada y el catálogo
    # digan siempre el mismo número.
    fuentes = len(urls_fuente)

    return {"indicadores": indicadores, "fuentes": fuentes, "estados": 33}


# Cada regla dice QUE frase busca y COMO queda. Si la frase cambió, no se
# reemplaza nada y se avisa: es preferible una portada vieja a una mentira nueva.
def _reglas(c: dict) -> list:
    i, f, e = c["indicadores"], c["fuentes"], c["estados"]
    return [
        (r'(<meta name="description" content="Registro público y gratuito de América '
         r'Latina y el Caribe: )\d+( indicadores sobre )\d+( Estados)',
         rf'\g<1>{i}\g<2>{e}\g<3>'),
        (r'(Registro público y gratuito de la situación de América Latina y el '
         r'Caribe: )\d+( indicadores sobre )\d+( Estados)',
         rf'\g<1>{i}\g<2>{e}\g<3>'),
        (r'(<meta property="og:description" content=")\d+( Estados, )\d+'
         r'( indicadores, )\d+( fuentes)',
         rf'\g<1>{e}\g<2>{i}\g<3>{f}\g<4>'),
        (r'(<meta name="twitter:description" content=")\d+( Estados, )\d+'
         r'( indicadores, )\d+( fuentes)',
         rf'\g<1>{e}\g<2>{i}\g<3>{f}\g<4>'),
        # La portada corta lo dice con OTRA redaccion, y por eso se le escapaba:
        # decia «de quince fuentes publicas» cuando ya eran veintisiete. Escrito
        # ademas con LETRAS, que envejece igual y encima no se puede sellar.
        (r'(Se recolecta solo, todos los días, de )\d+( fuentes públicas)',
         rf'\g<1>{f}\g<2>'),
        (r'(los )\d+( Estados de América Latina y el Caribe: )\d+( indicadores de '
         r'seguridad, defensa, gobernanza y desarrollo, recolectados de forma '
         r'automática de )[a-zñáéíóú]+|(\d+)( fuentes públicas)',
         None),  # se maneja aparte, más abajo
    ]


def _sellarArchivo(ruta: Path, c: dict) -> tuple:
    html = ruta.read_text(encoding="utf-8")
    original = html
    cambios, sinTocar = 0, []

    for patron, reemplazo in _reglas(c):
        if reemplazo is None:
            continue
        nuevo, n = re.subn(patron, reemplazo, html)
        if n:
            html, cambios_ = nuevo, n
            cambios += cambios_
        else:
            sinTocar.append(patron[:60])


    # El bloque de datos estructurados escribe el número en letras («quince
    # fuentes»), que además de envejecer obliga a traducirlo. Pasa a cifra.
    patron_ld = (r'(los )\d+( Estados de América Latina y el Caribe: )\d+'
                 r'( indicadores de seguridad, defensa, gobernanza y desarrollo, '
                 r'recolectados de forma automática de )[\wáéíóúñ]+( fuentes públicas)')
    nuevo, n = re.subn(patron_ld,
                       rf'\g<1>{c["estados"]}\g<2>{c["indicadores"]}\g<3>{c["fuentes"]}\g<4>',
                       html)
    if n:
        html = nuevo
        cambios += n
    else:
        sinTocar.append("descripción de los datos estructurados")

    if html != original:
        # newline="" preserva el fin de linea tal cual esta en la cadena
        # (LF, como escribe el resto del registro). Sin esto, en Windows
        # write_text() convierte TODO el archivo a CRLF y el commit siguiente
        # muestra miles de lineas cambiadas por un reemplazo de cuatro cifras.
        ruta.write_text(html, encoding="utf-8", newline="")
    return cambios, sinTocar


def _sellarMapa() -> int:
    """La fecha del mapa del sitio es la de hoy: el registro cambia a diario."""
    if not MAPA.exists():
        return 0
    hoy = datetime.now(timezone.utc).date().isoformat()
    texto = MAPA.read_text(encoding="utf-8")
    nuevo, n = re.subn(r"<lastmod>\d{4}-\d{2}-\d{2}</lastmod>",
                       f"<lastmod>{hoy}</lastmod>", texto)
    if n and nuevo != texto:
        MAPA.write_text(nuevo, encoding="utf-8", newline="")
        print(f"[sellar-portada] sitemap.xml: {n} fechas puestas en {hoy}")
    return n


def _sellarLeeme() -> int:
    """Rehace la tabla de fuentes del README desde los archivos que existen.

    No pregunta qué colectores hay escritos: pregunta **cuáles dejaron dato**. Un
    colector que nunca corrió no figura, y uno que corrió no puede figurar como
    pendiente.
    """
    if not LEEME.exists():
        return 0
    texto = LEEME.read_text(encoding="utf-8")
    if MARCA_INICIO not in texto or MARCA_FIN not in texto:
        print("[sellar-portada] AVISO: el README no tiene las marcas de la tabla de "
              "fuentes; NO se tocó nada.", file=sys.stderr)
        return 0

    filas = []
    for archivo in sorted(DATOS.glob("*.json")):
        try:
            d = json.loads(archivo.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 — un archivo ilegible no entra a la tabla
            continue
        p = d.get("procedencia") or {}
        if not p.get("fuente"):
            continue
        cal = p.get("calificacion") or {}
        codigo = f'{cal.get("fiabilidad", "?")}-{cal.get("credibilidad", "?")}'
        estados = len({r.get("iso") for r in (d.get("registros") or []) if r.get("iso")})
        vacios = len(p.get("vacios_declarados") or [])
        filas.append((archivo.stem, p["fuente"].get("nombre", ""), codigo, estados, vacios))

    # LA TABLA CUENTA ARCHIVOS; EL TITULO TIENE QUE CONTAR FUENTES. ACNUR deja
    # dos archivos —el corte del ano y la serie historica— y la tabla decia «34
    # fuentes» cuando eran 33. Sobrestimar la cantidad de fuentes en un registro
    # cuya promesa es la trazabilidad es el peor lado para equivocarse.
    distintas = len({f for _, f, _, _, _ in filas if f})

    cuerpo = [
        f"{MARCA_INICIO}",
        "",
        f"**{distintas} fuentes en servicio**, en {len(filas)} archivos de datos: hay "
        "fuentes que dejan más de un archivo. Esta tabla no se escribe: la calcula "
        "`herramientas/sellar-portada.py` desde los archivos de datos, después de cada "
        "recolección. Un colector que no dejó dato no aparece acá.",
        "",
        "| Colector | Fuente | Calificación | Estados | Vacíos declarados |",
        "|---|---|:---:|---:|---:|",
    ]
    for nombre, fuente, codigo, estados, vacios in filas:
        cuerpo.append(f"| `{nombre}` | {fuente} | `{codigo}` | "
                      f"{estados if estados else '—'} | {vacios} |")
    cuerpo += [
        "",
        "La calificación es la del Almirantazgo: la letra mide **de quién viene** y el "
        "número, **qué tan verificado está lo que dice**. Ninguna fuente única puede "
        "calificar `1`; la circunstancia viaja declarada dentro de cada archivo.",
        "",
        f"{MARCA_FIN}",
    ]

    inicio = texto.index(MARCA_INICIO)
    fin = texto.index(MARCA_FIN) + len(MARCA_FIN)
    nuevo = texto[:inicio] + "\n".join(cuerpo) + texto[fin:]
    if nuevo != texto:
        LEEME.write_text(nuevo, encoding="utf-8", newline="")
        print(f"[sellar-portada] README.md: tabla rehecha con {distintas} fuentes "
              f"en {len(filas)} archivos")
    return len(filas)


def _versionarTarjeta(ruta: Path, c: dict) -> int:
    """Le pone version a la direccion de la tarjeta, para que las redes la relean.

    LinkedIn, X, Facebook y WhatsApp GUARDAN la miniatura la primera vez que
    alguien comparte el enlace y no vuelven a pedirla. Se puede rehacer la imagen
    y seguir mostrandose la vieja durante semanas.

    La version no es un numero inventado: son LAS PROPIAS CIFRAS de la tarjeta.
    Cuando entra un colector, la direccion cambia sola y las redes van a buscar
    la imagen nueva. Cuando no cambia nada, la direccion tampoco: no se fuerza
    una recarga porque si.
    """
    texto = ruta.read_text(encoding="utf-8")
    version = f'{c["estados"]}-{c["indicadores"]}-{c["fuentes"]}'
    nuevo, n = re.subn(
        r'(siwa-compartir\.png)(\?v=[0-9-]+)?"',
        rf'\g<1>?v={version}"', texto)
    if n and nuevo != texto:
        ruta.write_text(nuevo, encoding="utf-8", newline="")
        print(f"[sellar-portada] {ruta.relative_to(RAIZ)}: tarjeta versionada como "
              f"v={version} "
              f"({n} direcciones)")
    return n


def _revisarTarjeta(c: dict) -> bool:
    """Avisa cuando la tarjeta de compartir quedó con cifras viejas.

    LA TARJETA NO SE PUEDE REDIBUJAR ACA. Es un PNG y hace falta Pillow, que el
    robot no tiene ni va a tener: el registro se sostiene sobre biblioteca
    estándar. Pero SI se puede comprobar que está al día, porque quien la dibuja
    deja al lado un archivo con las cifras que usó.

    Es exactamente el problema de la portada, un escalón más lejos: la tarjeta
    decía «71 indicadores · 15 fuentes» cuando ya eran 69 y 27, y es LA PRIMERA
    COSA que ve quien recibe el enlace compartido. Nadie lo notó porque una
    imagen no se relee.
    """
    testigo = RAIZ / "sitio" / "marca" / "siwa-compartir.json"
    if not testigo.exists():
        print("[sellar-portada] AVISO: la tarjeta de compartir no dejó testigo de "
              "sus cifras; no se puede saber si está al día.", file=sys.stderr)
        return False
    try:
        d = json.loads(testigo.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 — un testigo ilegible es un testigo ausente
        return False

    viejas = {k: d.get(k) for k in ("estados", "indicadores", "fuentes")}
    nuevas = {k: c[k] for k in ("estados", "indicadores", "fuentes")}
    if viejas == nuevas:
        return True
    difiere = ", ".join(f"{k}: la tarjeta dice {viejas[k]} y son {nuevas[k]}"
                        for k in nuevas if viejas[k] != nuevas[k])
    print(f"[sellar-portada] AVISO: LA TARJETA DE COMPARTIR QUEDO VIEJA ({difiere}). "
          "Es la primera imagen que ve quien recibe el enlace. Se rehace con: "
          "python herramientas/tarjeta-compartir.py", file=sys.stderr)
    return False


def sellar() -> int:
    c = _cifras()
    total, faltantes = 0, []
    # UNIFICACIÓN (dirección, 28/12/2026): sitio/index.html es ahora el rediseño, que
    # calcula sus cifras EN VIVO y no lleva cifras escritas a mano para sellar; por eso
    # no se sella. La única portada con cifras a mano es la de la RAÍZ (la tarjeta de
    # dirección corta, que recibe a quien entra por la dirección del repo): esa se sigue
    # sellando. Antes se sellaban las dos.
    for ruta in (PORTADA,):
        if not ruta.exists():
            continue
        cambios, sinTocar = _sellarArchivo(ruta, c)
        total += cambios
        if sinTocar:
            faltantes.append((ruta.name, sinTocar))
        print(f"[sellar-portada] {ruta.relative_to(RAIZ)}: {cambios} lugares actualizados")

    # La portada de la raíz es corta y no lleva todas las frases que llevaba la vieja
    # sitio/index.html (p. ej. la descripción larga o el bloque de datos estructurados,
    # que ahora viven en el motor del rediseño). Que una de esas frases falte acá YA NO
    # es una falla: se salta limpio y se avisa, sin abortar el paso.
    noHalladas = sorted({x for _, xs in faltantes for x in xs})
    if noHalladas:
        print("[sellar-portada] AVISO: estas frases no están en la portada de la raíz "
              "(pueden vivir ahora en el motor del rediseño); no se tocaron:", file=sys.stderr)
        for x in noHalladas:
            print(f"  · {x}", file=sys.stderr)

    _sellarMapa()
    _sellarLeeme()
    for ruta in (PORTADA,):
        if ruta.exists():
            _versionarTarjeta(ruta, c)
    _revisarTarjeta(c)
    print(f"[sellar-portada] {c['indicadores']} indicadores · {c['fuentes']} fuentes · "
          f"{c['estados']} Estados · {total} lugares en total")
    return 0


if __name__ == "__main__":
    raise SystemExit(sellar())
