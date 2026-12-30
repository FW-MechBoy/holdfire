"""Las reglas. No lee el equipo ni internet: trabaja con lo que le pasan.

Cada problema conocido termina en «si» (nombra algo que este equipo tiene), «quizas» (no nombra nada en particular) o «no» (es de algo que este equipo no tiene).
"""
from __future__ import annotations

import html
import re
import time
from collections.abc import Callable
from typing import Any

RECIENTE = 60          # días: un reporte más viejo ya no habla de la actualización pendiente
GRAVE = re.compile(r"\b((not|n't|fail\w* to|unable to|never) (\w+ ){0,2}(boot|start|turn on|sign in|log ?in)|boot(ing)? (loop|fail|hang|/)|blue screen|black screen|stop error|kernel panic|restart(ing)? repeatedly|recovery screen|bitlocker recovery|data loss|data corruption|los[et] (files|data)|unbootable|freez\w+|frozen|hangs?|unresponsive|fails for all users)", re.IGNORECASE)
MANUAL = re.compile(r"manual intervention|requires?\b|required|action needed", re.IGNORECASE)

# Lo que un problema puede nombrar, y la marca con la que el lector dice si este equipo lo tiene.
PIEZAS = {
    "bluetooth": r"\bbluetooth\b", "impresora": r"\bprint(er|ers|ing)?\b", "camara": r"\b(web)?cam(era|eras|s)?\b", "sqlserver": r"\bsql server\b", "iis": r"\b(iis|internet information services)\b", "hyperv": r"\bhyper-v\b",
    "controlador_dominio": r"\b(domain controllers?|active directory|lsass|ad ds|kerberos)\b", "dominio": r"\b(domain[- ]joined|group polic(y|ies)|enterprise|intune|configuration manager|sccm|autopilot|entra)\b", "wsus": r"\b(wsus|windows server update services)\b",
    "escritorio_remoto": r"\b(remote desktop|rdp|azure virtual desktop|windows 365)\b", "nvidia": r"\bnvidia\b", "amd": r"\b(amd|radeon)\b", "intel": r"\bintel\b", "citrix": r"\bcitrix\b", "outlook": r"\boutlook\b", "tarjeta": r"\bsmart ?cards?\b", "huella": r"\b(fingerprint|windows hello|facial recognition)\b",
}
PIEZAS_RE = {k: re.compile(v, re.IGNORECASE) for k, v in PIEZAS.items()}
ARCHIVO = re.compile(r"\b([\w-]+\.(?:sys|dll|exe))\b", re.IGNORECASE)
DEL_SISTEMA = {"explorer.exe", "lsass.exe", "svchost.exe", "winlogon.exe", "taskmgr.exe", "consent.exe"}
COMUNES = {"windows", "microsoft", "update", "updates", "security", "driver", "drivers", "software", "system", "server", "service", "services", "support", "manager", "device", "devices", "error", "english", "spanish", "runtime", "windows11", "tools", "studio", "application", "desktop", "client", "installer", "setup", "network", "audio", "graphics", "control", "center",
           "remote", "launcher", "assistant", "utility", "package", "version", "after", "might", "start", "power", "video", "media", "player", "office", "group", "policy", "connection", "access", "account", "files", "file", "search", "store", "health", "check", "calling", "speed", "installation", "installing", "install", "display", "camera", "bluetooth", "printer", "recovery", "issue"}


def _limpio(x: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x)).replace("\u200b", "")).strip()


def _numero(build: str) -> tuple[int, int]:
    a, _, b = build.partition(".")
    return int(a), int(b or 0)


