"""
Lógica de gestión de residuos de ECOSPHERE.

Recibe lo que detectó la IA (tipo de merma y confianza) y los datos del pesaje,
y devuelve el destino recomendado con el detalle de cada paso del razonamiento.
"""
from config import (COSTO_COMBUSTIBLE_REEMPLAZO, HUMEDAD_MAXIMA_PELLET,
                    MERMAS, UMBRAL_CONFIANZA)


def soles(valor):
    return f"S/ {valor:,.2f}"


def recomendar(clase, confianza, kg, humedad=None, etapa=None, confirmado=False, clase_ia=None):
    """Devuelve un diccionario con el destino recomendado y su justificación.

    confirmado=True: el operario revisó la foto y confirmó (o corrigió) el tipo,
    así que la decisión ya no depende de la confianza de la IA.
    """
    if clase not in MERMAS:
        raise ValueError(f"Clase desconocida: {clase}")
    if kg is None or kg < 0:
        raise ValueError("El peso (kg) debe ser un número mayor o igual a 0.")

    info = MERMAS[clase]
    detalle = []

    # 1. ¿La IA está segura? ¿Lo confirmó un operario?
    if confirmado:
        if clase_ia and clase_ia != clase:
            ia = MERMAS.get(clase_ia, {}).get("nombre", clase_ia)
            detalle.append(f"1. La IA propuso {ia} ({confianza:.0%}); el operario lo corrigió a {info['nombre']}.")
        else:
            detalle.append(f"1. La IA identificó {info['nombre']} ({confianza:.0%}) y el operario lo confirmó.")
        revision_manual = False
    else:
        detalle.append(f"1. La IA identificó: {info['nombre']} con {confianza:.0%} de confianza.")
        revision_manual = confianza < UMBRAL_CONFIANZA
        if revision_manual:
            detalle.append(f"   La confianza está por debajo de {UMBRAL_CONFIANZA:.0%}: "
                           "un operario debe confirmar el tipo antes de decidir.")

    # 2. Valor si se vende o transforma: kg × % aprovechable × precio por kg
    kg_aprovechables = kg * info["aprovechable"]
    ingreso_potencial = kg_aprovechables * info["precio_kg"]
    detalle.append(
        f"2. Ingreso potencial = {kg:,.1f} kg × {info['aprovechable']:.0%} aprovechable × "
        f"{soles(info['precio_kg'])}/kg = {soles(ingreso_potencial)}."
    )

    # 3. Valor si se quema en el horno: el combustible que se deja de comprar
    valor_horno = kg * COSTO_COMBUSTIBLE_REEMPLAZO
    detalle.append(
        f"3. Si se quema en el horno, ahorra combustible por {kg:,.1f} kg × "
        f"{soles(COSTO_COMBUSTIBLE_REEMPLAZO)}/kg = {soles(valor_horno)}."
    )

    # 4. Costo de oportunidad del horno
    costo_oportunidad = ingreso_potencial - valor_horno
    detalle.append(
        f"4. Costo de oportunidad del horno = {soles(ingreso_potencial)} − "
        f"{soles(valor_horno)} = {soles(costo_oportunidad)}."
    )

    # 5. Decisión
    if revision_manual:
        destino = "Revisión manual"
        producto = "Pendiente de confirmar el tipo de merma"
        cliente = "-"
    elif clase == "mezclado":
        destino = "Separar en la fuente"
        producto = info["producto"]
        cliente = info["cliente"]
        detalle.append("5. La merma viene mezclada: se recomienda separarla por tipo; "
                       "mientras tanto, va al horno.")
    elif costo_oportunidad > 0:
        destino = "Vender o transformar"
        producto = info["producto"]
        cliente = info["cliente"]
        detalle.append(f"5. Venderla deja {soles(costo_oportunidad)} más que quemarla: "
                       f"destino {producto} para {cliente}.")
    else:
        destino = "Horno de secado"
        producto = "Combustible propio"
        cliente = "Autoconsumo"
        detalle.append("5. Quemarla vale más que venderla: se usa como combustible.")

    # 6. Requisitos antes de vender
    alertas = []
    if destino == "Vender o transformar":
        alertas.append(info["requisito"])
        if humedad is not None and humedad > HUMEDAD_MAXIMA_PELLET and clase in ("aserrin", "recortes"):
            alertas.append(f"Humedad de {humedad:.0f} %: secar por debajo de "
                           f"{HUMEDAD_MAXIMA_PELLET} % antes de peletizar.")
    if alertas:
        detalle.append("6. Antes de vender: " + " ".join(alertas))

    if etapa and etapa != info["etapa_origen"] and clase != "mezclado":
        detalle.append(f"Nota: {info['nombre']} suele salir de {info['etapa_origen']}, "
                       f"pero se registró en {etapa}. Revisar el registro.")

    return {
        "clase": clase,
        "clase_ia": clase_ia or clase,
        "confirmado": bool(confirmado),
        "nombre": info["nombre"],
        "confianza": round(confianza, 4),
        "kg": round(kg, 2),
        "kg_aprovechables": round(kg_aprovechables, 2),
        "destino": destino,
        "producto": producto,
        "cliente": cliente,
        "humedad": humedad,
        "ingreso_potencial": round(ingreso_potencial, 2),
        "valor_horno": round(valor_horno, 2),
        "costo_oportunidad": round(costo_oportunidad, 2),
        "revision_manual": revision_manual,
        "alertas": alertas,
        "requisitos": info.get("requisitos", []),
        "detalle": detalle,
    }


if __name__ == "__main__":
    import json
    print(json.dumps(recomendar("aserrin", 0.93, 120, humedad=22, etapa="Reaserrío"),
                     ensure_ascii=False, indent=2))
