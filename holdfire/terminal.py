"""Lo que la terminal de Linux necesita para dibujar a pantalla completa, también por SSH: colores, teclado y mandar solo lo que cambió."""
from __future__ import annotations

import os
import re
import select
import signal
import subprocess
import sys
import threading
import time
import unicodedata
from collections.abc import Callable
from functools import lru_cache
from typing import Any

Color = tuple  # (rojo, verde, azul)
Celda = tuple  # (letra, color, fondo, fuerte): fuerte es False en el dibujo, y 0 o 1 en los textos, que salen primero

NEGRO, PANEL = (4, 4, 12), (12, 8, 28)
VACIA: Celda = (" ", NEGRO, NEGRO, False)
SUCIA: Celda = ("", NEGRO, NEGRO, False)          # no se sabe qué muestra la terminal ahí: distinta de cualquiera
TOPE = 124_000          # bytes por segundo: lo que se le manda como mucho a la terminal
BLOQUES = " ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█"          # el lugar de cada uno dice qué cuartos prende: 1 y 2 arriba, 4 y 8 abajo
CUARTOS = {c: i for i, c in enumerate(BLOQUES)}
PESO, VIVO = 0.3, 1.25          # con 256 colores: cuánto se evita el salpicado y cuánto se aviva el color
NIVELES = (0, 95, 135, 175, 215, 255)
VGA = [(0, 0, 0), (170, 0, 0), (0, 170, 0), (170, 85, 0), (0, 0, 170), (170, 0, 170), (0, 170, 170), (170, 170, 170), (85, 85, 85), (255, 85, 85), (85, 255, 85), (255, 255, 85), (85, 85, 255), (255, 85, 255), (85, 255, 255), (255, 255, 255)]
TRAMA = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)


@lru_cache(maxsize=60000)
def pareja(color: Color, cuantos: int) -> tuple[int, int, float]:
    """Los dos colores de la paleta que mezclados dan este, y cuánto de cada uno."""
    if cuantos == 256:
        lados = []
        for c in color:
            n = next(i for i in range(5) if c <= NIVELES[i + 1])
            lados.append((n, n + 1))
        opciones = {16 + 36 * r + 6 * g + b: (NIVELES[r], NIVELES[g], NIVELES[b]) for r in lados[0] for g in lados[1] for b in lados[2]}
        g = min(23, max(0, round((sum(color) / 3 - 8) / 10)))
        opciones.update({232 + n: (8 + 10 * n,) * 3 for n in (max(0, g - 2), g, min(23, g + 2))})
    else:
        opciones = {n: c for n, c in enumerate(VGA[:cuantos]) if n not in (3, 11) or color[1] > max(color[0] * 0.55, color[2] * 1.3)}          # amarillo solo en lo ámbar
    o, mejor = list(opciones.items()), None
    for i, (n, a) in enumerate(o):
        for k, b in o[i:]:
            d = [q - p for p, q in zip(a, b)]
            lejos = d[0] * d[0] * 2 + d[1] * d[1] * 4 + d[2] * d[2]
            t = min(1.0, max(0.0, sum(w * (c - p) * q for w, c, p, q in zip((2, 4, 1), color, a, d)) / lejos)) if lejos else 0.0
            error = sum(w * (p + q * t - c) ** 2 for w, c, p, q in zip((2, 4, 1), color, a, d)) + lejos * (PESO if cuantos == 256 else 0.4) * (0.3 + t * (1 - t) * 2.8)
            if mejor is None or error < mejor[0]:
                mejor = (error, n, k, t)
    return mejor[1:]


@lru_cache(maxsize=60000)
def codigo(color: Color, fondo: bool, cuantos: int, trama: int) -> str:
    """El pedido de color. trama es el lugar en el difuminado, o -1 para un color parejo."""
    if cuantos > 256:
        return f"{48 if fondo else 38};2;{color[0]};{color[1]};{color[2]}"
    if cuantos == 256 and trama >= 0:          # la paleta tira a gris: un poco más de color la compensa
        gris = sum(color) / 3
        color = tuple(min(255, max(0, int(gris + (c - gris) * VIVO))) for c in color)
    if cuantos == 16:          # con tan pocos, más contraste y menos salpicado
        color = tuple(min(255, max(0, int((c - 26) * 1.2))) for c in color)
    color = tuple(c & 248 | 4 for c in color)          # de a ocho: no se nota y evita miles de cuentas
    a, b, t = pareja(color, 8 if cuantos == 16 and fondo else cuantos)
    n = b if t > (0.5 if trama < 0 else (TRAMA[trama] + 0.5) / 16) else a
    return f"{48 if fondo else 38};5;{n}" if cuantos == 256 else str((40 if fondo else 30) + n if n < 8 else 82 + n)


