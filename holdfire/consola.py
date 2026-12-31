"""La respuesta en la terminal: la avenida de noche a pantalla completa, hecha con medios bloques y cuadrantes. Solo en Linux."""
from __future__ import annotations

import math
import os
import random
import textwrap
import threading
import time
from collections.abc import Callable
from itertools import accumulate
from typing import Any
from urllib.parse import urlsplit

from . import textos
from .terminal import BLOQUES, CUARTOS, NEGRO, PANEL, VACIA, Celda, Color, Pantalla, Tarea, limpiar

Tramos = dict  # {fila: (desde, [cuánto tapa cada punto, de 0 a 1])}
Puntos = list  # [(x, y)]

# Cada punto del dibujo es (rojo, verde, azul, luz): «luz» toma el color de la respuesta recién al pasar a letras, así la avenida se calcula una sola vez.
LUZ = {"busca": (0.92, 0.16, 0.95), "espera": (1.0, 0.17, 0.30), "dale": (0.16, 1.0, 0.50), "al_dia": (0.12, 0.80, 1.0), "no_se": (1.0, 0.62, 0.10)}
TINTA, GRIS, CIAN, AMBAR = (236, 240, 255), (150, 156, 186), (96, 228, 244), (255, 190, 92)
BUSCA, APAGON, CAIDA = 4.0, 0.5, 0.3          # segundos: lo mínimo que dura la entrada, el apagón y la caída de la barrera
TITULOS, CADA_UNO = 1.2, 0.7          # desde cuándo pueden pasar los títulos, y cuánto se ve cada uno
LLEGA = 1.7          # cuándo aparece el furgón
INCLINADA, LEVANTADA, PASO = 52.0, 83.0, 0.78
MUESTRA = 12          # cuántos paquetes pendientes se nombran
BUSCANDO: dict[str, Any] = {"veredicto": "busca", "palabra": "", "letrero": "", "motivos": []}


# ---------------------------------------------------------------- dibujo

def cobertura(polis: list[Puntos], an: int, al: int) -> Tramos:
    """Cuánto tapa cada punto la unión de los polígonos: exacto a lo ancho y con cuatro pasadas por fila. Da {fila: (desde, [0..1])}."""
    tramos = {}
    for p in polis:
        cruces = {}
        for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]):
            if y0 > y1:
                x0, y0, x1, y1 = x1, y1, x0, y0
            a, b = max(0, math.ceil(y0 * 4 - 0.5)), min(al * 4, math.ceil(y1 * 4 - 0.5))
            if a < b:
                m = (x1 - x0) / (y1 - y0)
                x = 2 * (x0 + ((a + 0.5) / 4 - y0) * m)
                for s in range(a, b):
                    cruces.setdefault(s, []).append(x)
                    x += m / 2
        for s, xs in cruces.items():
            xs.sort()
            tramos.setdefault(s, []).extend(zip(xs[::2], xs[1::2]))
    filas = {}
    for s, t in tramos.items():
        t.sort()
        fila = filas.setdefault(s >> 2, [0.0] * (an + 1))
        hasta = 0.0
        for a, b in t:
            a, b = max(a, hasta), min(b, an)
            if a >= b:
                continue
            hasta = b
            i, j = int(a), int(b)
            if i == j:
                fila[i] += (b - a) / 4
            else:
                fila[i] += (i + 1 - a) / 4
                for k in range(i + 1, j):
                    fila[k] += 0.25
                fila[j] += (b - j) / 4
    salida = {}
    for y, fila in filas.items():
        x0 = next((i for i, v in enumerate(fila) if v), None)
        if x0 is not None:
            x1 = an - 1
            while x1 > x0 and not fila[x1]:
                x1 -= 1
            salida[y] = (x0, fila[x0:x1 + 1])
    return salida


class Lienzo:
    """Puntos de media fila de alto y media letra de ancho. Las medidas de afuera van en letras a lo ancho y medias filas a lo alto, que son cuadradas."""

    def __init__(self, an: int, al: int, filas: list[list[Color]] | None = None) -> None:
        self.an, self.al = an, al
        self.filas = filas or [[(4.0, 4.0, 12.0, 0.0)] * an for _ in range(al)]

    def copia(self) -> Lienzo:
        return Lienzo(self.an, self.al, [f[:] for f in self.filas])

    def tapar(self, cob: Tramos, color: Color, a: float = 1.0, color2: Color | None = None, a2: float | None = None, suma: bool = False, ruido: Callable[[int], float] | None = None, rango: tuple[float, float] | None = None) -> None:
        """Pinta una cobertura; color y fuerza pueden cambiar de arriba a abajo."""
        if not cob:
            return
        y0, alto = rango or (min(cob), max(1, max(cob) - min(cob)))
        for y, (x0, c) in cob.items():
            q = min(1.0, max(0.0, (y - y0) / alto))
            r, g, b, s = color if not color2 else [i + (j - i) * q for i, j in zip(color, color2)]
            k = a if a2 is None else a + (a2 - a) * q
            if ruido:
                k *= ruido(y)
            fila = self.filas[y]
            for x, v in enumerate(c, x0):
                if v:
                    v *= k
                    R, G, B, S = fila[x]
                    if suma:
                        fila[x] = (R + r * v, G + g * v, B + b * v, S + s * v)
                    else:
                        fila[x] = (R + (r - R) * v, G + (g - G) * v, B + (b - B) * v, S + (s - S) * v)

    def poli(self, puntos: Puntos, color: Color, a: float = 1.0, **k: Any) -> None:
        self.tapar(cobertura([puntos], self.an, self.al), color, a, **k)

    def linea(self, puntos: Puntos, grosor: float, color: Color, a: float = 1.0, **k: Any) -> None:
        self.tapar(cobertura([tira(p, q, grosor) for p, q in zip(puntos, puntos[1:]) if p != q], self.an, self.al), color, a, **k)

    def halo(self, x: float, y: float, r: float, color: Color, a: float = 1.0, estira: float = 1.0) -> None:
        """Luz redonda que se suma."""
        R, G, B, S = (c * a for c in color)
        for j in range(max(0, int(y - r)), min(self.al, int(y + r) + 2)):
            fila, dy = self.filas[j], ((j + 0.5 - y) / r) ** 2
            for i in range(max(0, int((x - r * estira) * 2)), min(self.an, int((x + r * estira) * 2) + 2)):
                q = 1 - dy - (((i + 0.5) / 2 - x) / r / estira) ** 2
                if q > 0:
                    q *= q * q
                    p = fila[i]
                    fila[i] = (p[0] + R * q, p[1] + G * q, p[2] + B * q, p[3] + S * q)

    def halo_linea(self, p: tuple, q: tuple, r: float, color: Color, a: float = 1.0) -> None:
        """Luz alrededor de un tramo recto."""
        (x0, y0), (x1, y1) = p, q
        dx, dy = x1 - x0, y1 - y0
        largo = math.hypot(dx, dy) or 1.0
        dx, dy = dx / largo, dy / largo
        R, G, B, S = (c * a for c in color)
        for j in range(max(0, int(min(y0, y1) - r)), min(self.al, int(max(y0, y1) + r) + 2)):
            fila, vy = self.filas[j], j + 0.5 - y0
            for i in range(max(0, int((min(x0, x1) - r) * 2)), min(self.an, int((max(x0, x1) + r) * 2) + 2)):
                vx = (i + 0.5) / 2 - x0
                lado = vx * dy - vy * dx
                if -r < lado < r:
                    va = vx * dx + vy * dy
                    va = va if va < 0 else va - largo if va > largo else 0.0
                    z = 1 - (lado * lado + va * va) / r / r
                    if z > 0:
                        z *= z * z
                        c = fila[i]
                        fila[i] = (c[0] + R * z, c[1] + G * z, c[2] + B * z, c[3] + S * z)

    def oscurecer(self, x0: float, y0: float, x1: float, y1: float, k: float, borde: float) -> None:
        """Baja la luz de una zona, con los bordes suaves, para que se lea lo que va encima."""
        for y in range(max(0, int(y0 - borde)), min(self.al, int(y1 + borde))):
            fila, fy = self.filas[y], min(1.0, 1 + min(y - y0, y1 - y) / borde)
            for x in range(max(0, int((x0 - borde) * 2)), min(self.an, int((x1 + borde) * 2))):
                q = min(1.0, 1 + min(x / 2 - x0, x1 - x / 2) / borde) * fy
                if q > 0:
                    q = 1 - (1 - k) * q * q * (3 - 2 * q)
                    a, b, c, s = fila[x]
                    fila[x] = (a * q, b * q, c * q, s * q)


def tira(p: tuple, q: tuple, grosor: float) -> Puntos:
    (x0, y0), (x1, y1) = p, q
    n = grosor / 2 / (math.hypot(x1 - x0, y1 - y0) or 1.0)
    a, b = (y0 - y1) * n, (x1 - x0) * n
    return [(x0 + a, y0 + b), (x1 + a, y1 + b), (x1 - a, y1 - b), (x0 - a, y0 - b)]


def rueda(x: float, y: float, r: float) -> Puntos:
    return [(x + r * math.cos(math.tau * i / 18), y + r * math.sin(math.tau * i / 18)) for i in range(18)]


def caja(v: list[float], r: int) -> list[float]:
    """Promedio corrido."""
    ac, k = list(accumulate([0.0] * (r + 1) + v + [0.0] * r)), 1 / (2 * r + 1)
    return [(b - a) * k for a, b in zip(ac, ac[2 * r + 1:])]


def desenfocar(filas: list[list[float]], r: int) -> list[list[float]]:
    for _ in range(2):
        filas = [caja(f, r) for f in filas]
        filas = [list(c) for c in zip(*[caja(list(c), r) for c in zip(*filas)])]
    return filas


def resplandor(li: Lienzo, radios: tuple[tuple[int, float], ...]) -> None:
    """Las partes con mucha luz tiñen lo que tienen alrededor."""
    canales = []
    for n in range(4):
        brillo = [[max(0.0, a[n] + b[n] - 150) / 2 for a, b in zip(f[::2], f[1::2])] for f in li.filas]
        total = None
        for r, fuerza in radios:
            capa = desenfocar(brillo, r)
            total = [[v * fuerza for v in f] for f in capa] if total is None else [[a + v * fuerza for a, v in zip(f, g)] for f, g in zip(total, capa)]
        canales.append(total)
    for y, fila in enumerate(li.filas):
        r, g, b, s = (c[y] for c in canales)
        li.filas[y] = [(p[0] + r[x >> 1], p[1] + g[x >> 1], p[2] + b[x >> 1], p[3] + s[x >> 1]) for x, p in enumerate(fila)]


# ---------------------------------------------------------------- letras con volumen: trazos parejos, como los de las señales de tránsito

def redondear(puntos: Puntos, r: float) -> Puntos:
    salida = [puntos[0]]
    for a, b, c in zip(puntos, puntos[1:], puntos[2:]):
        la, lc = math.dist(a, b), math.dist(b, c)
        q = min(r, la * 0.5 if a != puntos[0] else la, lc * 0.5 if c != puntos[-1] else lc)
        p0, p1 = [(b[i] + (a[i] - b[i]) * q / la) for i in (0, 1)], [(b[i] + (c[i] - b[i]) * q / lc) for i in (0, 1)]
        for n in range(7):
            t = n / 6
            salida.append(tuple((1 - t) ** 2 * p0[i] + 2 * t * (1 - t) * b[i] + t * t * p1[i] for i in (0, 1)))
    return [*salida, puntos[-1]]


def trazo(puntos: Puntos, r: float = 0.17, gv: float = 0.2, gh: float = 0.165) -> Puntos:
    """Una línea gruesa: más ancha parada que acostada, para que no se empasten las letras chicas."""
    c, izq, der = redondear(puntos, r), [], []
    for i, p in enumerate(c):
        a, b = c[max(0, i - 1)], c[min(len(c) - 1, i + 1)]
        n = math.dist(a, b) or 1.0
        nx, ny = (a[1] - b[1]) / n * gv / 2, (b[0] - a[0]) / n * gh / 2
        izq.append((p[0] + nx, p[1] + ny))
        der.append((p[0] - nx, p[1] - ny))
    return izq + der[::-1]


