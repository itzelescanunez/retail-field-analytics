"""Normalización en SQL de catálogos capturados a mano."""

CADENAS_NORM = {
    "SUPER LINDERO": "Súper Lindero",
    "SÚPER LINDERO": "Súper Lindero",
    "LINDERO": "Súper Lindero",
    "MERCADO COBALTO": "Mercado Cobalto",
    "BODEGA TREBOL": "Bodega Trébol",
    "BODEGA TRÉBOL": "Bodega Trébol",
    "CLUB MERIDIANO": "Club Meridiano",
    "TIENDAS PALMAR": "Tiendas Palmar",
}

ESTADOS_NORM = {
    "CDMX": "Ciudad de México",
    "DISTRITO FEDERAL": "Ciudad de México",
    "CIUDAD DE MEXICO": "Ciudad de México",
    "NUEVO LEON": "Nuevo León",
    "JALISCO": "Jalisco",
    "PUEBLA": "Puebla",
    "YUCATAN": "Yucatán",
    "QUERETARO": "Querétaro",
}

# UTF-8 leído como latin-1
MOJIBAKE = {"Ã©": "é", "Ã³": "ó", "Ã¡": "á", "Ãº": "ú", "Ã±": "ñ", "Ã\u00ad": "í"}


def _lit(texto: str) -> str:
    return "'" + texto.replace("'", "''") + "'"


def sql_reparar_encoding(col: str) -> str:
    for roto, correcto in MOJIBAKE.items():
        col = f"replace({col}, {_lit(roto)}, {_lit(correcto)})"
    return col


def sql_normalizar(col: str, catalogo: dict, nulo: str = "NULL") -> str:
    """CASE que repara encoding, unifica variantes y trata vacíos como `nulo`."""
    limpio = f"TRIM({sql_reparar_encoding(col)})"
    casos = "\n".join(
        f"WHEN UPPER({limpio}) = {_lit(k)} THEN {_lit(v)}" for k, v in catalogo.items()
    )
    return f"""CASE
        WHEN {col} IS NULL OR UPPER(TRIM({col})) IN ('', 'NAN', 'S/A') THEN {nulo}
        {casos}
        ELSE {limpio} END"""


def sql_normalizar_cadena(col: str) -> str:
    return sql_normalizar(col, CADENAS_NORM, "'Sin cadena'")
