"""Las reglas con páginas y registros inventados que tienen la misma forma que los de verdad, y las dos pantallas."""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from holdfire import __main__ as programa
from holdfire import consola, motor, red, terminal, textos
from holdfire.ventana import Ventana
from tests.test_consola import abrir, hasta_el_final

AHORA = time.mktime((2026, 12, 30, 12, 0, 0, 0, 0, -1))


def fila(n, titulo, resumen, build, estado="Confirmed", arreglo=""):
    return f'<tr><td><div id="{n}msg"></div><a href="#{n}msgdesc"><b>{titulo}</b></a><br>{resumen}<br></td><td>OS Build {build}<br><a href="x">KB5000001</a><br>2026-12-08</td><td>{estado}<br>{arreglo}</td><td>2026-12-18 <br>15:24 PT</td></tr>'


def pagina(*filas, cliente="Windows 11, version 26H2"):
    detalles = "".join(f'<div id="{i}msgdesc"></div><p>Detalle {i}</p>Client: {cliente} Server: None' for i in range(1, len(filas) + 1))
    return f'<table><tr><th>Summary</th></tr>{"".join(filas)}</table><h2 id="issue-details">Issue details</h2>{detalles}'


def version(build, dia, clase="B", kb="KB5000009"):
    return f'<tr><td>General Availability Channel</td><td>2026-12 {clase}</td><td>{dia}</td><td>{build}</td><td><a>{kb}</a></td></tr>'


VERSIONES = "<table>" + version("26300.300", "2026-12-08") + version("26300.200", "2026-11-10") + version("26300.100", "2026-10-13") + version("26200.300", "2026-12-08") + "</table>"


def equipo(build="26300.200", tiene=(), programas=(), archivos=(), **mas):
    return {"windows": True, "sistema": "Windows 11 26H2", "version": "26H2", "build": build, "servidor": False, "programas": list(programas), "tiene": {**dict.fromkeys(motor.PIEZAS, False), **dict.fromkeys(tiene, True)}, "existe": lambda a: a.lower() in archivos, **mas}


def windows(e, *filas, versiones=VERSIONES, atacadas=(), **mas):
    return motor.windows(e, motor.leer_versiones(versiones, 26300), motor.leer_problemas(pagina(*filas, **mas)), list(atacadas), AHORA)


