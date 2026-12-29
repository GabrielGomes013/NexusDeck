@echo off
setlocal
cd /d "%~dp0"
echo NexusDeck - Iniciando o tablet virtual. Aguarde a tela do painel...
python emulator\touch.py --buildroot --manual
if errorlevel 1 pause