ESCAPES = {"A": "arriba", "B": "abajo", "H": "inicio", "F": "fin", "5~": "repag", "6~": "avpag", "1~": "inicio", "4~": "fin", "7~": "inicio", "8~": "fin"}
PARTES = re.compile(r"\x1bP[\s\S]*?\x1b\\|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b\[[0-9;:?<=>]*[ -/]*[@-~]|\x1bO[A-Z]|[^\x1b]|\x1b(?=\x1b)|\x1b[^\[\]OP\x1b]")          # Esc suelta no se come la respuesta que venga detrás


def leer(texto: str) -> tuple[list[str], str]:
    """Separa lo que llega en teclas, respuestas de la terminal y un resto a medio llegar."""
    salida, fin = [], 0
    while p := PARTES.match(texto, fin):
        t, fin = p.group(), p.end()
        t = t[1:] if re.match(r"\x1b[^\[\]OP]", t) else t          # Esc y enseguida una letra: vale la letra
        if t.startswith("\x1bP"):
            if re.match(r"\x1bP1\$r.*48[:;]2[:;]+(?:1[:;])?1[:;]2[:;]3", t):
                salida.append("=color")
        elif t[0] == "\x1b":
            salida.append("=da" if t.endswith("c") else "=listo" if t.endswith("0n") else ESCAPES.get(t[2:], ""))
        else:
            salida.append("enter" if t in "\r\n" else "repintar" if t == "\x0c" else t.lower() if t.isprintable() else "")          # \x0c es Ctrl+L
    return [t for t in salida if t], texto[fin:][-200:]


