"""La consola sin terminal: qué dibuja, qué dice y qué manda. En Linux, además, una terminal de verdad para ver que quede como estaba."""
from __future__ import annotations

import contextlib
import os
import random
import re
import string
import sys
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from holdfire import consola, motor, terminal, textos

PAQUETES = [{"nombre": n, "de": "1", "version": "2", "seguridad": n == "linux-generic"} for n in ("linux-generic", "cups")]


def caso(titulo, toca, url="https://bugs.launchpad.net/bugs/1"):
    return {"titulo": titulo, "detalle": "cups", "url": url, "toca": toca, "por": "cups", "grave": False, "nueva": True, "resuelto": False}


class Falso:
    """Un equipo con una respuesta ya puesta. Cuenta cuántas veces se buscó."""

    def __init__(self, idioma="es", casos=(), pendientes=PAQUETES, falla=None, **equipo):
        self.t, self.fase, self.veces, self.falla, self.sigue = textos.TEXTOS[idioma], "leyendo", 0, falla, threading.Event()
        r = motor.linux({"distro": "ubuntu", "sistema": "Ubuntu 26.04", "pendientes": pendientes, **equipo}, None if casos is None else list(casos), time.time())
        self.r = {**r, "sistema": "Ubuntu 26.04", "pagina": {}, "traducidos": {}, "fuentes": [("Launchpad", "https://bugs.launchpad.net/x", casos is not None)]}
        self.sigue.set()

    def leer(self):
        self.veces += 1
        self.sigue.wait(20)
        if self.falla:
            raise self.falla

    def informe(self):
        return textos.informe(self.t, self.r)


def abrir(e, medida, colores=256):
    return consola.Consola(SimpleNamespace(tamano=lambda: medida, colores=colores, ensuciar=lambda: None), e)


def hasta_el_final(c):
    """Adelanta el reloj hasta la respuesta. Devuelve la pantalla y las fases por las que pasó."""
    fases, limite = [c.fase], time.monotonic() + 60
    while time.monotonic() < limite and not (c.fase == "final" and (c.chica or c.lista_escena)):
        c.pintar(0.1)
        c.desde -= 0.3
        if c.fase != fases[-1]:
            fases.append(c.fase)
        time.sleep(0.005)
    c.desde -= 5
    return c.pintar(0.1), fases


def texto(z, cols):
    return "\n".join("".join(q[0] for q in z[i:i + cols]) for i in range(0, len(z), cols))


def informe(c):
    return " ".join(q[1] for linea in c.informe(90) for q in linea if q[3] is not None)


