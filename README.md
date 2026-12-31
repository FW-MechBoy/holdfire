<p align="center"><a href="README.md"><img alt="Español" src="https://img.shields.io/badge/Espa%C3%B1ol-FF2E4D?style=for-the-badge"></a> <a href="README.en.md"><img alt="English" src="https://img.shields.io/badge/English-1B2233?style=for-the-badge"></a></p>

<p align="center"><img src="docs/capturas/espera.es.webp" alt="La ventana de Holdfire dice Esperá: un furgón frenado por una barrera, en una avenida de noche, y el motivo al lado"></p>

<h1 align="center">Holdfire</h1>

<p align="center">
  <a href="https://github.com/FW-MechBoy/holdfire/actions/workflows/pruebas.yml"><img alt="Pruebas" src="https://github.com/FW-MechBoy/holdfire/actions/workflows/pruebas.yml/badge.svg"></a>
  <a href="https://www.python.org/downloads/"><img alt="Python 3.9+" src="https://img.shields.io/badge/Python-3.9%2B-0B7A55"></a>
  <a href="#instalarlo-en-windows"><img alt="Windows y Linux" src="https://img.shields.io/badge/Windows%20y%20Linux-0B7A55"></a>
  <a href="LICENSE"><img alt="Licencia MIT" src="https://img.shields.io/badge/Licencia-MIT-0B7A55"></a>
</p>

Sale una actualización y nunca sabés si instalarla ya o esperar unos días. Los fabricantes publican qué se rompió, pero nadie va a leer esas listas. Holdfire las baja, las compara con lo que tiene tu equipo y te contesta: **«Esperá.»**, **«Dale.»** o **«No lo sé.»**, siempre con el motivo y el enlace a la página oficial.

*Hold fire* es la orden de no disparar todavía.

Es gratis, de código abierto y no pide cuentas ni claves. No instala ni bloquea nada. Necesita internet para bajar las listas, pero las baja enteras y compara en tu máquina: lo que tenés instalado no sale de ahí.

## Cómo se usa

Abrilo antes de actualizar. No hay nada que elegir:

- **Esperá.** Hay un problema sin resolver que nombra algo que tenés, o uno serio que no aclara a quién le pasa.
- **Dale.** Nada de lo publicado te toca.
- **Al día.** No tenés nada pendiente.
- **No lo sé.** No pude bajar la lista, o tu sistema no publica una que se pueda leer sola. No adivina.

Si lo pendiente arregla fallas de seguridad, también te avisa que esperar tiene un costo.

<img src="docs/capturas/dale.es.webp" alt="La ventana de Holdfire dice Dale: los problemas publicados son de cosas que este equipo no tiene">

## Instalarlo en Windows

1. Bajá el [ZIP](https://github.com/FW-MechBoy/holdfire/archive/refs/heads/main.zip) y extraelo completo.
2. Doble clic en `instalar.cmd`. No pide permiso de administrador: queda solo para tu usuario. Como lo bajaste de internet, Windows puede pedirte que confirmes.

No hace falta tener Python: el instalador baja el oficial de python.org (11 MB), comprueba que sea el correcto y lo usa solo para esto. Después, buscá **Holdfire** en el menú Inicio. Para sacarlo: Aplicaciones instaladas, o `instalar.cmd -Quitar`.

También queda el comando `holdfire`, que abre la misma ventana.

## Instalarlo en Linux

```
git clone https://github.com/FW-MechBoy/holdfire.git
sudo sh holdfire/instalar.sh
```

Después escribí `holdfire`. Con escritorio se abre en tu navegador; en un servidor, en la terminal. Usa el Python del sistema, 3.9 o más nuevo. Para sacarlo: `sudo sh /opt/holdfire/instalar.sh --quitar`.

## Probalo sin instalar

Con [Python 3.9](https://www.python.org/downloads/) o más nuevo, desde la carpeta del proyecto:

```
python -m holdfire
```

No hay bibliotecas que instalar. En Linux el comando suele ser `python3`. El idioma es el del sistema; con `--idioma es` o `--idioma en` lo elegís, y en la ventana hay un botón.

## En un servidor Linux

Sin escritorio, la respuesta se ve en la terminal, también por SSH:

```
holdfire --consola
```

<img src="docs/capturas/consola.es.png" alt="La misma avenida dibujada con letras en una terminal: Esperá, con el motivo y el furgón frenado">

Con la tecla **E** cambiás el idioma. Sin `--idioma` usa el del servidor, que muchas veces está en inglés.

Para un script, en Windows o Linux, con la respuesta en texto:

```
holdfire --texto
```

Termina con 0 si dice «Dale» o «Al día», 1 si dice «Esperá» y 2 si no lo sabe.

## De dónde lo saca

| Sistema | Qué mira |
| --- | --- |
| Windows 10, 11 y Server 2016 en adelante | La lista de problemas conocidos de Microsoft para tu versión, y la de versiones publicadas. De CISA, las fallas de Windows que ya se usan para atacar |
| Ubuntu | Los reportes abiertos en Launchpad de cosas que se rompieron con una actualización |
| Fedora | Los votos en contra de quienes probaron cada actualización, en Bodhi |
| Arch | Los avisos oficiales, que suelen pedir un paso a mano |
| Debian, Red Hat y los demás | Te muestra qué hay pendiente, pero contesta «No lo sé»: no conozco una lista que se pueda leer sola |

Para saber si un problema te toca, busca si el título o el resumen nombran un archivo, un programa o un dispositivo, y se fija si lo tenés.

Se probó en Windows 11, Ubuntu 26.04, Fedora 42 y 44, Arch y Debian 12.

## Lo que no puede asegurar

- **«Dale» no es una garantía.** Dice que nadie publicó un problema que te toque, no que no exista.
- **Los problemas aparecen con los días.** Si la actualización salió recién, te lo avisa.
- **Compara por nombres.** Un problema explicado de otra manera se le puede escapar, y te lo muestra en «Le puede pasar a cualquiera».
- **En Windows mira la actualización mensual del sistema.** No los controladores, ni las de Office o la Tienda.
- **En Ubuntu, un reporte lo escribe cualquiera.** Leelo antes de decidir.
- **En Fedora baja las últimas 200 actualizaciones publicadas.** Si hace semanas que no actualizás, sobre varias va a decir que no sabe.
- **En Linux depende de las listas de paquetes de tu equipo.** Si están viejas, te lo dice.

## Desarrollo

La estructura, las pruebas y las reglas están en [docs/desarrollo.md](docs/desarrollo.md).

## Quién lo hizo

[FW-MechBoy](https://github.com/FW-MechBoy). Si te sirvió o encontraste un error, escribime por [LinkedIn](https://www.linkedin.com/in/landradeit).

## Licencia

Gratis para cualquier uso, también en tu trabajo: [MIT](LICENSE).
