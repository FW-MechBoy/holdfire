"""Todo lo que se lee, en los dos idiomas. Una prueba falla si a uno le falta algo."""
from __future__ import annotations

import ctypes
import os
import re
from typing import Any

from . import motor


def idioma_del_sistema() -> str:
    """Español si el sistema está en español; si no, inglés."""
    if os.name == "nt":
        return "es" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x0A else "en"
    return "es" if next((v for k in ("LC_ALL", "LC_MESSAGES", "LANG") if (v := os.environ.get(k))), "").startswith("es") else "en"


TEXTOS: dict[str, dict[str, Any]] = {
    "es": {
        "error": "No se pudo: {}",
        "ayuda": {"que": "Te dice si conviene actualizar hoy. Sin opciones, abre la ventana. No instala ni bloquea nada.", "idioma": "es o en", "consola": "la respuesta a pantalla completa en la terminal", "texto": "la respuesta en texto. Sale con 0 si dice dale o al día, 1 si dice esperá y 2 si no lo sabe"},
        "palabra": {"espera": "Esperá.", "dale": "Dale.", "al_dia": "Al día.", "no_se": "No lo sé."},
        "motivos": {
            "te_toca": "«{}». Te toca por esto: {}.", "grave": "«{}». Es serio y no aclara a qué equipos les pasa.", "opcional": "Lo único pendiente ({}) es una versión previa opcional. Lo mismo llega más probado en la próxima actualización mensual.", "nada_te_toca": "Entre los problemas que Microsoft reconoce para {}, no hay ninguno grave ni que nombre algo de tu equipo.",
            "nada_te_toca_linux": "Paquetes por actualizar: {}. No encontré reportes serios sobre ninguno.", "muy_nueva": "Salió hace muy poco, el {}: todavía pueden aparecer problemas.", "al_dia": "Ya tenés la última, {}, del {}. No hay nada que decidir.", "al_dia_linux": "No hay nada pendiente.",
            "sin_datos": "No pude bajar la lista oficial de problemas. Fijate si tenés internet y volvé a mirar.", "sin_version": "Microsoft no publica la historia de esta versión de Windows, o ya no tiene soporte.", "de_prueba": "Tu versión, {}, es más nueva que la última publicada: es de prueba, y no hay lista de problemas.",
            "rota": "En tu equipo quedó una instalación a medias. Arreglá eso primero, con «sudo apt --fix-broken install», y volvé a mirar.", "sin_ficha": "{} de los paquetes pendientes no están en la parte de la lista que bajé, así que sobre esos no sé.", "sin_soporte": "Esta versión de tu sistema dejó de recibir arreglos el {}. Lo que conviene es pasar a una más nueva.",
            "sin_pendientes": "El gestor de paquetes no me dijo qué hay pendiente.", "sin_lista": "Para {} no conozco una lista de problemas que se pueda leer sola.", "listas_viejas": "La lista de paquetes de tu equipo tiene {} días. Actualizala y volvé a mirar: puede haber algo más nuevo."},
        "piezas": {"servidor": "Windows Server", "bluetooth": "Bluetooth", "impresora": "una impresora", "camara": "una cámara", "sqlserver": "SQL Server", "iis": "el servidor web IIS", "hyperv": "Hyper-V", "controlador_dominio": "un controlador de dominio", "dominio": "un equipo en el dominio de una empresa", "wsus": "WSUS", "escritorio_remoto": "Escritorio remoto",
                   "nvidia": "una placa NVIDIA", "amd": "una placa o procesador AMD", "intel": "una placa o procesador Intel", "citrix": "Citrix", "outlook": "Outlook", "tarjeta": "un lector de tarjetas", "huella": "un lector de huellas o de cara"},
        "ui": {"lema": "¿Actualizo hoy?", "solo_lee": "No instala ni bloquea nada. Baja las listas públicas enteras y compara acá: lo que tenés instalado no sale de esta máquina.", "hecho": "Gratis y de código abierto, hecho por FW-MechBoy.", "leyendo": "Mirando tu equipo", "bajando": "Bajando la lista oficial de problemas", "otra": "Volver a mirar",
               "si": "Te toca", "quizas": "Le puede pasar a cualquiera", "no": "No te toca", "por_si": "Tenés {}.", "por_no": "Es de {}, y en este equipo no lo encontré.", "arregla": "La actualización lo arregla.", "ya_esta": "Ya está en la versión que tenés: esperar no lo evita.", "sin_casos": "No hay problemas abiertos que mostrar.",
               "riesgo": "Esperar también tiene un costo", "riesgo_txt": "Lo pendiente trae arreglos de seguridad. Si esperás, que sean días y no meses.", "atacadas": "Desde la versión que tenés, la agencia de ciberseguridad de Estados Unidos sumó {} fallas de Windows que ya se están usando para atacar.", "pendientes": "Lo que está pendiente", "mas": "Otros {}", "paquetes": "{} paquetes", "paquete": "1 paquete", "seguridad": "seguridad", "nada": "Nada pendiente.",
               "fuentes": "De dónde sale", "sin_bajar": "no se pudo bajar", "leer": "Leer en la página oficial", "limite": "Es lo que se sabe hoy. Que nadie haya reportado un problema no demuestra que no exista.", "cerrado": "El programa se cerró. Abrilo de nuevo."},
        "clases": {"B": "mensual, con arreglos de seguridad", "OOB": "de urgencia, fuera de fecha", "C": "previa opcional", "D": "previa opcional", "A": "", "": ""},
        "consola": {"hecho": "Hecho por FW-MechBoy", "teclas": [("ENTER", "volver a mirar"), ("↑↓", "moverse"), ("E", "English"), ("Q", "salir")], "abriendo": "Abriendo el navegador. Si no se abre en 20 segundos, sigo acá."},
    },
    "en": {
        "error": "It failed: {}",
        "ayuda": {"que": "Tells you whether to update today. With no options, it opens the window. It installs and blocks nothing.", "idioma": "es or en", "consola": "the answer, full screen in the terminal", "texto": "the answer as text. Exits with 0 for go ahead or up to date, 1 for hold and 2 if it does not know"},
        "palabra": {"espera": "Hold.", "dale": "Go ahead.", "al_dia": "Up to date.", "no_se": "I don't know."},
        "motivos": {
            "te_toca": "“{}”. It affects you because of this: {}.", "grave": "“{}”. It is serious and does not say which computers it happens to.", "opcional": "The only thing pending ({}) is an optional preview. The same changes arrive better tested in the next monthly update.", "nada_te_toca": "Among the problems Microsoft acknowledges for {}, none is serious or names anything on your computer.",
            "nada_te_toca_linux": "Packages to update: {}. I found no serious reports about any of them.", "muy_nueva": "It just came out, on {}: problems may still show up.", "al_dia": "You already have the latest, {}, from {}. There is nothing to decide.", "al_dia_linux": "Nothing is pending.",
            "sin_datos": "I could not download the official list of problems. Check your internet connection and try again.", "sin_version": "Microsoft does not publish the history of this Windows version, or it is out of support.", "de_prueba": "Your version, {}, is newer than the latest release: it is a preview, and there is no list of problems.",
            "rota": "An installation was left half done on your computer. Fix that first, with “sudo apt --fix-broken install”, and check again.", "sin_ficha": "{} of the pending packages are not in the part of the list I downloaded, so I don't know about those.", "sin_soporte": "This version of your system stopped getting fixes on {}. The best move is to go to a newer one.",
            "sin_pendientes": "The package manager did not tell me what is pending.", "sin_lista": "For {} I don't know a list of problems that can be read automatically.", "listas_viejas": "Your computer's package list is {} days old. Refresh it and check again: there may be something newer."},
        "piezas": {"servidor": "Windows Server", "bluetooth": "Bluetooth", "impresora": "a printer", "camara": "a camera", "sqlserver": "SQL Server", "iis": "the IIS web server", "hyperv": "Hyper-V", "controlador_dominio": "a domain controller", "dominio": "a computer in a company domain", "wsus": "WSUS", "escritorio_remoto": "Remote Desktop",
                   "nvidia": "an NVIDIA card", "amd": "an AMD card or processor", "intel": "an Intel card or processor", "citrix": "Citrix", "outlook": "Outlook", "tarjeta": "a card reader", "huella": "a fingerprint or face reader"},
        "ui": {"lema": "Should I update today?", "solo_lee": "It installs and blocks nothing. It downloads the full public lists and compares them here: what you have installed never leaves this machine.", "hecho": "Free and open source, made by FW-MechBoy.", "leyendo": "Looking at your computer", "bajando": "Downloading the official list of problems", "otra": "Check again",
               "si": "Affects you", "quizas": "Could happen to anyone", "no": "Doesn't affect you", "por_si": "You have {}.", "por_no": "It is about {}, and I did not find that on this computer.", "arregla": "The update fixes it.", "ya_esta": "It is already in the version you have: waiting does not avoid it.", "sin_casos": "There are no open problems to show.",
               "riesgo": "Waiting has a cost too", "riesgo_txt": "What is pending includes security fixes. If you wait, make it days, not months.", "atacadas": "Since the version you have, the US cybersecurity agency added {} Windows flaws that are already being used in attacks.", "pendientes": "What is pending", "mas": "{} more", "paquetes": "{} packages", "paquete": "1 package", "seguridad": "security", "nada": "Nothing pending.",
               "fuentes": "Where this comes from", "sin_bajar": "could not be downloaded", "leer": "Read it on the official page", "limite": "This is what is known today. No reported problem does not prove there is none.", "cerrado": "The program was closed. Open it again."},
        "clases": {"B": "monthly, with security fixes", "OOB": "urgent, out of schedule", "C": "optional preview", "D": "optional preview", "A": "", "": ""},
        "consola": {"hecho": "Made by FW-MechBoy", "teclas": [("ENTER", "check again"), ("↑↓", "move"), ("E", "Español"), ("Q", "quit")], "abriendo": "Opening the browser. If it does not open in 20 seconds, I will continue here."},
    },
}


