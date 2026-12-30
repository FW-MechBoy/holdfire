"""Baja las listas públicas de cada fabricante. Se piden enteras: a nadie se le cuenta qué hay instalado en este equipo."""
from __future__ import annotations

import gzip
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from . import __version__

TOPE = 15_000_000
SALUD = "https://learn.microsoft.com/{}/windows/release-health/"
ATACADAS = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
REGRESIONES = "https://api.launchpad.net/1.0/ubuntu?ws.op=searchTasks&tags=regression-update&order_by=-datecreated&ws.size=150"
CAMBIOS = "https://bodhi.fedoraproject.org/updates/?releases=F{}&status=stable&rows_per_page=50&page={}"
NOTICIAS = "https://archlinux.org/feeds/news/"
SERVIDORES = {20348: "server-2022", 17763: "10-1809-and-windows-server-2019", 14393: "10-1607-and-windows-server-2016", 26100: "server-2025"}


def bajar(url: str) -> str | None:
    """El texto, o nada si no se pudo."""
    pedido = urllib.request.Request(url, headers={"User-Agent": f"holdfire/{__version__}", "Accept": "application/json" if "bodhi." in url else "*/*", "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(pedido, timeout=45) as r:
            datos = r.read(TOPE)
            return (gzip.decompress(datos) if r.headers.get("Content-Encoding") == "gzip" else datos).decode("utf-8", "replace")
    except (OSError, ValueError, EOFError):
        return None


def varias(urls: list[str], juntas: int = 4) -> list[str | None]:
    with ThreadPoolExecutor(juntas) as hilos:
        return list(hilos.map(bajar, urls))


def datos(texto: str | None) -> Any:
    try:
        return json.loads(texto) if texto else None
    except ValueError:
        return None


def paginas_windows(equipo: dict[str, Any]) -> tuple[str, str]:
    """Las dos páginas de Microsoft para esta versión: la de problemas y la de versiones publicadas."""
    build = int(equipo["build"].split(".")[0])
    if equipo["servidor"]:
        return "status-windows-" + SERVIDORES.get(build, "desconocido"), "windows-server-release-info"
    nombre = "11" if build >= 22000 else "10"
    return f"status-windows-{nombre}-{equipo['version'].lower()}", "windows11-release-information" if nombre == "11" else "release-information"
