"""
Validación cruzada: una medida de precisión más confiable que una sola prueba.

Uso:
    python validacion_cruzada.py            # 5 vueltas
    python validacion_cruzada.py --vueltas 3

Divide las fotos de cada clase en 5 grupos. En cada vuelta entrena un modelo nuevo
con 4 grupos y lo prueba con el grupo restante. Así, TODAS las fotos se usan una vez
como prueba (sin que el modelo las haya visto) y la cifra final no depende de la suerte
de qué 20 fotos cayeron en el grupo de prueba.

No reemplaza al modelo guardado: solo mide. El modelo que usa la API sigue siendo
el de entrenar.py.
"""
import argparse
import json
import random

import numpy as np
import tensorflow as tf

from config import CARPETA_MODELO, MERMAS
from entrenar import construir_modelo, dataset, listar_fotos, pesos_por_clase


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vueltas", type=int, default=5)
    ap.add_argument("--epocas", type=int, default=12)
    ap.add_argument("--epocas-ajuste", type=int, default=4)
    args = ap.parse_args()

    clases, fotos = listar_fotos()
    rnd = random.Random(42)
    grupos = [[] for _ in range(args.vueltas)]
    for i, c in enumerate(clases):
        archivos = fotos[c][:]
        rnd.shuffle(archivos)
        for j, a in enumerate(archivos):
            grupos[j % args.vueltas].append((a, i))

    total = np.zeros((len(clases), len(clases)), dtype=int)
    exactitudes = []
    for v in range(args.vueltas):
        tf.keras.utils.set_random_seed(42 + v)
        prueba = grupos[v]
        resto = [p for k, g in enumerate(grupos) if k != v for p in g]
        rnd.shuffle(resto)
        n_val = max(len(clases), len(resto) // 8)
        val, ent = resto[:n_val], resto[n_val:]

        modelo, base = construir_modelo(len(clases))
        pesos = pesos_por_clase(ent, len(clases))
        parar = tf.keras.callbacks.EarlyStopping(monitor="val_accuracy", patience=4,
                                                 restore_best_weights=True)
        modelo.compile(optimizer=tf.keras.optimizers.Adam(1e-3),
                       loss="sparse_categorical_crossentropy", metrics=["accuracy"])
        modelo.fit(dataset(ent, 16, True), validation_data=dataset(val, 16, False),
                   epochs=args.epocas, class_weight=pesos, callbacks=[parar], verbose=0)
        if args.epocas_ajuste > 0:
            base.trainable = True
            for capa in base.layers[:-30]:
                capa.trainable = False
            modelo.compile(optimizer=tf.keras.optimizers.Adam(1e-5),
                           loss="sparse_categorical_crossentropy", metrics=["accuracy"])
            modelo.fit(dataset(ent, 16, True), validation_data=dataset(val, 16, False),
                       epochs=args.epocas_ajuste, class_weight=pesos, callbacks=[parar], verbose=0)

        pred = np.argmax(modelo.predict(dataset(prueba, 32, False), verbose=0), axis=1)
        real = np.array([p[1] for p in prueba])
        for r, p in zip(real, pred):
            total[r, p] += 1
        acc = float((pred == real).mean())
        exactitudes.append(acc)
        print(f"Vuelta {v + 1}/{args.vueltas}: {acc:.1%} ({int((pred == real).sum())} de {len(real)} fotos)", flush=True)

    n = int(total.sum())
    aciertos = int(np.trace(total))
    media, desv = float(np.mean(exactitudes)), float(np.std(exactitudes))
    print(f"\nExactitud promedio: {media:.1%} ± {desv:.1%}  ({aciertos} de {n} fotos, cada una probada una vez)")
    nombres = [MERMAS.get(c, {}).get("nombre", c) for c in clases]
    for i, c in enumerate(nombres):
        fila = total[i]
        print(f"  {c:<12} acierto {fila[i] / max(fila.sum(), 1):.0%} de {fila.sum()} fotos")

    CARPETA_MODELO.mkdir(exist_ok=True)
    (CARPETA_MODELO / "validacion_cruzada.json").write_text(json.dumps({
        "vueltas": args.vueltas, "clases": clases, "exactitud_por_vuelta": exactitudes,
        "exactitud_promedio": media, "desviacion": desv, "aciertos": aciertos, "fotos": n,
        "matriz": total.tolist(),
    }, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
