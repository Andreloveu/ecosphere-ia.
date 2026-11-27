"""
Configuración de ECOSPHERE.

IMPORTANTE: los precios y porcentajes de este archivo son VALORES DE EJEMPLO.
Reemplácenlos por las cotizaciones y pesajes reales de Matthei antes de presentar
cifras como reales.
"""
from pathlib import Path

CARPETA = Path(__file__).resolve().parent
CARPETA_DATASET = CARPETA / "dataset"
CARPETA_MODELO = CARPETA / "modelo_entrenado"
RUTA_MODELO = CARPETA_MODELO / "modelo_mermas.keras"
RUTA_ETIQUETAS = CARPETA_MODELO / "etiquetas.json"
RUTA_METRICAS = CARPETA_MODELO / "metricas.json"
RUTA_MATRIZ = CARPETA_MODELO / "matriz_confusion.png"
RUTA_BD = CARPETA / "ecosphere.db"

TAMANO_IMAGEN = (224, 224)

# Si la IA no está segura (confianza menor a esto), pide revisión humana.
UMBRAL_CONFIANZA = 0.70

# Lo que ahorra Matthei por cada kg de merma que quema en el horno,
# es decir, el costo del combustible que tendría que comprar para reemplazarla (S/ por kg).
COSTO_COMBUSTIBLE_REEMPLAZO = 0.12

# Humedad máxima (%) para peletizar sin secar antes.
HUMEDAD_MAXIMA_PELLET = 15

# Datos de la empresa (planteamiento del problema, Grupo 02)
EMPRESA = "E & J Matthei Maderas del Perú S.A."
PLANTA = "Planta Lurín, km 33,1"
CERTIFICADO_FSC = "RA-COC-004164"
ESPECIES = ["Shihuahuaco", "Quinilla", "Tahuarí", "Estoraque", "Otra"]

# Etapas del proceso donde nace la merma y qué merma sale de cada una
ETAPAS = {
    "Recepción": ["corteza"],
    "Reaserrío": ["aserrin", "recortes"],
    "Cepillado": ["viruta"],
}

# Una entrada por cada clase que reconoce la IA.
# Las claves deben coincidir con los nombres de las carpetas en dataset/.
MERMAS = {
    "aserrin": {
        "nombre": "Aserrín",
        "etapa_origen": "Reaserrío",
        "producto": "Pellets energéticos",
        "cliente": "Ladrilleras y panaderías con hornos de biomasa (Lima Sur)",
        "aprovechable": 0.85,   # fracción del peso que se puede vender
        "precio_kg": 0.45,      # S/ por kg (EJEMPLO)
        "requisito": "Debe estar limpio y seco para peletizar.",
        "requisitos": ["Aserrín limpio, sin tierra ni metales",
                       f"Humedad menor a {HUMEDAD_MAXIMA_PELLET} % (secado)",
                       "Peletizado"],
    },
    "viruta": {
        "nombre": "Viruta",
        "etapa_origen": "Cepillado",
        "producto": "Cama avícola y porcina",
        "cliente": "Granjas avícolas y porcinas de Lurín, Pachacámac y Chilca",
        "aprovechable": 0.90,
        "precio_kg": 0.50,
        "requisito": "Necesita pruebas de absorción, humedad y polvo, y evaluación veterinaria.",
        "requisitos": ["Prueba de absorción", "Prueba de humedad", "Prueba de polvo",
                       "Evaluación veterinaria"],
    },
    "corteza": {
        "nombre": "Corteza",
        "etapa_origen": "Recepción",
        "producto": "Sustrato y cobertura vegetal",
        "cliente": "Viveros y paisajismo (Lima Sur)",
        "aprovechable": 0.70,
        "precio_kg": 0.30,
        "requisito": "Se acondiciona (picado y oreado) antes de vender.",
        "requisitos": ["Picado", "Oreado", "Retirar piedras y tierra"],
    },
    "recortes": {
        "nombre": "Recortes",
        "etapa_origen": "Reaserrío",
        "producto": "Astillas para pellets energéticos",
        "cliente": "Ladrilleras y panaderías con hornos de biomasa (Lima Sur)",
        "aprovechable": 0.80,
        "precio_kg": 0.35,
        "requisito": "Se astillan antes de peletizar.",
        "requisitos": ["Astillado", f"Humedad menor a {HUMEDAD_MAXIMA_PELLET} % (secado)",
                       "Peletizado"],
    },
    # La IA no se entrena con esta clase (no hay fotos confiables de merma mezclada de
    # aserradero). La elige el operario al confirmar, o queda en revisión manual.
    "mezclado": {
        "nombre": "Merma mezclada o sucia",
        "etapa_origen": "Varias",
        "producto": "Separar por tipo antes de vender",
        "cliente": "Autoconsumo en el horno si no se puede separar",
        "aprovechable": 0.40,
        "precio_kg": 0.15,
        "requisito": "Mezclada pierde valor: conviene separarla en la fuente.",
        "requisitos": ["Separar por tipo en la fuente"],
    },
}
