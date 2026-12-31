"""holdfire: abre la ventana, o contesta en la terminal. No instala ni bloquea nada."""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from typing import Any

from . import __version__, consola, motor, red, terminal, textos

WINDOWS = os.name == "nt"
if WINDOWS:
    from . import windows as sistema
else:
    from . import linux as sistema  # type: ignore[no-redef]

COLOR = {"espera": "1;38;2;255;46;77", "dale": "1;38;2;61;255;154", "al_dia": "1;38;2;61;255;154", "no_se": "1;38;2;255;194;61", "gris": "38;2;135;160;155", "": "1"}
SALIDA = {"dale": 0, "al_dia": 0, "espera": 1, "no_se": 2}


class Equipo:
    """Este equipo, y lo que se sabe hoy de lo que tiene pendiente."""

    def __init__(self, t: dict[str, Any]) -> None:
        self.t, self.fase = t, "leyendo"
        self.r: dict[str, Any] | None = None

    def leer(self) -> None:
        self.fase = "leyendo"
        e = sistema.leer()
        self.fase = "bajando"
        self.r = self._windows(e) if e["windows"] else self._linux(e)

    def _windows(self, e: dict[str, Any]) -> dict[str, Any]:
        problemas, versiones = red.paginas_windows(e)
        urls = {i: red.SALUD.format(p) + problemas for i, p in (("en", "en-us"), ("es", "es-es"))}
        historia = red.SALUD.format("en-us") + versiones
        en, es, h, kev = red.varias([urls["en"], urls["es"], historia, red.ATACADAS])
        lista = motor.leer_problemas(en) if en and "issue-details" in en else None          # una página sin esa parte no es la que se espera
        ataques = [{"dia": v["dateAdded"]} for v in (red.datos(kev) or {}).get("vulnerabilities", ()) if v["vendorProject"] == "Microsoft" and "Windows" in v["product"]]
        r = motor.windows(e, motor.leer_versiones(h, int(e["build"].split(".")[0])) if h else None, lista, ataques, time.time())
        return {**r, "sistema": f"{e['sistema']} · {e['build']}", "pagina": urls, "traducidos": {p["id"]: (p["titulo"], p["resumen"]) for p in motor.leer_problemas(es or "")},
                "fuentes": [("Microsoft: Windows release health", urls, lista is not None), ("Microsoft: Windows release information", historia, bool(h)), ("CISA: Known Exploited Vulnerabilities", red.ATACADAS, bool(ataques))]}

    def _linux(self, e: dict[str, Any]) -> dict[str, Any]:
        casos, fuentes, ahora = None, [], time.time()
        if e["pendientes"] and e["distro"] == "ubuntu":
            d = red.datos(red.bajar(red.REGRESIONES))
            casos = motor.ubuntu(e, d["entries"], ahora) if d else None
            fuentes = [("Ubuntu: Launchpad, regression-update", "https://bugs.launchpad.net/ubuntu/+bugs?field.tag=regression-update", bool(d))]
        elif e["pendientes"] and e["distro"] == "fedora":
            paginas = [red.datos(x) for x in red.varias([red.CAMBIOS.format(e["version"], n) for n in (1, 2, 3, 4)], 2)]          # de a dos: es un servidor lento
            casos = motor.fedora(e, [u for p in paginas for u in p["updates"]]) if all(paginas) else None
            fuentes = [("Fedora: Bodhi", "https://bodhi.fedoraproject.org/updates/?releases=F" + e["version"], all(paginas))]
        elif e["pendientes"] and e["distro"] == "arch":
            x = red.bajar(red.NOTICIAS)
            casos = motor.arch(e, motor.leer_noticias(x), ahora) if x and "<rss" in x else None
            fuentes = [("Arch Linux: News", "https://archlinux.org/news/", casos is not None)]
        return {**motor.linux(e, casos, ahora), "sistema": e["sistema"], "pagina": {}, "traducidos": {}, "fuentes": fuentes}

    def informe(self) -> dict[str, Any]:
        return textos.informe(self.t, self.r or {})


