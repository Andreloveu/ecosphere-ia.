"""
Tablero de ECOSPHERE: registrar mermas con IA, ver indicadores, proyección y modelo.

Arrancar (con la API ya encendida en otra terminal):
    streamlit run tablero.py
"""
import hashlib
import json
from datetime import date, datetime, timedelta

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

import base_datos
from config import (CARPETA_DATASET, CARPETA_MODELO, CERTIFICADO_FSC, EMPRESA, ESPECIES, ETAPAS,
                    MERMAS, PLANTA, RUTA_MATRIZ, RUTA_METRICAS, UMBRAL_CONFIANZA)
from logica import recomendar

# ---------- Estilo ----------
VERDE = "#2F5A1A"
TINTA = "#1F2A18"
TINTA_2 = "#5B6553"
BORDE = "#DCE3D3"
# Color fijo por tipo de merma (sigue a la merma en todos los gráficos)
COLOR_MERMA = {"Aserrín": "#D19A3A", "Viruta": "#5E9A3A", "Corteza": "#6B3F22",
               "Recortes": "#2C7A8A", "Merma mezclada o sucia": "#A3A3A3"}
COLOR_DESTINO = {"Vender o transformar": "#3F7A1C", "Horno de secado": "#B7791F",
                 "Separar en la fuente": "#6B7280", "Revisión manual": "#B42318"}
ICONO_DESTINO = {"Vender o transformar": "✔", "Horno de secado": "🔥",
                 "Separar en la fuente": "⇄", "Revisión manual": "⚠"}
ORDEN_MERMAS = [m["nombre"] for m in MERMAS.values()]

st.set_page_config(page_title="ECOSPHERE · Mermas de madera", page_icon="🌿", layout="wide")
st.markdown(f"""
<style>
  .block-container {{padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1400px;}}
  .eco-hero {{display:flex; justify-content:space-between; align-items:flex-end; gap:24px;
             flex-wrap:wrap; padding:18px 24px; border-radius:14px; margin-bottom:14px;
             background: linear-gradient(120deg, #1E3D10 0%, #2F5A1A 55%, #4E7F2A 100%); color:white;}}
  .eco-hero h1 {{margin:0; font-size:2.1rem; letter-spacing:.06em; color:white;}}
  .eco-hero p {{margin:2px 0 0 0; opacity:.9}}
  .eco-hero .sub {{font-size:.85rem; opacity:.75}}
  .eco-kpis {{display:flex; gap:10px; flex-wrap:wrap}}
  .eco-kpi {{background:rgba(255,255,255,.12); border:1px solid rgba(255,255,255,.25);
            border-radius:10px; padding:8px 14px; min-width:120px}}
  .eco-kpi b {{display:block; font-size:1.25rem}}
  .eco-kpi span {{font-size:.75rem; opacity:.85}}
  .eco-pasos {{display:flex; gap:6px; flex-wrap:wrap; margin:4px 0 14px 0}}
  .eco-paso {{flex:1; min-width:120px; text-align:center; font-size:.8rem; padding:7px 6px;
             border-radius:8px; background:#EEF2E6; color:{TINTA_2}; border:1px solid {BORDE}}}
  .eco-paso.hecho {{background:#DCEBCB; color:{VERDE}; font-weight:600}}
  .eco-paso.actual {{background:{VERDE}; color:white; font-weight:600; border-color:{VERDE}}}
  .eco-titulo {{font-size:.78rem; text-transform:uppercase; letter-spacing:.08em;
               color:{TINTA_2}; margin-bottom:4px; font-weight:600}}
  .eco-clase {{font-size:1.9rem; font-weight:700; color:{TINTA}; line-height:1.1}}
  .eco-barra {{position:relative; height:12px; border-radius:6px; background:#E5E7EB; margin:10px 0 4px 0}}
  .eco-barra > div {{height:12px; border-radius:6px}}
  .eco-umbral {{position:absolute; top:-4px; width:2px; height:20px; background:{TINTA}}}
  .eco-leyenda-barra {{display:flex; justify-content:space-between; font-size:.75rem; color:{TINTA_2}}}
  .eco-destino {{border-radius:12px; padding:14px 18px; color:white; margin-bottom:6px}}
  .eco-destino .d1 {{font-size:.8rem; opacity:.85; text-transform:uppercase; letter-spacing:.06em}}
  .eco-destino .d2 {{font-size:1.45rem; font-weight:700; margin:2px 0}}
  .eco-destino .d3 {{font-size:.95rem; opacity:.95}}
  .eco-req {{display:flex; gap:8px; align-items:center; padding:5px 0; border-bottom:1px dashed {BORDE};
            font-size:.92rem}}
  .eco-req:last-child {{border-bottom:none}}
  .eco-caja {{display:inline-block; width:16px; height:16px; border:2px solid {VERDE}; border-radius:4px}}
  .eco-ficha td {{padding:4px 10px 4px 0; font-size:.9rem; vertical-align:top}}
  .eco-ficha td:first-child {{color:{TINTA_2}; white-space:nowrap}}
  .eco-vacio {{text-align:center; padding:56px 20px; color:{TINTA_2}; border:2px dashed {BORDE};
              border-radius:14px; background:#FAFBF7}}
  .eco-vacio b {{display:block; font-size:1.15rem; color:{TINTA}; margin-bottom:6px}}
  div[data-testid="stMetricValue"] {{font-size:1.45rem}}
</style>
""", unsafe_allow_html=True)