class EnWindows(unittest.TestCase):
    def test_lee_la_tabla_y_el_detalle(self):
        p = motor.leer_problemas(pagina(fila(1, "Uno &amp; dos", "Pasa algo.", "26300.300", "Resolved", '<a href="x">KB5000010</a>')))[0]
        self.assertEqual((p["titulo"], p["resumen"], p["build"], p["kb"], p["estado"], p["arreglo"], p["solo_servidor"]), ("Uno & dos", "Pasa algo.", "26300.300", "KB5000001", "resolved", "KB5000010", False))
        self.assertIn("Detalle 1", p["detalle"])

    def test_las_versiones_van_de_la_mas_nueva_a_la_mas_vieja_y_solo_las_mias(self):
        self.assertEqual([v["build"] for v in motor.leer_versiones(VERSIONES, 26300)], ["26300.300", "26300.200", "26300.100"])

    def test_espera_si_nombra_algo_que_tenes(self):
        r = windows(equipo(tiene=["bluetooth"]), fila(1, "Bluetooth might fail", "No sound", "26300.300"))
        self.assertEqual((r["veredicto"], r["motivos"]), ("espera", [("te_toca", "Bluetooth might fail", "bluetooth")]))

    def test_dale_si_nombra_algo_que_no_tenes(self):
        r = windows(equipo(), fila(1, "Bluetooth might fail", "No sound", "26300.300"))
        self.assertEqual((r["veredicto"], r["casos"][0]["toca"]), ("dale", "no"))

    def test_un_archivo_decide(self):
        f = fila(1, "Windows might not start with Viejo64.sys", "Restarts", "26300.300")
        self.assertEqual(windows(equipo(archivos=["viejo64.sys"]), f)["veredicto"], "espera")
        self.assertEqual(windows(equipo(), f)["veredicto"], "dale")

    def test_un_programa_instalado_tambien(self):
        f = fila(1, "Vortexaudio might stop working", "No sound", "26300.300")
        self.assertEqual(windows(equipo(programas=["Vortexaudio Pro 6"]), f)["motivos"], [("te_toca", "Vortexaudio might stop working", "Vortexaudio Pro 6")])
        self.assertEqual(windows(equipo(programas=["Windows Update Assistant"]), fila(1, "Windows update might fail", "x", "26300.300"))["veredicto"], "dale")          # palabras comunes no cuentan

    def test_espera_si_es_grave_y_no_dice_a_quien(self):
        self.assertEqual(windows(equipo(), fila(1, "Some devices might not start", "Black screen", "26300.300"))["motivos"][0][0], "grave")
        self.assertEqual(windows(equipo(), fila(1, "Clock shows wrong color", "x", "26300.300"))["veredicto"], "dale")

    def test_lo_que_ya_tenes_no_es_motivo_para_esperar(self):
        r = windows(equipo(), fila(1, "Some devices might not start", "x", "26300.200"))
        self.assertEqual((r["veredicto"], r["casos"][0]["nueva"]), ("dale", False))

    def test_lo_resuelto_no_frena_y_si_ya_lo_tenias_se_muestra_como_arreglo(self):
        r = windows(equipo(), fila(1, "Some devices might not start", "x", "26300.300", "Resolved", "KB5000011"), fila(2, "Black screen", "x", "26300.100", "Resolved", "KB5000001"))
        self.assertEqual((r["veredicto"], [(c["titulo"], c["resuelto"]) for c in r["casos"]]), ("dale", [("Black screen", True)]))

    def test_al_dia_de_prueba_y_sin_datos(self):
        self.assertEqual(windows(equipo("26300.300"))["veredicto"], "al_dia")
        self.assertEqual(windows(equipo("26300.999"))["motivos"], [("de_prueba", "26300.999")])
        self.assertEqual(motor.windows(equipo(), None, [], [], AHORA)["motivos"], [("sin_datos",)])
        self.assertEqual(motor.windows(equipo(), motor.leer_versiones(VERSIONES, 26300), None, [], AHORA)["veredicto"], "no_se")
        self.assertEqual(motor.windows(equipo("22000.1"), [], [], [], AHORA)["motivos"], [("sin_version",)])

    def test_una_version_previa_opcional_puede_esperar(self):
        r = windows(equipo(), versiones=version("26300.300", "2026-12-20", "D") + version("26300.200", "2026-11-10"))
        self.assertEqual((r["veredicto"], r["motivos"][0][0], r["seguridad"]), ("espera", "opcional", 0))

    def test_avisa_que_esperar_tiene_un_costo_y_si_es_muy_nueva(self):
        r = windows(equipo(), versiones=version("26300.300", "2026-12-29") + version("26300.200", "2026-11-10"), atacadas=[{"dia": "2026-11-01"}, {"dia": "2026-12-16"}])
        self.assertEqual((r["seguridad"], r["atacadas"], r["motivos"][-1]), (1, 1, ("muy_nueva", "2026-12-29")))

    def test_lo_que_es_solo_de_servidores_no_te_toca(self):
        r = windows(equipo(), fila(1, "Some devices might not start", "x", "26300.300"), cliente="None")
        self.assertEqual((r["veredicto"], r["casos"][0]["por"]), ("dale", "servidor"))


APT = "NOTE: x\nInst base-files [14ubuntu6] (14ubuntu6.3 Ubuntu:26.04/resolute-updates [amd64])\nInst libssl3t64 [3.5.5-1ubuntu3] (3.5.5-1ubuntu3.1 Ubuntu:26.04/resolute-updates, Ubuntu:26.04/resolute-security [amd64]) []\nInst linux-image-7.0.0-57-generic (7.0.0-57.57 Ubuntu:26.04/resolute-updates [amd64])\nConf base-files (14ubuntu6.3 x)\n"


