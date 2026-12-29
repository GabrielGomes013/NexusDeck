@echo off
setlocal
cd /d "%~dp0"
echo Iniciando controles do Windows...
python emulator\touch.py --buildroot --controls --manual
if errorlevel 1 pause