# ---------- Utilidades ----------
@st.cache_data(ttl=10, show_spinner=False)
def estado_api(url):
    try:
        return requests.get(f"{url}/salud", timeout=1.5).json()
    except Exception:
        return None


def soles(v):
    return f"S/ {v:,.2f}"


def nombre(clase):
    return MERMAS.get(clase, {}).get("nombre", clase)


def tarjeta():
    return st.container(border=True)


def estilo_grafico(fig, alto=300, leyenda=True):
    fig.update_layout(height=alto, margin=dict(l=8, r=8, t=36, b=8), plot_bgcolor="white",
                      paper_bgcolor="white", font=dict(color=TINTA, size=12),
                      title_font=dict(size=14, color=TINTA), showlegend=leyenda,
                      legend=dict(orientation="h", y=-0.18, x=0, title=None),
                      hoverlabel=dict(bgcolor="white", font_color=TINTA))
    fig.update_xaxes(showgrid=False, linecolor=BORDE, tickfont=dict(color=TINTA_2))
    fig.update_yaxes(gridcolor="#EEF0EA", zeroline=False, tickfont=dict(color=TINTA_2))
    return fig


def cargar_historial():
    filas = base_datos.leer_registros()
    if not filas:
        return pd.DataFrame()
    df = pd.DataFrame(filas)
    df["fecha"] = pd.to_datetime(df["fecha"])
    df["dia"] = df["fecha"].dt.date
    df["etapa"] = df["etapa"].fillna("Sin etapa")
    return df


# ---------- Barra lateral ----------
with st.sidebar:
    st.markdown("### ⚙️ Conexión")
    api_url = st.text_input("Dirección de la API", "http://127.0.0.1:8000")
    salud = estado_api(api_url)
    if salud:
        st.success("API conectada" + (" · modelo listo" if salud.get("modelo_entrenado") else " · sin modelo"))
    else:
        st.info("Modo integrado: el modelo de IA corre dentro del tablero.")
    if salud:
        st.markdown(f"[Probar la API (/docs)]({api_url}/docs) · [Exportar CSV]({api_url}/exportar.csv)")
    st.divider()
    st.markdown("### 🏭 Empresa")
    st.caption(f"{EMPRESA}\n\n{PLANTA}\n\nCadena de Custodia FSC {CERTIFICADO_FSC}")
    st.divider()
    st.markdown("### ♻️ Destino por merma")
    for clase, info in MERMAS.items():
        if clase == "mezclado":
            continue
        st.caption(f"**{info['nombre']}** ({info['etapa_origen']}) → {info['producto']}")


# ---------- Encabezado ----------
df_hist = cargar_historial()
hoy = df_hist[df_hist["dia"] == date.today()] if not df_hist.empty else pd.DataFrame()
kg_hoy = hoy["kg"].sum() if not hoy.empty else 0
ing_hoy = hoy.loc[hoy["destino"] == "Vender o transformar", "ingreso_potencial"].sum() if not hoy.empty else 0
st.markdown(f"""
<div class="eco-hero">
  <div>
    <h1>ECOSPHERE</h1>
    <p>Medir, decidir y vender las mermas de madera</p>
    <div class="sub">{EMPRESA} · {PLANTA} · FSC {CERTIFICADO_FSC}</div>
  </div>
  <div class="eco-kpis">
    <div class="eco-kpi"><span>Pesajes hoy</span><b>{len(hoy)}</b></div>
    <div class="eco-kpi"><span>Merma hoy</span><b>{kg_hoy:,.0f} kg</b></div>
    <div class="eco-kpi"><span>Ingreso potencial hoy</span><b>{soles(ing_hoy)}</b></div>
  </div>
</div>""", unsafe_allow_html=True)

pest_registro, pest_tablero, pest_proyeccion, pest_modelo = st.tabs(
    ["📷  Registrar merma", "📊  Tablero BI", "📈  Proyección y alertas", "🧠  Modelo de IA"])


# ======================================================================
# 1. REGISTRAR MERMA
# ======================================================================
def analizar(contenido, nombre_archivo, tipo_mime, datos):
    """Analiza con la API (sin guardar). Si la API no responde, usa el modelo local."""
    try:
        resp = requests.post(f"{api_url}/analizar",
                             files={"foto": (nombre_archivo, contenido, tipo_mime)},
                             data={**{k: v for k, v in datos.items() if v not in (None, "")},
                                   "guardar": "false"}, timeout=60)
        if resp.status_code != 200:
            raise RuntimeError(resp.json().get("detail", resp.text))
        return resp.json(), "API"
    except requests.ConnectionError:
        import modelo
        clase, confianza, prob = modelo.clasificar(contenido)
        r = recomendar(clase, confianza, datos["kg"], humedad=datos.get("humedad"), etapa=datos.get("etapa"))
        r["probabilidades"] = prob
        return r, "modelo local"