def tarea(paquete, titulo, estado="New", importancia="Undecided", dia="2026-12-23", n=1):
    return {"bug_target_name": paquete, "title": f'Bug #{n} in {paquete}: "{titulo}"', "status": estado, "importance": importancia, "date_created": dia + "T10:00:00+00:00", "web_link": f"https://bugs.launchpad.net/bugs/{n}"}


class EnLinux(unittest.TestCase):
    def equipo(self, distro="ubuntu", pendientes=None, **mas):
        return {"windows": False, "sistema": "Ubuntu 26.04", "distro": distro, "version": "26.04", "codigo": "resolute", "pendientes": motor.leer_apt(APT) if pendientes is None else pendientes, "fuentes": {"libssl3t64": "openssl", "base-files": "base-files"}, "listas": AHORA - 3600, **mas}

    def test_lee_lo_pendiente(self):
        self.assertEqual([(p["nombre"], p["de"], p["version"], p["seguridad"]) for p in motor.leer_apt(APT)], [("base-files", "14ubuntu6", "14ubuntu6.3", False), ("libssl3t64", "3.5.5-1ubuntu3", "3.5.5-1ubuntu3.1", True), ("linux-image-7.0.0-57-generic", "", "7.0.0-57.57", False)])
        self.assertEqual([(p["nombre"], p["version"]) for p in motor.leer_dnf("\nkernel-core.x86_64   6.17-1.fc42  updates\nvim.x86_64  2:9.1-3.fc42 updates\nObsoleting Packages\nx.noarch 1-1 y\n")], [("kernel-core", "6.17-1.fc42"), ("vim", "9.1-3.fc42")])
        self.assertEqual([(p["nombre"], p["de"], p["version"]) for p in motor.leer_pacman("glib2 2.90.2-1 -> 2.90.3-1\nbasura\n")], [("glib2", "2.90.2-1", "2.90.3-1")])

    def test_el_nucleo_viene_en_muchos_paquetes(self):
        f = {"linux-image-generic-hwe-24.04": "linux-meta-hwe-7.0", "linux-firmware": "linux-firmware"}
        self.assertEqual([motor.fuente_de(n, f) for n in ("linux-image-7.0.0-57-generic", "linux-image-generic-hwe-24.04", "linux-firmware", "vim")], ["linux", "linux-hwe-7.0", "linux-firmware", "vim"])

    def test_ubuntu_solo_cuenta_lo_que_habla_de_lo_pendiente(self):
        e = self.equipo()
        casos = motor.ubuntu(e, [tarea("linux (Ubuntu)", "Kernels 7.0.0-57 cause boot hangs", n=1), tarea("linux (Ubuntu)", "6.8.0-163 regression", "Confirmed", n=2), tarea("openssl (Ubuntu)", "handshake is slow", n=3), tarea("openssl (Ubuntu Noble)", "broken", "Confirmed", n=4),
                                 tarea("openssl (Ubuntu)", "not installable on Bionic", "Confirmed", n=5), tarea("openssl (Ubuntu)", "old", "Confirmed", dia="2025-01-01", n=6), tarea("vim (Ubuntu)", "broken", "Confirmed", n=7), tarea("base-files (Ubuntu Resolute)", "broken", "Invalid", n=8)], AHORA)
        self.assertEqual([(c["url"][-1], c["toca"], c["grave"]) for c in casos], [("1", "si", True), ("3", "quizas", False)])
        self.assertEqual(motor.linux(e, casos, AHORA)["veredicto"], "espera")
        self.assertEqual(motor.linux(e, casos[1:], AHORA)["motivos"], [("nada_te_toca_linux", 3)])

    def test_fedora_mira_los_votos_en_contra(self):
        e = self.equipo("fedora", [{"nombre": "kernel-core", "de": "", "version": "6.17-1.fc42", "seguridad": False}], fuentes={"kernel-core": "kernel"})
        def cambio(nvr, karma, *votos):
            return {"builds": [{"nvr": nvr}], "karma": karma, "type": "security", "url": "https://x", "comments": [{"karma": v, "text": "It does not boot"} for v in votos]}
        self.assertEqual([(c["toca"], c["grave"]) for c in motor.fedora(e, [cambio("kernel-6.17-1.fc42", -1, -1, 0), cambio("vim-9-1.fc42", -3, -1)])], [("si", True)])
        self.assertEqual(motor.fedora(e, [cambio("kernel-6.17-1.fc42", 3, 1)]), [])
        self.assertTrue(e["pendientes"][0]["seguridad"])
        self.assertEqual(e["sin_ficha"], 0)
        casos = motor.fedora(e, [cambio("vim-9-1.fc42", 3, 1)])
        self.assertEqual(motor.linux({**e, "soporte": "2026-05-13"}, casos, AHORA), {**motor.linux(e, casos, AHORA), "veredicto": "no_se", "motivos": [("sin_ficha", 1), ("sin_soporte", "2026-05-13")]})

    def test_primero_se_arregla_lo_que_quedo_a_medias(self):
        p = motor.leer_apt_lista("Listing...\nperl-modules-5.40/resolute-updates,resolute-security 5.40.1-7ubuntu0.7 all [upgradable from: 5.40.1-7ubuntu0.6]\n")
        self.assertEqual([(x["nombre"], x["de"], x["version"], x["seguridad"]) for x in p], [("perl-modules-5.40", "5.40.1-7ubuntu0.6", "5.40.1-7ubuntu0.7", True)])
        self.assertEqual(motor.linux(self.equipo(pendientes=p, rota=True), [], AHORA)["motivos"], [("rota",)])

    def test_arch_lee_los_avisos(self):
        xml = "<rss><item><title>glib2 &gt;= 2.90 requires manual intervention</title><link>https://archlinux.org/news/x/</link><description>&lt;p&gt;Run this&lt;/p&gt;</description><pubDate>Sat, 20 Dec 2026 10:00:00 +0000</pubDate></item><item><title>glib2 old</title><link>y</link><description>z</description><pubDate>Mon, 01 Jan 2024 10:00:00 +0000</pubDate></item></rss>"
        e = self.equipo("arch", motor.leer_pacman("glib2 2.90.2-1 -> 2.90.3-1\n"))
        c = motor.arch(e, motor.leer_noticias(xml), AHORA)
        self.assertEqual([(x["por"], x["detalle"], x["grave"]) for x in c], [("glib2", "Run this", True)])

    def test_lo_que_no_sabe_lo_dice(self):
        self.assertEqual(motor.linux(self.equipo("debian"), None, AHORA)["motivos"], [("sin_lista", "Ubuntu 26.04")])
        self.assertEqual(motor.linux(self.equipo(), None, AHORA)["motivos"], [("sin_datos", "Ubuntu 26.04")])
        self.assertEqual(motor.linux({**self.equipo(), "pendientes": None}, None, AHORA)["veredicto"], "no_se")
        self.assertEqual(motor.linux(self.equipo(pendientes=[]), None, AHORA)["veredicto"], "al_dia")
        self.assertEqual(motor.linux(self.equipo(pendientes=[], listas=AHORA - 20 * 86400), None, AHORA), {"pendientes": [], "casos": [], "seguridad": 0, "atacadas": 0, "motivos": [("listas_viejas", 20)], "veredicto": "no_se"})