def decir(t: dict[str, Any], e: BaseException) -> str:
    return t["error"].format(str(e) or type(e).__name__)


def letrero(r: dict[str, Any]) -> str:
    """Lo que lleva escrito el furgón: la actualización de Windows, o el paquete que importa y cuántos más vienen con él."""
    if not r["pendientes"]:
        return ""
    if "kb" in r["pendientes"][0]:
        return r["pendientes"][0]["kb"]
    clave, *datos = r["motivos"][0] if r["motivos"] else ("",)
    nombre = datos[1] if clave in ("te_toca", "grave") else motor.fuente_de(r["pendientes"][0]["nombre"], {})
    nombre = re.sub(r"-\d.*", "", nombre)[:12].rstrip("-.").upper()          # Fedora le pega la versión al nombre
    return nombre + (f" +{len(r['pendientes']) - 1}" if len(r["pendientes"]) > 1 else "")


def fallo(t: dict[str, Any], error: str) -> dict[str, Any]:
    """Si algo se rompió mirando, también es un «no lo sé», con el motivo a la vista."""
    return {"veredicto": "no_se", "palabra": t["palabra"]["no_se"], "sistema": "", "paquete": "", "letrero": "", "motivos": [error], "casos": {"si": [], "quizas": [], "no": []}, "riesgo": [], "pendientes": [], "fuentes": []}


