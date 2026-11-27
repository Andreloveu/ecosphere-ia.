"""
API de ECOSPHERE.

Arrancar:
    uvicorn api:app --reload

Luego abrir http://127.0.0.1:8000/docs para probar cada servicio desde el navegador.

Servicios:
    POST /analizar        foto + kg → tipo de merma, destino recomendado y detalle de la lógica
    POST /registrar       guarda el pesaje cuando el operario confirma o corrige el tipo
    GET  /historial       últimos análisis guardados
    GET  /reporte         indicadores del historial (aprovechamiento, ingreso potencial, etc.)
    GET  /exportar.csv    historial completo para Power BI o Excel
    GET  /modelo          precisión del modelo medida en las fotos de prueba
"""
import csv
import io
import json
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

import base_datos
import modelo
from config import RUTA_METRICAS
from logica import recomendar

app = FastAPI(title="ECOSPHERE · API de mermas de madera",
              description="Clasifica mermas por imagen, recomienda su destino y guarda el historial.",
              version="1.0")
base_datos.crear_tablas()


@app.get("/salud")
def salud():
    return {"estado": "ok", "modelo_entrenado": modelo.modelo_disponible()}


@app.post("/analizar")
async def analizar(foto: UploadFile = File(..., description="Foto de la merma"),
                   kg: float = Form(..., ge=0, description="Peso en la balanza (kg)"),
                   etapa: Optional[str] = Form(None, description="Recepción, Reaserrío, Cepillado..."),
                   humedad: Optional[float] = Form(None, ge=0, le=100, description="Humedad (%)"),
                   especie: Optional[str] = Form(None, description="Especie de madera"),
                   lote: Optional[str] = Form(None, description="Lote o guía FSC"),
                   operario: Optional[str] = Form(None),
                   guardar: bool = Form(True, description="False: solo analiza; se registra luego con /registrar")):
    if not modelo.modelo_disponible():
        raise HTTPException(503, "No hay modelo entrenado. Ejecuta primero: python entrenar.py")
    contenido = await foto.read()
    try:
        clase, confianza, probabilidades = modelo.clasificar(contenido)
    except Exception as e:
        raise HTTPException(400, f"No se pudo leer la imagen: {e}")
    resultado = recomendar(clase, confianza, kg, humedad=humedad, etapa=etapa)
    resultado["probabilidades"] = probabilidades
    if guardar:
        resultado["id_registro"] = base_datos.guardar(resultado, etapa=etapa, archivo=foto.filename,
                                                      especie=especie, lote=lote, operario=operario)
    return resultado


class Registro(BaseModel):
    clase: str = Field(..., description="Tipo de merma confirmado por el operario")
    clase_ia: Optional[str] = Field(None, description="Lo que propuso la IA")
    confianza: float = Field(..., ge=0, le=1, description="Confianza de la IA")
    kg: float = Field(..., ge=0)
    etapa: Optional[str] = None
    humedad: Optional[float] = Field(None, ge=0, le=100)
    especie: Optional[str] = None
    lote: Optional[str] = None
    operario: Optional[str] = None
    archivo: Optional[str] = None
    confirmado: bool = True


@app.post("/registrar")
def registrar(r: Registro):
    """Guarda un pesaje después de que el operario confirma o corrige el tipo de merma."""
    try:
        resultado = recomendar(r.clase, r.confianza, r.kg, humedad=r.humedad, etapa=r.etapa,
                               confirmado=r.confirmado, clase_ia=r.clase_ia)
    except ValueError as e:
        raise HTTPException(400, str(e))
    resultado["id_registro"] = base_datos.guardar(resultado, etapa=r.etapa, archivo=r.archivo,
                                                  especie=r.especie, lote=r.lote, operario=r.operario)
    resultado["frecuencia_30_dias"] = base_datos.frecuencia(r.clase)
    return resultado


@app.get("/historial")
def historial(limite: int = 50):
    return base_datos.leer_registros(limite)


@app.get("/reporte")
def reporte():
    return base_datos.resumen()


@app.get("/exportar.csv")
def exportar():
    filas = base_datos.leer_registros()
    salida = io.StringIO()
    escritor = csv.DictWriter(salida, fieldnames=base_datos.COLUMNAS, extrasaction="ignore")
    escritor.writeheader()
    escritor.writerows(filas)
    return StreamingResponse(iter(["﻿" + salida.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=ecosphere_historial.csv"})


@app.get("/modelo")
def metricas_modelo():
    if not RUTA_METRICAS.exists():
        raise HTTPException(404, "Todavía no hay métricas. Ejecuta: python evaluar.py")
    return json.loads(RUTA_METRICAS.read_text(encoding="utf-8"))