def bloque(x0: float, y0: float, x1: float, y1: float) -> Puntos:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


_e = [trazo([(0.29, 0.677), (0.10, 0.677), (0.10, 0.083), (0.53, 0.083)]), trazo([(0.12, 0.385), (0.46, 0.385), (0.46, 0.677), (0.27, 0.677)])]
_a = [trazo([(0.07, 0.677), (0.46, 0.677), (0.46, 0.0)]), trazo([(0.46, 0.43), (0.10, 0.43), (0.10, 0.083), (0.46, 0.083)], 0.14)]
_n = trazo([(0.1, 0.4), (0.1, 0.677), (0.46, 0.677), (0.46, 0)])
_tilde = [(0.20, 0.86), (0.36, 1.1), (0.60, 1.1), (0.40, 0.86)]
LETRAS = {
    "E": (0.58, [bloque(0, 0, 0.21, 1), bloque(0, 0, 0.58, 0.18), bloque(0, 0.41, 0.52, 0.585), bloque(0, 0.82, 0.58, 1)]),
    "D": (0.64, [bloque(0, 0, 0.21, 1), trazo([(0.1, 0.915), (0.54, 0.915), (0.54, 0.085), (0.1, 0.085)], 0.24)]),
    "A": (0.72, [[(0, 0), (0.25, 1), (0.47, 1), (0.72, 0), (0.505, 0), (0.36, 0.72), (0.215, 0)], bloque(0.16, 0.19, 0.56, 0.35)]),
    "N": (0.68, [bloque(0, 0, 0.2, 1), bloque(0.48, 0, 0.68, 1), [(0, 1), (0.22, 1), (0.68, 0), (0.46, 0)]]),
    "s": (0.54, [trazo([(0.50, 0.685), (0.10, 0.685), (0.10, 0.39), (0.44, 0.39), (0.44, 0.075), (0.02, 0.075)], 0.14, 0.2, 0.15)]),
    "p": (0.56, [bloque(0, -0.25, 0.2, 0.76), trazo([(0.1, 0.677), (0.46, 0.677), (0.46, 0.083), (0.1, 0.083)])]),
    "e": (0.56, _e), "é": (0.56, [*_e, _tilde]), "a": (0.56, _a), "á": (0.56, [*_a, _tilde]),
    "r": (0.42, [bloque(0, 0, 0.2, 0.76), trazo([(0.1, 0.3), (0.1, 0.677), (0.42, 0.677)], 0.2)]),
    "l": (0.31, [trazo([(0.1, 1), (0.1, 0.083), (0.31, 0.083)], 0.15)]),
    "d": (0.56, [bloque(0.36, 0, 0.56, 1), trazo([(0.46, 0.677), (0.1, 0.677), (0.1, 0.083), (0.46, 0.083)])]),
    "í": (0.3, [bloque(0.0, 0, 0.2, 0.76), [(x - 0.2, y) for x, y in _tilde]]),
    "o": (0.56, [trazo([(0.28, 0.677), (0.46, 0.677), (0.46, 0.083), (0.28, 0.083)]), trazo([(0.28, 0.677), (0.1, 0.677), (0.1, 0.083), (0.28, 0.083)])]),
    "H": (0.66, [bloque(0, 0, 0.21, 1), bloque(0.45, 0, 0.66, 1), bloque(0.1, 0.41, 0.56, 0.585)]),
    "G": (0.65, [trazo([(0.58, 0.915), (0.1, 0.915), (0.1, 0.085), (0.55, 0.085), (0.55, 0.47), (0.33, 0.47)], 0.24)]),
    "U": (0.66, [trazo([(0.1, 1), (0.1, 0.085), (0.56, 0.085), (0.56, 1)], 0.24)]),
    "I": (0.21, [bloque(0, 0, 0.21, 1)]),
    "h": (0.56, [bloque(0, 0, 0.2, 1), _n]), "n": (0.56, [bloque(0, 0, 0.2, 0.76), _n]),
    "t": (0.42, [trazo([(0.15, 0.93), (0.15, 0.083), (0.42, 0.083)], 0.15), bloque(0, 0.595, 0.4, 0.76)]),
    "k": (0.6, [bloque(0, 0, 0.2, 1), [(0.14, 0.3), (0.14, 0.5), (0.35, 0.76), (0.59, 0.76)], [(0.22, 0.46), (0.37, 0.58), (0.61, 0), (0.37, 0)]]),
    "w": (0.86, [trazo([(0.1, 0.76), (0.1, 0.083), (0.76, 0.083), (0.76, 0.76)]), bloque(0.33, 0.05, 0.53, 0.62)]),
    "'": (0.22, [[(0, 1), (0.2, 1), (0.15, 0.68), (0.03, 0.68)]]),
    ".": (0.21, [bloque(0, 0, 0.21, 0.2)]), " ": (0.16, [])}
SEPARA = 0.11


def ancho_palabra(palabra: str) -> float:
    return sum(LETRAS[c][0] + SEPARA for c in palabra) - SEPARA


def letras(palabra: str, x: float, base: float, alto: float) -> list[Puntos]:
    polis = []
    for c in palabra:
        ancho, formas = LETRAS[c]
        polis += [[(x + px * alto, base - py * alto) for px, py in f] for f in formas]
        x += (ancho + SEPARA) * alto
    return polis


# ---------------------------------------------------------------- la avenida

def clave(i: dict[str, Any]) -> tuple:
    """De qué depende el dibujo: con otro idioma u otra respuesta es otro."""
    return (i["veredicto"], i["palabra"], i["letrero"], *i["motivos"])


class Medidas:
    """Dónde va cada cosa según el tamaño de la terminal."""

    def __init__(self, cols: int, filas: int, puntos: bool = True) -> None:
        self.cols, self.filas, self.puntos = cols, filas, puntos
        self.asoma = 0 if filas < 30 else 4 if filas < 44 else 9          # cuánto se ve del informe sin tocar nada
        self.alto = filas * 2
        H = self.vista = 2 * (filas - 1 - self.asoma)          # abajo van las teclas y asoma el informe
        self.hy, self.cx, self.f, self.ojo = round(H * 0.735) + 0.3, cols * 0.565, cols * 0.7, 1.25          # horizonte, fuga, lente y altura de la cámara
        self.margen = 2 if cols < 100 else 4
        self.motivos: dict[tuple, tuple[list[str], list[str]]] = {}
        self.charco: dict[int, list[float]] = {}
        self.base: Lienzo | None = None
        self.fijas: dict[tuple, list[Celda]] = {}          # van con la medida: el hilo de un tamaño viejo no ensucia el nuevo
        self.letreros: dict[tuple, tuple[int, int, str] | None] = {}
        self.paso = H - self.hy
        self.z = self.ojo * self.f / (0.64 * self.paso)          # distancia a la que espera el furgón
        self.alta = H > cols * 0.75
        self.pivote, self.punta = (cols * 0.885, H * 0.738), cols * 0.115
        self.brazo = max(3.0, H * 0.047 if not self.alta else cols * 0.036)
        izquierda = self.pos(self.lado(self.z * 1.12) - 1.5, 0, self.z * 1.12)[0]
        self.quiebre = min(self.pivote[0] - cols * 0.36, izquierda - self.brazo * (1.3 if cols < 180 else 3)), self.pivote[1] - H * 0.17          # donde se parte la barrera: a la izquierda del furgón, para no tapar el cartel

        self.renglones = (0, 1) if filas < 30 else (1, 3) if filas < 44 else (2, 4)          # nombre y pregunta
        self.cartel = (self.margen, 6 if filas < 30 else 10, self.margen + min(60, max(49, int(cols * (0.72 if self.alta else 0.52)))), 18 if filas < 30 else 26)

    def lejos(self, i: dict[str, Any]) -> float:
        """A qué distancia queda el furgón: nunca tapa el motivo, ni le queda el cartel detrás de la barrera levantada."""
        z = self.z * {"busca": 1.12, "no_se": 1.12, "dale": PASO}.get(i["veredicto"], 1.0)
        if self.alta and i is not BUSCANDO:
            z = max(z, 4.55 if i["veredicto"] == "dale" else 0, 2.3 * self.f / max(4, self.hy - (self.palabra(i)[4] + len(motivo(self, i)[0])) * 2 - 1))
        return z

    def lado(self, z: float) -> float:
        """Cuánto a la derecha va el furgón: viene derecho por su carril."""
        x = (self.cols * (0.655 if not self.alta else 0.64) - self.cx) * self.z / self.f
        return x * (z / self.z) ** 0.55

    def pos(self, x: float, y: float, z: float) -> tuple[float, float]:
        return self.cx + x * self.f / z, self.hy + (self.ojo - y) * self.f / z

    def palabra(self, i: dict[str, Any]) -> tuple[str, float, float, float, int]:
        """Tamaño, línea de base y renglón del motivo."""
        p, H, v = i["palabra"], self.vista, i["veredicto"]
        libre = self.cols * (0.72 if v == "al_dia" or v == "dale" and (self.alta or self.cols < 72) else 0.84 if self.alta else 0.8 if self.cols < 72 else 0.78 if v == "no_se" else 0.66 if self.cols < 100 else 0.60)          # hasta la barrera levantada; con ella baja, el furgón queda más abajo
        ancho = ancho_palabra(p)
        alto = min(H * 0.27, libre / ancho)
        arriba = 5 if self.filas < 30 else 9 if self.filas < 44 else 12
        if v != "al_dia" and not self.alta:          # una palabra larga termina antes del cartel del furgón, o arriba de él
            z = self.lejos(i)
            x, y = self.pos(self.lado(z) - 1.35, 3.2, z)
            alto = min(alto, max((x - self.margen) / ancho, (y - arriba) / 1.2))
        base = arriba + alto * 1.08
        return p, ancho * alto, alto, base, math.ceil((base + (0.27 if "p" in p else 0.1) * alto + max(1, alto * 0.07)) / 2 + (0.2 if self.filas < 34 else 0.8))


def azar2(n: int = 64, semilla: int = 5) -> Callable[[float, float], float]:
    r = random.Random(semilla)
    t = [[r.random() for _ in range(n)] for _ in range(n)]

    def ruido(x: float, y: float) -> float:
        i, j = math.floor(x), math.floor(y)
        u, v = x - i, y - j
        u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        a, b = t[j % n], t[(j + 1) % n]
        i0, i1 = i % n, (i + 1) % n
        return (a[i0] * (1 - u) + a[i1] * u) * (1 - v) + (b[i0] * (1 - u) + b[i1] * u) * v
    return ruido


RUIDO = azar2()
TONOS = {          # de cada torre: pared, filo y ventana
    "cian": ((8, 15, 36, 0), (70, 235, 265, 0), (75, 290, 310, 0)),
    "azul": ((11, 12, 46, 0), (100, 130, 290, 0), (95, 140, 340, 0)),
    "luz": ((13, 6, 24, 11), (22, 12, 40, 250), (40, 24, 50, 285))}

CIUDAD = 13          # el sorteo de las torres que mejor encuadra la palabra y el furgón


def torres(m: Medidas) -> list[tuple]:
    r, luces, salida = random.Random(CIUDAD), random.Random(5), []
    escala = m.hy / m.f
    for lado in (-1, 1):
        z, tonos = 3.0, ("azul", "luz", "cian", "luz", "cian", "luz", "azul", "cian", "luz") if lado < 0 else ("cian", "luz", "azul", "luz", "luz", "cian", "luz", "azul", "luz")
        n = 0
        while z < 150:
            largo = r.uniform(7, 12) * (1 + z / 90)
            alto = max(9.0, z * escala * r.uniform(0.62, 1.12)) if n else 90.0
            x = r.uniform(7.2, 9.2) - (0.9 if n % 2 else 0)
            tapada = lado < 0 and n < 3          # quedan detrás de la palabra: casi a oscuras
            pisos = [[luces.choice((0.3, 0.55, 0.8, 1.0, 1.0)) * (0.5 if tapada else 1) if luces.random() < (0.45 if tapada else 0.55) else 0.0 for _ in range(9)] for _ in range(37)]
            salida.append((z, z + largo, lado * x, alto, *TONOS[tonos[n % 9]], pisos, r.random()))
            z += largo + r.choice((0.0, 0.0, 1.5))
            n += 1
    return salida


