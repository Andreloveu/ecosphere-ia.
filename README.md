# ECOSPHERE · IA para las mermas de madera

Prototipo del Grupo 02 (Administración Estratégica). Una red neuronal en Python reconoce el tipo de merma en una foto, una lógica de gestión de residuos decide su mejor destino, una API guarda cada análisis y un tablero BI muestra el historial y los reportes.

```
Foto + peso ──► Red neuronal ──► Lógica de destino ──► API ──► Historial (SQLite)
 (balanza)      (MobileNetV2)    (vender, horno,       (FastAPI)       │
                                  separar, revisar)                    ▼
                                                          Tablero (Streamlit) · Power BI
```

| Archivo | Qué hace |
|---|---|
| `config.py` | Tipos de merma, producto, cliente, % aprovechable y precio por kg. **Aquí van los precios reales.** |
| `entrenar.py` | Entrena la red neuronal con las fotos de `dataset/` |
| `evaluar.py` | Mide la precisión real con fotos que la red no vio al entrenar |
| `validacion_cruzada.py` | Precisión más confiable: prueba cada foto una vez con un modelo que no la vio (5 vueltas) |
| `logica.py` | Decide el destino: ingreso potencial = kg × % aprovechable × precio por kg, y lo compara con quemarla |
| `api.py` | Servicios web: analizar, historial, reporte, exportar CSV, métricas del modelo |
| `tablero.py` | Tablero BI: analizar fotos, indicadores, gráficos e historial |
| `datos_demo.py` | Carga 30 días de datos simulados para ver el tablero (marcados como demo) |

---

## Estado actual (26/11/2026)

- **Instalado y probado** en esta laptop con Python 3.12 en el entorno `.venv` (TensorFlow 2.21). `iniciar.bat` ya usa ese entorno: solo hagan doble clic.
- **Modelo entrenado** con **105 fotos públicas** con licencia libre (Wikimedia Commons y Openverse/Flickr), revisadas a mano con una regla estricta: **solo fotos de cerca donde el material llena la imagen**, sin paisajes, personas ni repetidas. Aserrín 27, viruta 43, corteza 23, recortes 12. Autor, licencia y enlace de cada foto en `dataset/CREDITOS_FOTOS_WEB.csv`. Las fotos descartadas están en `dataset_descartado/`.
- **4 clases entrenadas** (aserrín, viruta, corteza, recortes). "Merma mezclada o sucia" no se entrena porque no hay fotos confiables; la marca el operario al confirmar el tipo.
- **Resultado (validación cruzada de 5 vueltas):** acertó **75 de 105 fotos (71 % ± 6 %)**, cada foto probada por un modelo que no la vio al entrenar. Por tipo: aserrín 81 %, recortes 83 %, viruta 67 %, corteza 61 %. Se repite con `.venv\Scripts\python.exe validacion_cruzada.py`.
- **`fotos_para_demo/`**: fotos que el modelo no usó para entrenar y reconoce bien, más una (`5_..._confianza_baja`) que activa la confirmación del operario.
- El tablero tiene cargados **datos simulados** (marcados como demo). Bórrenlos con `.venv\Scripts\python.exe datos_demo.py --borrar` cuando tengan pesajes reales.

**Cómo decirlo al jurado:** "Entrenamos el modelo con 105 fotos públicas de mermas de madera, seleccionadas una por una. En validación cruzada acertó el 71 % de las fotos que no vio al entrenar. Cuando la IA no está segura, el operario confirma el tipo, y cada corrección sirve para reentrenarla. El siguiente paso es entrenarla con fotos de la planta de Matthei." No digan que son fotos de Matthei ni que la precisión es en planta.

**Pantalla Registrar merma (6 pasos):** etapa → foto (subir o tomar con la cámara) → pesaje (kg, humedad, especie, lote FSC, operario) → la IA clasifica y el operario confirma o corrige → destino, cliente, vender vs. quemar y condiciones antes de vender → registro con ficha de trazabilidad FSC y de material de descarte (DS 001-2022-MINAM), descargable. Otras pestañas: Tablero BI, Proyección y alertas (oferta de la próxima semana y anomalías por etapa) y Modelo de IA.

**Para mejorarlo con fotos propias:** agreguen fotos a cada carpeta de `dataset/` (pueden dejar las de internet) y ejecuten `.venv\Scripts\python.exe entrenar.py`.

## 1. Instalar