class Pantallas(unittest.TestCase):
    def test_cada_respuesta_en_cada_tamano_y_los_dos_idiomas(self):
        respuestas = {"espera": {"casos": [caso("No sound", "si")]}, "dale": {}, "al_dia": {"pendientes": []}, "no_se": {"casos": None}}
        for medida in ((1, 1), (20, 5), (50, 14), (60, 18), (80, 24), (61, 60)):
            for idioma, t in textos.TEXTOS.items():
                for v, r in respuestas.items():
                    with self.subTest(medida=medida, idioma=idioma, v=v):
                        c = abrir(Falso(idioma, **r), medida, 16 if medida[0] == 60 else 256)
                        z, _ = hasta_el_final(c)
                        self.assertEqual((c.escena["veredicto"], len(z)), (v, medida[0] * medida[1]))
                        dice = texto(z, medida[0])
                        if medida[0] >= 50:
                            self.assertIn(t["ui"]["lema"], dice)
                            self.assertIn(" Q  " + dict(t["consola"]["teclas"])["Q"], dice)
                            self.assertIn(t["palabra"][v] if c.chica else c.i["motivos"][0].split()[0], dice)
                        for k in ("fin", "inicio", "avpag"):
                            c.tocar(k)
                            self.assertEqual(len(c.pintar(0.1)), len(z))

    def test_una_falla_es_un_no_lo_se_con_el_motivo(self):
        c = abrir(Falso(falla=RuntimeError("se rompió")), (80, 24))
        z, _ = hasta_el_final(c)
        self.assertEqual((c.i["palabra"], "se rompió" in texto(z, 80)), ("No lo sé.", True))
        c.tocar("e")
        self.assertIn("It failed: se rompió", texto(c.pintar(0.1), 80))

    def test_la_busqueda_dura_lo_que_tarda_y_los_titulos_son_los_de_verdad(self):
        e = Falso(casos=[caso("Me toca", "si"), *(caso(f"Otro {n}", "quizas") for n in range(6))])
        e.sigue.clear()
        c = abrir(e, (80, 24))
        while not c.m.fijas:
            time.sleep(0.01)
        c.desde -= 30          # mucho más que la entrada
        self.assertIn(textos.TEXTOS["es"]["ui"]["leyendo"], texto(c.pintar(0.1), 80))
        e.fase = "bajando"
        self.assertIn(textos.TEXTOS["es"]["ui"]["bajando"], texto(c.pintar(0.1), 80))
        self.assertEqual((c.fase, c.titulos), ("busca", []))
        e.sigue.set()
        c.tarea.hilo.join()
        self.assertIn("Otro 3", texto(c.pintar(0.1), 80))
        self.assertEqual((c.fase, c.titulos), ("busca", ["Otro 3", "Otro 4", "Otro 5", "Me toca"]))
        self.assertEqual(hasta_el_final(c)[1], ["busca", "apagon", "golpe", "final"])

    def test_aunque_conteste_enseguida_se_ve_la_entrada(self):
        c = abrir(Falso(casos=None), (80, 24))
        c.tarea.hilo.join()
        while len(c.m.fijas) < 2:
            c.pintar(0.1)
            time.sleep(0.01)
        c.desde = time.monotonic() - consola.BUSCA + 0.5
        c.pintar(0.1)
        self.assertEqual(c.fase, "busca")
        c.desde -= 0.6
        c.pintar(0.1)
        self.assertEqual(c.fase, "apagon")

    def test_cambia_de_idioma_sin_buscar_de_nuevo(self):
        e = Falso(casos=[caso("No sound", "si")])
        c = abrir(e, (80, 24))
        z, _ = hasta_el_final(c)
        self.assertIn(" E  English", texto(z, 80))
        desde = c.desde
        c.tocar("e")
        dice = texto(c.pintar(0.1), 80)
        self.assertIn(" E  Español", dice)
        self.assertIn("Should I update today?", dice)
        self.assertEqual((e.veces, c.fase, c.desde, c.i["palabra"]), (1, "final", desde, "Hold."))
        c.tocar("enter")
        self.assertEqual((c.fase, c.i), ("busca", None))
        c.tarea.hilo.join()
        self.assertEqual((e.veces, c.tocar("q")), (2, True))

    def test_lo_que_no_entra_al_lado_del_furgon_abre_el_informe(self):
        largo = "NetworkManager drops the wired connection after every suspend and resume cycle on machines with more than one interface and cannot bring it back"
        e = Falso(casos=[caso(largo, "si"), caso("Printer is broken", "si"), caso("Not safe", "quizas", "javascript:alert(1)")], pendientes=[{"nombre": f"paquete-{n}", "de": "", "version": "1", "seguridad": False} for n in range(300)], listas=1.0)
        for medida in ((80, 24), (120, 36), (60, 18), (61, 60)):
            c = abrir(e, medida)
            hasta_el_final(c)
            m, i = c.m, c.i
            lineas, sobran = consola.motivo(m, i)
            self.assertEqual(sobran, i["motivos"][len(i["motivos"]) - len(sobran):])
            self.assertTrue(all(q in informe(c) for q in sobran if len(q) < 80))
            self.assertLess((m.palabra(i)[4] + len(lineas)) * 2, m.pivote[1] + 1)          # arriba de la barrera
            if not m.alta:
                self.assertLess(m.margen + max(map(len, lineas)), m.pos(m.lado(m.lejos(i)) - 1.5, 0, m.lejos(i))[0])          # y a la izquierda del furgón
        dice = informe(c)
        self.assertEqual((dice.count("paquete-"), "Otros 288" in dice, "javascript" in dice, "https://bugs.launchpad.net/bugs/1" in dice), (12, True, False, True))

    def test_una_lista_que_no_se_bajo_se_dice(self):
        c = abrir(Falso("en", casos=None), (80, 24))
        hasta_el_final(c)
        self.assertIn("could not be downloaded", informe(c))

    def test_el_cartel_del_furgon_pierde_primero_la_cuenta(self):
        m = consola.Medidas(80, 24, puntos=False)

        def lleva(que, z):
            return (consola.furgon(consola.Lienzo(160, m.alto), m, m.z * z, 0.0, que) or (0, 0, ""))[2]
        self.assertEqual([lleva("NETWORK-MANA +3", z) for z in (0.7, 1.0, 1.5, 6)], ["NETWORK-MANA +3", "NETWORK-MANA", "NETWORK-", ""])

    def test_el_cartel_del_furgon_no_queda_de_la_vez_anterior(self):
        def cartel(c, t):
            c.desde = time.monotonic() - t
            return "".join(q[0] for q in c.pintar(0.1) if q[1] == (214, 252, 255))
        c = abrir(Falso(), (80, 24))
        hasta_el_final(c)
        quieto = cartel(c, 5)
        cartel(c, 1.7)          # se saltean los últimos cuadros del furgón andando
        self.assertEqual(cartel(c, 5), quieto)
        c.tocar("enter")
        c.tarea.hilo.join()
        self.assertEqual((cartel(c, 1), "LINUX" in cartel(c, 3.9)), ("", True))          # antes de que venga el furgón, nada

    def test_la_palabra_no_tapa_el_furgon_ni_toca_la_barrera(self):
        for cols in range(60, 240, 9):
            for filas in range(18, 80, 5):
                for t in textos.TEXTOS.values():
                    with self.subTest(cols=cols, filas=filas, t=t["palabra"]["dale"]):
                        m = consola.Medidas(cols, filas)
                        self.assertLessEqual(m.margen + 3 + max(len(t["ui"][k]) for k in ("leyendo", "bajando")) + 3, m.cartel[2] - 1)          # la fase, con sus puntos, adentro del recuadro
                        i = {"veredicto": "dale", "palabra": t["palabra"]["dale"], "letrero": "LINUX +11", "motivos": [t["motivos"]["nada_te_toca_linux"].format(12)]}
                        _, ancho, alto, base, _ = m.palabra(i)
                        z = m.lejos(i)
                        x, techo = m.pos(m.lado(z) - 1.35, 3.2, z)
                        self.assertTrue(m.margen + ancho < x + 0.1 or base + alto * 0.12 < techo + 0.1)
                        self.assertLess(m.margen + ancho, m.pivote[0] - (m.pivote[1] - base) / 8.1 - m.brazo / 2 if base > m.pivote[1] - m.pivote[0] + m.punta else cols)

    def test_hay_letras_para_todo(self):
        for t in textos.TEXTOS.values():
            for palabra in t["palabra"].values():
                self.assertGreater(consola.ancho_palabra(palabra), 1)
        for c in string.ascii_uppercase + string.digits + "+-. ":
            grande, chica = consola.PUNTOS[c]
            self.assertEqual((len(grande), len(chica), max(grande) < 32, max(chica) < 8), (7, 5, True, True), c)
        self.assertEqual(len({q[0] for q in consola.PUNTOS.values()}), len(consola.PUNTOS) - 1)          # solo la O y el cero son iguales


