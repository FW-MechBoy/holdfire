# Desarrollo

## Estructura

| Archivo | Qué hace |
| --- | --- |
| `holdfire/__main__.py` | El comando y la salida por terminal |
| `holdfire/motor.py` | Las reglas, y cómo se lee cada página. No toca el equipo ni internet: trabaja con lo que le pasan, y así se prueba |
| `holdfire/red.py` | Las direcciones de las listas públicas, y cómo se bajan |
| `holdfire/windows.py`, `linux.py` | Qué sistema es, qué tiene y qué hay pendiente |
| `holdfire/consola.py` | La avenida a pantalla completa en la terminal, hecha con medios bloques. Solo en Linux: en Windows siempre se abre la ventana |
| `holdfire/terminal.py` | Lo que manda a la terminal y lee del teclado: cuántos colores hay, solo lo que cambió, y con un tope por segundo para que ande por SSH |
| `holdfire/ventana.py`, `pagina.html` | La ventana: la sirve la propia máquina, solo para sí misma y con una clave al azar, y se abre en Edge o Chrome |
| `holdfire/textos.py` | Todo lo que se lee, en español e inglés |
| `instalar.cmd`, `instalar.ps1` | El instalador de Windows. Para cambiar de Python hay que actualizar la dirección y la huella SHA-256 |
| `instalar.sh` | El instalador de Linux |
| `tests/` | Pruebas con páginas y registros inventados, con la misma forma que los de verdad |
| `docs/fuentes/capturas.py` | Genera las imágenes de `docs/capturas` con un equipo inventado |

## Pruebas

```
python -m unittest
pip install ruff==0.17.8
ruff check .
```

GitHub las corre en Windows y en Linux en cada cambio, junto con el programa leyendo la máquina de verdad, el instalador de los dos sistemas y cuatro distribuciones: Fedora, Rocky, Arch y Debian.

## Reglas

1. No instala, no bloquea y no cambia nada.
2. Las listas se piden enteras: nunca se manda qué hay instalado, ni el nombre de un paquete.
3. Una lista que no se pudo bajar, o que cambió de forma, es «No lo sé». Nunca «Dale».
4. «Esperá» siempre dice por qué, con el enlace a la página oficial.
5. Un problema que ya está en la versión instalada no es motivo para esperar.
6. Solo se usa la biblioteca estándar de Python, y la página no carga nada de internet.
7. Todo texto nuevo va en los dos idiomas de `textos.py`. Una prueba falla si falta alguno.
