@echo off
REM Arranca la API y el tablero de ECOSPHERE en Windows.
cd /d "%~dp0"
set PY=python
if exist ".venv\Scripts\python.exe" set PY=.venv\Scripts\python.exe
start "ECOSPHERE API" cmd /k %PY% -m uvicorn api:app --port 8000
timeout /t 5 >nul
start "ECOSPHERE Tablero" cmd /k %PY% -m streamlit run tablero.py
