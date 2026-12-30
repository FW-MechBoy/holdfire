"""Las imágenes de la documentación, con un equipo inventado. Uso, desde la raíz:  python docs/fuentes/capturas.py"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import threading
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
from holdfire.terminal import Pantalla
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
        subprocess.run([str(NAVEGADOR), "--headless=new", f"--user-data-dir={perfil}", "--disable-gpu", "--hide-scrollbars", "--force-prefers-reduced-motion", f"--force-device-scale-factor={escala}", f"--window-size={ancho},{alto}",
                        "--virtual-time-budget=6000", f"--screenshot={RAIZ / 'docs/capturas' / salida}", url], capture_output=True, timeout=60, check=True)


def ventana(idioma: str, salida: str, alto: int, *programas: str) -> None:
    """La página de verdad, servida como siempre."""
    v = Ventana(equipo(idioma, programas), idioma, None)
    v.leer()
    s = ThreadingHTTPServer(("127.0.0.1", 0), v._pedidos())
    threading.Thread(target=s.serve_forever, daemon=True).start()
    foto(f"http://127.0.0.1:{s.server_address[1]}/{v.clave}/", salida, 1240, alto)
    s.shutdown()


def pantalla(hacer: Any, salida: str) -> None:
    """La consola a pantalla completa, letra por letra."""
    p = Pantalla(consola_.FONDO, (120, 36))
    hacer(p)
    html = [f'<meta charset="utf-8"><body style="margin:0;background:rgb{p.fondo}"><pre style="margin:0;font:16px/20px Cascadia Mono,Consolas,monospace">']
    for fila in p.celdas:
        for letra, frente, fondo, fuerte in fila:
            medio = letra == "▀"
            estilo = f"background:linear-gradient(rgb{frente} 50%,rgb{fondo} 50%)" if medio else f"background:rgb{fondo};color:rgb{frente};font-weight:{700 if fuerte else 400}"
            html.append(f'<span style="display:inline-block;width:10px;height:20px;vertical-align:top;overflow:hidden;{estilo}">{"" if medio else escape(letra)}</span>')
        html.append("\n")
    with tempfile.TemporaryDirectory() as d:
        a = Path(d) / "c.html"
        a.write_text("".join(html), encoding="utf-8")
        foto(a.as_uri(), salida, 1200, 720, 2)


def barrera(idioma: str, p: Pantalla) -> None:
    c = consola_.Consola(equipo(idioma, ("Vortex Audio 6",)))
    c.tarea.hilo.join()  # type: ignore[union-attr]
    c.avanzar()
    c.dibujar(p, 4.2)


def main() -> None:
    (RAIZ / "docs/capturas").mkdir(exist_ok=True)
    portada = (RAIZ / "docs/fuentes/portada.html").as_uri()
    for i in ("es", "en"):
        foto(f"{portada}?{i}", f"portada.{i}.png", 1280, 560, 2)
        ventana(i, f"espera.{i}.png", 900, "Vortex Audio 6")
        ventana(i, f"dale.{i}.png", 660)
        pantalla(lambda p, i=i: barrera(i, p), f"consola.{i}.png")
    foto(f"{portada}?en", "vista-previa.png", 1280, 640, 1)


if __name__ == "__main__":
    main()