def registrar(payload):
    try:
        resp = requests.post(f"{api_url}/registrar", json=payload, timeout=30)
        if resp.status_code != 200:
            raise RuntimeError(resp.json().get("detail", resp.text))
        return resp.json()
    except requests.ConnectionError:
        r = recomendar(payload["clase"], payload["confianza"], payload["kg"], humedad=payload.get("humedad"),
                       etapa=payload.get("etapa"), confirmado=payload["confirmado"],
                       clase_ia=payload.get("clase_ia"))
        r["id_registro"] = base_datos.guardar(r, etapa=payload.get("etapa"), archivo=payload.get("archivo"),
                                              especie=payload.get("especie"), lote=payload.get("lote"),
                                              operario=payload.get("operario"))
        r["frecuencia_30_dias"] = base_datos.frecuencia(payload["clase"])
        return r


def pasos_html(actual):
    pasos = ["1 · Etapa y pesaje", "2 · Foto", "3 · IA clasifica", "4 · Operario confirma",
             "5 · Destino y valor", "6 · Registro FSC"]
    html = "".join(f'<div class="eco-paso {"hecho" if i < actual else "actual" if i == actual else ""}">{p}</div>'
                   for i, p in enumerate(pasos))
    return f'<div class="eco-pasos">{html}</div>'


def barra_confianza(conf):
    color = "#3F7A1C" if conf >= UMBRAL_CONFIANZA else "#B7791F"
    return f"""
    <div class="eco-barra"><div style="width:{conf*100:.0f}%;background:{color}"></div>
      <div class="eco-umbral" style="left:{UMBRAL_CONFIANZA*100:.0f}%"></div></div>
    <div class="eco-leyenda-barra"><span>0 %</span>
      <span>umbral {UMBRAL_CONFIANZA:.0%}: debajo, revisa un operario</span><span>100 %</span></div>"""


def grafico_probabilidades(prob, elegida):
    items = sorted(prob.items(), key=lambda kv: kv[1])
    nombres = [nombre(k) for k, _ in items]
    valores = [v for _, v in items]
    colores = [COLOR_MERMA.get(nombre(k), "#999") if k == elegida else "#C9CFC2" for k, _ in items]
    fig = go.Figure(go.Bar(x=valores, y=nombres, orientation="h", marker_color=colores,
                           text=[f"{v:.0%}" for v in valores], textposition="outside",
                           cliponaxis=False, hovertemplate="%{y}: %{x:.1%}<extra></extra>"))
    fig.update_xaxes(range=[0, 1.15], tickformat=".0%", showticklabels=False)
    fig.update_traces(marker_line_width=0)
    return estilo_grafico(fig, alto=40 + 34 * len(items), leyenda=False).update_layout(
        margin=dict(l=8, r=8, t=8, b=8), bargap=0.35)


def grafico_vender_vs_quemar(r):
    nombres = [f"Vender: {MERMAS[r['clase']]['producto']}", "Quemar en el horno"]
    valores = [r["ingreso_potencial"], r["valor_horno"]]
    fig = go.Figure(go.Bar(x=valores, y=nombres, orientation="h",
                           marker_color=["#3F7A1C", "#B7791F"],
                           text=[soles(v) for v in valores], textposition="outside",
                           hovertemplate="%{y}: S/ %{x:,.2f}<extra></extra>"))
    fig.update_xaxes(range=[0, max(valores + [1]) * 1.35], showticklabels=False)
    fig.update_yaxes(autorange="reversed")
    return estilo_grafico(fig, alto=130, leyenda=False).update_layout(margin=dict(l=8, r=8, t=8, b=8),
                                                                      bargap=0.4)


def ficha_trazabilidad(reg, datos):
    frec = reg.get("frecuencia_30_dias", {})
    filas = [
        ("N.° de registro", f"ECO-{reg['id_registro']:05d}"),
        ("Fecha y hora", datetime.now().strftime("%d/%m/%Y %H:%M")),
        ("Empresa", f"{EMPRESA} · {PLANTA}"),
        ("Cadena de Custodia FSC", f"{CERTIFICADO_FSC} · lote {datos.get('lote') or 'sin lote'}"),
        ("Etapa · especie", f"{datos.get('etapa') or '-'} · {datos.get('especie') or '-'}"),
        ("Material", reg["nombre"]),
        ("Características", f"Humedad {datos.get('humedad', 0):.0f} % · "
                            f"{reg['kg_aprovechables'] / reg['kg']:.0%} aprovechable" if reg["kg"] else "-"),
        ("Cantidad", f"{reg['kg']:,.1f} kg ({reg['kg_aprovechables']:,.1f} kg aprovechables)"),
        ("Frecuencia (30 días)", f"{frec.get('registros', 0)} pesajes · {frec.get('kg', 0):,.0f} kg · "
                                 f"{frec.get('dias_con_registro', 0)} días con registro"),
        ("Destino", f"{reg['destino']} → {reg['producto']}"),
        ("Cliente", reg.get("cliente") or "-"),
        ("Valor", f"Ingreso potencial {soles(reg['ingreso_potencial'])} · "
                  f"costo de oportunidad del horno {soles(reg['costo_oportunidad'])}"),
        ("Clasificación", ("Confirmada por operario" if reg.get("confirmado") else "Automática por IA")
                          + f" · {datos.get('operario') or 'operario sin nombre'}"),
    ]
    return filas


