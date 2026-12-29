# -*- coding: utf-8 -*-
"""¿Puede el lector VER todas las fuentes que el registro dice tener?

POR QUÉ EXISTE
---------------
La página trae una lista de las fuentes del registro. Se arma así:

    FUENTES_DEL_REGISTRO.map(([k,rot]) => ({rot, d:almacen[k]})).filter(x => x.d)

Ese `filter` es la trampa: **si la clave no existe, el renglón desaparece sin
decir nada.** No hay error en la consola, no falla ningún control, la página se
ve entera. Simplemente hay una fuente menos.

El 11 de septiembre de 2026 se midió: la página mostraba **36** fuentes, el
rótulo que ven Google y WhatsApp decía **48**, y en los archivos había **51**.
Tres cifras distintas en un mismo producto, y ninguna escrita con mala fe.

Dos causas, de distinta naturaleza:

1. **Cuatro renglones apuntaban a claves inexistentes** —`ipc`, `regimen`,
   `trata`, `bienes`— porque los conjuntos se llaman `percepcion_corrupcion`,
   `regimen_politico`, `trata_personas` y `bienes_culturales`. Transparency
   International, V-Dem Regímenes, el informe de trata del Departamento de
   Estado y el convenio UNIDROIT estaban recolectados, publicados y contados, y
   el lector no podía verlos donde iba a buscarlos.
2. **Diez conjuntos nunca se agregaron a la lista** al entrar al registro.
   Agregar un colector y olvidar el renglón no rompe nada visible.

QUÉ HACE ESTE CONTROL
----------------------
Cruza tres cosas que hasta hoy nadie cruzaba: los archivos que tienen fuente
declarada, las claves de la lista de la página, y los conjuntos que la página
carga de verdad. Falla en rojo si:

  · una fuente publicada no está en la lista y tampoco está declarada como
    excluida, con su motivo;
  · un renglón de la lista apunta a una clave que la página no carga —el caso
    que costó cuatro fuentes—;
  · algo está excluido por un motivo que ya no corre.

LO QUE NO MIRA
--------------
Si la fuente es buena, si el dato es reciente o si hay dos fuentes por asunto.
Eso lo miden la auditoría y la regla de las dos fuentes, que corren aparte.
Esto mira una sola cosa: que lo que el registro tiene, el lector lo pueda ver.
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
# Unificación (28/12/2026): el motor (la lista de fuentes de la página) vive ahora en
# sitio/motor-hook.html; sitio/index.html pasó a ser el rediseño. Este control lee el motor.
SITIO = RAIZ / "sitio" / "motor-hook.html"
DATOS = RAIZ / "datos" / "publico"

# LO QUE NO ES UNA FUENTE, y por qué. Cada exclusión se declara acá con su
# motivo: una exclusión sin motivo escrito es indistinguible de un olvido, que
# es exactamente lo que este control vino a encontrar.
NO_SON_FUENTES = {
    "auditoria.json": "es un CONTROL de la casa: mide al registro, no al mundo",
    "pantallas.json": "es un CONTROL de la casa: mide la maqueta, no al mundo",
    "reloj-actualidad.json": "es un CONTROL de la casa: mide si el registro está al día con sus fuentes",
    "mineria.json": "derivado propio, sin procedencia de tercero",
    "censo_subnacional.json": "es un INSTRUMENTO DE MEDICIÓN, no una fuente sobre el "
                              "mundo: cuenta qué se podría llegar a publicar por unidad "
                              "y a cuántos Estados alcanza, para decidir si la capa "
                              "subnacional llega al umbral que fijó la Dirección",
    "desplazamiento-serie.json": "es la serie histórica de ACNUR, que ya figura "
                                 "como «desplazamiento»: un mismo productor no se "
                                 "cuenta dos veces por entregar dos archivos",
    "subnacional.json": "SEGUNDA ETAPA: recolectada y todavía no publicada",
    "subnacional_datos.json": "SEGUNDA ETAPA: recolectada y todavía no publicada",
    "unidades.json": "SEGUNDA ETAPA: el padrón de unidades subnacionales",
    "gdl.json": "SEGUNDA ETAPA: subnacional, no publicada",
    "hapi.json": "SEGUNDA ETAPA: subnacional, no publicada",
    "subnacional_vigia.json": "es un CONTROL interno del robot: mide el reintento "
                              "sostenido de fuentes subnacionales, no una fuente sobre "
                              "el mundo (mismo criterio que auditoria.json y "
                              "reloj-actualidad.json)",
    # Las cuatro capas subnacionales SI se ven, pero en sitio/subnacional.html,
    # no en sitio/index.html: este control solo lee index.html (ver docstring),
    # asi que sin esta exclusion las marcaria como no encontrables aunque el
    # lector ya puede verlas. Ampliar el control para que tambien escanee
    # subnacional.html no es un cambio declarativo -- esa pagina arma sus
    # fuentes con un array FUENTES=[{arch:...}] totalmente distinto de
    # FUENTES_DEL_REGISTRO/almacen.X que este control sabe leer, y escribirle
    # un segundo parser es desarrollo, no una exclusion de bajo riesgo. Se
    # opta por declarar la exclusion (21/9/2026); si mas adelante se decide
    # unificar el control sobre las dos paginas, es tarea aparte.
    "subnacional_homicidios.json": "visible en subnacional.html (capa preliminar), "
                                   "no en index.html, que es lo unico que este control lee",
    "subnacional_robos.json": "visible en subnacional.html (capa preliminar), "
                              "no en index.html, que es lo unico que este control lee",
    "subnacional_acled.json": "visible en subnacional.html (capa preliminar), "
                              "no en index.html, que es lo unico que este control lee",
    "subnacional_focos.json": "visible en subnacional.html (capa preliminar), "
                              "no en index.html, que es lo unico que este control lee",
    "pdh_guatemala_subnacional.json": "prototipo subnacional, oculto por decision de "
                                      "Direccion",
    # LAS NUEVE DE COLOMBIA (Min. Defensa / Policía Nacional, vía datos.gov.co) Y
    # LA DE ARGENTINA (viales, Min. Seguridad/SNIC) wireadas el 23/9/2026, MISMO
    # PATRON que las cuatro de arriba: ya estan en `sitio/subnacional.html` ->
    # const FUENTES (con su rotulo, licencia y nota), visibles en la capa
    # preliminar. El PR #23 las publico en datos/publico/ y las cableo en esa
    # pagina, pero NO las agrego aca -- por eso este control las marcaba como
    # "publicada y no figura en la lista de fuentes" a pesar de que el lector SI
    # las puede ver. Se corrige dandolas de alta en esta misma exclusion, no en
    # index.html: la capa subnacional del mapa principal sigue apagada por
    # decision de Direccion (13/9/2026) y esto no la encinde.
    "subnacional_colombia_extorsion.json": "visible en subnacional.html (capa preliminar), "
                                           "no en index.html, que es lo unico que este control lee. "
                                           "Fuente: Ministerio de Defensa Nacional / Policia Nacional de "
                                           "Colombia, via datos.gov.co (Socrata) — CC BY-SA 4.0, "
                                           "https://www.datos.gov.co/resource/q2ib-t9am.json — "
                                           "Almirantazgo A2 (primaria oficial, fuente unica: rotulada)",
    "subnacional_colombia_incautacion_base_coca.json": "visible en subnacional.html (capa preliminar), "
                                           "no en index.html, que es lo unico que este control lee. "
                                           "Fuente: Ministerio de Defensa Nacional / Policia Nacional de "
                                           "Colombia, via datos.gov.co (Socrata) — CC BY-SA 4.0 — "
                                           "Almirantazgo A2 (primaria oficial, fuente unica: rotulada)",
    "subnacional_colombia_incautacion_basuco.json": "visible en subnacional.html (capa preliminar), "
                                           "no en index.html, que es lo unico que este control lee. "
                                           "Fuente: Ministerio de Defensa Nacional / Policia Nacional de "
                                           "Colombia, via datos.gov.co (Socrata) — CC BY-SA 4.0 — "
                                           "Almirantazgo A2 (primaria oficial, fuente unica: rotulada)",
    "subnacional_colombia_incautacion_cocaina.json": "visible en subnacional.html (capa preliminar), "
                                           "no en index.html, que es lo unico que este control lee. "
                                           "Fuente: Ministerio de Defensa Nacional / Policia Nacional de "
                                           "Colombia, via datos.gov.co (Socrata) — CC BY-SA 4.0 — "
                                           "Almirantazgo A2 (primaria oficial, fuente unica: rotulada)",
    "subnacional_colombia_incautacion_insumos_liquidos.json": "visible en subnacional.html (capa "
                                           "preliminar), no en index.html, que es lo unico que este "
                                           "control lee. Fuente: Ministerio de Defensa Nacional / "
                                           "Policia Nacional de Colombia, via datos.gov.co (Socrata) — "
                                           "CC BY-SA 4.0 — Almirantazgo A2 (primaria oficial, fuente "
                                           "unica: rotulada)",
    "subnacional_colombia_incautacion_marihuana.json": "visible en subnacional.html (capa preliminar), "
                                           "no en index.html, que es lo unico que este control lee. "
                                           "Fuente: Ministerio de Defensa Nacional / Policia Nacional de "
                                           "Colombia, via datos.gov.co (Socrata) — CC BY-SA 4.0 — "
                                           "Almirantazgo A2 (primaria oficial, fuente unica: rotulada)",
    "subnacional_colombia_secuestro.json": "visible en subnacional.html (capa preliminar), "
                                           "no en index.html, que es lo unico que este control lee. "
                                           "Fuente: Ministerio de Defensa Nacional / Policia Nacional de "
                                           "Colombia, via datos.gov.co (Socrata) — CC BY-SA 4.0 — "
                                           "Almirantazgo A2 (primaria oficial, fuente unica: rotulada)",
    "subnacional_colombia_terrorismo.json": "visible en subnacional.html (capa preliminar), "
                                           "no en index.html, que es lo unico que este control lee. "
                                           "Fuente: Ministerio de Defensa Nacional / Policia Nacional de "
                                           "Colombia, via datos.gov.co (Socrata) — CC BY-SA 4.0 — "
                                           "Almirantazgo A2 (primaria oficial, fuente unica: rotulada)",
    "subnacional_viales.json": "visible en subnacional.html (capa preliminar), "
                              "no en index.html, que es lo unico que este control lee. "
                              "Fuente: Ministerio de Seguridad — SNIC (Argentina) — CC BY 4.0, "
                              "https://www.argentina.gob.ar/seguridad/estadisticascriminales/bases-de-datos "
                              "— Almirantazgo A2 (primaria oficial, fuente unica: rotulada)",
    # POLICIAS (UNODC UN-CTS): es un INSUMO DE INDICADORES, no un renglon del
    # registro. Encabeza la clave «policias» en fuentesInd() —va antes que Our
    # World in Data por mas fresca y mas cobertura— y su procedencia UNODC UN-CTS
    # llega al lector en la ficha del indicador via metaInd(), no en la lista
    # FUENTES_DEL_REGISTRO. Ademas su JSON no trae la forma de fuente del registro
    # (no declara vacios_declarados), asi que sumarlo como renglon rompia el
    # armado de la lista. Se declara excluido (29/12/2026): este control solo
    # cruza esa lista.
    "policias_unodc.json": "insumo de indicadores (encabeza la clave «policias» en "
                           "fuentesInd); su procedencia UNODC UN-CTS se ve en la ficha "
                           "del indicador via metaInd, no en FUENTES_DEL_REGISTRO, y su "
                           "JSON no trae la forma de fuente del registro (sin "
                           "vacios_declarados)",
    # GDACS: se consulta en su propia pagina, sitio/gdacs.html (sistema de alerta
    # de desastres), no en el motor del registro, que es lo unico que este control
    # lee. Mismo criterio que las capas de sitio/subnacional.html (29/12/2026).
    "gdacs.json": "se consulta en su propia pagina sitio/gdacs.html (GDACS, "
                  "alerta de desastres), no en el motor del registro que es lo "
                  "unico que este control lee; mismo criterio que las capas de "
                  "sitio/subnacional.html",
    # LOS NUEVE INSUMOS DEL PRODUCTO «CORREDORES DE FLUJOS» (flujos.html). El robot
    # recolecta y publica el crudo de cada uno, pero NINGUNA pagina lo carga como
    # fuente directa: flujos.html arma su mapa con los flujos-*.json ya
    # precomputados, no con estos crudos (verificado 29/12/2026: cero referencias
    # en sitio/). No son renglones del registro ni fuentes consultables por si
    # mismas; cuando el producto cierre su curaduria, su anexo
    # (flujos-anexo-fuentes.html) nombra cada procedencia. Declararlos aca evita
    # que el crudo de un producto todavia no abierto cuente como fuente publica
    # —el mismo sobreconteo que ya corrigio este control en su dia—.
    "cicad_decomisos.json": "insumo crudo del producto Corredores de Flujos: ninguna "
                            "pagina lo carga como fuente directa (flujos.html usa los "
                            "flujos-*.json precomputados); su procedencia se nombra en "
                            "flujos-anexo-fuentes.html al abrirse el producto",
    "coca_ondcp.json": "insumo crudo del producto Corredores de Flujos: ninguna "
                       "pagina lo carga como fuente directa (flujos.html usa los "
                       "flujos-*.json precomputados); su procedencia se nombra en "
                       "flujos-anexo-fuentes.html al abrirse el producto",
    "especies_cites.json": "insumo crudo del producto Corredores de Flujos: ninguna "
                           "pagina lo carga como fuente directa (flujos.html usa los "
                           "flujos-*.json precomputados); su procedencia se nombra en "
                           "flujos-anexo-fuentes.html al abrirse el producto",
    "financiero_gfi.json": "insumo crudo del producto Corredores de Flujos: ninguna "
                           "pagina lo carga como fuente directa (flujos.html usa los "
                           "flujos-*.json precomputados); su procedencia se nombra en "
                           "flujos-anexo-fuentes.html al abrirse el producto",
    "migrantes_r4v.json": "insumo crudo del producto Corredores de Flujos: ninguna "
                          "pagina lo carga como fuente directa (flujos.html usa los "
                          "flujos-*.json precomputados); su procedencia se nombra en "
                          "flujos-anexo-fuentes.html al abrirse el producto",
    "migrantes_undesa.json": "insumo crudo del producto Corredores de Flujos: ninguna "
                             "pagina lo carga como fuente directa (flujos.html usa los "
                             "flujos-*.json precomputados); su procedencia se nombra en "
                             "flujos-anexo-fuentes.html al abrirse el producto",
    "minerales_comercio.json": "insumo crudo del producto Corredores de Flujos: ninguna "
                               "pagina lo carga como fuente directa (flujos.html usa los "
                               "flujos-*.json precomputados); su procedencia se nombra en "
                               "flujos-anexo-fuentes.html al abrirse el producto",
    "secop_colombia.json": "insumo crudo del producto Corredores de Flujos: ninguna "
                           "pagina lo carga como fuente directa (flujos.html usa los "
                           "flujos-*.json precomputados); su procedencia se nombra en "
                           "flujos-anexo-fuentes.html al abrirse el producto",
    "trata_unodc.json": "insumo crudo del producto Corredores de Flujos: ninguna "
                        "pagina lo carga como fuente directa (flujos.html usa los "
                        "flujos-*.json precomputados); su procedencia se nombra en "
                        "flujos-anexo-fuentes.html al abrirse el producto",
}


def nombre_de_fuente(d) -> str | None:
    f = (d.get("procedencia") or {}).get("fuente")
    if isinstance(f, str):
        return f.strip() or None
    if isinstance(f, dict):
        return (f.get("nombre") or "").strip() or None
    return None


def conjuntos_que_carga(html: str) -> dict:
    """De qué archivo sale cada `almacen.X`.

    Se busca, para cada asignación, el PRIMER `traer('...')` de su misma
    sentencia. El primero y no el más cercano: varios conjuntos se piden junto
    con su archivo de estado —`Promise.all([traer('oms.json'), traer('estado/
    oms.json')])`— y quedarse con el último devuelve el estado en vez del dato.
    """
    mapa = {}
    for m in re.finditer(r"almacen\.([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:d|serie|u|sd)\b", html):
        clave = m.group(1)
        # El comienzo de la sentencia: el `traer(` o el `Promise.all(` anterior
        # más lejano que no tenga otro cierre de sentencia en el medio.
        antes = html[:m.start()]
        corte = max(antes.rfind("\n  traer("), antes.rfind("\n  Promise.all("),
                    antes.rfind("\n    traer("), antes.rfind("\n    Promise.all("))
        if corte < 0:
            continue
        archivos = re.findall(r"traer\('([^']+)'\)", html[corte:m.start()])
        if archivos and clave not in mapa:
            mapa[clave] = archivos[0]
    return mapa


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    html = SITIO.read_text(encoding="utf-8")

    lista = re.search(r"const FUENTES_DEL_REGISTRO = \[(.*?)\];", html, re.S)
    if not lista:
        print("[fuentes] No se halló FUENTES_DEL_REGISTRO: el control no puede correr.")
        sys.exit(1)
    renglones = re.findall(r"\['([^']*)','", lista.group(1))
    carga = conjuntos_que_carga(html)

    fallas = []

    # 1. Renglones que apuntan a una clave que la página no carga. Es el caso
    #    que costó cuatro fuentes, y el que no deja ningún rastro visible.
    for k in renglones:
        if k not in carga:
            fallas.append(f"el renglón «{k}» apunta a un conjunto que la página no "
                          f"carga: el lector NO lo ve y nada avisa")

    repetidas = {k for k in renglones if renglones.count(k) > 1}
    for k in sorted(repetidas):
        fallas.append(f"el renglón «{k}» está dos veces en la lista")

    # 2. Fuentes publicadas que no llegan a la lista.
    listados = {carga.get(k) for k in renglones if k in carga}
    con_fuente = {}
    for ruta in sorted(DATOS.glob("*.json")):
        try:
            d = json.loads(ruta.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 — un archivo ilegible no es una fuente perdida
            continue
        if not isinstance(d, dict):
            continue
        n = nombre_de_fuente(d)
        if n:
            con_fuente[ruta.name] = n

    for archivo, fuente in sorted(con_fuente.items()):
        if archivo in listados:
            continue
        motivo = NO_SON_FUENTES.get(archivo)
        if motivo:
            continue
        fallas.append(f"«{fuente[:60]}» ({archivo}) está publicada y NO figura en la "
                      f"lista de fuentes: el lector no puede encontrarla")

    # 3. Exclusiones que ya no corren: o el archivo dejó de existir, o alguien lo
    #    agregó a la lista y olvidó sacarlo de acá.
    for archivo, motivo in sorted(NO_SON_FUENTES.items()):
        if not (DATOS / archivo).exists():
            continue
        if archivo in listados:
            fallas.append(f"{archivo} está en la lista Y declarado como excluido: "
                          f"una de las dos cosas sobra")

    # 4. IDENTIFICADORES REPETIDOS EN LA PAGINA. Es la quinta vez en este
    #    proyecto que un identificador repetido rompe algo en silencio —cuatro
    #    veces en los flujos del robot y una acá—, y siempre de la misma
    #    manera: el navegador se queda con el PRIMERO que encuentra, así que una
    #    sección queda muda y otra muestra la procedencia equivocada. Ninguna
    #    cifra es falsa y nada avisa. Ya no.
    ids = re.findall(r'\sid="([^"]+)"', html)
    for k, n in collections.Counter(ids).items():
        if n > 1:
            fallas.append(f"el identificador «{k}» está {n} veces en la página: el "
                          f"navegador se queda con el primero, así que una sección queda "
                          f"muda y otra muestra lo que no le corresponde")

    visibles = len([k for k in renglones if k in carga])
    print(f"[fuentes] {visibles} fuentes visibles en la lista · "
          f"{len(con_fuente)} archivos con fuente declarada · "
          f"{len([a for a in NO_SON_FUENTES if (DATOS / a).exists()])} excluidos con motivo")
    for f in fallas:
        print(f"  FALLA · {f}")
    if fallas:
        sys.exit(1)


if __name__ == "__main__":
    main()