E_WIN = equipo(tiene=["bluetooth"])
PAGINA = pagina(fila(1, "Bluetooth might fail", "No sound", "26300.300"), fila(2, "Clock is wrong", "x", "26300.300"), fila(3, "SQL Server is slow", "x", "26300.100", "Resolved", "KB5000001"))


def internet(urls):
    return [PAGINA.replace("Bluetooth might fail", "Bluetooth podría fallar") if "es-es" in u else VERSIONES if "release-information" in u else json.dumps({"vulnerabilities": [{"vendorProject": "Microsoft", "product": "Windows", "dateAdded": "2026-12-16"}]}) if "cisa" in u else PAGINA for u in urls]


class Completo(unittest.TestCase):
    """El programa entero, sin tocar internet ni el equipo."""

    def setUp(self):
        for que, por in (("sistema.leer", lambda: E_WIN), ("red.varias", internet)):
            objeto, nombre = que.split(".")
            m = mock.patch.object(getattr(programa, objeto), nombre, por)
            m.start()
            self.addCleanup(m.stop)

    def test_no_se_le_cuenta_a_nadie_que_hay_instalado(self):
        pedidas = []
        with mock.patch.object(red, "varias", lambda u: pedidas.extend(u) or internet(u)), mock.patch.object(programa.sistema, "leer", lambda: equipo(programas=["Secreto Pro"], tiene=["bluetooth"])):
            programa.Equipo(textos.TEXTOS["es"]).leer()
        self.assertEqual([u.split("/")[2] for u in pedidas], ["learn.microsoft.com"] * 3 + ["www.cisa.gov"])
        self.assertNotRegex(" ".join(pedidas).lower(), "secreto|bluetooth|26300")

    def test_contesta_en_los_dos_idiomas(self):
        for idioma, parte in (("es", "Bluetooth podría fallar"), ("en", "Bluetooth might fail")):
            e, salida = programa.Equipo(textos.TEXTOS[idioma]), io.StringIO()
            e.leer()
            i = e.informe()
            self.assertIn(parte, i["motivos"][0])
            self.assertEqual({k: len(v) for k, v in i["casos"].items()}, {"si": 1, "quizas": 1, "no": 1})
            self.assertEqual(len(i["riesgo"]), 2)
            self.assertTrue(i["casos"]["si"][0]["url"].endswith("status-windows-11-26h2#1msg"))
            with contextlib.redirect_stdout(salida):
                self.assertEqual(programa.mostrar(e), 1)
            self.assertIn(textos.TEXTOS[idioma]["palabra"]["espera"].upper(), salida.getvalue())

    def test_sin_internet_no_adivina(self):
        with mock.patch.object(red, "varias", lambda u: [None] * len(u)):
            e = programa.Equipo(textos.TEXTOS["es"])
            e.leer()
        self.assertEqual((e.informe()["veredicto"], [f["bien"] for f in e.informe()["fuentes"]]), ("no_se", [False] * 3))

    def test_una_pagina_que_cambio_no_se_toma_por_una_sin_problemas(self):
        with mock.patch.object(red, "varias", lambda u: ["<html>otra cosa</html>", None, VERSIONES, None]):
            e = programa.Equipo(textos.TEXTOS["es"])
            e.leer()
        self.assertEqual(e.r["veredicto"], "no_se")

    def test_se_dibuja_en_cualquier_tamano(self):
        for t in textos.TEXTOS.values():
            for medida in ((1, 1), (40, 18), (80, 24)):
                c = abrir(programa.Equipo(t), medida)
                self.assertEqual((len(hasta_el_final(c)[0]), c.i["palabra"]), (medida[0] * medida[1], t["palabra"]["espera"]))

    def test_la_ventana_solo_contesta_con_la_clave_y_por_la_direccion_local(self):
        v = Ventana(programa.Equipo(textos.TEXTOS["es"]), "es", None)
        s = ThreadingHTTPServer(("127.0.0.1", 0), v._pedidos())
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        base = f"http://127.0.0.1:{s.server_address[1]}/"

        def pedir(ruta, datos=None):
            with urllib.request.urlopen(base + v.clave + "/" + ruta, datos) as r:
                return r.read()
        self.assertIn(b"Holdfire", pedir(""))
        self.assertEqual(json.loads(pedir("inicio")), {"listo": False, "fase": "Mirando tu equipo"})
        v.leer()
        self.assertEqual(json.loads(pedir("inicio"))["veredicto"], "espera")
        self.assertEqual(json.loads(pedir("idioma", b'{"a": "en"}'))["otra"], "Check again")
        self.assertEqual(json.loads(pedir("inicio"))["palabra"], "Hold.")
        v.error = OSError("disk")          # una falla también es una respuesta, en el idioma de ahora
        r = json.loads(pedir("inicio"))
        self.assertEqual((r["listo"], r["palabra"], r["motivos"]), (True, "I don't know.", ["It failed: disk"]))
        with mock.patch.object(v.equipo, "informe", side_effect=KeyError("kb")):          # datos que no se pueden contar: lo dice, no parece cerrado
            v.leer()
            self.assertEqual(json.loads(pedir("inicio"))["veredicto"], "no_se")
        for url, cabecera in ((base + "otra/", {}), (base + v.clave + "/", {"Host": "malo.example"})):
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(urllib.request.Request(url, headers=cabecera))
            e.exception.close()