with pest_registro:
    st.session_state.setdefault("analisis", None)
    st.session_state.setdefault("registro", None)
    st.session_state.setdefault("n", 0)
    a = st.session_state["analisis"]
    reg = st.session_state["registro"]
    paso = 5 if reg else 3 if a else 0
    st.markdown(pasos_html(paso), unsafe_allow_html=True)

    izq, der = st.columns([1, 1.35], gap="large")

    # ----- Formulario -----
    with izq:
        with tarjeta():
            st.markdown('<div class="eco-titulo">1 · Etapa del proceso</div>', unsafe_allow_html=True)
            etapa = st.segmented_control("Etapa", list(ETAPAS) + ["Otra"], default="Reaserrío",
                                         key="etapa", label_visibility="collapsed")
            if etapa in ETAPAS:
                st.caption("Merma esperada: " + ", ".join(nombre(c) for c in ETAPAS[etapa]))

            st.markdown('<div class="eco-titulo" style="margin-top:10px">2 · Foto de la merma en la balanza</div>',
                        unsafe_allow_html=True)
            origen = st.segmented_control("Origen", ["Subir foto", "Tomar foto"], default="Subir foto",
                                          key="origen", label_visibility="collapsed")
            if origen == "Tomar foto":
                foto = st.camera_input("Cámara", label_visibility="collapsed", key=f"cam{st.session_state.n}")
            else:
                foto = st.file_uploader("Foto", type=["jpg", "jpeg", "png", "webp"],
                                        label_visibility="collapsed", key=f"up{st.session_state.n}")
            if foto:
                st.image(foto, width="stretch")

            st.markdown('<div class="eco-titulo" style="margin-top:10px">3 · Datos del pesaje</div>',
                        unsafe_allow_html=True)
            c1, c2 = st.columns(2)
            kg = c1.number_input("Peso en balanza (kg)", min_value=0.0, value=150.0, step=5.0)
            humedad = c2.number_input("Humedad (%)", min_value=0.0, max_value=100.0, value=12.0, step=1.0)
            c3, c4 = st.columns(2)
            especie = c3.selectbox("Especie de madera", ESPECIES)
            lote = c4.text_input("Lote / guía FSC", placeholder="Ej. L-1126-1")
            operario = st.text_input("Operario", placeholder="Nombre de quien pesa")

            if st.button("🔍  Analizar con IA", type="primary", width="stretch", disabled=foto is None):
                contenido = foto.getvalue()
                datos = {"kg": kg, "etapa": None if etapa == "Otra" else etapa, "humedad": humedad,
                         "especie": especie, "lote": lote.strip(), "operario": operario.strip()}
                with st.spinner("La IA está revisando la foto…"):
                    try:
                        r, via = analizar(contenido, getattr(foto, "name", "camara.jpg") or "camara.jpg",
                                          getattr(foto, "type", "image/jpeg") or "image/jpeg", datos)
                    except Exception as e:
                        st.error(f"No se pudo analizar la foto: {e}")
                        st.stop()
                st.session_state["analisis"] = {"r": r, "via": via, "datos": datos,
                                                "archivo": getattr(foto, "name", "camara.jpg"),
                                                "id": hashlib.md5(contenido).hexdigest()[:8]}
                st.session_state["registro"] = None
                st.rerun()

    # ----- Resultado -----
    with der:
        if not a:
            st.markdown("""<div class="eco-vacio"><b>Sube o toma una foto de la merma</b>
                Elige la etapa, registra el peso y pulsa <i>Analizar con IA</i>.<br>
                ECOSPHERE identifica si es corteza, aserrín, viruta o recortes, calcula cuánto vale
                y recomienda su mejor destino.</div>""", unsafe_allow_html=True)
        else:
            r, datos = a["r"], a["datos"]
            k = a["id"]

            # 3. Lo que ve la IA
            with tarjeta():
                c1, c2 = st.columns([1.1, 1])
                with c1:
                    st.markdown('<div class="eco-titulo">La IA identificó</div>', unsafe_allow_html=True)
                    st.markdown(f'<div class="eco-clase">{nombre(r["clase"])}</div>', unsafe_allow_html=True)
                    if r["confianza"] >= UMBRAL_CONFIANZA:
                        st.badge(f"Confianza {r['confianza']:.0%} · alta", icon="✅", color="green")
                    else:
                        st.badge(f"Confianza {r['confianza']:.0%} · requiere revisión", icon="⚠️", color="orange")
                    st.markdown(barra_confianza(r["confianza"]), unsafe_allow_html=True)
                    st.caption(f"Analizado con: {a['via']}")
                with c2:
                    st.markdown('<div class="eco-titulo">Probabilidad por tipo</div>', unsafe_allow_html=True)
                    st.plotly_chart(grafico_probabilidades(r["probabilidades"], r["clase"]), width="stretch",
                                    config={"displayModeBar": False})

            # 4. Confirmación del operario
            with tarjeta():
                st.markdown('<div class="eco-titulo">4 · Confirmación del operario</div>', unsafe_allow_html=True)
                opciones = list(MERMAS)
                c1, c2 = st.columns([1.3, 1])
                clase_sel = c1.selectbox("Tipo de merma", opciones, index=opciones.index(r["clase"]),
                                         format_func=nombre, key=f"sel{k}",
                                         help="Si la IA se equivocó, elige el tipo correcto. "
                                              "Si viene revuelta o sucia, elige «Merma mezclada o sucia».")
                corregido = clase_sel != r["clase"]
                confirmado = c2.checkbox("Revisé la foto y confirmo el tipo", value=corregido,
                                         disabled=corregido, key=f"conf{k}")
                confirmado = confirmado or corregido
                if r["confianza"] < UMBRAL_CONFIANZA and not confirmado:
                    st.warning("La IA no está segura. Mira la foto y confirma o corrige el tipo antes de decidir.")
                elif corregido:
                    st.info(f"Corregido por el operario: {nombre(r['clase'])} → {nombre(clase_sel)}. "
                            "Esta corrección sirve para reentrenar la IA.")

            dec = recomendar(clase_sel, r["confianza"], datos["kg"], humedad=datos["humedad"],
                             etapa=datos["etapa"], confirmado=confirmado, clase_ia=r["clase"])

            # 5. Destino y valor
            with tarjeta():
                st.markdown('<div class="eco-titulo">5 · Destino recomendado</div>', unsafe_allow_html=True)
                color = COLOR_DESTINO.get(dec["destino"], VERDE)
                st.markdown(f"""<div class="eco-destino" style="background:{color}">
                    <div class="d1">{ICONO_DESTINO.get(dec['destino'], '')} {dec['destino']}</div>
                    <div class="d2">{dec['producto']}</div>
                    <div class="d3">{"Cliente: " + dec['cliente'] if not dec['revision_manual'] else
                      "Si se confirma " + nombre(clase_sel) + ": " + MERMAS[clase_sel]['producto']
                      + " para " + MERMAS[clase_sel]['cliente']}</div></div>""", unsafe_allow_html=True)

                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Aprovechable", f"{dec['kg_aprovechables']:,.0f} kg",
                          f"{MERMAS[clase_sel]['aprovechable']:.0%} del peso", delta_color="off")
                m2.metric("Ingreso potencial", soles(dec["ingreso_potencial"]))
                m3.metric("Valor en el horno", soles(dec["valor_horno"]))
                m4.metric("Ganancia vs. horno", soles(dec["costo_oportunidad"]),
                          "vender conviene" if dec["costo_oportunidad"] > 0 else "horno conviene",
                          delta_color="normal" if dec["costo_oportunidad"] > 0 else "inverse",
                          help="Costo de oportunidad del horno: ingreso por vender − combustible "
                               "que se ahorra quemándola.")
                st.plotly_chart(grafico_vender_vs_quemar(dec), width="stretch", config={"displayModeBar": False})

                c1, c2 = st.columns(2)
                with c1:
                    st.markdown('<div class="eco-titulo">Condiciones antes de vender</div>', unsafe_allow_html=True)
                    st.markdown("".join(f'<div class="eco-req"><span class="eco-caja"></span>{q}</div>'
                                        for q in dec["requisitos"]), unsafe_allow_html=True)
                with c2:
                    st.markdown('<div class="eco-titulo">Alertas</div>', unsafe_allow_html=True)
                    avisos = list(dec["alertas"][1:]) if len(dec["alertas"]) > 1 else []
                    if datos["etapa"] and datos["etapa"] != MERMAS[clase_sel]["etapa_origen"] and clase_sel != "mezclado":
                        avisos.append(f"{nombre(clase_sel)} suele salir de {MERMAS[clase_sel]['etapa_origen']}, "
                                      f"no de {datos['etapa']}. Revisa el registro.")
                    if not avisos:
                        st.caption("Sin alertas.")
                    for av in avisos:
                        st.warning(av, icon="⚠️")

                with st.expander("Cómo se calculó (detalle de la lógica)"):
                    for p in dec["detalle"]:
                        st.write(p)

            # 6. Registro y ficha
            with tarjeta():
                st.markdown('<div class="eco-titulo">6 · Registro y trazabilidad FSC</div>', unsafe_allow_html=True)
                if not reg:
                    st.caption("Al registrar, el pesaje entra al historial, al tablero BI y a la ficha de "
                               "material de descarte (DS 001-2022-MINAM: material, características, cantidad "
                               "y frecuencia).")
                    if st.button("💾  Registrar pesaje", type="primary", width="stretch", key=f"reg{k}"):
                        payload = {"clase": clase_sel, "clase_ia": r["clase"], "confianza": r["confianza"],
                                   "kg": datos["kg"], "etapa": datos["etapa"], "humedad": datos["humedad"],
                                   "especie": datos["especie"], "lote": datos["lote"] or None,
                                   "operario": datos["operario"] or None, "archivo": a["archivo"],
                                   "confirmado": confirmado}
                        try:
                            st.session_state["registro"] = registrar(payload)
                        except Exception as e:
                            st.error(f"No se pudo registrar: {e}")
                            st.stop()
                        st.toast("Pesaje registrado", icon="✅")
                        st.rerun()
                else:
                    st.success(f"Registrado como ECO-{reg['id_registro']:05d}")
                    filas = ficha_trazabilidad(reg, datos)
                    st.markdown('<table class="eco-ficha">' +
                                "".join(f"<tr><td>{a_}</td><td>{b_}</td></tr>" for a_, b_ in filas) +
                                "</table>", unsafe_allow_html=True)
                    c1, c2 = st.columns(2)
                    c1.download_button("⬇️  Descargar ficha (CSV)",
                                       pd.DataFrame(filas, columns=["Campo", "Valor"]).to_csv(index=False)
                                       .encode("utf-8-sig"),
                                       file_name=f"ficha_ECO-{reg['id_registro']:05d}.csv", mime="text/csv",
                                       width="stretch")
                    if c2.button("➕  Nuevo pesaje", width="stretch"):
                        st.session_state["analisis"] = None
                        st.session_state["registro"] = None
                        st.session_state["n"] += 1
                        st.rerun()

    # Pesajes de hoy
    if not hoy.empty:
        st.markdown("#### Pesajes de hoy")
        st.dataframe(hoy[["fecha", "etapa", "nombre", "kg", "destino", "ingreso_potencial", "operario"]]
                     .rename(columns={"fecha": "Hora", "etapa": "Etapa", "nombre": "Merma", "kg": "kg",
                                      "destino": "Destino", "ingreso_potencial": "Ingreso potencial (S/)",
                                      "operario": "Operario"}),
                     hide_index=True, width="stretch",
                     column_config={"Hora": st.column_config.DatetimeColumn(format="HH:mm")})


