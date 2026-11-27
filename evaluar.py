"""
Mide la precisión real del modelo con las fotos de PRUEBA (las que no vio al entrenar).

Uso:
    python evaluar.py

Guarda modelo_entrenado/metricas.json y modelo_entrenado/matriz_confusion.png.
Esta es la cifra honesta para presentar: "X % de aciertos en N fotos de prueba".
"""
import json
from datetime import datetime
from pathlib import Path

import numpy as np

from config import CARPETA_MODELO, MERMAS, RUTA_MATRIZ, RUTA_METRICAS


def evaluar():
    from modelo import cargar, preparar
    modelo, etiquetas = cargar()
    info = json.loads((CARPETA_MODELO / "entrenamiento.json").read_text(encoding="utf-8"))
    rutas = info["particion"]["prueba"]
    reales = [etiquetas.index(Path(r).parent.name) for r in rutas]

    lotes = np.concatenate([preparar(Path(r).read_bytes()) for r in rutas])
    predichas = modelo.predict(lotes, verbose=0).argmax(axis=1).tolist()

    n = len(etiquetas)
    matriz = np.zeros((n, n), dtype=int)
    for r, p in zip(reales, predichas):
        matriz[r, p] += 1
    precision_global = float(np.trace(matriz) / matriz.sum())

    por_clase = {}
    for i, c in enumerate(etiquetas):
        vp = matriz[i, i]
        precision = vp / matriz[:, i].sum() if matriz[:, i].sum() else 0.0
        sensibilidad = vp / matriz[i, :].sum() if matriz[i, :].sum() else 0.0
        f1 = 2 * precision * sensibilidad / (precision + sensibilidad) if precision + sensibilidad else 0.0
        por_clase[c] = {"fotos_prueba": int(matriz[i, :].sum()),
                        "precision": round(float(precision), 3),
                        "sensibilidad": round(float(sensibilidad), 3),
                        "f1": round(float(f1), 3)}

    metricas = {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "fotos_prueba": int(matriz.sum()),
        "exactitud": round(precision_global, 4),
        "por_clase": por_clase,
        "clases": etiquetas,
        "matriz_confusion": matriz.tolist(),
        "pesos_imagenet": info.get("pesos_imagenet", True),
        "nota": "Medido con fotos que el modelo no vio durante el entrenamiento.",
    }
    RUTA_METRICAS.write_text(json.dumps(metricas, ensure_ascii=False, indent=2), encoding="utf-8")
    dibujar_matriz(matriz, etiquetas, precision_global)

    print(f"\nExactitud en prueba: {precision_global:.1%} ({np.trace(matriz)} de {matriz.sum()} fotos)")
    for c, m in por_clase.items():
        print(f"  {MERMAS.get(c, {}).get('nombre', c):28s} precisión {m['precision']:.0%}  "
              f"sensibilidad {m['sensibilidad']:.0%}  ({m['fotos_prueba']} fotos)")
    print(f"Métricas guardadas en {RUTA_METRICAS}")
    return metricas


def dibujar_matriz(matriz, etiquetas, exactitud):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    nombres = [MERMAS.get(e, {}).get("nombre", e) for e in etiquetas]
    fig, ax = plt.subplots(figsize=(6.5, 5.5))
    ax.imshow(matriz, cmap="Greens")
    ax.set_xticks(range(len(nombres)), nombres, rotation=30, ha="right")
    ax.set_yticks(range(len(nombres)), nombres)
    ax.set_xlabel("Lo que dijo la IA")
    ax.set_ylabel("Lo que era en realidad")
    ax.set_title(f"Matriz de confusión · exactitud {exactitud:.0%} en fotos de prueba")
    limite = matriz.max() / 2 if matriz.max() else 0
    for i in range(len(nombres)):
        for j in range(len(nombres)):
            ax.text(j, i, matriz[i, j], ha="center", va="center",
                    color="white" if matriz[i, j] > limite else "black")
    fig.tight_layout()
    fig.savefig(RUTA_MATRIZ, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    evaluar()
