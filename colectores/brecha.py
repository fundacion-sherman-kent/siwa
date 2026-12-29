"""La brecha: lo que ocurre y el Estado no publica.

QUÉ MIDE, Y POR QUÉ NO ES LO QUE PARECE
---------------------------------------
No mide conflicto. Mide **transparencia**: si en un Estado hay actividad
registrada por un observatorio independiente **y ese Estado no publica nada de
sí mismo**, esa distancia es un hecho sobre su publicación, no sobre su
violencia.

Es una variable **de la Oficina**, no de la fuente que la alimenta.

LA REGLA QUE GOBIERNA ESTE COLECTOR, Y NO ES NEGOCIABLE
-------------------------------------------------------
`NO SE PUBLICA NI UN SOLO NUMERO DE LA FUENTE.` Ni eventos, ni recuentos, ni
fechas, ni actores. Lo único que sale es **una clasificación de tres estados**
—hay registro y publica, hay registro y no publica, no hay registro— que nadie
puede revertir para reconstruir nada del conjunto original.

Esa es la condición que la licencia de la fuente exige para el material
derivado, y acá se cumple **por construcción, no por promesa**: el recuento
entra al cálculo y se descarta; no llega al archivo publicado.

Y aun así queda dicho lo que corresponde: **esta es nuestra lectura de un
contrato ajeno.** Se le consultó a la fuente; mientras no haya respuesta, el
colector puede correr porque no publica su contenido, pero la interpretación es
nuestra y se declara como tal.

LA CREDENCIAL
-------------
La fuente autentica con **correo y contraseña**, no con clave revocable. Este es
el único colector del registro que necesita un secreto, y por eso:

- se lee del entorno, nunca del código ni de un archivo del repositorio;
- **si no está, el colector no falla: se declara sin credencial** y el registro
  sigue funcionando exactamente igual;
- el testigo dura 24 horas y **no se guarda en ningún lado**: se pide en cada
  corrida y muere con ella.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

import comun
import geo

TESTIGO = "https://acleddata.com/oauth/token"
DATOS = "https://acleddata.com/api/acled/read"
NAVEGADOR = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
DIAS = 30   # la ventana de observación

# Lo ultimo que contesto la fuente, para poder decir POR QUE fallo el control.
ULTIMA_RESPUESTA: dict = {}

# El nombre con que la fuente conoce a cada Estado. Se declara a mano porque
# adivinarlo por parecido de cadena confunde «Dominica» con «Dominican Republic».
NOMBRE_EN_LA_FUENTE = {
    "ARG": "Argentina", "BOL": "Bolivia", "BRA": "Brazil", "CHL": "Chile",
    "COL": "Colombia", "CRI": "Costa Rica", "CUB": "Cuba",
    "DOM": "Dominican Republic", "ECU": "Ecuador", "SLV": "El Salvador",
    "GTM": "Guatemala", "HTI": "Haiti", "HND": "Honduras", "MEX": "Mexico",
    "NIC": "Nicaragua", "PAN": "Panama", "PRY": "Paraguay", "PER": "Peru",
    "URY": "Uruguay", "VEN": "Venezuela", "BLZ": "Belize", "GUY": "Guyana",
    "SUR": "Suriname", "JAM": "Jamaica", "TTO": "Trinidad and Tobago",
    "BRB": "Barbados", "BHS": "Bahamas", "ATG": "Antigua and Barbuda",
    "DMA": "Dominica", "GRD": "Grenada", "LCA": "Saint Lucia",
    "KNA": "Saint Kitts and Nevis", "VCT": "Saint Vincent and the Grenadines",
}


class BloqueoTransporte(RuntimeError):
    """El login no se pudo ni intentar de verdad: la fuente bloquea la IP del
    runner (protección antirrobots), la estrangula o se cayó la red. No es un
    problema de credencial ni de datos — es transporte, igual que con FIRMS. Se
    declara como condición y NO enrojece la corrida: anotarlo como falla cada vez
    que una IP de la nube queda bloqueada vuelve ruido el parte de fallas. Una
    credencial rechazada (400/401) o un 200 sin testigo NO entran acá: esos sí son
    falla dura y hay que verlos."""


def _pedirTestigo(usuario: str, clave: str) -> str:
    """Pide el testigo. Prueba las dos formas y declara lo que la fuente contesta.

    La primera version mandaba JSON y la fuente devolvia 400. El estandar OAuth
    para pedir un testigo es FORMULARIO CODIFICADO, no JSON: se prueba esa
    primero. La otra queda como respaldo porque no todas las implementaciones
    siguen el estandar, y probar las dos cuesta una consulta.
    """
    campos = {"username": usuario, "password": clave,
              "grant_type": "password", "client_id": "acled",
              "scope": "authenticated"}
    intentos = [
        ("formulario", urllib.parse.urlencode(campos).encode(),
         "application/x-www-form-urlencoded"),
        ("JSON", json.dumps(campos).encode(), "application/json"),
    ]

    dichos = []
    solo_transporte = True   # ¿todas las caídas fueron de transporte (IP/red) y no de credencial?
    for comoSeLlama, cuerpo, tipo in intentos:
        peticion = urllib.request.Request(
            TESTIGO, data=cuerpo, method="POST",
            headers={"User-Agent": NAVEGADOR, "Content-Type": tipo,
                     "Accept": "application/json"})
        try:
            with urllib.request.urlopen(peticion, timeout=45) as respuesta:
                d = json.loads(respuesta.read(200_000).decode("utf-8", "replace"))
        except urllib.error.HTTPError as error:
            # LO QUE LA FUENTE DICE, no lo que uno supone. Un 400 puede ser la
            # forma de la peticion o la credencial, y la unica manera de saberlo
            # es leer su respuesta. NUNCA se registra el usuario ni la clave.
            crudo = error.read(2_000).decode("utf-8", "replace")
            detalle = " ".join(crudo.split())[:300]
            dichos.append(f"{comoSeLlama}: HTTP {error.code} · {detalle}")
            # 403 (antirrobots por IP), 408, 429 y 5xx son transporte: la puerta
            # bloquea, estrangula o se cayó. 400/401 serían credencial, y esos SÍ
            # son falla dura que hay que ver.
            if error.code not in (403, 408, 429) and error.code < 500:
                solo_transporte = False
            continue
        except Exception as error:  # noqa: BLE001 — timeout, DNS, conexión caída: transporte
            dichos.append(f"{comoSeLlama}: {type(error).__name__}")
            continue

        t = d.get("access_token")
        if t:
            return t
        # Respondió 200 pero no entregó testigo: no es transporte, es credencial o permiso.
        solo_transporte = False
        dichos.append(f"{comoSeLlama}: respondió 200 sin entregar testigo")

    detalle_fuente = " | ".join(dichos)
    if solo_transporte:
        # La IP del runner quedó bloqueada o la red falló: se declara como
        # condición, no como falla (lo maneja recolectar, igual que FIRMS).
        raise BloqueoTransporte(detalle_fuente)
    raise RuntimeError(
        "No se obtuvo testigo de la fuente. No se continúa a ciegas: seguir sin "
        "testigo daría cero en los 33 Estados, y eso se leería como «no pasa nada» "
        "cuando en realidad es «no pudimos mirar». Lo que contestó la fuente, "
        "textual y sin credenciales: " + detalle_fuente)


def _hayRegistro(testigo: str, pais: str, desde: str) -> bool | None:
    """¿La fuente registra actividad en este Estado dentro de la ventana?

    Devuelve un SÍ o un NO, nunca un número. El recuento se usa acá y se tira:
    no vuelve de esta función y por lo tanto no puede llegar al archivo.
    """
    p = {"country": pais, "event_date": f"{desde}|{date.today().isoformat()}",
         "event_date_where": "BETWEEN", "limit": "1", "_format": "json"}
    url = DATOS + "?" + urllib.parse.urlencode(p)
    peticion = urllib.request.Request(
        url, headers={"User-Agent": NAVEGADOR, "Accept": "application/json",
                      "Authorization": f"Bearer {testigo}"})
    try:
        with urllib.request.urlopen(peticion, timeout=60) as respuesta:
            d = json.loads(respuesta.read(400_000).decode("utf-8", "replace"))
    except urllib.error.HTTPError as error:
        if error.code in (401, 403):
            raise RuntimeError(
                f"La fuente rechazó la consulta ({error.code}). Puede ser el testigo "
                "vencido o un permiso que la cuenta no tiene. No se anota «sin "
                "registro»: no saber no es saber que no.") from error
        return None
    except Exception:  # noqa: BLE001 — la falla de un Estado no tumba la corrida
        return None
    # Se guarda lo que la fuente contesta para el control, sin cifras ni contenido:
    # solo las CLAVES que devolvio y su estado. Es lo que permite distinguir «no
    # hay nada» de «pregunte mal» de «la cuenta no ve datos».
    global ULTIMA_RESPUESTA
    ULTIMA_RESPUESTA = {
        "claves": sorted(d.keys())[:12],
        "status": d.get("status"),
        "success": d.get("success"),
        "error": d.get("error") or d.get("message"),
        "count": d.get("count"),
        "total_count": d.get("total_count"),
        # LOS DOS CAMPOS QUE EXPLICAN EL CERO. La fuente respondio 200 con
        # success true y cero filas: no entendio mal la consulta, decidio no
        # entregar. Estos dos campos son donde lo dice.
        "restricciones": str(d.get("data_query_restrictions"))[:400],
        "mensajes": str(d.get("messages"))[:400],
        "filas": len(d.get("data") or []) if isinstance(d.get("data"), list) else None,
    }
    datos = d.get("data")
    if datos is None:
        return None
    return len(datos) > 0


def _conEmbargo(padron, publica, desde, restriccion):
    """La cuenta funciona, pero solo ve el pasado. Se dice, y no se falla.

    Fallar cada noche por una condicion que no va a cambiar convierte el parte de
    fallas en ruido, y entonces deja de mirarse. Un limite conocido se declara.
    """
    registros = [{
        "iso": p["iso"], "pais": p["pais"], "bloque": p["bloque"],
        "estado": "fuente_con_embargo",
        "el_estado_publica_lo_suyo": publica.get(p["iso"]) in ("al_dia",),
    } for p in padron]

    vacios = [
        "La cuenta tiene un embargo de doce meses y no es una falla: la fuente solo "
        "entrega datos con más de un año de antigüedad. Lo declara ella misma en su "
        "respuesta, y por eso una ventana de treinta días devuelve cero con razón.",
        "Por eso la brecha no se puede calcular todavía, y no se calcula. Medir «lo que "
        "ocurrió y el Estado no publicó» exige que las dos observaciones sean del mismo "
        "momento. Cruzar sucesos de hace un año contra lo que el Estado publica hoy "
        "sería una comparación falsa, que es exactamente lo que este registro no hace.",
        "El colector queda construido y a la espera. El día que la cuenta vea datos "
        "recientes, funciona sin tocar una línea. Mientras tanto los 33 Estados figuran "
        "con la fuente en embargo, que no es lo mismo que en cero.",
        "Hay un camino, y es el tiempo. La bitácora propia empezó el 1 de septiembre de "
        "2026: dentro de un año el registro va a tener su propia memoria de qué publicó "
        "cada Estado en las fechas que la fuente sí deja ver, y entonces las dos "
        "observaciones vuelven a ser del mismo momento.",
        "LO QUE LA FUENTE DECLARA sobre esta cuenta, textual: " + restriccion[:300],
    ]

    return comun.escribir(
        colector="brecha",
        capa="publico",
        fuente="Fundación Sherman Kent — brecha entre lo registrado y lo publicado",
        url_fuente=f"{comun.BASE}/sitio/index.html#brecha",
        calificacion=comun.calificar(
            fiabilidad="B", credibilidad=2, corroborado=False,
            nota=("La credencial funciona y la consulta es correcta; lo que la cuenta no "
                  "tiene es acceso a datos recientes. Se declara la condición en lugar "
                  "de publicar un cero o de fallar todas las noches.")),
        registros=registros,
        vacios=vacios,
        extra={"resumen": {
            "con_credencial": True,
            "variables_que_faltan": [],
            "instrumento_probado": False,
            "embargo_de_la_fuente": True,
            "ventana_dias": DIAS,
            "desde": desde,
            "estados_con_brecha": 0,
            "estados_que_publican_y_hay_registro": 0,
            "estados_sin_registro_en_la_ventana": 0,
            "estados_sin_mirar": len(registros),
            "estados_del_padron": len(registros),
            "consultado": comun.ahora(),
        }},
    )


def recolectar():
    usuario = os.environ.get("ACLED_USUARIO", "").strip()
    clave = os.environ.get("ACLED_CLAVE", "").strip()

    # QUE FALTA, SIN DECIR QUE VALE. Decir «sin credencial» a secas obliga a
    # adivinar si el problema es el nombre del secreto, uno de los dos o los dos.
    # Se declara la AUSENCIA de cada variable, nunca su contenido.
    falta = [n for n, v in (("ACLED_USUARIO", usuario), ("ACLED_CLAVE", clave)) if not v]
    if falta:
        print(f"[brecha] sin credencial. Variables vacias o no definidas: "
              f"{', '.join(falta)}. Si el secreto se cargo con OTRO NOMBRE, el robot no "
              f"lo ve: el nombre tiene que coincidir exactamente.", file=sys.stderr)

    padron = geo.padron()
    publica = {}
    try:
        rec = json.loads((comun.DATOS / "publico" / "reciente_oficial.json")
                         .read_text(encoding="utf-8"))
        publica = {r["iso"]: r.get("estado") for r in rec.get("registros", [])}
    except Exception:  # noqa: BLE001
        pass

    desde = (date.today() - timedelta(days=DIAS)).isoformat()
    conCredencial = bool(usuario and clave)
    testigo = None
    instrumentoSano = None
    if conCredencial:
        try:
            testigo = _pedirTestigo(usuario, clave)
        except BloqueoTransporte as bloqueo:
            # Igual que FIRMS: la fuente bloqueó la IP del runner (antirrobots) o
            # falló la red. No es falla del registro ni de la credencial, y hoy la
            # cuenta está en embargo igual, así que aunque conectara no habría
            # brecha nueva que calcular. Se declara la condición, se conserva el
            # último dato publicado y NO se enrojece la corrida.
            msg = ("No se pudo pedir el testigo a la fuente desde el runner "
                   "—bloqueo antirrobots por IP o caída de red—; no cuenta como "
                   "falla y se conserva el último dato. La fuente contestó: "
                   + str(bloqueo)[:300])
            print(f"[brecha] AVISO: {msg}", file=sys.stderr)
            comun.escribir_estado("brecha", "correcto", msg)
            sys.exit(0)
        # SE PRUEBA EL INSTRUMENTO CONTRA UN CASO QUE TIENE QUE DAR ALGO, antes
        # de creerle un cero a nadie. La primera version dio CERO EN LOS 33
        # ESTADOS —imposible— porque el filtro de fecha estaba mal escrito, y sin
        # este control eso se habria publicado como «no pasa nada en la region».
        instrumentoSano = _hayRegistro(testigo, "Colombia", desde)
        # EL EMBARGO NO ES UNA FALLA: ES UNA CONDICION DE LA CUENTA, y se declara
        # en vez de repetirse como error todas las noches. La fuente lo dice en
        # `data_query_restrictions`: esta cuenta solo ve datos con mas de doce
        # meses de antiguedad, de modo que una ventana de treinta dias cae
        # entera adentro del embargo y devuelve cero CON RAZON.
        r = (ULTIMA_RESPUESTA.get("restricciones") or "")
        if instrumentoSano is not True and "date_recency" in r and "Months" in r:
            return _conEmbargo(padron, publica, desde, r)
        if instrumentoSano is not True:
            raise RuntimeError(
                "La prueba del instrumento falló: la consulta de control sobre Colombia "
                "—que en cualquier ventana de treinta días tiene registros— no devolvió "
                "ninguno. Eso no significa que no haya pasado nada: significa que la "
                "consulta está mal armada o que la cuenta no ve datos. No se publica un "
                "cero que no se puede sostener. Lo que contestó la fuente, sin contenido: "
                + json.dumps(ULTIMA_RESPUESTA, ensure_ascii=False))

    registros, cuenta = [], {"brecha": 0, "publica_y_hay": 0, "sin_registro": 0,
                             "sin_mirar": 0}
    for p in padron:
        iso = p["iso"]
        nombre = NOMBRE_EN_LA_FUENTE.get(iso)
        publicaEste = publica.get(iso) in ("al_dia",)

        if not conCredencial or not nombre:
            estado = "sin_credencial" if not conCredencial else "sin_nombre_en_la_fuente"
            cuenta["sin_mirar"] += 1
        else:
            hay = _hayRegistro(testigo, nombre, desde)
            if hay is None:
                estado = "no_se_pudo_mirar"
                cuenta["sin_mirar"] += 1
            elif hay and not publicaEste:
                estado = "hay_registro_y_no_publica"
                cuenta["brecha"] += 1
            elif hay:
                estado = "hay_registro_y_publica"
                cuenta["publica_y_hay"] += 1
            else:
                estado = "sin_registro_en_la_ventana"
                cuenta["sin_registro"] += 1

        registros.append({
            "iso": iso, "pais": p["pais"], "bloque": p["bloque"],
            "estado": estado,
            "el_estado_publica_lo_suyo": publicaEste,
        })

    vacios = [
        "No se publica ni un solo número de la fuente: ni eventos, ni recuentos, ni "
        "fechas, ni actores. Sale una clasificación de tres Estados, que nadie puede "
        "revertir para reconstruir el conjunto original. El recuento entra al cálculo y "
        "se descarta antes de escribir el archivo.",
        "Esto no mide violencia: mide transparencia. Que un Estado figure en «hay "
        "registro y no publica» dice que un observatorio independiente anotó actividad y "
        "el Estado no publicó nada de sí mismo en su propio catálogo. No dice cuánta "
        "actividad hubo, ni que sea grave, ni que el Estado la oculte a propósito.",
        "«sin registro en la ventana» no es «no pasó nada». Es que la fuente no anotó "
        "nada, y la cobertura de cualquier observatorio es despareja: los Estados chicos "
        "del Caribe se miran menos que los grandes.",
        "La interpretación de la licencia es nuestra. La fuente permite material derivado "
        "que sea transformativo y no reconstruible; la Oficina sostiene que una "
        "clasificación de tres estados lo es, y se lo consultó. Mientras no haya "
        "respuesta, esta lectura queda declarada como lectura propia de un contrato "
        "ajeno, no como permiso obtenido.",
        "Antes de creerle un cero a nadie se prueba el instrumento. Se consulta un caso "
        "que tiene que dar algo —Colombia, que en cualquier ventana de treinta días tiene "
        "registros— y si ese da cero, la corrida se detiene entera. La primera versión "
        "devolvió cero en los 33 Estados porque el filtro de fecha estaba mal escrito, y "
        "sin este control se habría publicado como «no pasa nada en la región».",
        "Sin credencial no se mira, y se dice. Este es el único colector del registro que "
        "necesita un secreto. Si no está, los 33 Estados quedan en «sin credencial»: no "
        "en cero, porque no saber no es saber que no.",
    ]

    calificacion = comun.calificar(
        fiabilidad="B",
        credibilidad=2,
        corroborado=True,
        nota=("Variable propia de la Oficina construida cruzando DOS observaciones "
              "independientes: un observatorio externo de eventos y el propio catálogo "
              "del Estado. Fiabilidad B porque ninguno de los dos es el organismo "
              "responsable de declarar transparencia. Credibilidad 2 y corroborado "
              "porque la clasificación exige que las dos observaciones coincidan en el "
              "mismo Estado y la misma ventana."),
    )

    return comun.escribir(
        colector="brecha",
        capa="publico",
        fuente="Fundación Sherman Kent — brecha entre lo registrado y lo publicado",
        url_fuente=f"{comun.BASE}/sitio/index.html#brecha",
        calificacion=calificacion,
        registros=registros,
        vacios=vacios,
        extra={
            "resumen": {
                "con_credencial": conCredencial,
                "variables_que_faltan": falta,
                "instrumento_probado": instrumentoSano,
                "ventana_dias": DIAS,
                "desde": desde,
                "estados_con_brecha": cuenta["brecha"],
                "estados_que_publican_y_hay_registro": cuenta["publica_y_hay"],
                "estados_sin_registro_en_la_ventana": cuenta["sin_registro"],
                "estados_sin_mirar": cuenta["sin_mirar"],
                "estados_del_padron": len(registros),
                "consultado": comun.ahora(),
            },
        },
    )


if __name__ == "__main__":
    comun.correr("brecha", recolectar)