# ======================================================================
# 2. TABLERO BI
# ======================================================================
with pest_tablero:
    df = cargar_historial()
    if df.empty:
        st.info("Todavía no hay registros. Registra pesajes o carga datos de prueba con: python datos_demo.py")
    else:
        if df["demo"].any():
            st.warning("El historial incluye DATOS SIMULADOS de demostración. "
                       "Bórralos con `python datos_demo.py --borrar` antes de usar cifras reales.", icon="ℹ️")
        f1, f2, f3 = st.columns([2, 2, 1.2])
        dias = sorted(df["dia"].unique())
        rango = f1.select_slider("Periodo", options=dias, value=(dias[0], dias[-1]))
        tipos = f2.multiselect("Tipo de merma", [n for n in ORDEN_MERMAS if n in df["nombre"].unique()],
                               default=[n for n in ORDEN_MERMAS if n in df["nombre"].unique()])
        etapas_sel = f3.multiselect("Etapa", sorted(df["etapa"].dropna().unique()),
                                    default=sorted(df["etapa"].dropna().unique()))
        df = df[(df["dia"] >= rango[0]) & (df["dia"] <= rango[1]) & (df["nombre"].isin(tipos))
                & (df["etapa"].isin(etapas_sel))]

        vend = df[df["destino"] == "Vender o transformar"]
        no_vend = df[df["destino"] != "Vender o transformar"]
        kg_total = df["kg"].sum()
        k = st.columns(5)
        k[0].metric("Merma registrada", f"{kg_total:,.0f} kg", f"{len(df)} pesajes", delta_color="off")
        k[1].metric("Aprovechamiento", f"{100 * vend['kg'].sum() / kg_total:.1f} %" if kg_total else "—",
                    help="(kg con destino de venta ÷ kg generados) × 100")
        k[2].metric("Merma no aprovechada", f"{100 * no_vend['kg'].sum() / kg_total:.1f} %" if kg_total else "—",
                    help="(kg sin destino de venta ÷ kg generados) × 100")
        k[3].metric("Ingreso potencial", f"S/ {vend['ingreso_potencial'].sum():,.0f}",
                    help="kg × % aprovechable × precio por kg, de la merma con destino de venta")
        k[4].metric("Ganancia frente al horno", f"S/ {vend['costo_oportunidad'].sum():,.0f}",
                    help="Ingreso por vender − combustible que se ahorraría quemándola")

        g1, g2 = st.columns(2)
        por_etapa = df.groupby(["etapa", "nombre"], as_index=False)["kg"].sum()
        fig = go.Figure()
        for n in ORDEN_MERMAS:
            sub = por_etapa[por_etapa["nombre"] == n]
            if not sub.empty:
                fig.add_bar(x=sub["etapa"], y=sub["kg"], name=n, marker_color=COLOR_MERMA[n],
                            marker_line_color="white", marker_line_width=2,
                            hovertemplate=f"{n}<br>%{{x}}: %{{y:,.0f}} kg<extra></extra>")
        fig.update_layout(barmode="stack", title="Merma por etapa del proceso (kg)")
        g1.plotly_chart(estilo_grafico(fig), width="stretch")

        por_destino = df.groupby("destino", as_index=False)["kg"].sum().sort_values("kg", ascending=False)
        fig = go.Figure(go.Pie(labels=por_destino["destino"], values=por_destino["kg"], hole=0.6, sort=False,
                               marker=dict(colors=[COLOR_DESTINO.get(d, "#999") for d in por_destino["destino"]],
                                           line=dict(color="white", width=2)),
                               textinfo="percent", textposition="outside",
                               hovertemplate="%{label}: %{value:,.0f} kg<extra></extra>"))
        fig.update_layout(title="¿A dónde va la merma? (kg)")
        g2.plotly_chart(estilo_grafico(fig), width="stretch")

        g3, g4 = st.columns(2)
        diario = vend.groupby("dia", as_index=False)["ingreso_potencial"].sum()
        fig = go.Figure(go.Scatter(x=diario["dia"], y=diario["ingreso_potencial"], mode="lines+markers",
                                   line=dict(color="#3F7A1C", width=2), marker=dict(size=8),
                                   hovertemplate="%{x|%d/%m}: S/ %{y:,.0f}<extra></extra>"))
        fig.update_layout(title="Ingreso potencial por día (S/)", hovermode="x unified")
        g3.plotly_chart(estilo_grafico(fig, leyenda=False), width="stretch")

        por_tipo = df.groupby("nombre", as_index=False).agg(kg=("kg", "sum"),
                                                              ingreso=("ingreso_potencial", "sum"))
        por_tipo = por_tipo.sort_values("kg")
        fig = go.Figure(go.Bar(x=por_tipo["kg"], y=por_tipo["nombre"], orientation="h",
                               marker_color=[COLOR_MERMA.get(n, "#999") for n in por_tipo["nombre"]],
                               text=[f"{v:,.0f} kg" for v in por_tipo["kg"]], textposition="outside",
                               hovertemplate="%{y}: %{x:,.0f} kg<extra></extra>"))
        fig.update_xaxes(range=[0, por_tipo["kg"].max() * 1.25 if len(por_tipo) else 1])
        fig.update_layout(title="Merma por tipo (kg)")
        g4.plotly_chart(estilo_grafico(fig, leyenda=False), width="stretch")

        if "especie" in df and df["especie"].notna().any():
            por_esp = df.groupby(["especie", "nombre"], as_index=False)["kg"].sum()
            fig = go.Figure()
            for n in ORDEN_MERMAS:
                sub = por_esp[por_esp["nombre"] == n]
                if not sub.empty:
                    fig.add_bar(x=sub["especie"], y=sub["kg"], name=n, marker_color=COLOR_MERMA[n],
                                marker_line_color="white", marker_line_width=2,
                                hovertemplate=f"{n}<br>%{{x}}: %{{y:,.0f}} kg<extra></extra>")
            fig.update_layout(barmode="stack", title="Merma por especie de madera (kg)")
            st.plotly_chart(estilo_grafico(fig, alto=280), width="stretch")

        st.markdown("#### Historial")
        cols = ["fecha", "etapa", "especie", "lote", "nombre", "confianza", "confirmado", "kg", "destino",
                "producto", "ingreso_potencial", "costo_oportunidad", "operario"]
        tabla = df[[c for c in cols if c in df]]
        st.dataframe(tabla, width="stretch", hide_index=True, column_config={
            "fecha": st.column_config.DatetimeColumn("Fecha", format="DD/MM HH:mm"),
            "confianza": st.column_config.ProgressColumn("Confianza IA", format="percent", min_value=0, max_value=1),
            "confirmado": st.column_config.CheckboxColumn("Confirmado"),
            "ingreso_potencial": st.column_config.NumberColumn("Ingreso (S/)", format="%.2f"),
            "costo_oportunidad": st.column_config.NumberColumn("Costo oport. (S/)", format="%.2f"),
        })
        st.download_button("⬇️  Descargar reporte (CSV para Excel o Power BI)",
                           tabla.to_csv(index=False).encode("utf-8-sig"),
                           file_name="reporte_ecosphere.csv", mime="text/csv")