def informe(t: dict[str, Any], r: dict[str, Any]) -> dict[str, Any]:
    """La respuesta, ya en palabras. La usan la ventana, la consola y la salida de texto."""
    u, piezas, idioma = t["ui"], t["piezas"], "es" if t is TEXTOS["es"] else "en"

    def titulo(c: dict[str, Any]) -> tuple[str, str]:
        return r["traducidos"].get(c.get("ancla"), (c["titulo"], c["detalle"])) if idioma == "es" else (c["titulo"], c["detalle"])
    en_palabras = {c["titulo"]: titulo(c)[0] for c in r["casos"]}
    casos: dict[str, list[dict[str, str]]] = {"si": [], "quizas": [], "no": []}
    for c in r["casos"]:
        nota = [u[f"por_{c['toca']}"].format(piezas.get(c["por"], c["por"]))] if c["por"] and c["toca"] != "quizas" else []
        if c["resuelto"]:
            nota.append(u["arregla"])
        elif not c["nueva"]:
            nota.append(u["ya_esta"])
        nombre, detalle = titulo(c)
        casos[c["toca"]].append({"titulo": nombre, "detalle": detalle if detalle != c["por"] else "", "nota": " ".join(nota), "url": c.get("url") or f"{r['pagina'][idioma]}#{c['ancla']}"})
    riesgo = [u["riesgo_txt"]] if r["seguridad"] and r["veredicto"] != "al_dia" else []
    if r["atacadas"] and riesgo:
        riesgo.append(u["atacadas"].format(r["atacadas"]))
    cuantos = len(r["pendientes"])
    paquete = "" if not cuantos else r["pendientes"][0]["kb"] if "kb" in r["pendientes"][0] else u["paquete"] if cuantos == 1 else u["paquetes"].format(cuantos)
    return {
        "veredicto": r["veredicto"], "palabra": t["palabra"][r["veredicto"]], "sistema": r["sistema"], "paquete": paquete, "letrero": letrero(r), "motivos": [t["motivos"][k].format(*(en_palabras.get(d, piezas.get(d, d)) for d in datos)) for k, *datos in r["motivos"]], "casos": casos, "riesgo": riesgo,
        "pendientes": [{"nombre": p["kb"], "detalle": " · ".join(filter(None, (p["build"], p["dia"], t["clases"][p["clase"]])))} if "kb" in p else {"nombre": p["nombre"], "detalle": f"{p['de']} → {p['version']}".removeprefix(" → ") + (f" · {u['seguridad']}" if p["seguridad"] else "")} for p in r["pendientes"]],
        "fuentes": [{"nombre": n, "url": x.get(idioma, "") if isinstance(x, dict) else x, "bien": bien} for n, x, bien in r["fuentes"]]}
