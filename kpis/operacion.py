"""
KPIs de operación en campo — capa de lógica de negocio.
Reciben una fila por promotor (tiempos en formato HH:MM) y retornan métricas o tablas.
"""
import pandas as pd


def hhmm_a_min(valor) -> int | None:
    """'08:30' -> 510. Devuelve None si el valor no es una hora válida."""
    if not isinstance(valor, str) or len(valor) != 5:
        return None
    try:
        return int(valor[:2]) * 60 + int(valor[3:5])
    except ValueError:
        return None


def min_a_hhmm(minutos) -> str:
    """510 -> '08:30'. Devuelve '—' si no hay dato."""
    if minutos is None or pd.isna(minutos):
        return "—"
    m = int(minutos)
    return f"{m // 60:02d}:{m % 60:02d}"


def promedio_hhmm(serie: pd.Series) -> str:
    """Promedio de una columna HH:MM, también en HH:MM."""
    minutos = pd.to_numeric(serie.map(hhmm_a_min), errors="coerce")
    return min_a_hhmm(minutos.mean())


def _promedio_entero(serie: pd.Series) -> int:
    promedio = serie.mean()
    return int(round(promedio, 0)) if pd.notna(promedio) else 0


def kpi_operacion(df: pd.DataFrame) -> dict:
    """KPIs resumen del periodo."""
    plan = int(df["plan"].sum())
    realizadas = int(df["realizadas_total"].sum())
    return {
        "promotores":   df["usuario_id"].nunique(),
        "plan":         plan,
        "realizadas":   realizadas,
        "pct_visitas":  int(round(realizadas * 100 / plan, 0)) if plan else 0,
        "hora_inicio":  promedio_hhmm(df["hora_inicio"]),
        "hora_fin":     promedio_hhmm(df["hora_fin"]),
        "t_laborado":   promedio_hhmm(df["t_laborado"]),
        "t_traslado":   promedio_hhmm(df["t_traslado"]),
        "t_pdv":        promedio_hhmm(df["t_pdv"]),
        "pct_inicio":   _promedio_entero(df["pct_inicio"]),
        "pct_fin":      _promedio_entero(df["pct_fin"]),
        "pct_traslado": int(df["pct_traslado"].mean()) if df["pct_traslado"].notna().any() else 0,
        "pct_pdv":      int(df["pct_pdv"].mean()) if df["pct_pdv"].notna().any() else 0,
        "visitas_prom": float(df["visitas_prom"].mean()),
    }


def detalle_por_equipo(df: pd.DataFrame) -> pd.DataFrame:
    """Resumen por entidad: sumas de visitas y promedios de tiempos."""
    grupos = df.groupby("entidad")
    res = grupos.agg(
        promotores=("usuario_id", "nunique"),
        plan=("plan", "sum"),
        realizadas=("realizadas_total", "sum"),
        tareas_realizadas=("tareas_realizadas", "sum"),
        ausencias=("ausencias", "sum"),
    )
    res["pct_visitas"] = (res["realizadas"] / res["plan"] * 100).round(0)
    for col in ["hora_inicio", "hora_fin", "t_laborado", "t_traslado", "t_pdv"]:
        res[col] = grupos[col].apply(promedio_hhmm)
    for col in ["pct_inicio", "pct_fin", "pct_traslado", "pct_pdv"]:
        res[col] = grupos[col].mean().round(0)
    res["visitas_prom"] = grupos["visitas_prom"].mean().round(1)
    return res.reset_index()
