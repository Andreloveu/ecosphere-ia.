"""
Entrena la red neuronal que reconoce el tipo de merma en una foto.

Uso:
    python entrenar.py                 # entrenamiento normal (recomendado)
    python entrenar.py --epocas 15     # más vueltas de entrenamiento

Usa transferencia de aprendizaje: parte de MobileNetV2, una red ya entrenada con
millones de imágenes, y solo le enseña a distinguir nuestras clases de merma.
Por eso funciona con pocas fotos (desde ~80 por clase).

Las fotos se separan en tres grupos que no se mezclan:
  70 % entrenamiento, 15 % validación y 15 % prueba.
El grupo de prueba nunca se usa para entrenar: con él se mide la precisión real.
"""
import argparse
import json
import random
from datetime import datetime

import numpy as np
import tensorflow as tf

from config import (CARPETA_DATASET, CARPETA_MODELO, MERMAS, RUTA_ETIQUETAS, RUTA_MODELO,
                    TAMANO_IMAGEN)

EXTENSIONES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
MINIMO_POR_CLASE = 10


def listar_fotos():
    clases, fotos = [], {}
    for carpeta in sorted(p for p in CARPETA_DATASET.iterdir() if p.is_dir()):
        archivos = sorted(str(f) for f in carpeta.iterdir() if f.suffix.lower() in EXTENSIONES)
        if len(archivos) < MINIMO_POR_CLASE:
            print(f"  Aviso: '{carpeta.name}' tiene {len(archivos)} fotos; "
                  f"se necesitan al menos {MINIMO_POR_CLASE}. Se omite.")
            continue
        if carpeta.name not in MERMAS:
            print(f"  Aviso: '{carpeta.name}' no está en config.MERMAS. Agrégala allí para que "
                  "la lógica sepa qué hacer con ella.")
        clases.append(carpeta.name)
        fotos[carpeta.name] = archivos
    if len(clases) < 2:
        raise SystemExit("Se necesitan al menos 2 clases con fotos en dataset/.")
    return clases, fotos


def partir(clases, fotos, semilla=42):
    """Separa 70/15/15 dentro de cada clase, para que todas estén en los tres grupos."""
    rnd = random.Random(semilla)
    particion = {"entrenamiento": [], "validacion": [], "prueba": []}
    for i, c in enumerate(clases):
        archivos = fotos[c][:]
        rnd.shuffle(archivos)
        n = len(archivos)
        n_prueba = max(2, round(n * 0.15))
        n_val = max(2, round(n * 0.15))
        particion["prueba"] += [(a, i) for a in archivos[:n_prueba]]
        particion["validacion"] += [(a, i) for a in archivos[n_prueba:n_prueba + n_val]]
        particion["entrenamiento"] += [(a, i) for a in archivos[n_prueba + n_val:]]
    return particion


def cargar_imagen(ruta, etiqueta):
    datos = tf.io.read_file(ruta)
    img = tf.io.decode_image(datos, channels=3, expand_animations=False)
    img = tf.image.resize(img, TAMANO_IMAGEN)
    return tf.cast(img, tf.float32), etiqueta


def dataset(pares, lote, mezclar):
    rutas = [p[0] for p in pares]
    etiquetas = [p[1] for p in pares]
    ds = tf.data.Dataset.from_tensor_slices((rutas, etiquetas))
    if mezclar:
        ds = ds.shuffle(len(pares), seed=42)
    return ds.map(cargar_imagen, num_parallel_calls=tf.data.AUTOTUNE).batch(lote).prefetch(tf.data.AUTOTUNE)


