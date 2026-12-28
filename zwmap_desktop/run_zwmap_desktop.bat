@echo off
setlocal
set "ROOT=%~dp0.."
set "VENV_PY=%ROOT%\osm_context_dxf\.venv\Scripts\pythonw.exe"
if not exist "%VENV_PY%" (
    set "VENV_PY=%ROOT%\osm_context_dxf\.venv\Scripts\python.exe"
)
if not exist "%VENV_PY%" (
    echo Ambiente virtual nao encontrado em "%ROOT%\osm_context_dxf\.venv".
    pause
    exit /b 1
)
start "" "%VENV_PY%" "%~dp0app.py"
