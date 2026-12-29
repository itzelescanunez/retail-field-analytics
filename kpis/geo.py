"""
KPIs de geolocalización — capa de lógica de negocio.
Clasifican la distancia entre el check-in y la tienda, y resumen las anomalías.
"""
import pandas as pd


def clasificar_distancia(metros, umbral_alerta: float, umbral_critico: float) -> str:
    """Estatus de un check-in según su distancia a la tienda."""
    if pd.isna(metros):
        return "Sin dato"
    if metros <= umbral_alerta:
        return "En rango"
    if metros <= umbral_critico:
        return "Alerta"
    return "Crítico"


def clasificar_visitas(df: pd.DataFrame, umbral_alerta: float, umbral_critico: float) -> pd.Series:
    """Estatus de cada visita."""
    return df["distancia_metros"].map(
        lambda m: clasificar_distancia(m, umbral_alerta, umbral_critico)
    )


def kpi_geo(df: pd.DataFrame) -> dict:
    """KPIs resumen; requiere la columna estado_geo."""
    total = len(df)
    en_rango = int((df["estado_geo"] == "En rango").sum())
    return {
        "total":        total,
        "en_rango":     en_rango,
        "alerta":       int((df["estado_geo"] == "Alerta").sum()),
        "critico":      int((df["estado_geo"] == "Crítico").sum()),
        "pct_en_rango": round(en_rango / total * 100, 1) if total else 0,
    }


def anomalias_por(df: pd.DataFrame, columna: str) -> pd.DataFrame:
    """Visitas, críticas y alertas agrupadas por una columna (promotor, ruta...)."""
    return (
        df.assign(
            criticas=df["estado_geo"] == "Crítico",
            alertas=df["estado_geo"] == "Alerta",
        )
        .groupby(columna)
        .agg(visitas=("estado_geo", "size"), criticas=("criticas", "sum"), alertas=("alertas", "sum"))
        .reset_index()
        .sort_values("criticas", ascending=False)
    )