class Terminal(unittest.TestCase):
    def test_teclas_y_respuestas(self):
        self.assertEqual(terminal.leer("\x1b[A\x1b[6~qE\r\x0c"), (["arriba", "avpag", "q", "e", "enter", "repintar"], ""))
        self.assertEqual(terminal.leer("\x1bP1$r48;2;1;2;3m\x1b\\\x1b[?62;22c"), (["=color", "=da"], ""))
        self.assertEqual(terminal.leer("\x1bP1$r0;48:2:1:1:2:3m\x1b\\")[0] + terminal.leer("\x1bP0$r\x1b\\")[0], ["=color"])
        self.assertEqual((terminal.leer("\x1b\x1b[0n"), terminal.leer("\x1b\x1b[B")), ((["=listo"], ""), (["abajo"], "")))          # Esc suelta no se come lo que viene detrás
        self.assertEqual((terminal.leer("x\x1b["), terminal.leer("\x1bP1$r48;2")), ((["x"], "\x1b["), ([], "\x1bP1$r48;2")))

    def test_los_nombres_ocupan_lo_que_se_ve(self):
        self.assertEqual(terminal.limpiar("Camio\u0301n \u2764\ufe0f \u0915\u0941\u20dd\udcff\u200b"), "Camión \u2764 \u0915")

    def test_los_colores_existen(self):
        for color in ((0, 0, 0), (12, 8, 40), (255, 80, 100), (255, 255, 255)):
            a, b, t = terminal.pareja(color, 256)
            self.assertTrue(16 <= a <= 255 and 16 <= b <= 255 and 0 <= t <= 1)

    def test_limpia_lo_que_la_terminal_ensucia_al_cambiar_de_medida(self):
        """La terminal reacomoda lo que muestra después de que ya se redibujó: tiene que quedar como si nada."""
        reloj, muestra = [100.0], {}

        def llega(datos):
            y = x = 0
            for fila, col, corre, letra in re.findall(r"\x1b\[(\d+)(?:;(\d+))?H|\x1b\[(\d+)C|\x1b\[[?\d;]*[a-zA-Z]|(.)", datos):
                if fila:
                    y, x = int(fila) - 1, int(col or 1) - 1
                elif corre:
                    x += int(corre)
                elif letra:
                    muestra[y, x], x = letra, x + 1
        r = random.Random(1)
        with mock.patch.object(terminal, "time", SimpleNamespace(monotonic=lambda: reloj[0])):
            p = terminal.Pantalla()
            p.crudo = llega

            def mostrar(cols, filas, segundos):
                z = [(r.choice("abc"), (9, 9, 9), (4, 4, 12), 0) for _ in range(cols * filas - cols)] + [terminal.VACIA] * cols
                for _ in range(int(segundos * 10)):
                    p.mostrar(z, [0.0] * len(z), cols, filas)
                    reloj[0] += 0.1
                return {divmod(i, cols): q[0] for i, q in enumerate(z)}

            def distintas(z):
                return [k for k in z if z[k] != muestra.get(k)][:9]

            def ensuciar():
                for k in r.sample(sorted(muestra), 500):
                    muestra[k] = "#"
            self.assertEqual(distintas(mostrar(100, 30, 1)), [])
            for tarde in (0.2, 1.0):          # antes del primer repaso, y entre los dos
                for medida in ((50, 30), (100, 30)):
                    muestra.clear()
                    z = mostrar(*medida, tarde)
                    ensuciar()
                    self.assertTrue(distintas(z))
                    r.seed(2)
                    self.assertEqual(distintas(mostrar(*medida, 3)), [])
            ensuciar()          # y a mano, con Ctrl+L
            p.ensuciar()
            self.assertEqual(distintas(mostrar(100, 30, 2)), [])

    @unittest.skipIf(os.name == "nt", "en Windows no hay consola")
    def test_al_salir_la_terminal_queda_como_estaba(self):
        import fcntl
        import pty
        import select
        import signal
        import struct
        import termios
        codigo = "import time; from holdfire import consola, textos, red; red.bajar = lambda _: time.sleep(30)\nclass E: t, fase, leer = textos.TEXTOS['es'], 'bajando', lambda _: red.varias(['a'] * 3)\nconsola.abrir(E())"
        for salir in (b"q", b"\x03", signal.SIGHUP):          # mientras todavía está bajando
            with self.subTest(salir=salir):
                pid, fd = pty.fork()
                if not pid:
                    os.chdir(Path(__file__).parents[1])
                    os.execve(sys.executable, [sys.executable, "-c", codigo], {**os.environ, "TERM": "xterm-256color"})
                otra = os.open(f"/dev/pts/{struct.unpack('I', fcntl.ioctl(fd, 0x80045430, bytes(4)))[0]}", os.O_RDWR | os.O_NOCTTY)          # TIOCGPTN: os.ptsname recién está en Python 3.13
                fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
                antes, salida, limite, tocado, estado = termios.tcgetattr(otra), b"", time.monotonic() + 15, False, 0
                while time.monotonic() < limite:
                    if select.select([fd], [], [], 0.05)[0]:
                        with contextlib.suppress(OSError):
                            salida += os.read(fd, 65536)
                    if not tocado and textos.TEXTOS["es"]["ui"]["bajando"].encode() in salida:
                        os.write(fd, salir) if isinstance(salir, bytes) else os.kill(pid, salir)
                        tocado = True
                    listo, estado = os.waitpid(pid, os.WNOHANG)
                    if listo:
                        break
                else:
                    os.kill(pid, signal.SIGKILL)
                    self.fail("no salió")
                while select.select([fd], [], [], 0.1)[0] and (resto := os.read(fd, 65536)):
                    salida += resto
                self.assertEqual((estado, termios.tcgetattr(otra) == antes, salida.endswith(b"\x1b[?7h\x1b[?25h\x1b[?1049l")), (0, True, True))
                os.close(otra)
                os.close(fd)


if __name__ == "__main__":
    unittest.main()
