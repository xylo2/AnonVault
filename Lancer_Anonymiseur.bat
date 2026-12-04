@echo off
cd /d "%~dp0"

if exist ".venv\Scripts\pythonw.exe" (
    set "PYW_EXE=.venv\Scripts\pythonw.exe"
) else if exist "venv\Scripts\pythonw.exe" (
    set "PYW_EXE=venv\Scripts\pythonw.exe"
) else (
    set "PYW_EXE=pythonw.exe"
)

if not exist "audits" mkdir "audits"
start "" "%PYW_EXE%" gui_anonymizer.py --gui-errors %* 2> "audits\startup_error.log"
