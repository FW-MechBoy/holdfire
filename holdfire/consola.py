"""La respuesta en la terminal: una barrera baja o levantada, y abajo por qué."""
from __future__ import annotations

import math
import textwrap
import time
from typing import Any

from . import textos
from .terminal import Pantalla, Tarea, mezclar, rgb

FONDO, TINTA, GRIS, POSTE = rgb("07110f"), rgb("ecfff8"), rgb("87a09b"), rgb("3a504b")
COLOR = {"espera": rgb("ff2e4d"), "dale": rgb("3dff9a"), "al_dia": rgb("3dff9a"), "no_se": rgb("ffc23d"), "": rgb("87a09b")}
ANGULO = {"espera": 0.0, "dale": 62.0, "al_dia": 62.0, "no_se": 24.0}


def barrera(ancho: int, alto: int, grados: float, color: Any) -> list[list[Any]]:
    """La barrera de costado, con el poste a la derecha."""
    px, py, a = ancho - 6, alto * 0.62, math.radians(grados)
    puntos = [[FONDO] * ancho for _ in range(alto)]
    for y in range(alto):
        for x in range(ancho):
            dx, dy = px - x, py - y
            largo, lejos = dx * math.cos(a) + dy * math.sin(a), abs(-dx * math.sin(a) + dy * math.cos(a))
            if 0 <= largo < ancho - 10 and lejos < 1.6:
                puntos[y][x] = color if int(largo / 7) % 2 else TINTA
            elif abs(x - px) < 3 and y > py - 3:
                puntos[y][x] = color if y < py else POSTE
    return puntos


class Consola:
    def __init__(self, e: Any) -> None:
        self.e, self.u, self.c = e, e.t["ui"], e.t["consola"]
        self.arriba, self.error, self.ancho = 0, "", 0
        self.lineas: list[list[tuple[str, Any, bool]]] = []
        self.i: dict[str, Any] | None = None
        self.tarea: Tarea | None = Tarea(e.leer)

    def avanzar(self) -> None:
        if self.tarea and self.tarea.lista:
            t, self.tarea, self.ancho = self.tarea, None, 0
            self.error = textos.decir(self.e.t, t.falla) if t.falla else ""
            self.i = None if t.falla else self.e.informe()

    def tocar(self, k: str, pagina: int) -> bool:
        """Una tecla. Devuelve si hay que salir."""
        if k.lower() == "q":
            return True
        if k == "enter" and not self.tarea:
            self.i, self.arriba, self.tarea = None, 0, Tarea(self.e.leer)
        self.arriba += {"arriba": -1, "abajo": 1, "repag": -pagina, "avpag": pagina, "inicio": -10**6, "fin": 10**6}.get(k, 0)
        return False

    def _informe(self, i: dict[str, Any], ancho: int) -> list[list[tuple[str, Any, bool]]]:
        u = self.u
        salida: list[list[tuple[str, Any, bool]]] = []

        def titulo(texto: str, color: Any) -> None:
            salida.extend([[], [("// " + texto.upper(), color, True)]])

        def parrafo(texto: str, color: Any, fuerte: bool = False) -> None:
            salida.extend([(x, color, fuerte)] for x in textwrap.wrap(texto, ancho))

        if i["riesgo"]:
            titulo(u["riesgo"], COLOR["no_se"])
            for m in i["riesgo"]:
                parrafo(m, TINTA)
        for k, color in (("si", COLOR["espera"]), ("quizas", COLOR["no_se"]), ("no", GRIS)):
            if i["casos"][k]:
                titulo(u[k], color)
                for c in i["casos"][k]:
                    parrafo(c["titulo"], TINTA, True)
                    parrafo(c["nota"], color)
                    salida.append([(c["url"], GRIS, False)])
        titulo(u["pendientes"], TINTA)
        salida += [[(p["nombre"], TINTA, True), ("  " + p["detalle"], GRIS, False)] for p in i["pendientes"]] or [[(u["nada"], GRIS, False)]]
        titulo(u["fuentes"], TINTA)
        salida += [[(f["nombre"] + "  ", TINTA, False), (f["url"] if f["bien"] else u["sin_bajar"], GRIS if f["bien"] else COLOR["espera"], False)] for f in i["fuentes"]]
        parrafo(u["limite"], GRIS)
        return salida[1:]

    def dibujar(self, p: Pantalla, ahora: float) -> int:
        """Dibuja todo y devuelve cuántas filas entran en el informe."""
        p.limpiar()
        u, ancho, i = self.u, max(20, p.ancho - 4), self.i
        color = COLOR[i["veredicto"] if i else ""]
        x = p.escribir(1, 2, " HOLDFIRE ", FONDO, color, True)
        x = p.escribir(1, x + 2, u["lema"], TINTA, fuerte=True)
        if x + len(self.c["hecho"]) + 4 < p.ancho:
            p.escribir(1, p.ancho - len(self.c["hecho"]) - 2, self.c["hecho"], GRIS)
        y = 3
        if p.alto >= 22 and p.ancho >= 40:
            filas = max(4, min(9, p.alto // 4))
            grados = ANGULO[i["veredicto"]] if i else 12 + 12 * math.sin(ahora * 2)
            p.pixeles(y, barrera(ancho, filas * 2, grados, color), 2)
            y += filas + 1
        if self.error:
            for z in textwrap.wrap(self.error, ancho)[:4]:
                p.escribir(y, 2, z, COLOR["espera"], fuerte=True)
                y += 1
        elif not i:
            p.escribir(y, 2, u[self.e.fase] + "." * (int(ahora * 3) % 4), mezclar(TINTA, GRIS, 0.2), fuerte=True)
        else:
            p.escribir(y, p.escribir(y, 2, f" {i['palabra'].upper()} ", FONDO, color, True) + 2, i["sistema"], GRIS)
            y += 1
            for m in i["motivos"]:
                for z in textwrap.wrap(m, ancho):
                    p.escribir(y, 2, z, TINTA)
                    y += 1
        y += 1
        visibles = max(1, p.alto - y - 2)
        if i:
            if ancho != self.ancho:
                self.lineas, self.ancho = self._informe(i, ancho), ancho
            self.arriba = max(0, min(self.arriba, len(self.lineas) - visibles))
            for n, linea in enumerate(self.lineas[self.arriba:self.arriba + visibles]):
                x = 2
                for t, c, fuerte in linea:
                    x = p.escribir(y + n, x, t, c, fuerte=fuerte)
        x = 2
        for tecla, que in self.c["teclas"]:
            if x + len(tecla) + len(que) + 3 < p.ancho:
                x = p.escribir(p.alto - 1, p.escribir(p.alto - 1, x, f" {tecla} ", FONDO, TINTA, True) + 1, que, GRIS) + 2
        return visibles


def abrir(e: Any) -> int:
    c = Consola(e)
    with Pantalla(FONDO) as p:
        try:
            while True:
                c.avanzar()
                pagina = c.dibujar(p, time.monotonic())
                p.mostrar()
                if c.tocar(p.tecla(0.12), pagina):
                    return 0
        except KeyboardInterrupt:
            return 0
