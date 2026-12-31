"""La ventana: una página que se sirve solo a esta máquina y se abre en Edge o Chrome sin la barra del navegador.

La dirección lleva una clave al azar que cambia en cada uso, así otra página u otro usuario no puede pedirle nada. Se apaga sola al cerrar la ventana.
"""
from __future__ import annotations

import json
import os
import secrets
import subprocess
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from . import textos

SIN_SENALES = 150          # segundos: con la ventana minimizada, el navegador avisa una vez por minuto
CIERRE = 4
SEGURIDAD = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"


def _navegador(url: str) -> bool:
    for base in filter(None, map(os.environ.get, ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"))):
        for programa in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            if (ruta := Path(base) / programa).exists():
                # de invitado: sin historial ni los avisos de bienvenida del navegador, que tapan la ventana
                perfil = Path(os.environ.get("LOCALAPPDATA", base)) / "Holdfire" / "ventana"
                subprocess.Popen([str(ruta), f"--app={url}", f"--user-data-dir={perfil}", "--window-size=1280,860", "--guest", "--no-first-run", "--no-default-browser-check",
                                  "--disable-features=CalculateNativeWinOcclusion"])          # sin esto, si nace tapada por otra ventana queda negra
                return True
    return webbrowser.open(url)


class Ventana:
    def __init__(self, equipo: Any, idioma: str, sistema: Any) -> None:
        self.equipo, self.idioma, self.sistema, self.t = equipo, idioma, sistema, equipo.t
        self.clave, self.candado = secrets.token_urlsafe(24), threading.Lock()
        self.limite, self.cierre, self.vista, self.leido = 0.0, 0.0, False, False
        self.error: Exception | None = None

    def pagina(self) -> str:
        datos = json.dumps(self.t["ui"], ensure_ascii=False).replace("<", "\\u003c")
        return Path(__file__).with_name("pagina.html").read_text(encoding="utf-8").replace("__IDIOMA__", self.idioma).replace("__TEXTOS__", datos)

    def senal(self, ruta: str) -> None:
        """Mueve la hora de apagarse."""
        with self.candado:
            ahora, self.vista = time.monotonic(), True
            if ruta == "cerrar":          # si solo se recargó, el pedido de la página nueva llega antes de este plazo
                self.cierre, self.limite = ahora, ahora + CIERRE
            elif ruta != "sigo" or ahora > self.cierre + 1:
                self.limite = ahora + SIN_SENALES

    def leer(self) -> None:
        self.leido, self.error = False, None
        try:
            self.equipo.leer()
            self.equipo.informe()          # si los datos no se pueden contar, también es una falla: en «inicio» parecería que el programa se cerró
            self.leido = True
        except Exception as e:  # noqa: BLE001 - la persona solo ve la ventana: cualquier falla se dice ahí
            self.error = e

    def inicio(self) -> dict[str, Any]:
        """La respuesta o, si algo falló, un «no lo sé» con el motivo. Los dos en el idioma de ahora."""
        r = textos.fallo(self.t, textos.decir(self.t, e)) if (e := self.error) else self.equipo.informe() if self.leido else {}
        return {"listo": bool(r), "fase": self.t["ui"][self.equipo.fase], **r}

    def pedido(self, ruta: str, d: dict[str, Any]) -> Any:
        if ruta == "idioma" and d.get("a") in textos.TEXTOS:
            self.idioma = d["a"]
            self.t = self.equipo.t = textos.TEXTOS[self.idioma]
            return self.t["ui"]
        if ruta == "otra" and (self.leido or self.error):          # si ya está mirando, no empieza otra vez
            self.leido, self.error = False, None
            threading.Thread(target=self.leer, daemon=True).start()
        return {}

    def _pedidos(self) -> type[BaseHTTPRequestHandler]:
        ventana = self

        class Pedidos(BaseHTTPRequestHandler):
            def log_message(self, *_: Any) -> None:
                pass

            def _ruta(self) -> str | None:
                """Solo a quien trae la clave y llama por la dirección local."""
                _, clave, *resto = (*self.path.split("/", 2), "")
                propio = self.headers.get("Host") == f"127.0.0.1:{self.server.server_address[1]}"
                if not propio or not secrets.compare_digest(clave.encode(), ventana.clave.encode()):
                    self.send_error(404)
                    return None
                ventana.senal(resto[0])
                return resto[0]

            def _contestar(self, cuerpo: str, tipo: str = "application/json", codigo: int = 200) -> None:
                datos = cuerpo.encode()
                self.send_response(codigo)
                for k, v in (("Content-Type", tipo), ("Content-Length", str(len(datos))), ("Cache-Control", "no-store"), ("Referrer-Policy", "no-referrer"), ("X-Content-Type-Options", "nosniff"), ("Content-Security-Policy", SEGURIDAD)):
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(datos)

            def do_GET(self) -> None:
                ruta = self._ruta()
                if ruta == "":
                    self._contestar(ventana.pagina(), "text/html; charset=utf-8")
                elif ruta == "inicio":
                    self._contestar(json.dumps(ventana.inicio()))
                elif ruta == "sigo":
                    self._contestar("{}")
                elif ruta is not None:
                    self.send_error(404)

            def do_POST(self) -> None:
                ruta = self._ruta()
                if ruta is None:
                    return
                cuerpo = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 50_000))
                try:
                    self._contestar(json.dumps(ventana.pedido(ruta, json.loads(cuerpo or b"{}"))))
                except Exception as e:  # noqa: BLE001 - la persona solo ve la ventana: cualquier falla se dice ahí
                    self._contestar(json.dumps({"error": textos.decir(ventana.t, e)}), codigo=400)

        return Pedidos

    def abrir(self, navegador: bool = True) -> int:
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), self._pedidos())
        servidor.daemon_threads = True
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        threading.Thread(target=self.leer, daemon=True).start()
        url = f"http://127.0.0.1:{servidor.server_address[1]}/{self.clave}/"
        if navegador and not _navegador(url):
            servidor.shutdown()
            servidor.server_close()
            return 2
        if not navegador:
            print(url, flush=True)
        self.limite = time.monotonic() + (600 if not navegador else 30 if os.name == "nt" else 20)
        segundo_intento = not navegador or os.name != "nt"
        if navegador and os.name != "nt":
            print(self.t["consola"]["abriendo"], flush=True)
        while time.monotonic() < self.limite:
            time.sleep(0.3)
            if not self.vista and not segundo_intento and time.monotonic() > self.limite - 8:          # la ventana propia no abrió
                segundo_intento, self.limite = True, time.monotonic() + 60
                webbrowser.open(url)
        servidor.shutdown()
        servidor.server_close()
        return 0 if self.vista else 2
