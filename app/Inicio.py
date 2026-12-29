import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

import streamlit as st

from app.auth import check_password
from config import parquet_dir
from etl.pipeline import MARCADOR, ejecutar

check_password()


@st.cache_resource(show_spinner="Generando datos sintéticos (solo la primera vez)...")
def preparar_datos():
    if not (parquet_dir() / MARCADOR).exists():
        ejecutar(parquet_dir())


preparar_datos()
st.sidebar.caption("Demo con datos 100% sintéticos")

st.navigation([
    st.Page("vistas/1_Operacion_Global.py", title="Operación Global", icon="📊", default=True),
    st.Page("vistas/2_Monitor_Geo.py", title="Monitor Geo", icon="📍"),
    st.Page("vistas/3_Ejecucion_Marca.py", title="Ejecución de Marca", icon="🛒"),
    st.Page("vistas/4_Sell_Out.py", title="Sell Out", icon="📦"),
]).run()