class EnWindowsNoHayConsola(unittest.TestCase):
    def test_siempre_abre_la_ventana(self):
        for orden in ([], ["--consola"]):
            with mock.patch.object(programa, "WINDOWS", True), mock.patch.object(programa.os, "system"), mock.patch("holdfire.ventana.Ventana.abrir", return_value=2) as ventana, mock.patch.object(consola, "abrir") as terminal_, mock.patch.object(terminal, "sirve", return_value=True), mock.patch.object(sys, "argv", ["holdfire", *orden]):
                self.assertEqual(programa.main(), 2)
            ventana.assert_called_once()
            terminal_.assert_not_called()


class Textos(unittest.TestCase):
    def test_los_dos_idiomas_dicen_lo_mismo(self):
        def claves(d, antes=""):
            return {k2 for k, v in d.items() for k2 in (claves(v, f"{antes}{k}.") if isinstance(v, dict) else {(antes + k, str(v).count("{}"), len(v) if isinstance(v, list) else 0)})}
        self.assertEqual(claves(textos.TEXTOS["es"]), claves(textos.TEXTOS["en"]))

    def test_el_furgon_lleva_el_nombre_de_lo_pendiente(self):
        def dice(motivos, *pendientes):
            return textos.letrero({"motivos": motivos, "pendientes": pendientes})
        nucleo, otro = {"nombre": "linux-image-7.0.0-30-generic"}, {"nombre": "cups"}
        self.assertEqual(dice([("nada_te_toca", "KB5000009")], {"kb": "KB5000009"}), "KB5000009")
        self.assertEqual(dice([("nada_te_toca_linux", 2)], nucleo, otro), "LINUX +1")
        self.assertEqual(dice([("te_toca", "Printer is broken", "cups")], nucleo, otro), "CUPS +1")
        self.assertEqual(dice([("te_toca", "mesa-26.1.2-3.fc44", "mesa-26.1.2-3.fc44")], otro), "MESA")
        self.assertEqual(dice([("al_dia_linux",)]), "")

    def test_cada_respuesta_se_puede_escribir_en_grande(self):
        for t in textos.TEXTOS.values():
            for palabra in t["palabra"].values():
                self.assertTrue(consola.letras(palabra, 0, 10, 10))

    def test_cada_pieza_tiene_nombre(self):
        self.assertEqual({*motor.PIEZAS, "servidor"}, set(textos.TEXTOS["es"]["piezas"]))

    def test_este_equipo_se_puede_leer(self):
        e = programa.sistema.leer()
        self.assertTrue(e["sistema"])
        if e["windows"]:
            self.assertLessEqual(set(e["tiene"]), set(motor.PIEZAS))
            self.assertFalse(e["existe"]("no-existe-esto.sys"))

    def test_un_texto_de_internet_no_le_puede_dar_ordenes_a_la_terminal(self):
        self.assertEqual((terminal.limpiar("a\x1b[2Jb\n名"), programa.limpio("a\x1b[2Jb")), ("a[2Jb?", "a[2Jb"))

    @unittest.skipIf(os.name == "nt", "en Windows no hay head")
    def test_si_head_corta_la_salida_no_es_un_error(self):
        codigo = "import sys; from holdfire import __main__ as p; p.main = lambda: print('x\\n' * 100000) or 0; sys.exit(p.correr())"
        r = subprocess.run(["bash", "-o", "pipefail", "-c", '"$0" -c "$1" | head -1', sys.executable, codigo], capture_output=True, text=True, check=False, cwd=Path(__file__).parents[1])
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "x\n", ""))


if __name__ == "__main__":
    unittest.main()
