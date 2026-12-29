import pandas as pd
import pytest

from kpis.geo import anomalias_por, clasificar_distancia, clasificar_visitas, kpi_geo


@pytest.fixture
def df_visitas():
    df = pd.DataFrame({"promotor": ["Ana", "Ana", "Bob", "Bob"], "distancia_metros": [50, 500, 5000, 9000]})
    df["estado_geo"] = clasificar_visitas(df, 300, 1000)
    return df


@pytest.mark.parametrize("metros,esperado", [
    (0, "En rango"), (300, "En rango"), (301, "Alerta"), (1000, "Alerta"), (1001, "Crítico"), (None, "Sin dato"),
])
def test_clasificar_distancia(metros, esperado):
    assert clasificar_distancia(metros, 300, 1000) == esperado


def test_kpi_geo(df_visitas):
    assert kpi_geo(df_visitas) == {"total": 4, "en_rango": 1, "alerta": 1, "critico": 2, "pct_en_rango": 25.0}


def test_kpi_geo_vacio(df_visitas):
    assert kpi_geo(df_visitas.head(0))["pct_en_rango"] == 0


def test_anomalias_por(df_visitas):
    r = anomalias_por(df_visitas, "promotor")
    assert r.iloc[0].to_dict() == {"promotor": "Bob", "visitas": 2, "criticas": 2, "alertas": 0}
