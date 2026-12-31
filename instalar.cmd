@echo off
rem Doble clic para instalar Holdfire. No pide permiso de administrador. Esta consola se cierra enseguida: el avance se ve en una ventana.
start "" powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "%~dp0instalar.ps1" -Ventana %*