Necesitan Python 3.10, 3.11 o 3.12 ([python.org](https://www.python.org/downloads/)). En una terminal, dentro de esta carpeta:

```
pip install -r requirements.txt
```

## 2. Juntar las fotos (lo más importante)

La red aprende de ejemplos. Pongan las fotos en la carpeta de cada clase:

```
dataset/
  aserrin/    dataset/corteza/    dataset/viruta/    dataset/recortes/    dataset/mezclado/
```

- **Cantidad:** mínimo 10 por clase para que corra; **recomendado 100 o más** por clase para resultados confiables.
- **Variedad:** distintas horas del día, luz natural y artificial, de cerca y de lejos, montones grandes y pequeños, en sacos y a granel. La red aprende lo que ve: si todas las fotos de viruta son de día y las de aserrín de noche, aprenderá la luz y no la merma.
- **Una foto, una clase:** en `mezclado/` van las fotos de merma revuelta o sucia.
- **Celular sirve.** Tomen ráfagas moviéndose un poco; no copien la misma foto varias veces.
- **Dónde:** idealmente en la planta de Matthei. Si no se puede, en otra maderera o carpintería, y lo dicen así en la presentación.

## 3. Entrenar

```
python entrenar.py
```

La primera vez descarga los pesos de MobileNetV2 (necesita internet). En una laptop sin tarjeta gráfica tarda de 5 a 20 minutos con unas 500 fotos. Al terminar, evalúa solo y muestra:

```
Exactitud en prueba: 91.3% (63 de 69 fotos)
```

*(Ese número es un ejemplo de formato; el suyo saldrá de sus fotos.)*

## 4. La cifra que se presenta

`evaluar.py` mide la exactitud con el 15 % de las fotos que **nunca** se usaron para entrenar. Esa es la cifra honesta para el jurado:

> "El modelo acertó en el X % de N fotos de prueba que no vio durante el entrenamiento."

Queda guardada en `modelo_entrenado/metricas.json`, junto con la **matriz de confusión** (`matriz_confusion.png`), que muestra en qué clases se confunde. Si el resultado es bajo, la solución casi siempre es más fotos y más variadas.

## 5. Poner los precios reales

Abran `config.py` y cambien `precio_kg`, `aprovechable` y `COSTO_COMBUSTIBLE_REEMPLAZO` por cotizaciones reales. Los valores que vienen son de ejemplo.

## 6. Encender la API y el tablero

En Windows, doble clic en `iniciar.bat`. En Mac o Linux, `./iniciar.sh`. O a mano, en dos terminales:

```
python -m uvicorn api:app --port 8000
python -m streamlit run tablero.py
```

- Tablero: http://localhost:8501
- API con página de pruebas: http://127.0.0.1:8000/docs

Para ver el tablero con datos antes de tener pesajes reales: `python datos_demo.py`. Bórrenlos con `python datos_demo.py --borrar`. Mientras existan, el tablero muestra un aviso de que son simulados.

## 7. Conectar Power BI

Con la API encendida: **Obtener datos → Web →** `http://127.0.0.1:8000/exportar.csv`. También pueden descargar el CSV desde el tablero y usar **Obtener datos → Texto/CSV**.

Visuales sugeridos: tarjeta de kg totales, tarjeta de % de aprovechamiento (destino = "Vender o transformar"), barras de kg por `nombre`, línea de `ingreso_potencial` por `fecha`, y una tabla por `etapa`.

## 8. Guion de demo para el jurado (2 minutos)

1. **Registrar merma.** Etapa Cepillado, suban `fotos_para_demo/4_viruta.jpg`, 150 kg, especie y lote. Pulsen **Analizar con IA**.
2. Muestren lo que vio la IA, el destino (cama avícola para granjas de Lurín, Pachacámac y Chilca), **vender vs. quemar** y las condiciones antes de vender. Abran "Cómo se calculó".
3. Pulsen **Registrar pesaje** y muestren la **ficha de trazabilidad FSC**.
4. **Nuevo pesaje** con `5_..._confianza_baja.jpg`: la IA no está segura → "Revisión manual" → el operario confirma y el destino cambia. Esa es la parte "humano + IA".
5. **Tablero BI** (indicadores del documento), **Proyección y alertas** (oferta comprometible de la próxima semana) y **Modelo de IA** (71 % en validación cruzada y matriz de confusión).
6. Cierren con: "Con fotos de la planta y las correcciones del operario, el modelo mejora; el sistema ya está listo para recibirlas."

Si la confianza sale baja, el sistema pide **revisión manual**: eso también es parte de la lógica y se puede mostrar como una fortaleza.

## Preguntas frecuentes

- **¿Por qué MobileNetV2?** Es una red ya entrenada con millones de imágenes; reutilizarla (transferencia de aprendizaje) permite buenos resultados con pocas fotos y corre en una laptop.
- **¿Qué pasa si la IA duda?** Debajo de 70 % de confianza (`UMBRAL_CONFIANZA` en `config.py`), no decide sola y pide revisión.
- **¿Funciona sin internet?** Sí, después del primer entrenamiento.
- **`python entrenar.py --sin-imagenet`** usa una red pequeña sin descargar nada. Sirve solo para probar que todo corre; no es el modelo real.
