"""Las imágenes de la documentación, con un equipo inventado. Uso, desde la raíz:  python docs/fuentes/capturas.py"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import threading
import time
from html import escape
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any

RAIZ = Path(__file__).parents[2]
sys.path.insert(0, str(RAIZ))
from holdfire import __main__ as programa
from holdfire import consola as consola_
from holdfire import motor, textos
from holdfire.terminal import CUARTOS
from holdfire.ventana import Ventana

NAVEGADOR = next(p for p in (Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"), Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")) if p.exists())
def problema(n: int, titulo: str, resumen: str, build: str, estado: str = "Confirmed", arreglo: str = "") -> str:
    return f'<tr><td><div id="{n}msg"></div><b>{titulo}</b><br>{resumen}<br></td><td>OS Build {build} KB5099001</td><td>{estado}<br>{arreglo}</td><td>2026-12-18</td></tr>'


EN = [problema(1, "Sound might stop working on devices with Vortex Audio", "Apps that use the Vortex Audio driver might lose sound after the update.", "26300.10900"), problema(2, "Task Manager might show the wrong processor speed", "The speed shown might stay at the base value.", "26300.10900"),
      problema(3, "Printers connected by USB might print blank pages", "Restarting the printer helps for a while.", "26300.10900"), problema(4, "SQL Server connections might stay open", "Linked servers can pile up connections.", "26300.10800", "Resolved", "KB5099001")]
ES = [problema(1, "El sonido puede dejar de funcionar en equipos con Vortex Audio", "Las aplicaciones que usan el controlador de Vortex Audio pueden quedarse sin sonido después de actualizar.", "26300.10900"), problema(2, "El Administrador de tareas puede mostrar mal la velocidad del procesador", "La velocidad puede quedar fija en el valor base.", "26300.10900"),
      problema(3, "Las impresoras conectadas por USB pueden imprimir hojas en blanco", "Reiniciar la impresora ayuda por un rato.", "26300.10900"), problema(4, "Las conexiones de SQL Server pueden quedar abiertas", "Los servidores vinculados pueden acumular conexiones.", "26300.10800", "Resolved", "KB5099001")]
VERSIONES = "".join(f"<tr><td>2026-{m} B</td><td>2026-{m}-08</td><td>26300.{b}</td><td>{k}</td></tr>" for m, b, k in ((12, 10900, "KB5099001"), (11, 10800, "KB5098001")))
ATACADAS = json.dumps({"vulnerabilities": [{"vendorProject": "Microsoft", "product": "Windows", "dateAdded": "2026-12-02"}] * 2})
programa.red.varias = lambda _: [f'<table>{"".join(EN)}</table><h2 id="issue-details"></h2>', f'<table>{"".join(ES)}</table>', VERSIONES, ATACADAS]


def equipo(idioma: str, programas: tuple[str, ...]) -> Any:
    programa.sistema = SimpleNamespace(leer=lambda: {"windows": True, "sistema": "Windows 11 26H2", "version": "26H2", "build": "26300.10800", "servidor": False, "programas": programas, "tiene": dict.fromkeys(motor.PIEZAS, False), "existe": lambda _: False})  # type: ignore[assignment]
    e = programa.Equipo(textos.TEXTOS[idioma])
    e.leer()
    return e


def foto(url: str, salida: str, ancho: int, alto: int, escala: float = 1.5) -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
        subprocess.run([str(NAVEGADOR), "--headless=new", f"--user-data-dir={perfil}", "--hide-scrollbars", "--force-prefers-reduced-motion", f"--force-device-scale-factor={escala}", f"--window-size={ancho},{alto}",
                        "--virtual-time-budget=6000", f"--screenshot={RAIZ / 'docs/capturas' / salida}", url], capture_output=True, timeout=60, check=True)


def ventana(idioma: str, salida: str, alto: int, *programas: str, escala: float = 1.5) -> None:
    """La página de verdad, servida como siempre."""
    v = Ventana(equipo(idioma, programas), idioma, None)
    v.leer()
    s = ThreadingHTTPServer(("127.0.0.1", 0), v._pedidos())
    threading.Thread(target=s.serve_forever, daemon=True).start()
    foto(f"http://127.0.0.1:{s.server_address[1]}/{v.clave}/", salida, 1280, alto, escala)
    s.shutdown()


def consola(idioma: str) -> None:
    """La terminal a pantalla completa, letra por letra. En Linux, que es donde hay consola."""
    ancho, alto = 120, 36
    e = equipo(idioma, ())
    pendientes = [{"nombre": n, "de": "", "version": v, "seguridad": s} for n, v, s in (("vortex-audio", "6.2-1", False), ("openssl", "3.5.5-1", True), ("curl", "8.18.0-1", True))]
    caso = {"titulo": "vortex-audio 6.2: no sound after the update", "detalle": "vortex-audio", "toca": "si", "nueva": True, "resuelto": False, "grave": False, "por": "vortex-audio", "url": "https://bugs.launchpad.net/bugs/1", "estado": ""}
    e.r = {**motor.linux({"distro": "ubuntu", "sistema": "Ubuntu 26.04 LTS", "pendientes": pendientes}, [caso], 0), "sistema": "Ubuntu 26.04 LTS", "pagina": {}, "traducidos": {}, "fuentes": [("Ubuntu: Launchpad, regression-update", "https://bugs.launchpad.net/ubuntu", True)]}
    e.leer = lambda: None
    c = consola_.Consola(SimpleNamespace(tamano=lambda: (ancho, alto), colores=1 << 24, ensuciar=lambda: None), e)
    c.tarea.hilo.join()  # type: ignore[union-attr]
    while not (c.fase == "final" and c.lista_escena):          # adelanta el reloj hasta la respuesta
        c.pintar(0.1)
        c.desde -= 1
        time.sleep(0.01)
    c.desde, c.chispas = time.monotonic() - 5, []
    html = ['<meta charset="utf-8"><body style="margin:0;background:#04040c"><pre style="margin:0;font:16px/20px Cascadia Mono,Consolas,monospace">']
    for n, (letra, frente, fondo, fuerte) in enumerate(c.pintar(0.1)):
        estilo, cuartos = f"background:rgb{tuple(fondo)}", CUARTOS.get(letra)
        if cuartos is None:
            estilo += f";color:rgb{tuple(frente)};font-weight:{700 if fuerte else 400}"
        elif cuartos:          # los bloques se pintan: la letra del navegador deja rayas
            estilo = "background:" + ",".join(f"linear-gradient(rgb{tuple(frente)} 0 0) {x} {y}/50.5% 50.5% no-repeat" for bit, x, y in ((1, 0, 0), (2, "100%", 0), (4, 0, "100%"), (8, "100%", "100%")) if cuartos & bit) + f",rgb{tuple(fondo)}"
        html.append(f'<span style="display:inline-block;width:10px;height:20px;vertical-align:top;overflow:hidden;{estilo}">{escape(letra) if cuartos is None else ""}</span>' + "\n" * (n % ancho == ancho - 1))
    with tempfile.TemporaryDirectory() as d:
        a = Path(d) / "c.html"
        a.write_text("".join(html), encoding="utf-8")
        foto(a.as_uri(), f"consola.{idioma}.png", ancho * 10, alto * 20, 2)          # a 1,5 quedan rayas entre las celdas


def main() -> None:
    (RAIZ / "docs/capturas").mkdir(exist_ok=True)
    for i in ("es", "en"):
        ventana(i, f"espera.{i}.webp", 720, "Vortex Audio 6")
        ventana(i, f"dale.{i}.webp", 720)
        consola(i)
    ventana("en", "vista-previa.jpg", 640, "Vortex Audio 6", escala=1)


if __name__ == "__main__":
    main()