def limpio(texto: str) -> str:
    # Los textos vienen de internet: sin los caracteres de control no pueden escribirle órdenes a la terminal.
    return re.sub(r"[\x00-\x1f\x7f-\x9f]", "", texto)


def pintar(texto: str, color: str) -> str:
    return f"\x1b[{COLOR[color]}m{limpio(texto)}\x1b[0m" if sys.stdout.isatty() and not os.environ.get("NO_COLOR") else limpio(texto)


def mostrar(e: Equipo) -> int:
    u, i = e.t["ui"], e.informe()
    v = i["veredicto"]
    print("\n" + pintar(u["lema"], "") + "  " + pintar(i["sistema"], "gris") + "\n\n  " + pintar(i["palabra"].upper(), v))
    for m in i["motivos"]:
        print("  " + limpio(m))
    if i["riesgo"]:
        print("\n" + pintar(f"// {u['riesgo'].upper()}", "no_se"))
        for m in i["riesgo"]:
            print("  " + m)
    for k, color in (("si", "espera"), ("quizas", "no_se"), ("no", "gris")):
        if i["casos"][k]:
            print("\n" + pintar(f"// {u[k].upper()}", color))
            for c in i["casos"][k]:
                print("  " + pintar(c["titulo"], "") + (f"\n    {limpio(c['nota'])}" if c["nota"] else "") + "\n    " + pintar(c["url"], "gris"))
    if i["pendientes"]:
        print("\n" + pintar(f"// {u['pendientes'].upper()}", ""))
        for p in i["pendientes"][:12]:
            print(f"  {limpio(p['nombre'])} {pintar(p['detalle'], 'gris')}")
        if len(i["pendientes"]) > 12:
            print("  " + pintar(u["mas"].format(len(i["pendientes"]) - 12), "gris"))
    if i["fuentes"]:
        print("\n" + pintar(f"// {u['fuentes'].upper()}", ""))
        for f in i["fuentes"]:
            print(f"  {f['nombre']} {pintar(f['url'] if f['bien'] else u['sin_bajar'], 'gris' if f['bien'] else 'espera')}")
    print("\n  " + pintar(u["limite"], "gris") + "\n")
    return SALIDA[v]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if WINDOWS:
        os.system("")          # prende los colores de la consola vieja
    previo = argparse.ArgumentParser(add_help=False)
    previo.add_argument("--idioma", "--lang", choices=("es", "en"), default=textos.idioma_del_sistema())
    idioma = previo.parse_known_args()[0].idioma
    t = textos.TEXTOS[idioma]
    a = t["ayuda"]
    p = argparse.ArgumentParser(prog="holdfire", description=a["que"])
    p.add_argument("--version", action="version", version=f"Holdfire {__version__}. {t['consola']['hecho']}: https://github.com/FW-MechBoy/holdfire")
    p.add_argument("--idioma", "--lang", choices=("es", "en"), help=a["idioma"])
    p.add_argument("--consola", "--console", action="store_true", help=argparse.SUPPRESS if WINDOWS else a["consola"])
    p.add_argument("--texto", "--text", action="store_true", help=a["texto"])
    d = p.parse_args()
    d.consola &= not WINDOWS          # en Windows siempre es la ventana
    e = Equipo(t)
    sin_escritorio = not WINDOWS and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    if not d.texto and (d.consola or sin_escritorio) and terminal.sirve():
        return consola.abrir(e)
    if d.texto or d.consola or sin_escritorio:
        print(t["ui"]["bajando"] + "...", file=sys.stderr)
        try:
            e.leer()
        except (ValueError, OSError, RuntimeError, KeyError) as x:
            print(textos.decir(t, x), file=sys.stderr)
            return 3
        return mostrar(e)
    from .ventana import Ventana
    salida = Ventana(e, idioma, sistema).abrir()
    return consola.abrir(e) if salida == 2 and not WINDOWS and terminal.sirve() else salida          # sin navegador, la consola


def correr() -> int:
    try:
        salida = main()
        if sys.stdout:          # con pythonw no hay
            sys.stdout.flush()
        return salida
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())          # para que Python no se queje al cerrar
        return 0


if __name__ == "__main__":
    sys.exit(correr())
