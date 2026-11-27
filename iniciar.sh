#!/bin/bash
# Arranca la API y el tablero de ECOSPHERE en Mac o Linux.
cd "$(dirname "$0")"
python3 -m uvicorn api:app --port 8000 &
sleep 5
python3 -m streamlit run tablero.py