def construir_modelo(n_clases, usar_imagenet=True):
    aumento = tf.keras.Sequential([
        tf.keras.layers.RandomFlip("horizontal_and_vertical"),
        tf.keras.layers.RandomRotation(0.1),
        tf.keras.layers.RandomZoom(0.15),
        tf.keras.layers.RandomContrast(0.15),
        tf.keras.layers.RandomBrightness(0.15, value_range=(0, 255)),
    ], name="aumento_de_datos")
    if usar_imagenet:
        base = tf.keras.applications.MobileNetV2(
            input_shape=TAMANO_IMAGEN + (3,), include_top=False, weights="imagenet")
        base.trainable = False  # fase 1: solo se entrena la parte final
    else:
        # Modo prueba sin internet: red pequeña desde cero, solo para verificar que todo corre.
        base = tf.keras.Sequential([
            tf.keras.layers.Conv2D(16, 3, strides=2, activation="relu"),
            tf.keras.layers.MaxPooling2D(),
            tf.keras.layers.Conv2D(32, 3, activation="relu"),
            tf.keras.layers.MaxPooling2D(),
            tf.keras.layers.Conv2D(64, 3, activation="relu"),
        ], name="red_pequena_prueba")

    entrada = tf.keras.Input(shape=TAMANO_IMAGEN + (3,), name="imagen")
    x = aumento(entrada)
    x = tf.keras.layers.Rescaling(1 / 127.5, offset=-1, name="normalizar")(x)
    # Con pesos preentrenados, la base trabaja en modo inferencia (mantiene sus estadísticas).
    x = base(x, training=False) if usar_imagenet else base(x)
    x = tf.keras.layers.GlobalAveragePooling2D()(x)
    x = tf.keras.layers.Dropout(0.25)(x)
    salida = tf.keras.layers.Dense(n_clases, activation="softmax", name="tipo_de_merma")(x)
    return tf.keras.Model(entrada, salida, name="ecosphere_mermas"), base


def pesos_por_clase(pares, n_clases):
    conteo = np.bincount([p[1] for p in pares], minlength=n_clases)
    total = conteo.sum()
    return {i: float(total / (n_clases * c)) for i, c in enumerate(conteo) if c}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--epocas", type=int, default=12, help="vueltas con la base congelada")
    ap.add_argument("--epocas-ajuste", type=int, default=6, help="vueltas de ajuste fino")
    ap.add_argument("--lote", type=int, default=16)
    ap.add_argument("--sin-imagenet", action="store_true",
                    help="no descargar pesos preentrenados (solo para pruebas sin internet)")
    args = ap.parse_args()

    tf.keras.utils.set_random_seed(42)
    print("Buscando fotos en", CARPETA_DATASET)
    clases, fotos = listar_fotos()
    for c in clases:
        print(f"  {c}: {len(fotos[c])} fotos")
    particion = partir(clases, fotos)
    print({k: len(v) for k, v in particion.items()})

    ds_ent = dataset(particion["entrenamiento"], args.lote, True)
    ds_val = dataset(particion["validacion"], args.lote, False)

    modelo, base = construir_modelo(len(clases), usar_imagenet=not args.sin_imagenet)
    pesos = pesos_por_clase(particion["entrenamiento"], len(clases))
    parar = tf.keras.callbacks.EarlyStopping(monitor="val_accuracy", patience=4,
                                             restore_best_weights=True)

    print("\nFase 1: entrenar la parte final de la red")
    modelo.compile(optimizer=tf.keras.optimizers.Adam(1e-3),
                   loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    h1 = modelo.fit(ds_ent, validation_data=ds_val, epochs=args.epocas,
                    class_weight=pesos, callbacks=[parar])

    h2 = None
    if not args.sin_imagenet and args.epocas_ajuste > 0:
        print("\nFase 2: ajuste fino de las últimas capas")
        base.trainable = True
        for capa in base.layers[:-30]:
            capa.trainable = False
        modelo.compile(optimizer=tf.keras.optimizers.Adam(1e-5),
                       loss="sparse_categorical_crossentropy", metrics=["accuracy"])
        h2 = modelo.fit(ds_ent, validation_data=ds_val, epochs=args.epocas_ajuste,
                        class_weight=pesos, callbacks=[parar])

    CARPETA_MODELO.mkdir(exist_ok=True)
    modelo.save(RUTA_MODELO)
    RUTA_ETIQUETAS.write_text(json.dumps(clases, ensure_ascii=False), encoding="utf-8")
    historial = {k: [float(x) for x in v] for k, v in h1.history.items()}
    if h2:
        for k, v in h2.history.items():
            historial[k] += [float(x) for x in v]
    (CARPETA_MODELO / "entrenamiento.json").write_text(json.dumps({
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "clases": clases,
        "fotos_por_grupo": {k: len(v) for k, v in particion.items()},
        "pesos_imagenet": not args.sin_imagenet,
        "historial": historial,
        "particion": {k: [p[0] for p in v] for k, v in particion.items()},
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nModelo guardado en {RUTA_MODELO}")

    from evaluar import evaluar
    evaluar()


if __name__ == "__main__":
    main()
