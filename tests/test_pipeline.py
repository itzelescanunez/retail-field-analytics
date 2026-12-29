import duckdb
import numpy as np
import pandas as pd
import pytest

from config import CLIENTES
from etl.generar_datos_sinteticos import CADENAS, CIUDADES, generar_puntos_venta
from etl.normalizacion import ESTADOS_NORM, sql_normalizar, sql_normalizar_cadena


def test_generador_determinista():
    a, b, c = (generar_puntos_venta(np.random.default_rng(s)) for s in (7, 7, 8))
    pd.testing.assert_frame_equal(a, b)
    assert not a.equals(c)


@pytest.mark.parametrize("cliente_id", CLIENTES)
def test_actividad_dia(datos, cliente_id):
    df = pd.read_parquet(datos / "actividad_dia" / f"actividad_dia_{cliente_id}.parquet")
    assert not df.duplicated(["usuario_id", "dia"]).any()
    assert (df["visitas_realizadas"] <= df["total_visitas"]).all()
    # Las visitas no realizadas deben sobrevivir al ETL
    assert 0.5 < df["visitas_realizadas"].sum() / df["total_visitas"].sum() < 0.99
    con_jornada = df.dropna(subset=["horas_jornada"])
    assert (con_jornada["horas_en_pdv"] <= con_jornada["horas_jornada"] + 1e-6).all()
    assert con_jornada["horas_jornada"].between(0, 16).all()


def test_total_de_visitas_se_conserva(datos):
    crudo = len(pd.read_parquet(datos / "global" / "actividad.parquet"))
    dias = [pd.read_parquet(p)["total_visitas"].sum() for p in (datos / "actividad_dia").iterdir()]
    assert sum(dias) == crudo


def test_geo_normaliza_catalogos(datos):
    geo = pd.concat(pd.read_parquet(p) for p in (datos / "geo").iterdir())
    assert set(geo["cadena"]) == {c[0] for c in CADENAS}
    assert set(geo["estado"]) == {c[3] for c in CIUDADES}


def test_sell_out_mensual_cuadra_con_detalle(datos):
    detalle = pd.read_parquet(datos / "sell_out" / "detalle_sell_out.parquet")
    mes = pd.read_parquet(datos / "sell_out" / "sell_out_mes.parquet")
    assert mes["piezas"].sum() == detalle["piezas"].sum()
    assert mes["monto"].sum() == pytest.approx(detalle["monto"].sum())


@pytest.mark.parametrize("valor,esperado", [
    ("SUPER LINDERO", "Súper Lindero"), ("Club Meridiano ", "Club Meridiano"),
    ("", "Sin cadena"), (None, "Sin cadena"), ("Otra Tienda", "Otra Tienda"),
])
def test_normalizar_cadena(valor, esperado):
    sql = f"SELECT {sql_normalizar_cadena('v')} FROM (SELECT ?::VARCHAR AS v)"
    assert duckdb.execute(sql, [valor]).fetchone()[0] == esperado


@pytest.mark.parametrize("valor,esperado", [
    ("cdmx", "Ciudad de México"), ("YucatÃ¡n", "Yucatán"), ("nan", None),
])
def test_normalizar_estado(valor, esperado):
    sql = f"SELECT {sql_normalizar('v', ESTADOS_NORM)} FROM (SELECT ?::VARCHAR AS v)"
    assert duckdb.execute(sql, [valor]).fetchone()[0] == esperado
