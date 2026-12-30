"""Qué Windows es, y qué tiene: programas, dispositivos y papeles. Solo lee el registro; no hace falta ser administrador."""
from __future__ import annotations

import contextlib
import ctypes
import os
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

try:
    import winreg
except ImportError:          # las pruebas de este archivo también corren en Linux
    winreg = None  # type: ignore[assignment]

CLASES = r"SYSTEM\CurrentControlSet\Control\Class"
BLUETOOTH, CAMARA, PANTALLA, HUELLA, TARJETA = "{e0cbf06c-cd8b-4647-bb8a-263b43f0f974}", "{ca3e7ab9-b4c3-4ae6-8251-579ef933890f}", "{4d36e968-e325-11ce-bfc1-08002be10318}", "{53d29ef7-377c-4d14-864b-eb3a85769359}", "{50dd5230-ba8a-11d1-bf5d-0000f805f530}"
VIRTUALES = re.compile(r"microsoft (print to pdf|xps)|onenote|^fax$|send to|enviar a", re.IGNORECASE)


def _valores(raiz: Any, donde: str, vista: int = 0) -> dict[str, Any]:
    with contextlib.suppress(OSError), winreg.OpenKey(raiz, donde, 0, winreg.KEY_READ | vista) as k:
        return {n.lower(): v for n, v, _ in (winreg.EnumValue(k, i) for i in range(winreg.QueryInfoKey(k)[1]))}
    return {}


def _hijas(raiz: Any, donde: str, vista: int = 0) -> Iterator[str]:
    with contextlib.suppress(OSError), winreg.OpenKey(raiz, donde, 0, winreg.KEY_READ | vista) as k:
        yield from [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]


def existe(archivo: str) -> bool:
    raiz = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    return "/" not in archivo and "\\" not in archivo and any((raiz / d / archivo).exists() for d in ("System32/drivers", "System32"))


def _en_dominio() -> bool | None:
    nombre, estado = ctypes.c_wchar_p(), ctypes.c_int()
    try:
        red = ctypes.WinDLL("netapi32")
        if red.NetGetJoinInformation(None, ctypes.byref(nombre), ctypes.byref(estado)):
            return None
        red.NetApiBufferFree(nombre)
    except OSError:
        return None
    return estado.value == 3


def leer() -> dict[str, Any]:
    m, u = winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER
    v = _valores(m, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", winreg.KEY_WOW64_64KEY)
    build, servidor = f"{v.get('currentbuildnumber', '0')}.{v.get('ubr', 0)}", v.get("installationtype") != "Client"
    desinstalar = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    programas = sorted({str(d["displayname"]).strip() for raiz, vista in ((m, winreg.KEY_WOW64_64KEY), (m, winreg.KEY_WOW64_32KEY), (u, 0)) for h in _hijas(raiz, desinstalar, vista) if (d := _valores(raiz, f"{desinstalar}\\{h}", vista)).get("displayname") and not d.get("systemcomponent")})
    todos, servicios = " ".join(programas).lower(), {s.lower() for s in _hijas(m, r"SYSTEM\CurrentControlSet\Services")}

    def clase(guid: str) -> list[str]:
        return [str(d.get("driverdesc")) for h in _hijas(m, f"{CLASES}\\{guid}") if h.isdigit() and (d := _valores(m, f"{CLASES}\\{guid}\\{h}")).get("driverdesc")]
    placas = " ".join(clase(PANTALLA)).lower()
    impresoras = [p for p in _hijas(m, r"SYSTEM\CurrentControlSet\Control\Print\Printers") if not VIRTUALES.search(p)] + [p for p in _hijas(u, r"Printers\Connections") if p]
    procesador = str(_valores(m, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0").get("processornamestring", "")).lower()
    tiene = {
        "bluetooth": bool(clase(BLUETOOTH)), "impresora": bool(impresoras), "camara": bool(clase(CAMARA)), "huella": bool(clase(HUELLA)), "tarjeta": bool(clase(TARJETA)), "sqlserver": any(s.startswith("mssql") for s in servicios), "iis": "w3svc" in servicios, "hyperv": "vmms" in servicios,
        "controlador_dominio": _valores(m, r"SYSTEM\CurrentControlSet\Control\ProductOptions").get("producttype") == "LanmanNT", "dominio": _en_dominio(), "wsus": bool(_valores(m, r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate").get("wuserver")) or "wsusservice" in servicios,
        "escritorio_remoto": None, "nvidia": "nvidia" in placas, "amd": "amd" in placas or "radeon" in placas or "amd" in procesador, "intel": "intel" in placas or "intel" in procesador, "citrix": "citrix" in todos, "outlook": None}
    version = str(v.get("displayversion") or v.get("releaseid") or "")
    nombre = str(v.get("productname", "Windows")) if servidor else f"Windows {'11' if int(build.split('.')[0]) >= 22000 else '10'}"          # en Windows 11 el registro sigue diciendo 10
    return {"windows": True, "sistema": f"{nombre} {version}".strip(), "build": build, "version": version, "servidor": servidor, "programas": programas, "tiene": tiene, "existe": existe}
