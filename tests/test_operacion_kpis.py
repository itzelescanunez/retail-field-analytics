import pandas as pd
import pytest

from kpis.operacion import detalle_por_equipo, hhmm_a_min, kpi_operacion, min_a_hhmm, promedio_hhmm


@pytest.fixture
def df_promotores():
    return pd.DataFrame({
        "usuario_id": [1, 2, 3],
        "entidad": ["Norte", "Norte", "Sur"],
        "plan": [10, 10, 20], "realizadas_total": [10, 5, 15],
        "tareas_realizadas": [3, 2, 4], "ausencias": [0, 1, 2],
        "hora_inicio": ["08:00", "09:00", None], "hora_fin": ["16:00", "17:00", "18:00"],
        "t_laborado": ["08:00"] * 3, "t_traslado": ["02:00"] * 3, "t_pdv": ["06:00"] * 3,
        "pct_inicio": [100, 0, None], "pct_fin": [100, 100, 100],
        "pct_traslado": [25, 25, 25], "pct_pdv": [75, 75, 75], "visitas_prom": [5.0, 4.0, 3.0],
    })


@pytest.mark.parametrize("valor,esperado", [("08:30", 510), ("00:00", 0), ("", None), (None, None), ("ab:cd", None)])
def test_hhmm_a_min(valor, esperado):
    assert hhmm_a_min(valor) == esperado


def test_min_a_hhmm():
    assert min_a_hhmm(510) == "08:30"
    assert min_a_hhmm(None) == "—"


def test_promedio_hhmm_ignora_vacios():
    assert promedio_hhmm(pd.Series(["08:00", None, "09:00"])) == "08:30"
    assert promedio_hhmm(pd.Series([None, None])) == "—"


def test_kpi_operacion(df_promotores):
    r = kpi_operacion(df_promotores)
    assert (r["promotores"], r["plan"], r["realizadas"], r["pct_visitas"]) == (3, 40, 30, 75)
    assert r["hora_inicio"] == "08:30"
    assert r["pct_inicio"] == 50


def test_detalle_por_equipo(df_promotores):
    r = detalle_por_equipo(df_promotores).set_index("entidad")
    assert r.loc["Norte", "pct_visitas"] == 75
    assert r.loc["Norte", "tareas_realizadas"] == 5
    assert r.loc["Sur", "ausencias"] == 2
    assert r.loc["Norte", "hora_inicio"] == "08:30"
    assert r.loc["Sur", "hora_inicio"] == "—"
