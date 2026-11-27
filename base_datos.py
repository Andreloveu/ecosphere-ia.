"""Historial de pesajes y análisis en SQLite (archivo ecosphere.db)."""
import sqlite3
from contextlib import closing
from datetime import datetime

from config import RUTA_BD

COLUMNAS = ["id", "fecha", "etapa", "clase", "nombre", "confianza", "kg", "kg_aprovechables",
            "destino", "producto", "cliente", "ingreso_potencial", "valor_horno",
            "costo_oportunidad", "revision_manual", "clase_ia", "confirmado", "especie", "lote",
            "operario", "humedad", "archivo", "demo"]

# Columnas agregadas después de la primera versión: se crean solas en bases antiguas.
_NUEVAS = {"cliente": "TEXT", "clase_ia": "TEXT", "confirmado": "INTEGER DEFAULT 0",
           "especie": "TEXT", "lote": "TEXT", "operario": "TEXT", "humedad": "REAL"}


def conectar(ruta=RUTA_BD):
    con = sqlite3.connect(ruta)
    con.row_factory = sqlite3.Row
    return con


def crear_tablas(ruta=RUTA_BD):
    with closing(conectar(ruta)) as con, con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS registros (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                etapa TEXT,
                clase TEXT NOT NULL,
                nombre TEXT,
                confianza REAL,
                kg REAL,
                kg_aprovechables REAL,
                destino TEXT,
                producto TEXT,
                ingreso_potencial REAL,
                valor_horno REAL,
                costo_oportunidad REAL,
                revision_manual INTEGER,
                archivo TEXT,
                demo INTEGER DEFAULT 0
            )""")
        existentes = {f["name"] for f in con.execute("PRAGMA table_info(registros)")}
        for col, tipo in _NUEVAS.items():
            if col not in existentes:
                con.execute(f"ALTER TABLE registros ADD COLUMN {col} {tipo}")


def guardar(resultado, etapa=None, archivo=None, fecha=None, demo=False, ruta=RUTA_BD,
            especie=None, lote=None, operario=None):
    crear_tablas(ruta)
    fecha = fecha or datetime.now().isoformat(timespec="seconds")
    fila = {
        "fecha": fecha, "etapa": etapa, "clase": resultado["clase"], "nombre": resultado["nombre"],
        "confianza": resultado["confianza"], "kg": resultado["kg"],
        "kg_aprovechables": resultado["kg_aprovechables"], "destino": resultado["destino"],
        "producto": resultado["producto"], "cliente": resultado.get("cliente"),
        "ingreso_potencial": resultado["ingreso_potencial"], "valor_horno": resultado["valor_horno"],
        "costo_oportunidad": resultado["costo_oportunidad"],
        "revision_manual": int(resultado["revision_manual"]),
        "clase_ia": resultado.get("clase_ia", resultado["clase"]),
        "confirmado": int(bool(resultado.get("confirmado"))),
        "especie": especie, "lote": lote, "operario": operario,
        "humedad": resultado.get("humedad"), "archivo": archivo, "demo": int(demo),
    }
    cols = ", ".join(fila)
    marcas = ", ".join("?" for _ in fila)
    with closing(conectar(ruta)) as con, con:
        cur = con.execute(f"INSERT INTO registros ({cols}) VALUES ({marcas})", tuple(fila.values()))
        return cur.lastrowid


def leer_registros(limite=None, ruta=RUTA_BD):
    crear_tablas(ruta)
    sql = "SELECT * FROM registros ORDER BY fecha DESC, id DESC"
    params = ()
    if limite:
        sql += " LIMIT ?"
        params = (int(limite),)
    with closing(conectar(ruta)) as con:
        return [dict(f) for f in con.execute(sql, params)]


def frecuencia(clase, dias=30, ruta=RUTA_BD):
    """Cuántas veces y cuántos kg de una merma se registraron en los últimos `dias` días.
    Sirve para la declaración de material de descarte (DS 001-2022-MINAM)."""
    crear_tablas(ruta)
    with closing(conectar(ruta)) as con:
        f = con.execute(
            "SELECT COUNT(*) AS n, COALESCE(SUM(kg),0) AS kg, COUNT(DISTINCT substr(fecha,1,10)) AS d "
            "FROM registros WHERE clase = ? AND fecha >= date('now', ?)",
            (clase, f"-{int(dias)} days")).fetchone()
    return {"registros": f["n"], "kg": round(f["kg"], 1), "dias_con_registro": f["d"], "periodo_dias": dias}


def resumen(ruta=RUTA_BD):
    """Indicadores del grupo calculados sobre el historial."""
    filas = leer_registros(ruta=ruta)
    kg_total = sum(f["kg"] or 0 for f in filas)
    vendidos = [f for f in filas if f["destino"] == "Vender o transformar"]
    kg_aprov = sum(f["kg"] or 0 for f in vendidos)
    por_clase, por_destino = {}, {}
    for f in filas:
        por_clase[f["nombre"]] = por_clase.get(f["nombre"], 0) + (f["kg"] or 0)
        por_destino[f["destino"]] = por_destino.get(f["destino"], 0) + (f["kg"] or 0)
    return {
        "registros": len(filas),
        "kg_generados": round(kg_total, 1),
        "kg_aprovechados": round(kg_aprov, 1),
        "aprovechamiento_pct": round(100 * kg_aprov / kg_total, 1) if kg_total else 0,
        "merma_no_aprovechada_pct": round(100 * (kg_total - kg_aprov) / kg_total, 1) if kg_total else 0,
        "ingreso_potencial": round(sum(f["ingreso_potencial"] or 0 for f in vendidos), 2),
        # Cuánto más se gana vendiendo la merma en vez de quemarla en el horno
        "ganancia_frente_al_horno": round(sum(f["costo_oportunidad"] or 0 for f in vendidos), 2),
        "revisiones_manuales": sum(f["revision_manual"] for f in filas),
        "confirmados_por_operario": sum(f.get("confirmado") or 0 for f in filas),
        "kg_por_tipo": {k: round(v, 1) for k, v in por_clase.items()},
        "kg_por_destino": {k: round(v, 1) for k, v in por_destino.items()},
        "incluye_datos_demo": any(f["demo"] for f in filas),
    }
