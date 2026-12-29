import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app.auth import check_password
check_password()

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import duckdb
from config import parquet
from kpis import ejecucion as k

# ─────────────────────────────────────────
# CONFIGURACIÓN
# ─────────────────────────────────────────
st.set_page_config(
    page_title="Ejecución de Marca",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .metric-card {
        background: #ffffff;
        border: 1px solid #E2E4E9;
        border-radius: 12px;
        padding: 20px;
        text-align: center;
    }
    .metric-value { font-size: 2rem; font-weight: 700; margin: 0; }
    .metric-label { font-size: 0.75rem; color: #6B7280; text-transform: uppercase;
                    letter-spacing: 0.08em; margin: 0; }
    .section-title { font-size: 1.1rem; font-weight: 600; color: #1A1D23;
                     border-left: 4px solid #0057FF; padding-left: 10px; margin-bottom: 16px; }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────
# CONEXIÓN DUCKDB
# ─────────────────────────────────────────
@st.cache_resource
def get_con():
    con = duckdb.connect()
    con.execute(f"CREATE OR REPLACE VIEW v_reporte_marca_pdv  AS SELECT * FROM read_parquet('{parquet('reporte_marca_pdv', 'ejecucion')}')")
    con.execute(f"CREATE OR REPLACE VIEW v_detalle_venta_cero AS SELECT * FROM read_parquet('{parquet('venta_cero', 'ejecucion')}')")
    con.execute(f"CREATE OR REPLACE VIEW v_precios     AS SELECT * FROM read_parquet('{parquet('precios', 'ejecucion')}')")
    return con

con = get_con()

# ─────────────────────────────────────────
# CARGA DE DATOS
# ─────────────────────────────────────────
@st.cache_data(ttl=300)
def cargar_ejecucion(fecha_ini, fecha_fin, marca, cadena):
    filtros = f"fecha >= '{fecha_ini}' AND fecha <= '{fecha_fin}'"
    if marca != "Todas":
        filtros += f" AND marca = '{marca}'"
    if cadena != "Todas":
        filtros += f" AND cadena = '{cadena}'"
    return con.execute(f"""
        SELECT cadena, punto_venta, municipio, estado, marca,
               SUM(total_visitas)         AS total_visitas,
               SUM(cant_sku)              AS cant_sku,
               SUM(cumple_planograma)     AS cumple_planograma,
               SUM(cant_sku_agotados)     AS cant_sku_agotados,
               SUM(cant_sku_preagotados)  AS cant_sku_preagotados
        FROM v_reporte_marca_pdv
        WHERE {filtros}
        GROUP BY cadena, punto_venta, municipio, estado, marca
        ORDER BY cadena, punto_venta, marca
    """).df()

@st.cache_data(ttl=300)
def cargar_venta_cero(fecha_ini, fecha_fin, marca):
    filtros = f"fecha >= '{fecha_ini}' AND fecha <= '{fecha_fin}'"
    if marca != "Todas":
        filtros += f" AND marca = '{marca}'"
    return con.execute(f"""
        SELECT marca, producto, cadena, punto_venta, estado,
               inventario, ejecutada, fecha, promotor
        FROM v_detalle_venta_cero
        WHERE {filtros}
        ORDER BY marca, producto
    """).df()

@st.cache_data(ttl=300)
def cargar_precios(fecha_ini, fecha_fin, cadena):
    filtros = f"fecha >= '{fecha_ini}' AND fecha <= '{fecha_fin}'"
    if cadena != "Todas":
        filtros += f" AND cadena = '{cadena}'"
    return con.execute(f"""
        SELECT producto, categoria, cadena, precio,
               CAST(is_propio AS INTEGER) AS is_propio,
               fecha, promotor
        FROM v_precios
        WHERE {filtros}
        ORDER BY producto, cadena
    """).df()

@st.cache_data(ttl=600)
def cargar_filtros():
    marcas  = con.execute("SELECT DISTINCT marca  FROM v_reporte_marca_pdv WHERE marca  IS NOT NULL ORDER BY marca").df()
    cadenas = con.execute("SELECT DISTINCT cadena FROM v_reporte_marca_pdv WHERE cadena IS NOT NULL ORDER BY cadena").df()
    return ["Todas"] + marcas["marca"].tolist(), ["Todas"] + cadenas["cadena"].tolist()

# ─────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🛒 Ejecución de Marca")
    st.markdown("---")
    hoy = con.execute("SELECT MAX(fecha) FROM v_reporte_marca_pdv").fetchone()[0]
    fecha_ini = st.date_input("Fecha inicio", value=hoy.replace(day=1))
    fecha_fin = st.date_input("Fecha fin",    value=hoy)
    marcas_opts, cadenas_opts = cargar_filtros()
    marca_sel  = st.selectbox("Marca",  marcas_opts)
    cadena_sel = st.selectbox("Cadena", cadenas_opts)
    st.markdown("---")
    st.caption(f"Datos sintéticos · {hoy.year}")

fi, ff = str(fecha_ini), str(fecha_fin)

# ─────────────────────────────────────────
# TÍTULO
# ─────────────────────────────────────────
st.title("Ejecución de Marca — Alimentos Brisal")
st.caption(f"Periodo: {fi}  →  {ff}  |  Marca: {marca_sel}  |  Cadena: {cadena_sel}")

# ─────────────────────────────────────────
# CARGA
# ─────────────────────────────────────────
with st.spinner("Cargando datos..."):
    df_ejec = cargar_ejecucion(fi, ff, marca_sel, cadena_sel)
    df_cero = cargar_venta_cero(fi, ff, marca_sel)
    df_prec = cargar_precios(fi, ff, cadena_sel)

if df_ejec.empty:
    st.warning("Sin datos para el periodo y filtros seleccionados.")
    st.stop()

# ─────────────────────────────────────────
# KPIs GENERALES
# ─────────────────────────────────────────
st.markdown('<p class="section-title">KPIs generales</p>', unsafe_allow_html=True)

kpis = k.kpi_generales(df_ejec)

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("PDVs visitados",    f"{kpis['pdvs_unicos']:,}")
col2.metric("Total visitas",     f"{kpis['total_visitas']:,}")
col3.metric("% Planograma",      f"{kpis['pct_planograma']}%")
col4.metric("% SKU agotados",    f"{kpis['pct_agotados']}%",    delta=f"{kpis['total_agotados']:,} SKUs",    delta_color="inverse")
col5.metric("% SKU preagotados", f"{kpis['pct_preagotados']}%", delta=f"{kpis['total_preagotados']:,} SKUs", delta_color="inverse")

st.divider()

# ─────────────────────────────────────────
# EJECUCIÓN POR MARCA Y PDV
# ─────────────────────────────────────────
st.markdown('<p class="section-title">Ejecución por marca y PDV</p>', unsafe_allow_html=True)

col_a, col_b = st.columns(2)

with col_a:
    df_marca = k.visitas_por_marca(df_ejec)
    fig1 = px.bar(df_marca, x="total_visitas", y="marca", orientation="h", labels={"total_visitas": "visitas"},
                  title="Visitas por marca", color="marca",
                  color_discrete_sequence=["#0057FF","#0D9488","#E55B4D","#D97706"])
    fig1.update_layout(showlegend=False, height=300, margin=dict(l=0,r=0,t=40,b=0),
                       plot_bgcolor="white", paper_bgcolor="white")
    fig1.update_xaxes(showgrid=True, gridcolor="#F4F5F7")
    st.plotly_chart(fig1, width="stretch")

with col_b:
    df_plan = k.cumplimiento_planograma_por_marca(df_ejec)
    fig2 = px.bar(df_plan, x="marca", y="pct_planograma", labels={"pct_planograma": "pct"}, title="% Cumplimiento planograma por marca",
                  color="marca", color_discrete_sequence=["#0057FF","#0D9488","#E55B4D","#D97706"], text="pct_planograma")
    fig2.update_traces(texttemplate="%{text}%", textposition="outside")
    fig2.update_layout(showlegend=False, height=300, margin=dict(l=0,r=0,t=40,b=0),
                       plot_bgcolor="white", paper_bgcolor="white", yaxis_range=[0,110])
    st.plotly_chart(fig2, width="stretch")

st.markdown("**Top 10 PDVs por visitas**")
top_pdv = k.top_pdvs_por_visitas(df_ejec)
fig3 = px.bar(top_pdv, x="total_visitas", y="punto_venta", orientation="h", color="cadena",
              labels={"total_visitas": "visitas"},
              color_discrete_sequence=px.colors.qualitative.Set2)
fig3.update_layout(height=320, margin=dict(l=0,r=0,t=10,b=0),
                   plot_bgcolor="white", paper_bgcolor="white",
                   legend=dict(orientation="h", yanchor="bottom", y=1.02))
st.plotly_chart(fig3, width="stretch")

st.divider()

# ─────────────────────────────────────────
# AGOTADOS Y PREAGOTADOS
# ─────────────────────────────────────────
st.markdown('<p class="section-title">Agotados y preagotados</p>', unsafe_allow_html=True)

col_c, col_d = st.columns(2)

with col_c:
    df_agot = k.agotados_por_marca(df_ejec)
    df_melt = df_agot.melt(id_vars="marca", value_vars=["pct_agotados","pct_preagotados"], var_name="tipo", value_name="pct")
    df_melt["tipo"] = df_melt["tipo"].map({"pct_agotados":"Agotados","pct_preagotados":"Preagotados"})
    fig4 = px.bar(df_melt, x="marca", y="pct", color="tipo", barmode="group",
                  title="% SKU agotados y preagotados por marca",
                  color_discrete_map={"Agotados":"#E55B4D","Preagotados":"#D97706"}, text="pct")
    fig4.update_traces(texttemplate="%{text}%", textposition="outside")
    fig4.update_layout(height=320, margin=dict(l=0,r=0,t=40,b=0),
                       plot_bgcolor="white", paper_bgcolor="white", legend=dict(title=""))
    st.plotly_chart(fig4, width="stretch")

with col_d:
    top_agot = k.top_pdvs_agotados(df_ejec)
    fig5 = px.bar(top_agot, x="cant_sku_agotados", labels={"cant_sku_agotados": "sku_agotados"}, y="punto_venta", orientation="h",
                  title="Top 10 PDVs con más SKU agotados", color_discrete_sequence=["#E55B4D"])
    fig5.update_layout(height=320, showlegend=False, margin=dict(l=0,r=0,t=40,b=0),
                       plot_bgcolor="white", paper_bgcolor="white")
    st.plotly_chart(fig5, width="stretch")

if not df_cero.empty:
    st.markdown("**Productos con venta cero**")
    col_e, col_f = st.columns(2)
    with col_e:
        estatus = k.estatus_ejecucion(df_cero)
        fig6 = go.Figure(go.Pie(
            labels=["Ejecutada","Pendiente"],
            values=[estatus["ejecutada"], estatus["pendiente"]],
            hole=0.55, marker_colors=["#0D9488","#E55B4D"]
        ))
        fig6.update_layout(title="Estatus ejecución — venta cero", height=280,
                           margin=dict(l=0,r=0,t=40,b=0), paper_bgcolor="white")
        st.plotly_chart(fig6, width="stretch")
    with col_f:
        df_cero_marca = k.venta_cero_por_marca(df_cero)
        fig7 = px.bar(df_cero_marca, x="marca", y="registros", title="Registros venta cero por marca",
                      color="marca", color_discrete_sequence=["#0057FF","#0D9488","#E55B4D","#D97706","#888780"])
        fig7.update_layout(showlegend=False, height=280, margin=dict(l=0,r=0,t=40,b=0),
                           plot_bgcolor="white", paper_bgcolor="white")
        st.plotly_chart(fig7, width="stretch")

st.divider()

# ─────────────────────────────────────────
# PRECIOS
# ─────────────────────────────────────────
st.markdown('<p class="section-title">Precios — propio vs competencia</p>', unsafe_allow_html=True)

if not df_prec.empty:
    col_g, col_h = st.columns(2)
    with col_g:
        df_tipo = k.precio_promedio_por_tipo(df_prec)
        fig8 = px.bar(df_tipo, x="tipo", y="precio", title="Precio promedio — propio vs competencia",
                      color="tipo", color_discrete_map={"Propio":"#0D9488","Competencia":"#D97706"}, text="precio")
        fig8.update_traces(texttemplate="$%{text:.2f}", textposition="outside")
        fig8.update_layout(showlegend=False, height=300, margin=dict(l=0,r=0,t=40,b=0),
                           plot_bgcolor="white", paper_bgcolor="white",
                           yaxis_range=[0, df_tipo["precio"].max()*1.2])
        st.plotly_chart(fig8, width="stretch")
    with col_h:
        fig9 = px.box(k.agregar_tipo(df_prec[df_prec["precio"].notna()]), x="tipo", y="precio",
                      title="Distribución de precios", color="tipo",
                      color_discrete_map={"Propio":"#0D9488","Competencia":"#D97706"})
        fig9.update_layout(showlegend=False, height=300, margin=dict(l=0,r=0,t=40,b=0),
                           plot_bgcolor="white", paper_bgcolor="white")
        st.plotly_chart(fig9, width="stretch")

    df_cat = k.precio_por_categoria(df_prec)
    if not df_cat.empty:
        fig10 = px.bar(df_cat, x="categoria", y="precio", color="tipo", barmode="group",
                       title="Precio promedio por categoría",
                       color_discrete_map={"Propio":"#0D9488","Competencia":"#D97706"}, text="precio")
        fig10.update_traces(texttemplate="$%{text:.2f}", textposition="outside")
        fig10.update_layout(height=320, margin=dict(l=0,r=0,t=40,b=0),
                            plot_bgcolor="white", paper_bgcolor="white", legend=dict(title=""))
        st.plotly_chart(fig10, width="stretch")

st.divider()

# ─────────────────────────────────────────
# TABLA DETALLADA
# ─────────────────────────────────────────
with st.expander("Ver datos detallados de ejecución"):
    df_tabla = df_ejec.rename(columns={
        "total_visitas": "visitas", "cant_sku": "sku", "cumple_planograma": "planograma",
        "cant_sku_agotados": "sku_agotados", "cant_sku_preagotados": "sku_preagotados",
    })
    df_tabla["% planograma"]  = (df_tabla["planograma"]      / df_tabla["visitas"] * 100).round(1)
    df_tabla["% agotados"]    = (df_tabla["sku_agotados"]    / df_tabla["sku"]     * 100).round(1)
    df_tabla["% preagotados"] = (df_tabla["sku_preagotados"] / df_tabla["sku"]     * 100).round(1)
    st.dataframe(
        df_tabla[["cadena","punto_venta","estado","marca","visitas","sku",
                  "% planograma","sku_agotados","% agotados","sku_preagotados","% preagotados"]],
        width="stretch", hide_index=True
    )
