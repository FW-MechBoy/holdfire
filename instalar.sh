#!/bin/sh
# Instala Holdfire en /opt/holdfire y agrega el comando «holdfire».
# Uso:  sudo sh instalar.sh     Para sacarlo:  sudo sh instalar.sh --quitar
# In English:  sudo sh instalar.sh [--lang en]     To remove it:  sudo sh instalar.sh --remove
set -eu
umask 022
quitar=; idioma=${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}
case "$idioma" in es*) idioma=es;; *) idioma=en;; esac
texto() { if [ "$idioma" = es ]; then echo "$1"; else echo "$2"; fi; }
fallar() { texto "$1" "$2" >&2; exit 1; }
while [ $# -gt 0 ]; do
  case "$1" in
    --idioma|--lang) case "${2:-}" in es|en) idioma=$2;; *) fallar "El idioma es es o en" "The language is es or en";; esac; shift;;
    --quitar|--remove) quitar=si;;
    *) fallar "No conozco la opcion $1" "Unknown option $1";;
  esac
  shift
done
[ "$(id -u)" = 0 ] || fallar "Hace falta sudo: sudo sh instalar.sh" "It needs sudo: sudo sh instalar.sh"

destino=/opt/holdfire; comando=/usr/local/bin/holdfire; menu=/usr/share/applications/holdfire.desktop
if [ -e "$comando" ] && ! grep -q "$destino" "$comando"; then fallar "Ya hay otro programa en $comando: no lo toco." "There is another program at $comando: I won't touch it."; fi
if [ -n "$quitar" ]; then
  rm -rf "$destino" "$comando" "$menu"
  texto "Holdfire quedo desinstalado." "Holdfire was removed."
  exit 0
fi

aqui=$(cd "$(dirname "$0")" && pwd)
[ -f "$aqui/holdfire/motor.py" ] || fallar "Falta el programa al lado del instalador." "The program is not next to the installer."
python=
for p in python3 python3.14 python3.13 python3.12 python3.11 python3.10 python3.9; do
  if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import sys; sys.exit(sys.version_info < (3, 9))'; then python=$(command -v "$p"); break; fi
done
[ -n "$python" ] || fallar "Hace falta Python 3.9 o mas nuevo. En Red Hat, Oracle, Rocky y Alma 8: dnf install python3.11" "It needs Python 3.9 or newer. On Red Hat, Oracle, Rocky and Alma 8: dnf install python3.11"

mkdir -p "$destino" /usr/local/bin
rm -rf "$destino/holdfire"
cp -R "$aqui/holdfire" "$aqui/LICENSE" "$aqui/instalar.sh" "$destino/"
chown -R 0:0 "$destino"; chmod -R go-w "$destino"          # lo puede usar root: que nadie mas lo pueda cambiar

# -I: que no cargue un holdfire.py que haya en la carpeta desde donde se lo llama.
cat > "$comando" <<FIN
#!/bin/sh
exec "$python" -I -c 'import sys; sys.path.insert(0, "$destino"); from holdfire.__main__ import correr; sys.exit(correr())' "\$@"
FIN
chmod 755 "$comando"
if [ -d /usr/share/applications ]; then
  printf '[Desktop Entry]\nType=Application\nName=Holdfire\nExec=%s\nIcon=%s\nCategories=System;Utility;\n' "$comando" "$destino/holdfire/holdfire.svg" > "$menu"
fi
texto "Listo. Para usarlo, escribi: holdfire" "Done. To use it, type: holdfire"
