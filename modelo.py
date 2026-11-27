"""Carga la red neuronal entrenada y clasifica una imagen de merma."""
import io
import json

import numpy as np
from PIL import Image

from config import RUTA_ETIQUETAS, RUTA_MODELO, TAMANO_IMAGEN

_modelo = None
_etiquetas = None


def modelo_disponible():
    return RUTA_MODELO.exists() and RUTA_ETIQUETAS.exists()


def cargar():
    global _modelo, _etiquetas
    if _modelo is None:
        if not modelo_disponible():
            raise FileNotFoundError(
                "No hay modelo entrenado. Pon fotos en dataset/ y ejecuta: python entrenar.py")
        import tensorflow as tf  # se importa aquí para que el resto cargue rápido
        _modelo = tf.keras.models.load_model(RUTA_MODELO)
        _etiquetas = json.loads(RUTA_ETIQUETAS.read_text(encoding="utf-8"))
    return _modelo, _etiquetas


def preparar(imagen_bytes):
    img = Image.open(io.BytesIO(imagen_bytes)).convert("RGB").resize(TAMANO_IMAGEN)
    return np.expand_dims(np.asarray(img, dtype="float32"), 0)


def clasificar(imagen_bytes):
    """Devuelve (clase, confianza, probabilidades_por_clase)."""
    modelo, etiquetas = cargar()
    prob = modelo.predict(preparar(imagen_bytes), verbose=0)[0]
    i = int(np.argmax(prob))
    return etiquetas[i], float(prob[i]), {e: round(float(p), 4) for e, p in zip(etiquetas, prob)}