class Pantalla:
    """Guarda lo que la terminal ya muestra y manda solo lo que cambió, sin pasarse del tope."""

    def __init__(self) -> None:
        self.resto, self.cola, self.debe, self.contesta, self.enviado = "", [], 0, False, 0.0          # type: ignore[var-annotated]
        self.visto, self.medida, self.saldo, self.reloj = [], (0, 0), 24000.0, time.monotonic()          # type: ignore[var-annotated]
        self.inicio, self.oido, self.colores = self.reloj, self.reloj, 256
        self.repasos: list[float] = []

    def __enter__(self) -> Pantalla:  # noqa: PYI034 (Self no está en Python 3.9)
        import termios
        import tty
        self.termios, self.previo = termios, termios.tcgetattr(0)
        self.senales = {s: signal.signal(s, self.cortar) for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT)}
        self.senales.update({s: signal.signal(s, h) for s, h in ((signal.SIGTSTP, signal.SIG_IGN), (signal.SIGINT, self.cortar))})
        tty.setcbreak(0)
        try:
            self.crudo("\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[0m\x1b[2J")
            self.colores = self.preguntar()
        except BaseException:          # con __enter__ a medias, Python no llama a __exit__
            self.__exit__()
            raise
        return self

    def __exit__(self, *_: object) -> None:
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT):          # un segundo Ctrl+C no deja la limpieza a medias
            signal.signal(s, signal.SIG_IGN)
        try:
            limite = time.monotonic() + 0.3
            while self.debe > 0 and (self.contesta or time.monotonic() - self.inicio < 2) and time.monotonic() < limite:          # que ninguna respuesta caiga en el intérprete de comandos
                self.recibir(0.05)
            if not select.select([], [1], [], 0.5)[1]:          # la terminal no lee: se descarta lo que quedó en el camino
                self.termios.tcflush(1, self.termios.TCOFLUSH)
            self.crudo("\x1b\\\x1b[?2026l\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l")
        except (OSError, KeyboardInterrupt, self.termios.error):
            pass
        try:
            self.termios.tcsetattr(0, self.termios.TCSAFLUSH, self.previo)
        except self.termios.error:
            pass
        for s, antes in self.senales.items():
            signal.signal(s, antes)

    @staticmethod
    def tamano() -> tuple[int, int]:
        cols, filas = os.get_terminal_size(1)
        return cols or 80, filas or 24          # las conexiones por puerto serie no saben su medida

    @staticmethod
    def cortar(*_: object) -> None:
        raise KeyboardInterrupt

    @staticmethod
    def crudo(texto: str) -> None:
        datos = texto.encode()
        while datos:
            datos = datos[os.write(1, datos):]

    def preguntar(self) -> int:
        """Cuántos colores hay. SSH no lo cuenta, así que se pone un color exacto y se le pide a la terminal que lo repita."""
        term = os.environ.get("TERM", "")
        if os.environ.get("COLORTERM") in ("truecolor", "24bit") or term.endswith("-direct"):
            return 1 << 24
        if not re.search("256|xterm|screen|tmux|rxvt|kitty|alacritty|foot|ghostty|wezterm", term) or term.endswith("-16color"):
            return 16
        if os.environ.get("TMUX"):          # tmux no repite el color, pero sabe qué puede la terminal de afuera
            try:
                if "RGB" in subprocess.run(["tmux", "display-message", "-p", "#{client_termfeatures}"], capture_output=True, text=True, timeout=0.3, check=False).stdout:
                    return 1 << 24
            except (OSError, subprocess.SubprocessError):
                pass
        self.crudo("\x1b[48;2;1;2;3m\x1bP$qm\x1b\\\x1b[0m\x1b[c")
        self.debe = 1
        limite, llego = time.monotonic() + 0.3, []
        while "=da" not in llego and (falta := limite - time.monotonic()) > 0:
            llego += self.recibir(falta)
        self.crudo("\r\x1b[2K")
        self.cola, self.debe = [t for t in llego if t[0] != "="], int("=da" not in llego)
        return 1 << 24 if "=color" in llego else 256

    def recibir(self, espera: float) -> list[str]:
        if not select.select([0], [], [], max(0.0, espera))[0]:
            return []
        leido = os.read(0, 4096)
        if not leido:          # se cortó la conexión
            raise KeyboardInterrupt
        ahora = time.monotonic()
        if ahora - self.oido > 1:          # una respuesta que quedó cortada no se traga las teclas que siguen
            self.resto = ""
        self.oido = ahora
        teclas, self.resto = leer(self.resto + leido.decode("utf-8", "ignore"))
        return teclas

    def teclas(self, espera: float) -> list[str]:
        """Las teclas tocadas. De paso, atiende lo que contesta la terminal."""
        llego, self.cola = self.cola or self.recibir(espera), []
        for t in llego:
            if t == "=color" and self.colores == 256:          # la respuesta llegó tarde: igual sirve
                self.colores, self.visto = 1 << 24, []
            elif t in ("=listo", "=da"):
                self.debe, self.contesta = max(0, self.debe - 1), True
        return [t for t in llego if t[0] != "="]

    def ensuciar(self) -> None:
        """Que se vuelva a mandar todo, sin borrar antes: así no destella."""
        self.visto = [SUCIA] * len(self.visto)

    def mostrar(self, destino: list[Celda], orden: list[float], cols: int, filas: int) -> bool:
        """Manda los cambios, primero los de menor orden. Lo que no entra en el tope queda para el cuadro que viene."""
        ahora = time.monotonic()
        self.saldo, self.reloj = min(24000.0, self.saldo + (ahora - self.reloj) * TOPE), ahora
        if self.repasos and ahora >= self.repasos[0]:
            self.repasos.pop(0)
            self.ensuciar()
        if self.contesta and self.debe >= 2 and ahora - self.enviado < 2:          # la terminal viene atrasada
            return False
        salida = []
        if self.medida != (cols, filas) or len(self.visto) != len(destino):
            self.repasos = [ahora + 0.4, ahora + 1.5] if self.visto else []          # muchas terminales reacomodan lo que muestran después de avisar la medida nueva, y pisan lo recién dibujado
            self.medida, self.visto = (cols, filas), [VACIA] * len(destino)
            salida.append(f"\x1b[0;{codigo(NEGRO, True, self.colores, -1)}m" + "".join(f"\x1b[{y + 1}H" + " " * cols for y in range(filas)) + "\x1b[0m")
        cambios = [i for i, (a, b) in enumerate(zip(destino, self.visto)) if a is not b and a != b]
        if not cambios and not salida:
            return True
        if self.saldo < 0 and not salida:
            return False
        peso = 24 if self.colores > 256 else 17
        pesados = sum(destino[i] is not VACIA for i in cambios)          # lo negro va de corrido y casi no pesa
        completo = pesados <= max(800, len(destino) // 7, self.saldo / peso)          # un cambio chico va entero aunque se pase: después se espera
        if not completo:
            visto = self.visto
            cambios.sort(key=lambda i: -999 if destino[i][3] is not False or visto[i][3] is not False else -500 if destino[i] is VACIA else orden[i])
            queda, n = max(self.saldo, 800 * peso), 0
            while queda > 0:
                queda -= 1.5 if destino[cambios[n]] is VACIA else peso
                n += 1
            cambios = sorted(cambios[:n])
        tinta = fondo = fuerte = None
        antes, ricos = -2, self.colores
        for i in cambios:
            letra, a, b, negrita = self.visto[i] = destino[i]
            y, x = divmod(i, cols)
            if i != antes + 1 or not x:
                salida.append(f"\x1b[{i - antes - 1}C" if antes >= 0 and antes // cols == y else f"\x1b[{y + 1};{x + 1}H")
            antes, pide = i, []
            t, liso = (x & 3) + 4 * (2 * y & 3), b == PANEL or negrita is not False
            if letra in CUARTOS:
                a, b = codigo(a, False, ricos, t if negrita is False else -1), codigo(b, True, ricos, -1 if liso else t + 4)
                if letra == "▀" and ricos == 16:
                    letra, a, b = dieciseis(destino[i], t)
                elif letra != " " and ricos != 16 and (a != tinta) + (b != fondo) > ("3" + b[1:] != tinta) + ("4" + a[1:] != fondo):          # el mismo dibujo al revés sale más barato
                    letra, a, b = BLOQUES[15 - CUARTOS[letra]], "3" + b[1:], "4" + a[1:]
            else:
                a, b = codigo(a, False, ricos, -1), codigo(b, True, ricos, -1)
                if negrita != fuerte:
                    pide.append("1" if negrita else "22")
                    fuerte = negrita
            if letra != " " and a != tinta:
                pide.append(a)
                tinta = a
            if b != fondo:
                pide.append(b)
                fondo = b
            if pide:
                salida.append(f"\x1b[{';'.join(pide)}m")
            salida.append(letra)
        texto = "\x1b[?2026h" * (ricos != 16) + "".join(salida) + "\x1b[0m" + "\x1b[?2026l" * (ricos != 16)
        if len(texto) > 3000 and ricos != 16:
            texto += "\x1b[5n"
            self.debe, self.enviado = self.debe + 1, ahora
        self.saldo -= len(texto.encode())
        self.crudo(texto)
        return completo


def dieciseis(celda: Celda, t: int) -> tuple[str, str, str]:
    """Consola de 16 colores: los fondos son solo ocho, así que el punto más claro va siempre como letra."""
    _, a, b, _ = celda
    ta, tb = codigo(a, False, 16, t), codigo(b, False, 16, t + 4)
    if ta == tb:
        return "█", ta, "40"
    if int(tb) >= 90 and int(ta) < 90:
        return "▄", tb, "4" + ta[1:]
    return "▀", ta, "4" + tb[-1]


def sirve() -> bool:
    """Si hay una terminal de verdad, que acepta colores y teclas."""
    return bool(sys.stdin and sys.stdout and sys.stdin.isatty() and sys.stdout.isatty() and not os.environ.get("NO_COLOR") and os.environ.get("TERM") != "dumb")


def limpiar(texto: str) -> str:
    """Los nombres vienen de afuera: sin caracteres de control ni de ancho doble o nulo, que romperían el dibujo."""
    return "".join("?" if unicodedata.east_asian_width(c) in "WF" else c for c in unicodedata.normalize("NFC", texto) if unicodedata.category(c)[0] != "C" and unicodedata.category(c) not in ("Mn", "Me"))


class Tarea:
    """Algo que tarda, mientras la pantalla se sigue moviendo."""

    def __init__(self, hacer: Callable[[], Any]) -> None:
        self.valor: Any = None
        self.falla: Exception | None = None
        self.hilo = threading.Thread(target=self._correr, args=(hacer,), daemon=True)
        self.hilo.start()

    def _correr(self, hacer: Callable[[], Any]) -> None:
        try:
            self.valor = hacer()
        except Exception as x:  # noqa: BLE001 (se muestra en la pantalla)
            self.falla = x

    @property
    def lista(self) -> bool:
        return not self.hilo.is_alive()
