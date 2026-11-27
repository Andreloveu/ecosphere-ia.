"""
Carga 30 días de registros SIMULADOS para mostrar cómo se ve el tablero.

Uso:
    python datos_demo.py            # agrega datos de demostración
    python datos_demo.py --borrar   # borra solo los datos de demostración

Los registros quedan marcados como demo y el tablero muestra un aviso mientras existan.
No los presenten como datos reales de Matthei.
"""
import argparse
import random
from contextlib import closing
from datetime import datetime, timedelta

import base_datos
from config import ESPECIES
from logica import recomendar

# Etapa, clase, kg mínimos y máximos por pesaje (valores inventados para la demo)
PATRON = [("Recepción", "corteza", 40, 120), ("Reaserrío", "aserrin", 80, 220),
          ("Reaserrío", "recortes", 30, 110), ("Cepillado", "viruta", 60, 180),
          ("Cepillado", "mezclado", 10, 50)]


def cargar(dias=30, semilla=7):
    rnd = random.Random(semilla)
    hoy = datetime.now().replace(hour=8, minute=0, second=0, microsecond=0)
    n = 0
    for d in range(dias, 0, -1):
        dia = hoy - timedelta(days=d)
        if dia.weekday() == 6:
            continue
        for etapa, clase, kmin, kmax in PATRON:
            for _ in range(rnd.randint(1, 2)):
                confianza = rnd.uniform(0.55, 0.69) if rnd.random() < 0.08 else rnd.uniform(0.75, 0.99)
                confirmado = rnd.random() < 0.6
                r = recomendar(clase, confianza, round(rnd.uniform(kmin, kmax), 1),
                               humedad=round(rnd.uniform(8, 25), 1), etapa=etapa,
                               confirmado=confirmado, clase_ia=clase)
                fecha = (dia + timedelta(minutes=rnd.randint(0, 540))).isoformat(timespec="seconds")
                base_datos.guardar(r, etapa=etapa, archivo="demo.jpg", fecha=fecha, demo=True,
                                   especie=rnd.choice(ESPECIES[:4]),
                                   lote=f"L-{dia:%m%d}-{rnd.randint(1, 3)}",
                                   operario=rnd.choice(["Operario A", "Operario B"]))
                n += 1
    print(f"Se cargaron {n} registros de demostración.")


def borrar():
    base_datos.crear_tablas()
    with closing(base_datos.conectar()) as con, con:
        n = con.execute("DELETE FROM registros WHERE demo = 1").rowcount
    print(f"Se borraron {n} registros de demostración.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--borrar", action="store_true")
    borrar() if ap.parse_args().borrar else cargar()