def leer_versiones(pagina: str, build: int) -> list[dict[str, Any]]:
    """La historia de una versión de Windows, de la más nueva a la más vieja."""
    salida = {}
    for fila in re.findall(r"<tr[^>]*>(.*?)</tr>", pagina, re.DOTALL):
        celdas = [_limpio(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", fila, re.DOTALL)]
        texto = " | ".join(celdas)
        b, kb, dia, clase = re.search(rf"\b({build}\.\d+)\b", texto), re.search(r"\bKB\d{6,8}\b", texto), re.search(r"\b20\d\d-\d\d-\d\d\b", texto), re.search(r"\b20\d\d-\d\d (OOB|[A-D])\b", texto)
        if b and kb and dia:
            salida[b[1]] = {"build": b[1], "kb": kb[0], "dia": dia[0], "clase": clase[1] if clase else ""}
    return sorted(salida.values(), key=lambda v: _numero(v["build"]), reverse=True)


def leer_problemas(pagina: str) -> list[dict[str, Any]]:
    """La tabla de problemas conocidos de una versión de Windows, con el detalle de cada uno."""
    salida: dict[str, dict[str, Any]] = {}
    for fila in re.findall(r"<tr[^>]*>(.*?)</tr>", pagina, re.DOTALL):
        celdas = re.findall(r"<td[^>]*>(.*?)</td>", fila, re.DOTALL)
        ancla = re.search(r'id="(\w+msg)"', fila)
        if len(celdas) != 4 or not ancla or ancla[1] in salida:
            continue
        titulo = re.search(r"<b>(.*?)</b>", celdas[0], re.DOTALL)
        b, kbs = re.search(r"\b(\d{5}\.\d+)\b", _limpio(celdas[1])), re.findall(r"KB\d{6,8}", celdas[2])
        i = pagina.find(f'id="{ancla[1]}desc"')
        fin = pagina.find('msgdesc"', i + len(ancla[1]) + 10) if i >= 0 else -1
        detalle = _limpio(pagina[i:fin if fin > 0 else i + 20_000].partition(">")[2]) if i >= 0 else ""
        cliente = re.search(r"Client:\s*(\w+)", detalle)
        salida[ancla[1]] = {"id": ancla[1], "titulo": _limpio(titulo[1]) if titulo else _limpio(celdas[0]), "resumen": _limpio(celdas[0].split("<br", 1)[-1].partition(">")[2]) if "<br" in celdas[0] else "", "build": b[1] if b else "", "kb": (re.findall(r"KB\d{6,8}", celdas[1]) or [""])[0],
                            "estado": (_limpio(celdas[2]).split() or [""])[0].lower(), "arreglo": kbs[0] if kbs else "", "detalle": detalle, "solo_servidor": bool(cliente and cliente[1] == "None")}
    return list(salida.values())


def toca(p: dict[str, Any], equipo: dict[str, Any]) -> tuple[str, str]:
    """Si un problema nombra algo que este equipo tiene, y qué es. Mira el título y el resumen: el detalle nombra demasiadas cosas."""
    if p.get("solo_servidor") and not equipo.get("servidor"):
        return "no", "servidor"
    texto = f"{p['titulo']} {p['resumen']}"
    archivos = [a for a in ARCHIVO.findall(texto) if a.lower() not in DEL_SISTEMA]
    if archivos:
        hay = next((a for a in archivos if equipo["existe"](a)), "")
        return ("si", hay) if hay else ("no", archivos[0])
    palabras = set(re.findall(r"[a-z][a-z0-9]{4,}", texto.lower()))
    for programa in equipo["programas"]:
        if suya := next((w for w in re.findall(r"[a-z][a-z0-9]{4,}", programa.lower())[:2] if w in palabras and w not in COMUNES), ""):
            return "si", programa if len(programa) < 60 else suya
    nombradas = [k for k, r in PIEZAS_RE.items() if r.search(texto)]
    sabe = [(k, equipo["tiene"].get(k)) for k in nombradas]
    if falta := next((k for k, v in sabe if v is False), ""):
        return "no", falta
    return ("si", sabe[0][0]) if sabe and all(v for _, v in sabe) else ("quizas", "")


def windows(equipo: dict[str, Any], versiones: list[dict[str, Any]] | None, problemas: list[dict[str, Any]] | None, atacadas: list[dict[str, Any]] | None, ahora: float) -> dict[str, Any]:
    """«Esperá» solo si la actualización pendiente trae algo sin resolver que le toca a este equipo, o que es grave y puede tocarle a cualquiera."""
    mia = _numero(equipo["build"])
    actual = next((v for v in versiones or [] if _numero(v["build"]) == mia), None)
    r: dict[str, Any] = {"pendientes": [], "casos": [], "motivos": [], "seguridad": 0, "atacadas": 0}
    if not versiones or problemas is None:
        return {**r, "veredicto": "no_se", "motivos": [("sin_version" if versiones == [] else "sin_datos",)]}
    if mia > _numero(versiones[0]["build"]):          # versiones de prueba
        return {**r, "veredicto": "no_se", "motivos": [("de_prueba", equipo["build"])]}
    r["pendientes"] = [v for v in versiones if _numero(v["build"]) > mia]
    for p in problemas:
        cual, por = toca(p, equipo)
        nueva = bool(p["build"]) and _numero(p["build"])[1] > mia[1]
        resuelto = p["estado"].startswith("resolved")
        if resuelto and (not r["pendientes"] or nueva):          # ya no pasa: o lo tenés arreglado, o el arreglo viene junto
            continue
        r["casos"].append({"titulo": p["titulo"], "detalle": p["resumen"], "ancla": p["id"], "toca": cual, "por": por, "grave": bool(GRAVE.search(f"{p['titulo']} {p['resumen']}")), "nueva": nueva, "resuelto": resuelto, "estado": p["estado"], "kb": p["kb"]})
    if not r["pendientes"]:
        return {**r, "veredicto": "al_dia", "motivos": [("al_dia", versiones[0]["kb"], versiones[0]["dia"])]}
    r["seguridad"] = sum(v["clase"] == "B" for v in r["pendientes"])
    r["atacadas"] = sum(a["dia"] > actual["dia"] for a in atacadas or []) if actual else 0
    frenan = [c for c in r["casos"] if c["nueva"] and not c["resuelto"] and (c["toca"] == "si" or c["toca"] == "quizas" and c["grave"])]
    if frenan:
        r["veredicto"], r["motivos"] = "espera", [("te_toca" if c["toca"] == "si" else "grave", c["titulo"], c["por"]) for c in frenan]
    elif all(v["clase"] in ("C", "D") for v in r["pendientes"]):
        r["veredicto"], r["motivos"] = "espera", [("opcional", r["pendientes"][0]["kb"])]
    else:
        r["veredicto"], r["motivos"] = "dale", [("nada_te_toca", r["pendientes"][0]["kb"])]
    if ahora - _segundos(r["pendientes"][0]["dia"]) < 4 * 86400:
        r["motivos"].append(("muy_nueva", r["pendientes"][0]["dia"]))
    return r


def _segundos(dia: str) -> float:
    return time.mktime(time.strptime(dia[:10], "%Y-%m-%d"))


def leer_apt(texto: str) -> list[dict[str, Any]]:
    """Lo que apt instalaría, según «apt-get -s dist-upgrade»."""
    return [{"nombre": n, "de": de or "", "version": v, "seguridad": "-security" in resto} for n, de, v, resto in re.findall(r"^Inst (\S+)(?: \[([^\]]*)\])? \((\S+) ([^)]*)\)", texto, re.MULTILINE)]


def leer_apt_lista(texto: str) -> list[dict[str, Any]]:
    """Lo mismo, según «apt list --upgradable»: contesta aunque haya una instalación a medias."""
    return [{"nombre": n, "de": de, "version": v, "seguridad": "-security" in donde} for n, donde, v, de in re.findall(r"^([^/\s]+)/(\S+) (\S+) \S+ \[upgradable from: ([^\]]+)\]", texto, re.MULTILINE)]


def leer_dnf(texto: str) -> list[dict[str, Any]]:
    salida = []
    for linea in texto.splitlines():
        if linea.startswith(("Obsoleting", "Security:")):
            break
        if (c := linea.split()) and len(c) == 3 and "." in c[0] and re.match(r"\d", c[1]):
            salida.append({"nombre": c[0].rpartition(".")[0], "de": "", "version": c[1].split(":")[-1], "seguridad": False})
    return salida


def leer_pacman(texto: str) -> list[dict[str, Any]]:
    return [{"nombre": n, "de": a, "version": b.split(":")[-1], "seguridad": False} for n, a, b in re.findall(r"^(\S+) (\S+) -> (\S+)$", texto, re.MULTILINE)]


def fuente_de(nombre: str, fuentes: dict[str, str]) -> str:
    """El paquete de origen. El núcleo viene repartido en varios, y uno nuevo todavía no está instalado."""
    f = fuentes.get(nombre, nombre)
    if re.match(r"linux-(meta|signed|restricted)", f) or re.match(r"linux-(image|headers|modules|generic|tools)", f):
        return "linux" + (m[0] if (m := re.search(r"-(hwe|oem|aws|azure|gcp)(-[\d.]+)?", f)) else "")
    return f


def ubuntu(equipo: dict[str, Any], tareas: list[dict[str, Any]], ahora: float) -> list[dict[str, Any]]:
    """Reportes abiertos de «esto se rompió con una actualización» sobre los paquetes pendientes."""
    codigo, casos = equipo["codigo"], {}
    suyas: dict[str, set[str]] = {}
    for p in equipo["pendientes"]:
        suyas.setdefault(fuente_de(p["nombre"], equipo["fuentes"]), set()).add(p["version"])
    for t in tareas:
        m = re.match(r"(\S+) \(Ubuntu(?: (\w+))?\)", t["bug_target_name"])
        titulo = _limpio(re.sub(r'^Bug #\d+ in [^:]+: "(.*)"$', r"\1", t["title"], flags=re.DOTALL))
        if not m or m[1] not in suyas or ahora - _segundos(t["date_created"]) > RECIENTE * 86400 or (m[2] or codigo).lower() != codigo or t["status"] in ("Fix Released", "Invalid", "Won't Fix"):
            continue
        series = {s for s in re.findall(r"\b(?:trusty|xenial|bionic|focal|jammy|noble|oracular|plucky|questing|resolute|[12]\d\.(?:04|10))\b", titulo.lower())}
        if series and not series & {codigo, equipo["version"]}:          # habla de otra versión de Ubuntu
            continue
        nombra = {v for v in re.findall(r"\d+\.\d+[\w.+~-]*\d", titulo) if len(v) > 4 and v != equipo["version"]}
        exacta = any(v.split(":")[-1].startswith(n) for n in nombra for v in suyas[m[1]])
        if nombra and not exacta:          # habla de otra versión del programa
            continue
        confirmado = t["status"] != "New" or t["importance"] in ("High", "Critical")
        casos[t["web_link"].rpartition("/")[2]] = {"titulo": titulo, "detalle": m[1], "url": t["web_link"], "toca": "si" if exacta or confirmado else "quizas", "por": m[1], "grave": bool(GRAVE.search(titulo)), "nueva": True, "resuelto": False, "estado": t["status"].lower(), "kb": ""}
    return list(casos.values())


def fedora(equipo: dict[str, Any], cambios: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Las actualizaciones pendientes que alguien probó y votó en contra. Anota cuántas no estaban en la lista."""
    suyas: dict[str, list[dict[str, Any]]] = {}
    casos, vistas = [], set()
    for p in equipo["pendientes"]:
        suyas.setdefault(f"{fuente_de(p['nombre'], equipo['fuentes'])}-{p['version']}", []).append(p)
    for c in cambios:
        nvr = next((b["nvr"] for b in c["builds"] if b["nvr"] in suyas), "")
        vistas.add(nvr)
        if nvr and c["type"] == "security":
            for p in suyas[nvr]:
                p["seguridad"] = True
        if quejas := [x for x in c["comments"] if x["karma"] < 0] if nvr else []:
            casos.append({"titulo": nvr, "detalle": _limpio(quejas[-1]["text"])[:300], "url": c["url"], "toca": "si" if (c["karma"] or 0) <= 0 else "quizas", "por": nvr, "grave": any(GRAVE.search(q["text"]) for q in quejas), "nueva": True, "resuelto": False, "estado": f"{c['karma'] or 0:+d}", "kb": ""})
    equipo["sin_ficha"] = sum(len(p) for nvr, p in suyas.items() if nvr not in vistas)
    return casos


def leer_noticias(xml: str) -> list[dict[str, Any]]:
    """Los avisos de Arch. Son pocos y fijos: alcanza con buscar las etiquetas."""
    salida = []
    for item in re.findall(r"<item>(.*?)</item>", xml, re.DOTALL):
        x = {k: html.unescape(m[1]).strip() if (m := re.search(rf"<{k}>(.*?)</{k}>", item, re.DOTALL)) else "" for k in ("title", "link", "description", "pubDate")}
        try:
            dia = time.mktime(time.strptime(x["pubDate"][:25].strip(), "%a, %d %b %Y %H:%M:%S"))
        except ValueError:
            continue
        salida.append({"titulo": _limpio(x["title"]), "url": x["link"], "detalle": _limpio(x["description"])[:400], "cuando": dia})
    return salida


def arch(equipo: dict[str, Any], noticias: list[dict[str, Any]], ahora: float) -> list[dict[str, Any]]:
    """Los avisos recientes que nombran un paquete pendiente: suelen pedir un paso a mano antes de actualizar."""
    pendientes, casos = {p["nombre"] for p in equipo["pendientes"]}, []
    for n in noticias:
        nombra = sorted(pendientes & set(re.findall(r"[a-z0-9][\w.+-]*\w", n["titulo"].lower())), key=len)
        if nombra and ahora - n["cuando"] < RECIENTE * 86400:
            casos.append({"titulo": n["titulo"], "detalle": n["detalle"], "url": n["url"], "toca": "si", "por": nombra[-1], "grave": bool(MANUAL.search(n["titulo"])), "nueva": True, "resuelto": False, "estado": "", "kb": ""})
    return casos


def linux(equipo: dict[str, Any], casos: list[dict[str, Any]] | None, ahora: float) -> dict[str, Any]:
    """«casos» viene en None cuando no hay una lista oficial que se pueda leer, o cuando no se pudo bajar."""
    pendientes = equipo["pendientes"]
    r: dict[str, Any] = {"pendientes": sorted(pendientes or [], key=lambda p: not p["seguridad"]), "casos": casos or [], "seguridad": sum(p["seguridad"] for p in pendientes or []), "atacadas": 0, "motivos": []}
    viejas = int((ahora - equipo["listas"]) / 86400) if equipo.get("listas") else 0
    if equipo.get("rota"):
        r["veredicto"], r["motivos"] = "espera", [("rota",)]
    elif pendientes is None:
        r["veredicto"], r["motivos"] = "no_se", [("sin_pendientes",)]
    elif not pendientes and viejas <= 7:
        r["veredicto"], r["motivos"] = "al_dia", [("al_dia_linux",)]
    elif not pendientes:
        r["veredicto"] = "no_se"
    elif casos is None:
        r["veredicto"], r["motivos"] = "no_se", [("sin_datos" if equipo["distro"] in CON_LISTA else "sin_lista", equipo["sistema"])]
    elif frenan := [c for c in casos if c["toca"] == "si" or c["grave"]]:
        r["veredicto"], r["motivos"] = "espera", [("te_toca" if c["toca"] == "si" else "grave", c["titulo"], c["por"]) for c in frenan]
    else:
        r["veredicto"], r["motivos"] = "dale", [("nada_te_toca_linux", len(pendientes))]
    if sin := equipo.get("sin_ficha"):
        r["motivos"].append(("sin_ficha", sin))
        if r["veredicto"] == "dale" and sin * 2 > len(pendientes or []):          # no miré la mayoría: no puedo decir dale
            r["veredicto"], r["motivos"] = "no_se", r["motivos"][1:]
    if viejas > 7:
        r["motivos"].append(("listas_viejas", viejas))
    if equipo.get("soporte") and _segundos(equipo["soporte"]) < ahora:
        r["motivos"].append(("sin_soporte", equipo["soporte"]))
    return r


CON_LISTA: dict[str, Callable[..., list[dict[str, Any]]]] = {"ubuntu": ubuntu, "fedora": fedora, "arch": arch}
