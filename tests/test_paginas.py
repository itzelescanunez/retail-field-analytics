"""Pruebas de humo: cada dashboard corre completo con datos sintéticos."""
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