def carteles(m: Medidas) -> list[tuple]:
    """Los letreros que cuelgan de las torres: x, abajo, arriba, ancho y distancia."""
    k = 1.75 if m.alta else 2.3
    return [(5.7, 2.9, 6.2, 1.25, m.z * 1.18, 0), (5.7, 2.8, 6.0, 1.25, m.z * 1.8, 1), (5.7, 2.8, 6.0, 1.25, m.z * 2.8, 0), (-5.7, 2.6, 5.9, 1.3, m.z * k, 1), (-5.7, 2.6, 5.9, 1.3, m.z * k * 1.45, 1), (-5.7, 2.6, 5.9, 1.3, m.z * k * 2.1, 0)]


def avenida(m: Medidas) -> Lienzo:
    """Un trazador por columnas: como las paredes son verticales, cada columna de la pantalla es un solo rayo visto desde arriba."""
    W, H, hy, f, ojo = m.cols * 2, m.alto, m.hy, m.f, m.ojo
    edificios, cuerpo, pies = torres(m), [], []
    cielo = []
    for k in range(2 * H):
        q = max(0.0, 1 - (hy - (k + 0.5) / 2) / hy)
        cielo.append((5 + 40 * q ** 5, 4 + 6 * q ** 5, 16 + 70 * q ** 4, 34 * q ** 6))
    for i in range(W):
        suma, pie = [[0.0, 0.0, 0.0, 0.0] for _ in range(H)], 0.0
        for sub in (0.25, 0.75):
            col = (i + sub) / 2
            s = (col - m.cx) / f
            choques = []
            for e in edificios:
                z0, z1, x = e[0], e[1], e[2]
                if (s < 0) != (x < 0):
                    continue
                if abs(s * z0) >= abs(x):
                    if abs(s * z0) < abs(x) + 16:
                        choques.append((z0, abs(s * z0) - abs(x), 16.0, True, e))
                elif abs(s * z1) > abs(x):
                    choques.append((x / s, x / s - z0, z1 - z0, False, e))
            choques.sort(key=lambda c: c[0])
            tope = 2 * H if not choques else min(2 * H, max(0, round(2 * (hy + ojo * f / choques[0][0]))))
            pie += (hy + ojo * f / choques[0][0] if choques else hy + 0.6) / 2
            for d, u, largo, frente, (_, _, x, alto, pared, filo, vidrio, pisos, dado) in choques:
                arriba = 2 * (hy - (alto - ojo) * f / d)
                if arriba >= tope:
                    continue
                niebla = 1 - math.exp(-d / 46)
                claro = 1.5 if frente else 0.9
                fondo = [p * claro + (n - p * claro) * niebla * 0.75 for p, n in zip(pared, (40, 12, 78, 12))]
                viva = 1 - niebla * 0.6
                esquina = abs(col - (m.cx + x * f / (d - u if not frente else d))) < 0.42
                lejos = abs(col - (m.cx + (x + (largo if x > 0 else -largo) if frente else x) * f / (d if frente else d - u + largo))) < 0.3
                nv = u / 2.7 + dado
                cv = int(nv)
                hay = 0.2 < nv - cv < 0.74
                b = [p[(cv * 5 + int(dado * 99)) % 9] for p in pisos] if hay else None
                for k in range(max(0, int(arriba)), int(tope)):
                    v = (hy - (k + 0.5) / 2) * d / f + ojo
                    if esquina or k < arriba + 1.1:
                        c, q = filo, viva * (0.95 if esquina else 0.75)
                    elif lejos:
                        c, q = filo, viva * 0.3
                    else:
                        nf = v / 3.1 + dado
                        cf = int(nf)
                        c = None
                        if hay and 0.26 < nf - cf < 0.8 and v > 2.4:
                            luz = b[cf % 37]
                            if luz:
                                c, q = vidrio, luz * viva * (0.55 if (dado * 7 + cf) % 3 < 1 and int((nf - cf) * 14) % 2 else 1.0)
                            else:
                                c, q = fondo, 1.45
                    calle = 10 / (1 + max(0.0, v) * 0.5)
                    o = suma[k >> 1]
                    if c is None:
                        o[0] += fondo[0] + calle * 0.6
                        o[1] += fondo[1]
                        o[2] += fondo[2] + calle
                        o[3] += fondo[3] + calle * 0.5
                    else:
                        o[0] += c[0] * q
                        o[1] += c[1] * q
                        o[2] += c[2] * q
                        o[3] += c[3] * q
                tope = max(0, min(tope, int(arriba)))
            brillo = 1 / (1 + (s * 7) ** 2)
            for k in range(tope if choques else 2 * H):
                c, o = cielo[k], suma[k >> 1]
                q = 0.35 + 0.95 * brillo
                o[0] += c[0] * q
                o[1] += c[1] * q
                o[2] += c[2] * q
                o[3] += c[3] * q
        cuerpo.append([(a / 4, b / 4, c / 4, d / 4) for a, b, c, d in suma])
        pies.append(pie)
    li = Lienzo(W, H, [list(fila) for fila in zip(*cuerpo)])
    colgar(li, m)
    piso(li, m, pies)
    resplandor(li, ((1, 0.55), (max(3, H // 16), 0.75)))
    return li


def colgar(li: Lienzo, m: Medidas) -> None:
    """Cables, faroles y letreros."""
    r = random.Random(3)
    for n in range(7):
        z = 11 + n * n * 1.6
        a, b = m.pos(-8, r.uniform(0.55, 0.95) * z * m.hy / m.f, z), m.pos(8, r.uniform(0.45, 0.9) * z * m.hy / m.f, z + 6)
        panza = (b[0] - a[0]) * 0.13
        li.linea([(a[0] + (b[0] - a[0]) * t / 14, a[1] + (b[1] - a[1]) * t / 14 + panza * (1 - (t / 7 - 1) ** 2)) for t in range(15)], 0.42, (74, 72, 150, 0), 0.75 / (1 + n * 0.16))
    for z in (m.z * 1.5, m.z * 2.2, m.z * 3.2, m.z * 4.6):
        for x in (-5.0, 5.0):
            a, b = m.pos(x, 4.3, z), m.pos(x * 0.8, 4.35, z)
            li.linea([m.pos(x, 0, z), a], 0.5, (12, 10, 26, 0))
            li.linea([a, b], max(0.5, 5 / z), (240, 250, 255, 0), 0.9)
    for x, abajo, arriba, ancho, z, luz in carteles(m):
        (x0, y0), (x1, y1) = m.pos(x - ancho / 2, arriba, z), m.pos(x + ancho / 2, abajo, z)
        corte = (x1 - x0) * 0.25
        marco = [(x0, y0), (x1 - corte, y0), (x1, y0 + corte), (x1, y1), (x0, y1)]
        li.poli(marco, (14, 6, 24, 16))
        li.linea([*marco, marco[0]], max(0.5, (x1 - x0) * 0.1), (0, 40, 60, 0) if not luz else (30, 190, 220, 0), 1.0)
        if not luz:
            li.linea([*marco, marco[0]], max(0.5, (x1 - x0) * 0.1), (30, 0, 30, 250))


def senales(li: Lienzo, m: Medidas, v: str) -> None:
    """Lo que dicen los letreros: cruces, flechas o la incógnita, según la respuesta."""
    for x, abajo, arriba, ancho, z, luz in carteles(m):
        (x0, y0), (x1, y1) = m.pos(x - ancho / 2, arriba, z), m.pos(x + ancho / 2, abajo, z)
        a = (x1 - x0) * 0.27
        if a < 0.8:
            continue
        n, cx = 3, (x0 + x1) / 2
        color, g = (40, 10, 20, 235), max(0.6, a * 0.5)
        for i in range(n):
            y = y0 + (y1 - y0) * (i + 0.5) / n
            if v == "espera":
                formas = [[(cx - a, y - a), (cx + a, y + a)], [(cx - a, y + a), (cx + a, y - a)]]
            elif v in ("dale", "al_dia"):
                formas = [[(cx - a, y), (cx, y - a), (cx + a, y)], [(cx, y - a), (cx, y + a)]]
            elif v == "no_se":
                formas = [[(cx - a * 0.8, y - a * 0.7), (cx + a * 0.7, y - a * 0.7), (cx + a * 0.7, y), (cx, y + a * 0.2)], [(cx, y + a * 0.8), (cx, y + a * 1.15)]]
            else:
                formas = [[(cx - a, y + a * 0.6), (cx, y - a * 0.4), (cx + a, y + a * 0.6)]]
            for forma in formas:
                li.linea(forma, g, color)


def piso(li: Lienzo, m: Medidas, pies: list[float]) -> None:
    """El asfalto mojado: devuelve lo de arriba, estirado y roto por los charcos."""
    W, H, hy, f = li.an, li.al, m.hy, m.f
    sumas = []
    for i in range(W):
        ac = [(0.0, 0.0, 0.0, 0.0)]
        for y in range(H):
            p, a = li.filas[y][i], ac[-1]
            ac.append((a[0] + p[0], a[1] + p[1], a[2] + p[2], a[3] + p[3]))
        sumas.append(ac)
    for y in range(int(hy), H):
        fila, agua = li.filas[y], []
        z = m.ojo * f / max(0.35, y + 0.5 - hy)
        for i in range(W):
            k = y + 0.5 - pies[i]
            if k < 0:
                agua.append(0.0)
                continue
            x = ((i + 0.5) / 2 - m.cx) / f * z
            n = RUIDO(x * 0.55 + 9, z * 0.5) * 0.65 + RUIDO(x * 1.7, z * 1.3 + 7) * 0.35
            c = min(1.0, max(0.0, (n - 0.33) * 3.4))
            onda = RUIDO(i * 0.05, y * 0.83 + 3) - 0.5
            j = min(W - 1, max(0, int(i + onda * k * 0.55)))
            centro, abre = pies[j] - k * 1.25, 0.9 + k * 0.42
            a, b = max(0, int(centro - abre)), max(1, min(H, int(pies[j]) + 1, int(centro + abre) + 1))
            s0, s1, q = sumas[j][min(a, b - 1)], sumas[j][b], (0.34 + 0.9 * c) / max(1, b - min(a, b - 1))
            q *= 1 + 0.35 * onda
            agua.append(c)
            r = [7 + (s1[0] - s0[0]) * q, 6 + (s1[1] - s0[1]) * q, 18 + (s1[2] - s0[2]) * q, 2 + (s1[3] - s0[3]) * q]
            fila[i] = tuple(r)
        desde = next((i for i in range(W) if pies[i] <= y + 0.5), W)          # el agua también corre la luz de costado
        hasta = next((i for i in range(W, 0, -1) if pies[i - 1] <= y + 0.5), 0)
        if hasta - desde > 4:
            ancho = 1 + int((y - hy) * 0.12)
            fila[desde:hasta] = list(zip(*[caja([fila[desde][n]] * ancho + [p[n] for p in fila[desde:hasta]] + [fila[hasta - 1][n]] * ancho, ancho)[ancho:-ancho] for n in range(4)]))
        m.charco[y] = agua
    for x, color in ((-4.6, (170, 215, 255, 40)), (4.6, (70, 20, 70, 230))):
        for z0, z1 in ((90, m.z * 2.5), (m.z * 2.5, m.z * 1.3), (m.z * 1.3, 2.5)):
            li.linea([m.pos(x, 0, z0), m.pos(x, 0, z1)], 0.35 + 2.4 / z1, color, 0.85)


# ---------------------------------------------------------------- lo que se mueve

PUNTOS = {          # letras de 5 por 7 puntos y de 3 por 5, un renglón por número
    "0": ((14, 17, 17, 17, 17, 17, 14), (7, 5, 5, 5, 7)), "1": ((4, 12, 4, 4, 4, 4, 14), (2, 6, 2, 2, 7)), "2": ((14, 17, 1, 2, 4, 8, 31), (7, 1, 7, 4, 7)), "3": ((31, 2, 4, 2, 1, 17, 14), (7, 1, 7, 1, 7)), "4": ((2, 6, 10, 18, 31, 2, 2), (5, 5, 7, 1, 1)),
    "5": ((31, 16, 30, 1, 1, 17, 14), (7, 4, 7, 1, 7)), "6": ((6, 8, 16, 30, 17, 17, 14), (7, 4, 7, 5, 7)), "7": ((31, 1, 2, 4, 8, 8, 8), (7, 1, 1, 1, 1)), "8": ((14, 17, 17, 14, 17, 17, 14), (7, 5, 7, 5, 7)), "9": ((14, 17, 17, 15, 1, 2, 12), (7, 5, 7, 1, 7)),
    "A": ((14, 17, 17, 31, 17, 17, 17), (2, 5, 7, 5, 5)), "B": ((30, 17, 17, 30, 17, 17, 30), (6, 5, 6, 5, 6)), "C": ((14, 17, 16, 16, 16, 17, 14), (7, 4, 4, 4, 7)), "D": ((30, 17, 17, 17, 17, 17, 30), (6, 5, 5, 5, 6)), "E": ((31, 16, 16, 30, 16, 16, 31), (7, 4, 6, 4, 7)),
    "F": ((31, 16, 16, 30, 16, 16, 16), (7, 4, 6, 4, 4)), "G": ((14, 17, 16, 23, 17, 17, 14), (7, 4, 5, 5, 7)), "H": ((17, 17, 17, 31, 17, 17, 17), (5, 5, 7, 5, 5)), "I": ((14, 4, 4, 4, 4, 4, 14), (7, 2, 2, 2, 7)), "J": ((7, 2, 2, 2, 2, 18, 12), (1, 1, 1, 5, 2)),
    "K": ((17, 18, 20, 24, 20, 18, 17), (5, 5, 6, 5, 5)), "L": ((16, 16, 16, 16, 16, 16, 31), (4, 4, 4, 4, 7)), "M": ((17, 27, 21, 21, 17, 17, 17), (5, 7, 7, 5, 5)), "N": ((17, 25, 21, 19, 17, 17, 17), (6, 5, 5, 5, 5)), "O": ((14, 17, 17, 17, 17, 17, 14), (2, 5, 5, 5, 2)),
    "P": ((30, 17, 17, 30, 16, 16, 16), (6, 5, 6, 4, 4)), "Q": ((14, 17, 17, 17, 21, 18, 13), (2, 5, 5, 6, 3)), "R": ((30, 17, 17, 30, 20, 18, 17), (6, 5, 6, 5, 5)), "S": ((15, 16, 16, 14, 1, 1, 30), (3, 4, 2, 1, 6)), "T": ((31, 4, 4, 4, 4, 4, 4), (7, 2, 2, 2, 2)),
    "U": ((17, 17, 17, 17, 17, 17, 14), (5, 5, 5, 5, 7)), "V": ((17, 17, 17, 17, 17, 10, 4), (5, 5, 5, 5, 2)), "W": ((17, 17, 17, 21, 21, 21, 10), (5, 5, 7, 7, 5)), "X": ((17, 17, 10, 4, 10, 17, 17), (5, 5, 2, 5, 5)), "Y": ((17, 17, 10, 4, 4, 4, 4), (5, 5, 2, 2, 2)),
    "Z": ((31, 1, 2, 4, 8, 16, 31), (7, 1, 2, 4, 7)), "+": ((0, 4, 4, 31, 4, 4, 0), (0, 2, 7, 2, 0)), "-": ((0, 0, 0, 31, 0, 0, 0), (0, 0, 7, 0, 0)), ".": ((0, 0, 0, 0, 0, 12, 12), (0, 0, 0, 0, 2)), " ": ((0,) * 7, (0,) * 5)}


def letrero_de_puntos(li: Lienzo, texto: str, px: float, py: float, e: float) -> bool:
    """El cartel en grande sobre la cabina. False si no entra."""
    for cual, w in ((0, 5), (1, 3)):
        ancho = len(texto) * (w + 1) - 1
        if ancho + 2 <= e * 4.75 and all(c in PUNTOS for c in texto):
            break
    else:
        return False
    alto = 7 - 2 * cual
    x0, y0 = round(px * 2 - ancho / 2), round(py - alto / 2)
    li.poli(bloque(x0 / 2 - 1, y0 - 1, (x0 + ancho) / 2 + 1, y0 + alto + 1), (8, 30, 50, 0))
    li.halo(px, y0 + alto / 2, e * 0.75, (10, 60, 85, 0), 0.9, 2.2)
    for n, c in enumerate(texto):
        for j, bits in enumerate(PUNTOS[c][cual]):
            for i in range(w):
                x, y = x0 + n * (w + 1) + i, y0 + j
                if bits >> w - 1 - i & 1 and 0 <= x < li.an and 0 <= y < li.al:
                    li.filas[y][x] = (205, 250, 255, 0)
    return True


def furgon(li: Lienzo, m: Medidas, z: float, x: float, lleva: str) -> tuple[int, int, str] | None:
    """El vehículo, en perspectiva. Devuelve el casillero y el texto del cartel si va escrito con letras de verdad."""
    c, s, e = math.cos(0.42) * 1.12, math.sin(0.42) * 1.12, m.f / z

    def p(a: float, y: float, w: float = 0.0) -> tuple[float, float]:
        return m.pos(x + a * c + w * s, y * 1.12, z + w * c - a * s)
    suelo = p(0, 0)[1]
    roto = lambda y: 0.55 + 0.9 * abs(RUIDO(y * 0.9, 4.2) - 0.25)
    li.poli([p(-1.35, 0), p(1.35, 0), p(1.35, 0, 4.4), p(-1.35, 0, 4.4)], (3, 2, 8, 0), 0.9)
    for a, b, tinta, fuerza in ((-1.18, -0.5, (225, 225, 255, 40), 0.62), (0.5, 1.18, (225, 225, 255, 40), 0.62), (-0.95, 0.95, (30, 170, 200, 0), 0.22)):          # reflejo en el piso
        q0, q1 = p(a, 0), p(b, 0)
        li.poli([q0, q1, (q1[0] + 0.25 * e, suelo + 1.9 * e), (q0[0] - 0.25 * e, suelo + 1.9 * e)], tinta, fuerza, a2=0.0, suma=True, ruido=roto)
    for a in (-1.12, 0.62):
        li.poli([p(a, 0), p(a + 0.5, 0), p(a + 0.5, 0.5), p(a, 0.5)], (5, 4, 12, 0))
    magenta, cian, g = (235, 50, 235, 30), (90, 235, 255, 0), max(0.55, e * 0.062)
    lado = [p(1.38, 0.32), p(1.36, 1.15), p(1.1, 2.12, 0.6), p(1.12, 2.2, 0.35), p(1.12, 2.95, 0.35), p(1.3, 3.05, 1.2), p(1.3, 3.05, 4.6), p(1.3, 0.32, 4.6)]
    li.poli(lado, (44, 14, 78, 18), color2=(16, 6, 34, 6))
    li.poli([p(1.38, 0, 0.6), p(1.38, 0.72, 0.7), p(1.38, 0.72, 1.5), p(1.38, 0, 1.6)], (4, 3, 10, 0))
    li.linea([p(1.12, 2.95, 0.35), p(1.3, 3.05, 1.2), p(1.3, 3.05, 4.6), p(1.3, 0.32, 4.6)], g, magenta, 0.9)
    li.linea([p(1.38, 0.34, 0), p(1.3, 0.34, 4.6)], g * 0.8, magenta, 0.6)
    li.poli([p(-1.36, 1.15), p(1.36, 1.15), p(1.1, 2.24, 0.5), p(-1.1, 2.24, 0.5)], (20, 28, 70, 6), color2=(54, 70, 138, 30))
    for a, b, tinta in ((-0.85, -0.42, (120, 225, 250, 10)), (-0.27, -0.14, (120, 225, 250, 10)), (0.3, 0.72, (60, 24, 80, 170))):          # la calle en el parabrisas
        li.poli([p(a - 0.25, 1.2), p(b - 0.25, 1.2), p(b + 0.26, 2.12, 0.58), p(a + 0.26, 2.12, 0.58)], tinta, 0.5)
    li.poli([p(-1.38, 0.3), p(1.38, 0.3), p(1.36, 1.15), p(-1.36, 1.15)], (84, 66, 134, 24), color2=(24, 16, 48, 8))
    li.poli([p(-1.12, 2.2, 0.35), p(1.12, 2.2, 0.35), p(1.12, 2.95, 0.35), p(-1.12, 2.95, 0.35)], (34, 30, 76, 8), color2=(12, 11, 34, 4))
    for y in (0.6, 0.78, 0.96):
        li.linea([p(-0.42, y), p(0.42, y)], g * 0.7, (14, 10, 30, 0), 0.8)
    li.poli([p(-1.44, 0.2), p(1.44, 0.2), p(1.44, 0.42), p(-1.44, 0.42)], (46, 36, 80, 10), color2=(12, 8, 24, 0))
    li.linea([p(-1.4, 0.34), p(-1.36, 1.15), p(-1.1, 2.14, 0.6), p(-1.12, 2.2, 0.35), p(-1.12, 2.95, 0.35), p(1.12, 2.95, 0.35)], g, cian, 0.95)
    li.linea([p(-1.36, 1.15), p(1.36, 1.15)], g * 0.8, (170, 190, 255, 0), 0.75)
    li.linea([p(1.4, 0.34), p(1.36, 1.15), p(1.1, 2.14, 0.6), p(1.12, 2.2, 0.35), p(1.12, 2.95, 0.35)], g, magenta, 0.95)
    for a in (-0.7, 0.0, 0.7):
        li.linea([p(a - 0.14, 3.02, 0.5), p(a + 0.14, 3.02, 0.5)], max(0.6, e * 0.09), (120, 20, 60, 250), 0.95)
    for a in (-1.18, 0.52):
        q = p(a + 0.33, 0.86)
        li.poli([p(a, 0.74), p(a + 0.66, 0.74), p(a + 0.66, 0.98), p(a, 0.98)], (330, 335, 360, 60))
        li.halo(q[0], q[1], e * 1.15, (120, 135, 190, 10), 0.65, 1.5)
    (px, py), entran = p(0, 2.6, 0.3), int(e * 2.6) - 2
    for texto in (lleva, lleva.partition(" +")[0]):          # si no entra entero, primero se cae el «+N»
        if texto and m.puntos and letrero_de_puntos(li, texto, px, py, e):
            return None
        if len(texto) <= entran:
            break
    else:
        texto = texto[:entran] if entran > 4 else ""
    if not texto:
        li.poli([p(-1.1, 2.35, 0.28), p(1.1, 2.35, 0.28), p(1.1, 2.86, 0.28), p(-1.1, 2.86, 0.28)], (70, 215, 240, 0), 0.8)
        return None
    fila, col = int(py / 2), round(px - len(texto) / 2)
    y0, y1 = (fila * 2 - 1, fila * 2 + 3) if e * 0.8 < 8 else (fila * 2 - 2, fila * 2 + 4)
    li.poli(bloque(col - 1, y0, col + len(texto) + 1, y1), (10, 40, 62, 0))
    li.linea([(col - 1, y0 + 0.5), (col + len(texto) + 1, y0 + 0.5)], 1, (70, 220, 245, 0))
    li.linea([(col - 1, y1 - 0.5), (col + len(texto) + 1, y1 - 0.5)], 1, (40, 150, 190, 0))
    for a in (col - 0.75, col + len(texto) + 0.75):
        li.linea([(a, y0), (a, y1)], 0.5, (70, 220, 245, 0))
    li.halo(px, fila * 2 + 1, e * 1.1, (10, 60, 80, 0), 0.8, 2.2)
    return fila, col, texto


def brazo(li: Lienzo, a: tuple, b: tuple, grueso: float, halo: float = 1.0, desde: float = 0.0) -> None:
    """Un tramo de la barrera, con franjas inclinadas y su luz."""
    largo = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / largo, (b[1] - a[1]) / largo
    nx, ny = (uy, -ux) if ux < 0 else (-uy, ux)          # hacia abajo de la pantalla
    if ny < 0:
        nx, ny = -nx, -ny
    en = lambda d, t: (a[0] + ux * d + nx * t, a[1] + uy * d + ny * t)
    g = grueso / 2
    if halo:
        li.halo_linea(a, b, grueso * 2.4, (0, 0, 0, 95), halo)
    li.poli([en(0, -g), en(largo, -g), en(largo, g), en(0, g)], (40, 0, 10, 250), color2=(10, 0, 4, 190))
    paso, blancas = grueso * 1.9, []
    d = -paso + (desde % (2 * paso))
    while d < largo:
        corte = [(d + grueso * 0.55, -g), (d + paso + grueso * 0.55, -g), (d + paso - grueso * 0.55, g), (d - grueso * 0.55, g)]
        blancas.append([en(min(largo, max(0.0, q)), t) for q, t in corte])
        d += 2 * paso
    li.tapar(cobertura(blancas, li.an, li.al), (232, 222, 236, 25))
    li.linea([en(0, g - 0.25), en(largo, g - 0.25)], 0.5, (30, 0, 20, 190), 0.55)


def barrera(li: Lienzo, m: Medidas, grados: float, rota: bool = False, luz: float = 1.0, fuerza: float = 1.0, halo: float = 1.0) -> None:
    """El poste, la luz, el brazo y el apoyo de la izquierda."""
    (px, py), H, g, C = m.pivote, m.vista, m.brazo, m.cols
    ancho, abajo = max(2.6, C * 0.03), min(H - 3.0, H * 0.94)
    sombra = lambda x, w: li.poli([(x - w, abajo - 0.6), (x + w, abajo - 0.6), (x + w * 0.8, abajo + 1.2), (x - w * 1.2, abajo + 1.2)], (6, 4, 14, 0))
    apoyo = m.punta + g * 0.4
    sombra(apoyo, ancho * 1.15)
    li.poli(bloque(apoyo - ancho * 0.42, py + g * 0.4, apoyo + ancho * 0.42, abajo), (26, 16, 44, 26), color2=(9, 5, 18, 6))
    for lado in (-1, 1):
        li.linea([(apoyo + lado * ancho * 0.42, py + g * 0.8), (apoyo + lado * ancho * 0.42, abajo)], 0.5, (10, 0, 20, 220), 0.9 * fuerza)
    li.poli(bloque(apoyo - ancho * 0.6, py + g * 0.5, apoyo + ancho * 0.6, py + g * 0.5 + max(1.0, g * 0.35)), (40, 20, 50, 160), fuerza)
    ly, lr = H * 0.565 if not m.alta else py - C * 0.115, max(1.7, g * 0.62)
    lx = px + ancho * 0.2
    m.foco = lx, ly
    li.linea([(lx, ly), (lx, py)], max(0.8, ancho * 0.2), (14, 9, 26, 10))
    li.poli(bloque(lx - lr * 1.45, ly - lr * 1.4, lx + lr * 1.45, ly + lr * 1.4), (16, 8, 26, 30))
    li.halo(lx, ly, lr * 6, (0, 0, 0, 170), luz)
    li.poli(rueda(lx, ly, lr), (60 + 90 * luz, 30 + 50 * luz, 60 + 60 * luz, 60 + 330 * luz))
    corte, x0, x1, y0 = ancho * 0.55, px - ancho * 0.85, px + ancho * 1.15, py - g * 1.55
    marco = [(x0, abajo), (x0, y0 + corte), (x0 + corte, y0), (x1, y0), (x1, abajo)]
    sombra((x0 + x1) / 2, ancho * 1.5)
    li.poli([*marco[1:4], (x1, abajo), (x0, abajo)], (44, 22, 66, 34), color2=(12, 6, 24, 8))
    li.linea(marco, max(0.5, g * 0.13), (20, 0, 30, 245), 0.95 * fuerza)
    if rota:
        medio = m.quiebre
        brazo(li, (px, py), medio, g * 0.95, fuerza)
        brazo(li, medio, (m.punta + C * 0.03, min(abajo - 2, py + H * 0.13)), g * 0.95, fuerza, g)
        li.halo(*medio, g * 1.8, (255, 220, 160, 200), 1.0)
        li.poli(rueda(*medio, g * 0.45), (300, 290, 260, 80))
    else:
        a = math.radians(grados)
        largo = px - m.punta
        brazo(li, (px, py), (px - largo * math.cos(a), py - largo * math.sin(a)), g, halo)
    li.poli(rueda(px, py, g * 0.72), (24, 8, 30, 60))
    li.poli(rueda(px, py, g * 0.42), (120, 70, 110, 330))


def estelas(li: Lienzo, m: Medidas, q: float) -> None:
    """Las luces que deja el furgón al pasar, saliendo por la izquierda."""
    for n, (y0, y1, g, color) in enumerate(((0.80, 0.905, 1.0, (190, 235, 215, 160)), (0.815, 0.965, 0.7, (20, 60, 40, 230)), (0.79, 0.86, 0.55, (20, 70, 50, 210)), (0.835, 1.0, 1.1, (150, 220, 190, 150)))):
        fin = (m.cols * (0.66 - n * 0.012), m.vista * y0)
        ini = (m.cols * (0.64 - 0.72 * q), m.vista * (y0 + (y1 - y0) * q))
        li.halo_linea(fin, ini, 2.2 * g + 0.8, (10, 20, 15, 110), 0.7)
        li.linea([ini, fin], g * max(0.8, m.brazo * 0.2), color, 0.85)


def palabra(li: Lienzo, m: Medidas, i: dict[str, Any]) -> None:
    """La respuesta, con cara, costado y luz propia, sobre la escena bajada."""
    texto, _, alto, base, _ = m.palabra(i)
    polis = letras(texto, m.margen, base, alto)
    fondo = max(1.0, alto * 0.115)
    pasos = max(2, round(fondo * 2))
    costado = [[(px + fondo * 0.8 * n / pasos, py + fondo * n / pasos) for px, py in p] for n in range(1, pasos + 1) for p in polis]
    cara, lado = cobertura(polis, li.an, li.al), cobertura(costado, li.an, li.al)
    mascara = [[0.0] * m.cols for _ in range(li.al)]
    for y, (x0, c) in cara.items():
        for x, q in enumerate(c, x0):
            mascara[y][x >> 1] += q / 2
    cerca, amplio = desenfocar(mascara, 1), desenfocar(mascara, max(2, round(alto * 0.16)))
    for y, fila in enumerate(li.filas):
        a, b = cerca[y], amplio[y]
        if m.puntos and max(b) > 0.004:          # con 16 colores el resplandor sale gris: ahí va sin
            li.filas[y] = [(p[0], p[1], p[2], p[3] + a[x >> 1] * 95 + b[x >> 1] * 130) if b[x >> 1] > 0.003 else p for x, p in enumerate(fila)]
    li.tapar(lado, (22, 3, 14, 84) if m.puntos else (0, 0, 0, 0), color2=(6, 0, 6, 46) if m.puntos else None)          # con 16 colores el costado cierra las letras: va negro
    if i["veredicto"] == "no_se":          # interferencia: la misma palabra corrida en cian y magenta, y algunas franjas fuera de lugar
        corre = max(1, round(alto * 0.14))
        franjas = {y: d for y0, y1, d in ((0.50, 0.60, -1), (0.80, 0.89, 1))[:2 if alto > 14 else alto > 10] for y in range(round(base - alto * (1 - y0)), round(base - alto * (1 - y1)))}
        cara = {y: (max(0, x0 + franjas.get(y, 0) * corre), c) for y, (x0, c) in cara.items()}
        for d, color in ((-corre, (0, 225, 255, 0)), (corre, (255, 20, 215, 0))):
            li.tapar({y: (max(0, x0 + d * (2 if y in franjas else 1) // 1), c) for y, (x0, c) in cara.items() if y in franjas}, color, 0.95)
    li.tapar(cara, (300, 296, 300, 10), color2=(20, 4, 10, 268), rango=(base - alto * 0.95, alto * 0.9))


def mojar(li: Lienzo, m: Medidas, i: dict[str, Any]) -> None:
    """La luz de la palabra y de la barrera baja cae al piso mojado."""
    texto, _, alto, base, _ = m.palabra(i)
    perfil = [0.0] * (li.an + 1)
    for x0, c in cobertura(letras(texto, m.margen, base, alto), li.an, li.al).values():
        for x, q in enumerate(c, x0):
            perfil[x] += q / alto
    perfil, baja, H = caja(perfil, 2), i["veredicto"] in ("espera", "no_se"), m.vista
    for y, agua in m.charco.items():
        fila, q, cae = li.filas[y], min(1.0, (y - m.hy) / 5), max(0.0, 1 - (y - m.hy) / (H - m.hy) * 0.7)
        for x in range(li.an):
            k = perfil[min(li.an, max(0, int(x + (RUIDO(x * 0.08, y * 0.8) - 0.5) * 7)))] * q * 135
            if baja and m.punta * 2 < x < m.pivote[0] * 2:
                k += cae * (0.35 + 1.1 * RUIDO(x * 0.08, y * 0.45)) * 95
            if k:
                k *= 0.12 + agua[x]
                p = fila[x]
                fila[x] = (p[0] + k * 0.16, p[1] + k * 0.14, p[2] + k * 0.18, p[3] + k)


def apagar(li: Lienzo, m: Medidas, i: dict[str, Any]) -> None:
    """Baja la luz de la escena detrás de la palabra y del motivo."""
    _, ancho, _, base, renglon = m.palabra(i)
    lineas, borde = motivo(m, i)[0], max(5, m.cols * 0.06)
    li.oscurecer(-9, -9, m.margen + ancho - 1, base, 0.3, borde)
    li.oscurecer(-9, base + borde * 0.4, m.margen + max(map(len, lineas), default=0), (renglon + len(lineas)) * 2, 0.35, borde * 0.7)


def motivo(m: Medidas, i: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Los motivos que entran al lado del furgón, en renglones, y los que no: esos abren el informe."""
    if (listo := m.motivos.get(clave(i))) is None:
        listo = m.motivos[clave(i)] = _motivo(m, i)
    return listo


def _motivo(m: Medidas, i: dict[str, Any]) -> tuple[list[str], list[str]]:
    v, renglon, py, todos = i["veredicto"], m.palabra(i)[4], m.pivote[1], i["motivos"]
    z = 0.0 if m.alta else m.lejos(i)
    ancho = int(min(62, m.cols - 14 if m.alta else m.cols * 0.6 if v == "al_dia" else m.pos(m.lado(z) - 1.5, 0, z)[0] - m.margen - 3))
    quiebre, punta = m.quiebre, (m.punta, py + m.vista * 0.13)          # la barrera partida baja hacia la izquierda: un renglón corto entra más abajo

    def entran(lineas: list[str]) -> bool:
        for n, q in enumerate(lineas, renglon + 1):
            x = min(m.margen + len(q), quiebre[0])
            techo = m.hy - 13 if m.alta else quiebre[1] + (quiebre[0] - x) / (quiebre[0] - punta[0]) * (punta[1] - quiebre[1]) + 3 * (m.filas < 24) if v == "no_se" else py - m.brazo / 2 + 0.5 if v == "espera" else m.hy
            if n * 2 > techo:
                return False
        return True

    def partir(motivos: list[str], a: int) -> list[str]:
        return [q for x in motivos for q in textwrap.wrap(x, a)]
    for cuantos in range(len(todos), 0, -1):
        for a in range(ancho, min(ancho, 24) - 1, -2):
            if entran(lineas := partir(todos[:cuantos], a)):
                if cuantos < len(todos) and not m.asoma:          # el informe no asoma: que se note que hay más
                    lineas[-1] += " …"
                return lineas, todos[cuantos:]
    lineas = partir(todos[:1], ancho)
    while len(lineas) > 1 and not entran(lineas):
        lineas = textwrap.wrap(todos[0], ancho, max_lines=len(lineas) - 1, placeholder="…")
    return lineas, todos


# ---------------------------------------------------------------- de puntos a letras

def celdas(li: Lienzo, m: Medidas, tinte: Color, zona: list[int] | None = None, cuadrantes: bool = True) -> dict[tuple[int, int], Celda]:
    """Pasa el dibujo a letras: en cada casillero, los dos colores y el corte que mejor lo imitan. Da {(fila, columna): celda}."""
    tr, tg, tb = tinte
    x0, y0, x1, y1 = zona or (0, 0, m.cols, m.filas)
    salida, NADA = {}, li.filas[0][0] if li.filas[0][0] == (4.0, 4.0, 12.0, 0.0) else None

    def tono(r: float, g: float, b: float, s: float) -> Color:
        r, g, b = r + s * tr, g + s * tg, b + s * tb
        t = max(r, g, b)
        if t > 255:          # lo que se pasa de brillo se va al blanco
            k, w = 255 / t, min(1.0, (t - 255) / 420)
            r, g, b = [c * k + (255 - c * k) * w for c in (r, g, b)]
        return r, g, b

    def redondo(r: float, g: float, b: float) -> Color:
        return (min(255, max(0, int(r / 4 + 0.5) * 4)), min(255, max(0, int(g / 4 + 0.5) * 4)), min(255, max(0, int(b / 4 + 0.5) * 4)))
    for y in range(max(0, y0), min(m.filas, y1)):
        arriba, abajo = li.filas[2 * y], li.filas[2 * y + 1]
        for x in range(max(0, x0), min(m.cols, x1)):
            a, b, c, d = arriba[2 * x], arriba[2 * x + 1], abajo[2 * x], abajo[2 * x + 1]
            if a is b is c is d is NADA:
                salida[y, x] = VACIA
                continue
            a, b, c, d = tono(*a), tono(*b), tono(*c), tono(*d)
            ab, cd = abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2]), abs(c[0] - d[0]) + abs(c[1] - d[1]) + abs(c[2] - d[2])
            if ab + cd < 42 or not cuadrantes:
                letra, uno, otro = "▀", [(p + q) / 2 for p, q in zip(a, b)], [(p + q) / 2 for p, q in zip(c, d)]
            else:
                p, mejor = (a, b, c, d), None
                for corte in (3, 5, 9, 1, 2, 4, 8):
                    u, o = [q for i, q in enumerate(p) if corte >> i & 1], [q for i, q in enumerate(p) if not corte >> i & 1]
                    mu, mo = [sum(k) / len(u) for k in zip(*u)], [sum(k) / len(o) for k in zip(*o)]
                    error = sum((q[i] - mu[i]) ** 2 for q in u for i in (0, 1, 2)) + sum((q[i] - mo[i]) ** 2 for q in o for i in (0, 1, 2))
                    if mejor is None or error < mejor[0]:
                        mejor = (error, corte, mu, mo)
                _, corte, uno, otro = mejor
                letra = BLOQUES[corte]
            uno, otro = redondo(*uno), redondo(*otro)
            salida[y, x] = (" ", uno, uno, False) if uno == otro else (letra, uno, otro, False)
    return salida


def cuadro(base: Lienzo, m: Medidas, i: dict[str, Any], grados: float | None = None, z: float | None = None, estela: float | None = None, lleva: str | None = None, entero: bool = True) -> tuple[Lienzo, tuple[int, int, str] | None]:
    """Todo junto, de atrás para adelante. Devuelve el dibujo y lo que el furgón lleva escrito con letras de verdad."""
    li, v, letrero = base.copia(), i["veredicto"], None
    if entero:          # lo que no cambia durante el movimiento
        preparado(li, m, i)
    if v != "al_dia" and (z or i is not BUSCANDO):
        if estela is None:
            estela = 1.0 if v == "dale" else 0.0
        if estela:
            estelas(li, m, estela)
        z = z or m.lejos(i)
        letrero = furgon(li, m, z, m.lado(z), i["letrero"] if lleva is None else lleva)
    barrera(li, m, {"espera": 0.0, "busca": INCLINADA}.get(v, LEVANTADA) if grados is None else grados, v == "no_se" and grados is None)
    if entero:
        cartel(li, m) if i is BUSCANDO else palabra(li, m, i)
    return li, letrero


def preparado(li: Lienzo, m: Medidas, i: dict[str, Any]) -> None:
    senales(li, m, i["veredicto"])
    if i is not BUSCANDO:
        mojar(li, m, i)
        apagar(li, m, i)


def cartel(li: Lienzo, m: Medidas) -> None:
    """Por acá pasan los avisos mientras busca."""
    x0, y0, x1, y1 = m.cartel
    corte = 2.5 if m.filas < 30 else 4
    y0, y1 = y0 + 0.5, y1 - 0.5
    marco = [(x0, y0), (x1 - corte, y0), (x1, y0 + corte), (x1, y1), (x0, y1)]
    li.linea([*marco, marco[0]], 3.0, (0, 30, 40, 60), 0.2, suma=True)
    li.poli(marco, (*PANEL, 0))
    li.linea([*marco, marco[0]], 1.0, (70, 215, 240, 0), 0.9)
    li.poli(bloque(x0, y0 - 0.5, x0 + 1, y1 + 0.5), (60, 0, 60, 255))


# ---------------------------------------------------------------- el programa

class Consola:
    def __init__(self, p: Any, e: Any) -> None:
        self.p, self.e, self.arriba, self.azar = p, e, 0, random.Random(4)
        self.i: dict[str, Any] | None = None          # la respuesta en palabras; nada mientras busca
        self.fase, self.desde, self.tarea = "busca", 0.0, None          # type: ignore[var-annotated]
        self.medir()
        self.mirar()

    # la búsqueda

    def mirar(self) -> None:
        self.i, self.titulos, self.llego, self.viene, self.arriba, self.lineas = None, [], 0.0, None, 0, None          # type: ignore[var-annotated]
        self.parado: tuple[Any, ...] = (0.0, "", [], None)
        self.tarea = Tarea(self.e.leer)
        self.pasar("busca")

    def armar(self) -> None:
        """Pone en palabras lo que se encontró."""
        self.i, self.lineas = textos.fallo(self.e.t, textos.decir(self.e.t, self.tarea.falla)) if self.tarea.falla else self.e.informe(), None
        titulos = [q["titulo"] for k in ("no", "quizas", "si") for q in self.i["casos"][k]]
        self.titulos = sorted(titulos, key=lambda q: q in "".join(self.i["motivos"][:1]))[-4:]          # el que te toca, al final

    def idioma(self) -> None:
        """Pasa al otro idioma sin buscar de nuevo ni repetir la animación."""
        self.e.t = textos.TEXTOS["en" if self.e.t is textos.TEXTOS["es"] else "es"]
        if self.i:
            self.armar()
            if self.base:
                self.dibujo(self.i, self.m)

    # tamaños y dibujos ya hechos

    def medir(self, cambio: bool = False) -> None:
        self.cols, self.filas = self.p.tamano()
        self.n, self.chica = self.cols * self.filas, self.cols < 60 or self.filas < 18
        self.lineas, self.pres, self.parado = None, {}, (0.0, "", [], None)          # type: ignore[var-annotated]
        self.gotas, self.quietas, self.chispas = [], [], []          # type: ignore[var-annotated]
        self.orden, self.fondo = [0.0] * self.n, [VACIA] * self.n
        if self.chica:
            return
        self.m = m = Medidas(self.cols, self.filas, self.p.colores != 16)
        negro = Lienzo(m.cols * 2, m.alto)
        cartel(negro, m)
        self.solo_cartel = self.lista(celdas(negro, m, LUZ["busca"], None, m.puntos), m)
        threading.Thread(target=self.preparar, args=(m, cambio), daemon=True).start()

    @property
    def base(self) -> Lienzo | None:
        return None if self.chica else self.m.base

    def preparar(self, m: Medidas, cambio: bool) -> None:
        if cambio:          # mientras arrastran la ventana no se dibuja cada tamaño
            time.sleep(0.12)
        if m is self.m:
            m.base = avenida(m)
            for i in (self.i if self.fase == "final" else None, BUSCANDO):
                if i and m is self.m:
                    self.dibujo(i, m)
            if self.i and m is self.m:          # llegó mientras se dibujaba lo otro
                self.dibujo(self.i, m)

    def dibujo(self, i: dict[str, Any], m: Medidas) -> None:
        """La pantalla entera de una respuesta, hecha una sola vez."""
        if clave(i) not in m.fijas:
            li, m.letreros[clave(i)] = cuadro(m.base, m, i)  # type: ignore[arg-type]
            m.fijas[clave(i)] = self.lista(celdas(li, m, self.tinte(i["veredicto"]), None, m.puntos), m)

    def tinte(self, v: str) -> Color:
        """Con 16 colores no hay verde azulado ni ámbar: mejor uno puro que un salpicado."""
        return LUZ[v] if self.p.colores != 16 else {"dale": (0.1, 1.0, 0.1), "al_dia": (0.1, 1.0, 1.0), "no_se": (1.0, 0.95, 0.05)}.get(v, LUZ[v])

    @staticmethod
    def lista(dic: dict[tuple[int, int], Celda], m: Medidas) -> list[Celda]:
        z = [VACIA] * (m.cols * m.filas)
        for (y, x), q in dic.items():
            z[y * m.cols + x] = q
        return z

    def ordenar(self, x: float, y: float) -> None:
        """La luz avanza desde un punto; los bordes, desparejos."""
        r = random.Random(1)
        self.orden = [math.hypot(i % self.cols - x, (i // self.cols - y) * 2) + r.random() * 6 for i in range(self.n)]

    @property
    def escena(self) -> dict[str, Any]:
        return self.i if self.i and self.fase != "busca" else BUSCANDO

    @property
    def lista_escena(self) -> bool:
        return not self.chica and clave(self.escena) in self.m.fijas

    # el paso del tiempo

    def pasar(self, fase: str) -> None:
        self.fase, self.desde = fase, time.monotonic()
        if self.chica:
            return
        m = self.m
        if fase == "busca":
            self.ordenar(m.cx, m.hy / 2)
        elif fase == "final":
            v = self.escena["veredicto"]
            self.ordenar(m.punta if v == "espera" else m.cx if v == "no_se" else m.pivote[0], m.pivote[1] / 2)
            _, ancho, _, _, renglon = m.palabra(self.escena)
            for i in range(self.n):
                y, x = divmod(i, self.cols)
                if y < renglon and x < m.margen + ancho + 2:          # primero la palabra
                    self.orden[i] = self.orden[i] * 0.2 - 60

    def avanzar(self) -> None:
        t = time.monotonic() - self.desde
        if self.fase == "busca" and not self.i and self.tarea.lista:
            self.llego = t
            self.armar()
            if self.base:
                threading.Thread(target=self.dibujo, args=(self.i, self.m), daemon=True).start()
        if self.fase == "busca" and self.i and t > max(BUSCA, max(TITULOS, self.llego) + CADA_UNO * len(self.titulos)) and (self.chica or clave(self.i) in self.m.fijas):
            self.pasar("final" if self.chica else "apagon")
            t = 0.0
        if self.chica:
            self.fase = "final" if self.i and self.fase != "busca" else "busca"
            return
        m, i, lista = self.m, self.escena, self.lista_escena
        v, self.letrero = i["veredicto"], m.letreros.get(clave(i))          # el del furgón quieto: si anda, mover pone el suyo
        if self.fase == "busca":
            self.fondo = m.fijas[clave(i)] if lista else self.solo_cartel
            if t > LLEGA and self.viene is None:
                self.viene = not (self.i and self.i["veredicto"] == "al_dia")          # sin nada pendiente no viene ningún furgón
            if lista and self.viene:
                q, lleva = min(1.0, (t - LLEGA) / 2.1), self.i["letrero"] if self.i else ""
                if self.parado[:2] != (q, lleva):          # quieto se dibuja una sola vez: la espera puede ser larga
                    self.mover(i, m.lejos(i) + 7 * m.z * (1 - q) ** 2.2, INCLINADA, lleva=lleva)
                    self.parado = (q, lleva, self.fondo, self.letrero)
                self.fondo, self.letrero = self.parado[2:]
        elif self.fase == "apagon":
            self.fondo = [VACIA] * self.n
            if t > APAGON and lista:
                self.pasar("golpe")
        elif self.fase == "golpe":
            q = min(1.0, t / CAIDA)
            hasta = {"espera": 0.0, "no_se": 14.0}.get(v, LEVANTADA)
            grados = INCLINADA + (hasta - INCLINADA) * (q * q if hasta < INCLINADA else 1 - (1 - q) ** 2)
            li = Lienzo(m.cols * 2, m.alto)
            barrera(li, m, grados, luz=min(1.0, 0.3 + q), fuerza=0.9 if q < 1 else 1.5, halo=0 if q < 1 else 1.8)          # sin resplandor mientras cae: pesa la mitad
            self.fondo = self.lista(celdas(li, m, self.tinte(v), None, m.puntos), m)
            if t > CAIDA + 0.09:
                self.pasar("final")
                if v in ("espera", "no_se"):
                    self.saltar()
        elif lista:
            self.fondo = m.fijas[clave(i)]
            if v == "dale" and t < 3.0:
                q = max(0.0, min(1.0, (t - 0.9) / 1.9))
                q = q * q * (3 - 2 * q)
                self.mover(i, m.lejos(i) * (1 + (1 / PASO - 1) * (1 - q)), LEVANTADA, q)          # siempre viene hacia acá

    def mover(self, i: dict[str, Any], z: float, grados: float, estela: float = 0.0, lleva: str | None = None) -> None:
        """El furgón andando: solo se rehace la parte de la pantalla por donde pasa."""
        m, v = self.m, i["veredicto"]
        if clave(i) not in self.pres:
            self.pres[clave(i)] = m.base.copia()  # type: ignore[union-attr]
            preparado(self.pres[clave(i)], m, i)
        li, self.letrero = cuadro(self.pres[clave(i)], m, i, grados, z, estela, lleva, False)
        e, x = m.f / z, m.lado(z)
        (cx, suelo), arriba = m.pos(x, 0, z), m.pos(x, 3.3, min(z, m.lejos(i)))[1]          # hasta donde llega el techo al final: el dibujo de abajo ya lo tiene ahí
        zona = [int(cx - 2.6 * e), int(arriba / 2) - 1, int(cx + 3.4 * e) + 1, int((suelo + 2.2 * e) / 2) + 1]
        if v == "dale":
            zona = [0, min(zona[1], int(m.alto * 0.385)), max(zona[2], int(m.cols * 0.83)), m.filas]
            _, ancho, alto, base, renglon = m.palabra(i)
            costado = max(ancho, 62 if not m.alta else 99) + 4

            def libre(y: int, x: int) -> bool:
                if y * 2 < base + alto * 0.15 and x < m.margen + ancho + alto * 0.15:          # la palabra va siempre por delante
                    return False
                return y > renglon + 3 or x > m.margen + costado or x > m.cols * 0.5
        else:
            def libre(y: int, x: int) -> bool:
                return y * 2 >= m.cartel[3] or x > m.cartel[2] + 1
        self.fondo = self.fondo[:]
        for (y, x), q in celdas(li, m, self.tinte(v), zona, m.puntos).items():
            if libre(y, x):
                self.fondo[y * self.cols + x] = q

    # lo que se mueve por encima

    def saltar(self) -> None:
        r, m, v = self.azar, self.m, self.escena["veredicto"]
        for _ in range(34 if v == "espera" else 16):
            x = m.punta + 1 if v == "espera" else m.quiebre[0]
            y = m.pivote[1] if v == "espera" else m.quiebre[1]
            self.chispas.append([x, y, r.uniform(-26, 48), -r.uniform(8, 46), r.uniform(0.35, 1.0)])

    def brillar(self, z: list[Celda], x: int, y: int, cuarto: str, color: Color, cuanto: float) -> None:
        """Prende un cuarto o media letra sobre lo que haya, sin tapar textos ni partes ya claras."""
        i = y * self.cols + x
        if 0 <= x < self.cols and 0 <= y < self.filas - 1:
            c, a, b, f = z[i]
            if f is False and c in CUARTOS and b != PANEL and max(b) < 130 and max(a) < 190:
                k = tuple((p + q) >> 1 for p, q in zip(a, b)) if c != " " else b
                z[i] = (cuarto, tuple(int(p + (q - p) * cuanto) & ~3 for p, q in zip(k, color)), k, False)

    def llover(self, z: list[Celda], tope: int) -> None:
        r, filas = self.azar, max(1, tope)
        while len(self.quietas) < self.n // 190:
            self.quietas.append((r.randrange(self.cols), r.randrange(filas)))
        calma = self.escena["veredicto"] == "al_dia"
        if not calma or r.random() < 0.5:
            self.quietas[r.randrange(len(self.quietas))] = (r.randrange(self.cols), r.randrange(filas))
        self.gotas = [(x - 1 if n % 2 else x, y + 3, n + 1) for x, y, n in self.gotas if y + 3 < filas]
        while len(self.gotas) < (4 if calma else 9):
            self.gotas.append((r.randrange(self.cols), r.randrange(-6, max(1, filas - 8)), 0))
        for lista, cuanto in ((self.quietas, 0.2), ([g[:2] for g in self.gotas], 0.42)):
            for x, y in lista:
                if y + 1 < filas:
                    self.brillar(z, x, y, "▐", (176, 190, 240), cuanto)
                    self.brillar(z, x, y + 1, "▌", (176, 190, 240), cuanto * 0.75)

    def animar(self, z: list[Celda], tope: int, dt: float) -> None:
        if self.fase in ("apagon", "golpe") or not self.lista_escena:
            return
        self.llover(z, tope)
        m, v = self.m, self.escena["veredicto"]
        for _ in range(6):          # el agua tiembla
            y, x = self.azar.randrange(int(m.hy / 2) + 1, self.filas - 1), self.azar.randrange(self.cols)
            c, a, b, f = z[y * self.cols + x]
            if y < tope and f is False and c in CUARTOS and max(a) < 150 and max(b) < 150:
                z[y * self.cols + x] = (c, *(tuple(min(255, int(k * 1.35) + 6) & ~3 for k in q) for q in (a, b)), f)
        vivas = []
        for x, y, vx, vy, vida in self.chispas:
            x, y, vy, vida = x + vx * dt, y + vy * dt, vy + 95 * dt, vida - dt
            if vida > 0 and 0 <= x < self.cols and 0 <= y < m.alto - 2:
                vivas.append([x, y, vx, vy, vida])
                if y // 2 < tope:
                    q = "▘▝▖▗"[int(x * 2) % 2 + 2 * (int(y) % 2)]
                    i = int(y) // 2 * self.cols + int(x)
                    c, a, b, f = z[i]
                    if f is False and c in CUARTOS:
                        z[i] = (q, (255, 236, 200) if vida > 0.3 else (255, 150, 90), b, False)
        self.chispas = vivas
        t = time.monotonic() - self.desde
        if v in ("espera", "dale") and t < 0.3:
            _, ancho, alto, base, _ = m.palabra(self.escena)
            for y in range(int((base - alto * 1.1) / 2), min(tope, int(base + alto * 0.27) // 2 + 1)):
                for i in range(y * self.cols + m.margen, y * self.cols + min(self.cols, int(m.margen + ancho) + 1)):
                    c, a, b, f = z[i]
                    if f is False:
                        z[i] = (c, *((250, 246, 250) if max(q) > 175 else q for q in (a, b)), f)
        if (v in ("espera", "no_se") and t > 1.5 or v == "busca" and t > BUSCA) and int(t * 2) % 4 == 3:          # la luz respira
            x, y = m.foco
            for j in range(int(y) // 2 - 1, int(y) // 2 + 2):
                for i in range(int(x) - 2, int(x) + 3):
                    if j < tope and i < self.cols:
                        c, a, b, f = z[j * self.cols + i]
                        if c in CUARTOS:
                            z[j * self.cols + i] = (c, *(tuple(int(k * (0.35 + 0.5 * n)) & ~3 for k, n in zip(q, LUZ[v])) for q in (a, b)), f)
        if v == "no_se" and t > 1.5 and t % 2.7 < 0.16:          # interferencia
            _, ancho, alto, base, _ = m.palabra(self.escena)
            y = int((base - alto * (0.2 + 0.6 * (int(t / 2.7) * 0.37 % 1))) / 2)
            for j, d in ((y, 3), (y + 1, -2)) if alto > 14 else ((y, 1),):
                a, b = j * self.cols + m.margen, j * self.cols + min(self.cols, int(m.margen + ancho + 4))
                z[a:b] = z[a + d:b + d]

    # los textos

    def escribir(self, z: list[Celda], y: int, x: int, texto: str, color: Color, fuerte: bool = False, fondo: Color | bool | None = None) -> int:
        for c in limpiar(texto):
            if 0 <= y < self.filas and 0 <= x < self.cols:
                _, a, b, _ = z[y * self.cols + x]
                f = b if fondo is True else fondo or tuple(min(40, int((p + q) * 0.3)) & ~7 for p, q in zip(a, b))
                z[y * self.cols + x] = (c, color, f, int(fuerte))          # 0 y 1 en los textos, False en el dibujo: así salen primero
            x += 1
        return x

    @property
    def color(self) -> Color:
        luz = LUZ["busca" if self.fase in ("busca", "apagon") else self.escena["veredicto"]]
        if self.p.colores == 16 and luz is LUZ["no_se"]:
            return 200, 130, 0          # el ámbar de esa consola
        return tuple(min(255, int(70 + 185 * c)) if self.p.colores != 16 else 195 * (c > 0.5) for c in luz)

    def informe(self, ancho: int) -> list[list[tuple]]:
        """Los renglones del informe: listas de (columna, texto, color, fuerte)."""
        u, i, C, salida = self.e.t["ui"], self.escena, self.color, []          # type: ignore[var-annotated]
        doble = ancho >= 92
        x = 35 if ancho >= 108 else 29 if doble else 2
        cabe = min(96, ancho - x - 4)

        def tramo(titulo: str, color: Color, *partes: list[tuple[str, Color, bool]]) -> None:
            renglones: list[list[tuple]] = []
            for n, parte in enumerate(partes):
                renglones += [[]] * bool(n)
                for texto, tinta, fuerte in parte:
                    renglones += [[(x, q, tinta, fuerte)] for q in textwrap.wrap(texto, cabe, break_on_hyphens=False)]          # una dirección no se corta en el guion
            izq = textwrap.wrap(titulo, x - 4) if doble else []
            renglones += [[]] * (len(izq) - len(renglones))
            if titulo:
                renglones = [[(x - 2, "█" if n else "▙", color, None), *q] for n, q in enumerate(renglones)]
            for n, q in enumerate(izq):
                renglones[n].append((0, q, color, True))
            borde = lambda c: [[(x - 2, c, color, None)] if titulo else []]
            salida.extend([*(borde("▄") if doble else [[(0, titulo, color, True)]] if titulo else []), *renglones, *borde("▀")])

        def caso(q: dict[str, str], tinta: Color) -> list[tuple[str, Color, bool]]:
            url = q["url"] if q["url"].startswith("https://") else ""
            return [x for x in ((q["titulo"], TINTA, True), (q["nota"], tinta, False), (q["detalle"], GRIS, False), (url and f"{u['leer']}: {url}", CIAN, False)) if x[0]]
        if sobran := [] if self.chica else motivo(self.m, i)[1]:
            tramo(i["palabra"], C, *[[(q, TINTA, True)] for q in sobran])
        if i["casos"]["si"]:
            tramo(u["si"], C, *[caso(q, C) for q in i["casos"]["si"]])
        if i["riesgo"]:
            tramo(u["riesgo"], AMBAR, *[[(q, TINTA, False)] for q in i["riesgo"]])
        for k, color in (("quizas", AMBAR), ("no", GRIS)):
            if i["casos"][k]:
                tramo(u[k], color, *[caso(q, color) for q in i["casos"][k]])
        if pendientes := i["pendientes"]:
            otros = [(u["mas"].format(len(pendientes) - MUESTRA), CIAN, True)] if len(pendientes) > MUESTRA else []
            tramo(u["pendientes"], TINTA, [x for q in pendientes[:MUESTRA] for x in ((q["nombre"], CIAN, True), (q["detalle"], GRIS, False)) if x[0]] + otros)
        if i["fuentes"]:
            tramo(u["fuentes"], TINTA, *[[(q["nombre"], TINTA, False), (urlsplit(q["url"]).netloc, CIAN, False) if q["bien"] else (u["sin_bajar"], AMBAR, False)] for q in i["fuentes"]])
        tramo("", GRIS, *[[(q, GRIS, False)] for q in (u["limite"], u["solo_lee"], u["hecho"])])
        return salida

    @property
    def minimo(self) -> int:
        return 0 if self.chica else self.m.asoma

    @property
    def cabe(self) -> int:
        """Hasta dónde sube el informe."""
        return self.filas - 1 - (3 if self.filas < 30 else 4)

    def textos(self, z: list[Celda]) -> int:
        """Escribe todo y devuelve la primera fila que tapa el informe."""
        m, u, i, fase = self.m, self.e.t["ui"], self.escena, self.fase
        oscuro = fase in ("apagon", "golpe")
        y0, y1 = m.renglones
        x = self.escribir(z, y0, m.margen, "Holdfire", TINTA if not oscuro else GRIS, True)
        if self.i:
            self.escribir(z, y0, x + 2, " · ".join(q for q in (self.i["sistema"], self.i["paquete"]) if q), GRIS)
        self.escribir(z, y1, m.margen, u["lema"], TINTA if not oscuro else GRIS, True)
        t = time.monotonic() - self.desde
        lista = fase == "final" and self.lista_escena
        if fase == "busca":
            X0, Y0, X1, Y1 = m.cartel
            fila, abajo, n = int(Y0 / 2) + (1 if self.filas < 30 else 2), int(Y1 / 2) - (2 if self.filas < 30 else 3), int((t - max(TITULOS, self.llego)) / CADA_UNO)
            if self.titulos and t > TITULOS:
                for q in textwrap.wrap(self.titulos[min(n, len(self.titulos) - 1)], int(X1 - X0) - 6, max_lines=2, placeholder="…"):
                    self.escribir(z, fila, m.margen + 3, q, TINTA, True)
                    fila += 1
            self.escribir(z, abajo, m.margen + 3, u[self.e.fase] + "." * (int(t * 2) % 4), CIAN)
        if lista:
            renglon = m.palabra(i)[4]
            for n, q in enumerate(motivo(m, i)[0]):
                self.escribir(z, renglon + n, m.margen, q, TINTA, True)
        if fase in ("busca", "final") and self.letrero:
            y, x, q = self.letrero
            for n, c in enumerate(limpiar(q)):
                k = y * self.cols + x + n
                if x + n < self.cols and (fase == "final" or z[k][0] in CUARTOS and max(z[k][2]) < 150):          # mientras se acerca, la barrera le pasa por delante
                    z[k] = (c, (214, 252, 255), (10, 40, 62), 1)
        tope = self.hoja(z, int(m.palabra(i)[3] / 2)) if lista else self.filas - 1
        self.pie(z, oscuro)
        return tope

    def hoja(self, z: list[Celda], tapa: int) -> int:
        """El informe, una hoja que sube desde abajo tapando la escena."""
        margen = self.m.margen if not self.chica else 1
        if self.lineas is None:
            self.lineas = self.informe(self.cols - 2 * margen - 1)
        self.arriba = max(self.minimo, min(self.arriba, len(self.lineas) + 3))
        alto = min(self.arriba, self.cabe)
        salta, y0 = max(0, self.arriba - self.cabe), self.filas - 1 - alto
        for y in range(y0, self.filas - 1):
            z[y * self.cols:(y + 1) * self.cols] = [(" ", NEGRO, NEGRO, 0)] * self.cols
            n = y - y0 - 1 + salta
            if y0 < y < self.filas - 2 and 0 <= n < len(self.lineas):          # el último renglón queda libre, para despegarse de las teclas
                for x, texto, color, fuerte in self.lineas[n]:
                    if fuerte is None:
                        self.chapa(z, y, margen + x, texto, color)
                    else:
                        self.escribir(z, y, margen + x, texto, color, fuerte, True)
        if alto:
            filo = tuple(int(c * 0.6) for c in self.color) if self.p.colores != 16 else self.color
            z[y0 * self.cols:(y0 + 1) * self.cols] = [("▀", filo, NEGRO, 0)] * self.cols
            if salta:
                for x in range(self.cols - 1 - margen, self.cols - margen):
                    self.escribir(z, y0 + 1 + int((alto - 3) * min(1.0, salta / max(1, len(self.lineas) + 3 - self.cabe))), x, "█", self.color, False, NEGRO)
        if y0 <= tapa:          # la palabra quedó tapada: que la respuesta siga a la vista
            texto = f" {self.escena['palabra']} "
            self.escribir(z, 0 if self.chica else self.m.renglones[0], self.cols - margen - len(texto), texto, NEGRO, True, self.color)
        return y0

    def chapa(self, z: list[Celda], y: int, x: int, parte: str, color: Color) -> None:
        """Un renglón de chapa: canto de color, fondo que se apaga hacia la derecha y la esquina de arriba cortada."""
        i, fin = y * self.cols, self.cols - self.m.margen - 2
        z[i + x] = (parte if parte in "▄▀" else "█", color, NEGRO, 0)
        for j in range(x + 1, fin):
            q = min(1.0, (j - x) / (fin - x) * 1.25)
            c = tuple(int(p * 0.26 * (1 - q) + n * (0.4 + 0.6 * q)) & ~1 for p, n in zip(color, (11, 13, 42))) if self.p.colores != 16 else NEGRO
            falta = fin - j
            letra = parte if parte in "▄▀" else " "
            if parte == "▄" and falta <= 3:
                letra = "▖" if falta == 3 else ""
            elif parte == "▙" and falta <= 2:
                letra = "▙" if falta == 2 else "▖"
            z[i + j] = (" ", c, c, 0) if letra == " " else (letra, c, NEGRO, 0) if letra else (" ", NEGRO, NEGRO, 0)

    def pie(self, z: list[Celda], oscuro: bool = False) -> None:
        y, x = self.filas - 1, self.m.margen if not self.chica else 0
        z[y * self.cols:] = [VACIA] * self.cols
        teclas = self.e.t["consola"]["teclas"][2 if self.fase == "busca" else 0:]          # mientras busca no hay qué recorrer
        def largo(aire: int) -> int:
            return x + sum(len(a) + len(b) + 3 + aire for a, b in teclas) - aire
        while len(teclas) > 1 and largo(1) > self.cols:          # si no entran todas, la de salir queda
            teclas = [q for n, q in enumerate(teclas) if n != min(1, len(teclas) - 2)]
        aire = 2 if largo(2) <= self.cols else 1
        for tecla, que in teclas:
            x = self.escribir(z, y, x, f" {tecla} ", NEGRO, True, (70, 72, 92) if oscuro else self.color if tecla == "ENTER" else (190, 196, 224))
            x = self.escribir(z, y, x + 1, que, GRIS if not oscuro else (90, 94, 116), False, NEGRO) + aire

    def solo_texto(self, z: list[Celda]) -> None:
        """Una terminal muy chica: la respuesta y el motivo, sin escena."""
        ancho, u, i = max(8, self.cols - 2), self.e.t["ui"], self.escena
        self.escribir(z, 0, 1, "Holdfire", TINTA, True, NEGRO)
        lineas: list[list[tuple]] = [*[[(0, q, TINTA, True)] for q in textwrap.wrap(u["lema"], ancho)], []]
        if i is BUSCANDO:
            lineas += [[(0, q, CIAN, False)] for q in textwrap.wrap(u[self.e.fase], ancho)]
        else:
            lineas += [[(0, f" {i['palabra']} ", NEGRO, True, self.color)], *[[(0, q, TINTA, True)] for x in i["motivos"] for q in textwrap.wrap(x, ancho)], [], *self.informe(ancho - 1)]
        alto = max(1, self.filas - 2)
        self.arriba = max(0, min(self.arriba, len(lineas) - alto))
        for n, linea in enumerate(lineas[self.arriba:self.arriba + alto]):
            for x, texto, color, fuerte, *fondo in linea:
                if fuerte is None:
                    if texto in "▄▀":
                        continue
                    texto, fuerte = "▌", False
                self.escribir(z, n + 1, 1 + x, texto, color, fuerte, fondo[0] if fondo else NEGRO)
        self.pie(z)

    # el bucle

    def tocar(self, k: str) -> bool:
        """Una tecla. Devuelve si hay que salir."""
        pagina = max(1, self.cabe - 2)
        if k == "enter" and self.fase == "final":
            self.mirar()
        elif k == "e":
            self.idioma()
        elif k == "repintar":
            self.p.ensuciar()
        self.arriba += {"arriba": -2, "abajo": 2, "repag": -pagina, "avpag": pagina, "inicio": -10**6, "fin": 10**6}.get(k, 0)
        return k == "q"

    def pintar(self, dt: float) -> list[Celda]:
        """La pantalla de este momento, casillero por casillero."""
        if self.p.tamano() != (self.cols, self.filas):
            desde, self.arriba = self.desde, self.arriba if self.arriba > self.minimo else 0
            self.medir(True)
            self.pasar(self.fase)
            self.desde = desde          # acomodar no vuelve a empezar la búsqueda
        self.avanzar()
        if self.chica:
            z = [VACIA] * self.n
            self.solo_texto(z)
        else:
            z = self.fondo[:]
            self.animar(z, self.textos(z), dt)
        return z

    def correr(self) -> None:
        antes = time.monotonic()
        while True:
            ahora = time.monotonic()
            z, antes = self.pintar(min(0.3, ahora - antes)), ahora
            completo, t = self.p.mostrar(z, self.orden, self.cols, self.filas), ahora - self.desde
            movido = self.fase in ("apagon", "golpe") or not completo or self.chispas or (self.fase == "busca" and LLEGA - 0.1 < t < BUSCA) or (self.escena["veredicto"] == "dale" and t < 3)
            limite = ahora + (0.066 if movido else 0.125)
            while True:
                for k in self.p.teclas(limite - time.monotonic()):
                    if self.tocar(k):
                        return
                    limite = 0
                if time.monotonic() >= limite:
                    break


def abrir(e: Any) -> int:
    c = None
    try:
        with Pantalla() as p:
            c = Consola(p, e)
            c.correr()
    except (KeyboardInterrupt, OSError):
        pass
    if c and not c.tarea.lista:          # al cerrar, Python esperaría a que terminen las bajadas
        os._exit(0)
    return 0
