@echo off
setlocal
cd /d "%~dp0"
echo Iniciando o painel de leitura do Windows...
python emulator\touch.py --buildroot --windows --manual --demo
if errorlevel 1 pause
