"""Lo justo para dibujar a pantalla completa en una terminal, igual en Windows y en Linux: colores, medios bloques y teclado."""
from __future__ import annotations

import os
import re
import shutil
import sys
import threading
import time
import unicodedata
from collections.abc import Callable, Sequence
from functools import lru_cache
from typing import Any

if os.name == "nt":
    import msvcrt
else:
    import select
    import termios
    import tty

Color = tuple  # (rojo, verde, azul)
TECLAS = {"H": "arriba", "P": "abajo", "K": "izq", "M": "der", "I": "repag", "Q": "avpag", "G": "inicio", "O": "fin"}          # las que manda Windows
ESCAPES = {"A": "arriba", "B": "abajo", "D": "izq", "C": "der", "H": "inicio", "F": "fin", "5~": "repag", "6~": "avpag", "1~": "inicio", "4~": "fin"}
SUELTAS = {"\r": "enter", "\n": "enter", "\x1b": "esc", "\x7f": "borrar", "\x08": "borrar", "\t": "tab"}
NIVELES = (0, 95, 135, 175, 215, 255)


def sirve() -> bool:
    """Si hay una terminal de verdad, que acepta colores y teclas."""
    return bool(sys.stdin and sys.stdout and sys.stdin.isatty() and sys.stdout.isatty() and not os.environ.get("NO_COLOR") and os.environ.get("TERM") != "dumb")


def rgb(hexa: str) -> Color:
    return tuple(int(hexa[i:i + 2], 16) for i in (0, 2, 4))


def mezclar(a: Color, b: Color, cuanto: float) -> Color:
    return tuple(round(x + (y - x) * cuanto) for x, y in zip(a, b))


def limpiar(texto: str) -> str:
    """Los nombres vienen de archivos y registros: sin caracteres de control ni de ancho doble, que romperían el dibujo."""
    return "".join("?" if unicodedata.east_asian_width(c) in "WF" else c for c in texto if unicodedata.category(c)[0] != "C" and not unicodedata.combining(c))


@lru_cache(maxsize=4096)
def _codigo(color: Color, fondo: bool, rico: bool) -> str:
    que = 48 if fondo else 38
    if rico:
        return f"{que};2;{color[0]};{color[1]};{color[2]}"
    i = [min(range(6), key=lambda n: abs(NIVELES[n] - c)) for c in color]
    return f"{que};5;{16 + 36 * i[0] + 6 * i[1] + i[2]}"


class Pantalla:
    """Una grilla de letras con su color. Solo se manda lo que cambió, para que ande bien por SSH."""

    def __init__(self, fondo: Color, medida: tuple[int, int] | None = None) -> None:
        self.fondo, self.medida, self.antes, self.cola = fondo, medida, [], []          # type: ignore[var-annotated]
        self.rico = os.name == "nt" or os.environ.get("COLORTERM", "") in ("truecolor", "24bit")
        self.limpiar()

    def __enter__(self) -> Pantalla:  # noqa: PYI034 (Self no está en Python 3.9)
        if os.name != "nt":
            self.previo = termios.tcgetattr(sys.stdin)
            tty.setcbreak(sys.stdin)
        sys.stdout.write("\x1b[?1049h\x1b[?25l")
        return self

    def __exit__(self, *_: object) -> None:
        sys.stdout.write("\x1b[0m\x1b[?25h\x1b[?1049l")
        sys.stdout.flush()
        if os.name != "nt":
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, self.previo)

    def limpiar(self) -> None:
        self.ancho, self.alto = self.medida or shutil.get_terminal_size()
        self.celdas = [[(" ", self.fondo, self.fondo, False)] * self.ancho for _ in range(self.alto)]

    def escribir(self, y: int, x: int, texto: str, color: Color, fondo: Color | None = None, fuerte: bool = False) -> int:
        """Escribe y devuelve dónde terminó. Sin fondo, deja el que había."""
        for c in limpiar(texto):
            if 0 <= y < self.alto and 0 <= x < self.ancho:
                self.celdas[y][x] = (c, color, fondo or self.celdas[y][x][2], fuerte)
            x += 1
        return x

    def pixeles(self, y: int, dibujo: Sequence[Sequence[Color]], x: int = 0) -> None:
        """Dos puntos por letra: el de arriba con el color de la letra y el de abajo con el del fondo."""
        for f in range(0, len(dibujo) - 1, 2):
            if y + f // 2 < self.alto:
                for c, (a, b) in enumerate(zip(dibujo[f], dibujo[f + 1]), x):
                    if c < self.ancho:
                        self.celdas[y + f // 2][c] = ("▀", a, b, False)

    def mostrar(self) -> None:
        todo = len(self.antes) != self.alto or len(self.antes[0]) != self.ancho
        salida, estilo = ["\x1b[2J"] if todo else [], None
        for y, fila in enumerate(self.celdas):
            seguido = -1
            for x, celda in enumerate(fila):
                if not todo and self.antes[y][x] == celda or y == self.alto - 1 and x == self.ancho - 1:          # la última esquina haría correr la pantalla
                    continue
                if seguido != x:
                    salida.append(f"\x1b[{y + 1};{x + 1}H")
                if celda[1:] != estilo:
                    estilo = celda[1:]
                    salida.append(f"\x1b[0;{'1;' if celda[3] else ''}{_codigo(celda[1], False, self.rico)};{_codigo(celda[2], True, self.rico)}m")
                salida.append(celda[0])
                seguido = x + 1
        self.antes = self.celdas
        if salida:
            sys.stdout.write("".join(salida))
            sys.stdout.flush()

    def tecla(self, espera: float) -> str:
        """El nombre de la tecla, la letra, o nada si no se tocó ninguna."""
        if self.cola:
            return self.cola.pop(0)
        if os.name == "nt":
            limite = time.monotonic() + espera
            while not msvcrt.kbhit():
                if time.monotonic() > limite:
                    return ""
                time.sleep(0.01)
            c = msvcrt.getwch()
            if c in "\x00\xe0":
                return TECLAS.get(msvcrt.getwch(), "")
            if c == "\x03":
                raise KeyboardInterrupt
            return SUELTAS.get(c, c if c.isprintable() else "")
        if not select.select([sys.stdin], [], [], espera)[0]:
            return ""
        if not (leido := os.read(sys.stdin.fileno(), 256)):          # se cortó la conexión
            raise KeyboardInterrupt
        self.cola = leer_teclas(leido.decode("utf-8", "ignore"))
        return self.cola.pop(0) if self.cola else ""


def leer_teclas(texto: str) -> list[str]:
    salida = []
    for esc, c in re.findall(r"\x1b[\[O]([0-9;]*[A-Za-z~])|([\s\S])", texto):
        if t := ESCAPES.get(esc, "") if esc else SUELTAS.get(c, c if c.isprintable() else ""):
            salida.append(t)
    return salida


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
