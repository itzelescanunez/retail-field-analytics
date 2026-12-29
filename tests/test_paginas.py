"""Pruebas de humo: cada dashboard corre completo con datos sintéticos."""
import json
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

PAGINAS = Path(__file__).parent.parent / "app" / "vistas"


@pytest.fixture(autouse=True)
def usar_datos(datos, monkeypatch):
    monkeypatch.setenv("PARQUET_DIR", str(datos))
    st.cache_data.clear()
    st.cache_resource.clear()


def abrir(nombre):
    at = AppTest.from_file(str(PAGINAS / nombre), default_timeout=60).run()
    assert not at.exception, at.exception
    return at


def test_inicio():
    at = AppTest.from_file(str(PAGINAS.parent / "Inicio.py"), default_timeout=60).run()
    assert not at.exception, at.exception
    assert "Operación Global" in at.title[0].value


def test_operacion_global():
    at = abrir("1_Operacion_Global.py")
    assert not at.info
    # La cuenta de sistema no debe aparecer
    assert not any("auditor.demo" in m.value for m in at.markdown)


def test_monitor_geo():
    at = abrir("2_Monitor_Geo.py")
    at.sidebar.button[0].click().run()
    assert not at.exception, at.exception
    assert not at.warning


def test_ejecucion_marca():
    at = abrir("3_Ejecucion_Marca.py")
    assert not at.warning
    assert len(at.metric) == 5


def test_sell_out():
    at = abrir("4_Sell_Out.py")
    # El periodo inicial termina en el último mes con datos (junio de 2026)
    assert "6/2026" in at.caption[0].value
    at.sidebar.selectbox[0].select_index(1).run()
    assert not at.exception, at.exception


def test_sell_out_ejes_legibles():
    at = abrir("4_Sell_Out.py")
    figuras = [json.loads(g.proto.spec) for g in at.get("plotly_chart")]
    ejes = {f["layout"].get("xaxis", {}).get("title", {}).get("text"): f for f in figuras}
    # Sin "category", el eje de años muestra valores intermedios como 2,022.5
    assert ejes["Año"]["layout"]["xaxis"]["type"] == "category"
    # Pesos y piezas van en gráficas separadas porque sus escalas son muy distintas
    piezas = next(f for f in figuras if f["layout"].get("title", {}).get("text") == "Por canal (piezas)")
    assert len(piezas["data"]) == 1


def test_umbrales_reclasifican_el_listado(datos):
    at = abrir("2_Monitor_Geo.py")
    at.sidebar.button[0].click().run()
    antes = at.dataframe[1].value["Estatus"].value_counts()
    at.sidebar.slider[0].set_value(100).run()
    despues = at.dataframe[1].value["Estatus"].value_counts()
    assert despues["Alerta"] > antes["Alerta"]


@pytest.mark.parametrize("pagina", ["1_Operacion_Global.py", "4_Sell_Out.py"])
def test_generar_excel(pagina):
    at = abrir(pagina)
    boton = next(b for b in at.button if "Excel" in b.label)
    boton.click().run()
    assert not at.exception, at.exception