# ======================================================================
# 3. PROYECCIÓN Y ALERTAS
# ======================================================================
with pest_proyeccion:
    df = cargar_historial()
    if df.empty or df["dia"].nunique() < 7:
        st.info("Se necesitan al menos 7 días de pesajes para proyectar la generación y detectar anomalías.")
    else:
        st.caption("La IA proyecta cuántos kilos saldrán la próxima semana para prometer a los clientes "
                   "suministro estable, y alerta cuando una etapa genera más merma de lo normal. "
                   "Versión inicial: promedio y tendencia de las últimas semanas; mejora con más historial.")
        diario = df.groupby(["dia", "nombre"], as_index=False)["kg"].sum()
        diario["dia"] = pd.to_datetime(diario["dia"])
        ultimo = diario["dia"].max()
        filas_proy = []
        fig = go.Figure()
        for n in ORDEN_MERMAS:
            sub = diario[diario["nombre"] == n].set_index("dia")["kg"]
            if sub.empty:
                continue
            serie = sub.resample("D").sum()
            serie = serie[serie.index.day_of_week != 6]  # la planta no opera domingos
            semanal = serie.rolling(6, min_periods=3).sum()
            fig.add_scatter(x=semanal.index, y=semanal.values, name=n, mode="lines",
                            line=dict(color=COLOR_MERMA[n], width=2),
                            hovertemplate=f"{n}<br>%{{x|%d/%m}}: %{{y:,.0f}} kg/semana<extra></extra>")
            prom_dia = serie.tail(12).mean()
            tend = (serie.tail(6).mean() - serie.tail(12).head(6).mean()) if len(serie) >= 12 else 0
            proy = max(0.0, (prom_dia + tend / 2) * 6)
            fig.add_scatter(x=[semanal.index[-1], ultimo + timedelta(days=7)], y=[semanal.iloc[-1], proy],
                            mode="lines+markers", line=dict(color=COLOR_MERMA[n], width=2, dash="dot"),
                            marker=dict(size=8), showlegend=False,
                            hovertemplate=f"{n} (proyección)<br>%{{y:,.0f}} kg/semana<extra></extra>")
            info = next(v for v in MERMAS.values() if v["nombre"] == n)
            filas_proy.append({"Merma": n, "Proyección próxima semana (kg)": round(proy),
                               "Aprovechable (kg)": round(proy * info["aprovechable"]),
                               "Producto": info["producto"],
                               "Ingreso potencial (S/)": 0.0 if info["nombre"] == MERMAS["mezclado"]["nombre"]
                               else round(proy * info["aprovechable"] * info["precio_kg"], 2)})
        fig.update_layout(title="Generación semanal por tipo (kg, suma de 6 días) · punteado = proyección",
                          hovermode="x unified")
        st.plotly_chart(estilo_grafico(fig, alto=340), width="stretch")
        proy = pd.DataFrame(filas_proy)
        c1, c2 = st.columns([1.6, 1])
        c1.markdown("#### Oferta comprometible la próxima semana")
        c1.dataframe(proy, hide_index=True, width="stretch")
        c2.metric("Ingreso potencial proyectado", f"S/ {proy['Ingreso potencial (S/)'].sum():,.0f}",
                  "próxima semana", delta_color="off")
        c2.metric("Merma proyectada", f"{proy['Proyección próxima semana (kg)'].sum():,.0f} kg", delta_color="off")

        st.markdown("#### Alertas de anomalía por etapa")
        por_dia_etapa = df.groupby(["etapa", "dia"], as_index=False)["kg"].sum()
        alertas = []
        for et, sub in por_dia_etapa.groupby("etapa"):
            media, desv = sub["kg"].mean(), sub["kg"].std()
            if not desv or pd.isna(desv):
                continue
            for _, f in sub[sub["kg"] > media + 2 * desv].iterrows():
                alertas.append({"Fecha": f["dia"], "Etapa": et, "Merma del día (kg)": round(f["kg"]),
                                "Normal (kg)": round(media), "Exceso": f"+{(f['kg'] / media - 1):.0%}"})
        if alertas:
            st.dataframe(pd.DataFrame(alertas).sort_values("Fecha", ascending=False), hide_index=True,
                         width="stretch")
            st.caption("Se marca un día cuando la merma de una etapa supera su promedio + 2 desviaciones: "
                       "posible pérdida de rendimiento de la madera.")
        else:
            st.success("Sin anomalías: ninguna etapa superó su promedio + 2 desviaciones en el periodo.")


