"""Qué Linux es y qué tiene por actualizar. Pregunta al gestor de paquetes sin instalar nada."""
from __future__ import annotations

import contextlib
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from . import motor

LISTAS = {"apt": "/var/lib/apt/lists", "pacman": "/var/lib/pacman/sync"}


def _correr(orden: list[str], bien: tuple[int, ...] = (0,)) -> str | None:
    try:
        r = subprocess.run(orden, check=False, capture_output=True, timeout=90, stdin=subprocess.DEVNULL, env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.decode("utf-8", "replace") if r.returncode in bien else None


def _fecha(carpeta: str) -> float:
    """Cuándo se bajaron por última vez las listas de paquetes."""
    with contextlib.suppress(OSError):
        return max((p.stat().st_mtime for p in (*Path(carpeta).glob("*Release"), *Path(carpeta).glob("*.db"), Path(carpeta) / "partial") if p.exists()), default=0.0)
    return 0.0


def leer(raiz: str = "/") -> dict[str, Any]:
    datos = dict(re.findall(r'^(\w+)="?([^"\n]*)"?$', _texto(raiz + "etc/os-release"), re.MULTILINE))
    distro = datos.get("ID", "")
    e: dict[str, Any] = {"windows": False, "sistema": datos.get("PRETTY_NAME") or "Linux", "distro": distro, "version": datos.get("VERSION_ID", ""), "codigo": datos.get("VERSION_CODENAME", ""), "pendientes": None, "fuentes": {}, "listas": 0.0, "soporte": datos.get("SUPPORT_END", "")}
    if shutil.which("apt-get"):
        texto = _correr(["apt-get", "-s", "-o", "Debug::NoLocking=1", "dist-upgrade"])
        e["pendientes"], e["listas"] = motor.leer_apt(texto) if texto is not None else None, _fecha(LISTAS["apt"])
        if texto is None and (lista := _correr(["apt", "list", "--upgradable"])) is not None:          # se niega a calcular cuando quedó algo a medias
            e["pendientes"], e["rota"] = motor.leer_apt_lista(lista), True
        fuentes = _correr(["dpkg-query", "-W", "-f", "${Package} ${source:Package}\n"])
    elif dnf := shutil.which("dnf") or shutil.which("yum"):
        texto = _correr([dnf, "-q", "check-update"], (0, 100))          # 100: hay algo para actualizar
        e["pendientes"] = motor.leer_dnf(texto) if texto is not None else None
        fuentes = re.sub(r"-[^-\s]+-[^-\s]+\.src\.rpm", "", _correr(["rpm", "-qa", "--qf", "%{NAME} %{SOURCERPM}\n"]) or "")
    elif shutil.which("pacman"):
        propio = shutil.which("checkupdates")          # el de Arch baja las listas aparte, sin tocar las del sistema
        texto = _correr([propio], (0, 2)) if propio else _correr(["pacman", "-Qu"], (0, 1))
        e["pendientes"], fuentes = motor.leer_pacman(texto) if texto is not None else None, ""
        e["listas"] = 0.0 if propio else _fecha(LISTAS["pacman"]) or 1.0
    else:
        fuentes = ""
    e["fuentes"] = dict(x.split(" ", 1) for x in (fuentes or "").splitlines() if " " in x)
    return e


def _texto(ruta: str) -> str:
    try:
        return Path(ruta).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
