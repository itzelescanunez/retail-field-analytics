import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app.auth import check_password
check_password()

import streamlit as st
import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import date
from config import CLIENTES_SELL_OUT, parquet
from etl.normalizacion import sql_normalizar_cadena
from kpis import sell_out as k
import io

st.set_page_config(page_title="Sell Out", layout="wide")

st.markdown("""
<style>
    .metric-card { background:#ffffff; border:1px solid #E2E4E9; border-radius:12px; padding:20px; text-align:center; }
    .metric-value { font-size:2rem; font-weight:700; margin:0; color:#1A1D23; }
    .metric-label { font-size:0.75rem; color:#6B7280; text-transform:uppercase; letter-spacing:0.08em; margin:0; }
    .section-title { font-size:1.1rem; font-weight:600; color:#1A1D23; border-left:4px solid #0057FF; padding-left:10px; margin-bottom:16px; }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────
# CONEXIÓN — usa parquets condensados
# ─────────────────────────────────────────
@st.cache_resource
def get_con():
    con = duckdb.connect()
    # Agregado mensual: evita escanear el detalle por tienda en cada consulta
    con.execute(f"CREATE OR REPLACE VIEW sell_out    AS SELECT * FROM read_parquet('{parquet('sell_out_mes', 'sell_out')}')")
    con.execute(f"CREATE OR REPLACE VIEW producto    AS SELECT * FROM read_parquet('{parquet('producto', 'sell_out')}')")
    con.execute(f"CREATE OR REPLACE VIEW canal       AS SELECT * FROM read_parquet('{parquet('canal', 'sell_out')}')")
    con.execute(f"CREATE OR REPLACE VIEW cadena_cat  AS SELECT * FROM read_parquet('{parquet('cadena', 'global')}')")
    return con

con = get_con()

# ─────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────
st.sidebar.title("Sell Out")

cliente_sel = st.sidebar.selectbox("Cliente", list(CLIENTES_SELL_OUT.values()))
cliente_id  = {v: k for k, v in CLIENTES_SELL_OUT.items()}[cliente_sel]

@st.cache_data(ttl=600)
def ultimo_mes_datos(cliente_id):
    row = con.execute("""
                      SELECT MAX(anio * 100 + mes) AS ym
                      FROM sell_out WHERE cliente_id = ?
                      """, [cliente_id]).fetchone()
    if row and row[0]:
        return date(int(row[0]) // 100, int(row[0]) % 100, 1)
    return date.today().replace(day=1)

ultima     = ultimo_mes_datos(cliente_id)
inicio_def = ultima.replace(month=1)  # inicio del mismo año

anios_disp = list(range(con.execute("SELECT MIN(anio) FROM sell_out").fetchone()[0], ultima.year + 1))
anio_ini   = st.sidebar.selectbox("Año inicio", anios_disp, index=len(anios_disp)-1)
mes_ini    = st.sidebar.selectbox("Mes inicio", list(range(1, 13)), index=0)
anio_fin   = st.sidebar.selectbox("Año fin", anios_disp, index=len(anios_disp)-1)
mes_fin    = st.sidebar.selectbox("Mes fin", list(range(1, 13)), index=ultima.month - 1)

@st.cache_data(ttl=600)
def cargar_canales(cliente_id):
    return con.execute("""
                       SELECT DISTINCT c.nombre
                       FROM sell_out s
                                JOIN canal c ON c.id = s.canal_id
                       WHERE s.cliente_id = ?
                       ORDER BY c.nombre
                       """, [cliente_id]).df()

canales_disp = ["Todos"] + cargar_canales(cliente_id)["nombre"].tolist()
canal_sel    = st.sidebar.selectbox("Canal", canales_disp)

def metric_card(col, label, value, color="#1A1D23"):
    col.markdown(f"""
    <div class="metric-card">
        <p class="metric-label">{label}</p>
        <p class="metric-value" style="color:{color}">{value}</p>
    </div>
    """, unsafe_allow_html=True)

# ─────────────────────────────────────────
# CARGA — agregado mensual con sus catálogos
# ─────────────────────────────────────────
@st.cache_data(ttl=300)
def cargar_sell_out(cliente_id):
    return con.execute(f"""
        SELECT s.anio, s.mes, s.producto_id, s.monto, s.piezas, s.pdvs,
               COALESCE(p.nombre, 'Sin nombre')     AS producto,
               p.marca,
               COALESCE(c.nombre, 'Sin canal')      AS canal,
               COALESCE(c.segmento, 'Sin segmento') AS segmento,
               {sql_normalizar_cadena("cad.nombre")} AS cadena
        FROM sell_out s
        LEFT JOIN producto   p   ON p.id   = s.producto_id
        LEFT JOIN canal      c   ON c.id   = s.canal_id
        LEFT JOIN cadena_cat cad ON cad.id = s.cadena_id
        WHERE s.cliente_id = ?
    """, [cliente_id]).df()

# ─────────────────────────────────────────
# RENDER
# ─────────────────────────────────────────
st.title("📦 Sell Out")
st.caption(f"{cliente_sel}  ·  {mes_ini}/{anio_ini} — {mes_fin}/{anio_fin}"
           + (f"  ·  Canal: {canal_sel}" if canal_sel != "Todos" else ""))
st.divider()

with st.spinner("Cargando datos..."):
    df_cliente = cargar_sell_out(cliente_id)

# El reparto por canal y el comparativo anual usan sus propios recortes
df_periodo_total = k.filtrar_periodo(df_cliente, (anio_ini, mes_ini), (anio_fin, mes_fin))
if canal_sel != "Todos":
    df_cliente = df_cliente[df_cliente["canal"] == canal_sel]
df_periodo = k.filtrar_periodo(df_cliente, (anio_ini, mes_ini), (anio_fin, mes_fin))
kpis = k.kpi_sell_out_mes(df_periodo)

col1, col2, col3, col4, col5 = st.columns(5)
metric_card(col1, "Monto total",       f"${kpis['monto']:,}")
metric_card(col2, "Piezas vendidas",   f"{kpis['piezas']:,}")
metric_card(col3, "PDV × producto",    f"{kpis['pdv_producto']:,}")
metric_card(col4, "Productos activos", f"{kpis['productos']:,}")
metric_card(col5, "Monto / PDV × prod", f"${kpis['monto_por_pdv']:,}")

st.divider()

# Tendencia
st.markdown('<p class="section-title">Tendencia mensual</p>', unsafe_allow_html=True)
df_tend = k.tendencia_mes(df_periodo)

if not df_tend.empty:
    tab1, tab2, tab3 = st.tabs(["Monto", "Piezas", "PDV × producto"])
    with tab1:
        fig = px.bar(df_tend, x="periodo", y="monto", color_discrete_sequence=["#0057FF"])
        fig.update_layout(xaxis_title="", yaxis_title="$", height=350, xaxis_tickangle=-45)
        st.plotly_chart(fig, width="stretch")
    with tab2:
        fig = px.bar(df_tend, x="periodo", y="piezas", color_discrete_sequence=["#7C3AED"])
        fig.update_layout(xaxis_title="", yaxis_title="Piezas", height=350, xaxis_tickangle=-45)
        st.plotly_chart(fig, width="stretch")
    with tab3:
        fig = px.line(df_tend, x="periodo", y="pdv", markers=True)
        fig.update_traces(line_color="#0057FF")
        fig.update_layout(xaxis_title="", yaxis_title="PDV", height=350, xaxis_tickangle=-45)
        st.plotly_chart(fig, width="stretch")

st.divider()

# Rankings
st.markdown('<p class="section-title">Ranking</p>', unsafe_allow_html=True)
df_prod   = k.ranking_por(df_periodo, ["producto", "marca"], n=15)
df_cadena = k.ranking_por(df_periodo, "cadena", n=15)
df_canal  = k.ranking_por(df_periodo_total, ["canal", "segmento"])

col1, col2 = st.columns(2)
with col1:
    fig = px.bar(df_prod, x="monto_total", y="producto", orientation="h",
                 color_discrete_sequence=["#0057FF"])
    fig.update_layout(xaxis_title="$", yaxis_title="", height=420, yaxis=dict(autorange="reversed"))
    st.plotly_chart(fig, width="stretch")
with col2:
    fig = px.bar(df_cadena, x="monto_total", y="cadena", orientation="h",
                 color_discrete_sequence=["#7C3AED"])
    fig.update_layout(xaxis_title="$", yaxis_title="", height=420, yaxis=dict(autorange="reversed"))
    st.plotly_chart(fig, width="stretch")

st.divider()

# Canal
st.markdown('<p class="section-title">Distribución por canal</p>', unsafe_allow_html=True)
if not df_canal.empty:
    col1, col2 = st.columns(2)
    with col1:
        fig = go.Figure(go.Pie(labels=df_canal["canal"], values=df_canal["monto_total"],
                               hole=0.5, textinfo="label+percent"))
        fig.update_layout(title="Por canal (monto)", height=350, showlegend=False)
        st.plotly_chart(fig, width="stretch")
    with col2:
        fig = px.bar(df_canal, x="canal", y="piezas_total", color_discrete_sequence=["#7C3AED"])
        fig.update_layout(title="Por canal (piezas)", xaxis_title="", yaxis_title="Piezas", height=350)
        st.plotly_chart(fig, width="stretch")

st.divider()

# Comparativo anual
st.markdown('<p class="section-title">Comparativo mismo mes — histórico</p>', unsafe_allow_html=True)
df_comp = k.comparativo_anual(df_cliente, mes_fin)

if not df_comp.empty:
    fig = px.bar(df_comp, x="anio", y="monto", color_discrete_sequence=["#0057FF"], text="monto")
    fig.update_traces(texttemplate="$%{text:,.0f}", textposition="outside")
    fig.update_layout(xaxis_title="Año", xaxis_type="category", yaxis_title="$", height=350)
    st.plotly_chart(fig, width="stretch")

st.divider()

# Exportar
st.markdown('<p class="section-title">Exportar datos</p>', unsafe_allow_html=True)
if st.button("📥 Generar Excel"):
    with st.spinner("Generando archivo..."):
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            pd.DataFrame([{
                "Monto total": kpis["monto"],
                "Piezas vendidas": kpis["piezas"],
                "PDV x producto": kpis["pdv_producto"],
                "Productos activos": kpis["productos"],
                "Monto por PDV x producto": kpis["monto_por_pdv"],
            }]).to_excel(writer, sheet_name="KPIs", index=False)
            df_tend.to_excel(writer,   sheet_name="Tendencia",  index=False)
            df_prod.to_excel(writer,   sheet_name="Productos",  index=False)
            df_cadena.to_excel(writer, sheet_name="Cadenas",    index=False)
            df_canal.to_excel(writer,  sheet_name="Canales",    index=False)
            df_comp.to_excel(writer,   sheet_name="Comparativo anual", index=False)
        buffer.seek(0)
    st.download_button(
        "⬇️ Descargar Excel", data=buffer,
        file_name=f"sell_out_{cliente_sel}_{anio_ini}_{mes_ini}_{anio_fin}_{mes_fin}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