# ======================================================================
# 4. MODELO DE IA
# ======================================================================
with pest_modelo:
    if not RUTA_METRICAS.exists():
        st.info("Aún no hay métricas. Entrena el modelo con: python entrenar.py")
    else:
        m = json.loads(RUTA_METRICAS.read_text(encoding="utf-8"))
        ruta_cv = CARPETA_MODELO / "validacion_cruzada.json"
        cv = json.loads(ruta_cv.read_text(encoding="utf-8")) if ruta_cv.exists() else None
        conteo = {nombre(p.name): sum(1 for f in p.iterdir() if f.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"})
                  for p in sorted(CARPETA_DATASET.iterdir()) if p.is_dir()}
        k = st.columns(4)
        if cv:
            k[0].metric("Exactitud (validación cruzada)", f"{cv['exactitud_promedio']:.0%}",
                        f"± {cv['desviacion']:.0%} entre {cv['vueltas']} vueltas", delta_color="off",
                        help="Cada foto se probó una vez con un modelo que no la vio al entrenar.")
            k[1].metric("Fotos evaluadas", cv["fotos"], f"{cv['aciertos']} aciertos", delta_color="off")
        k[2].metric("Exactitud en grupo de prueba", f"{m['exactitud']:.0%}", f"{m['fotos_prueba']} fotos",
                    delta_color="off")
        k[3].metric("Fotos de entrenamiento", sum(v for n, v in conteo.items() if v >= 10))
        st.caption(m["nota"] + f" Evaluado el {m['fecha'][:10]}. "
                   "Fotos públicas con licencia libre (créditos en dataset/CREDITOS_FOTOS_WEB.csv). "
                   "La precisión en planta se medirá con fotos de Matthei.")
        c1, c2 = st.columns([1, 1.2])
        with c1:
            st.markdown("#### Precisión por tipo")
            pc = pd.DataFrame(m["por_clase"]).T.rename(index=nombre)
            pc = pc.rename(columns={"fotos_prueba": "Fotos de prueba", "precision": "Precisión",
                                    "sensibilidad": "Sensibilidad", "f1": "F1"})
            if cv:
                mat = cv["matriz"]
                pc["Val. cruzada"] = [
                    mat[cv["clases"].index(c)][cv["clases"].index(c)] / max(sum(mat[cv["clases"].index(c)]), 1)
                    if c in cv["clases"] else None
                    for c in [next((k for k in MERMAS if nombre(k) == n), n) for n in pc.index]]
            st.dataframe(pc, width="stretch", column_config={
                c: st.column_config.NumberColumn(format="percent") for c in
                ["Precisión", "Sensibilidad", "F1", "Val. cruzada"]})
            st.markdown("#### Fotos por tipo")
            st.dataframe(pd.DataFrame({"Fotos": {n: v for n, v in conteo.items() if v > 0}}), width="stretch")
            st.caption("«Merma mezclada o sucia» no se entrena: la marca el operario al confirmar.")
        with c2:
            if RUTA_MATRIZ.exists():
                st.markdown("#### Matriz de confusión")
                st.image(str(RUTA_MATRIZ), width="stretch")
