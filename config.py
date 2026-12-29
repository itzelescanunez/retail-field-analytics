"""Configuración compartida: rutas de datos y catálogos ficticios."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).parent


def parquet_dir() -> Path:
    return Path(os.getenv("PARQUET_DIR", str(BASE_DIR / "data" / "parquet")))


def parquet(nombre: str, carpeta: str = "global") -> str:
    path = parquet_dir() / carpeta / f"{nombre}.parquet"
    if not path.exists():
        raise FileNotFoundError(
            f"No existe {path}. Ejecuta: python -m etl.generar_datos_sinteticos"
        )
    return str(path)


# Empresas ficticias
CLIENTES = {
    1: "Alimentos Brisal",
    2: "Lácteos Nevara",
    3: "Bebidas Solmar",
    4: "Electrónica Quanta Demo",
    5: "Cuidado Lumbre",
}
CLIENTES_SELL_OUT = {2: "Lácteos Nevara", 6: "Nevara Mayoreo"}


def parquet_actividad_dia(cliente_id: int) -> str:
    return parquet(f"actividad_dia_{cliente_id}", "actividad_dia")


def parquet_geo(cliente_id: int) -> str:
    return parquet(f"actividad_geo_{cliente_id}", "geo")
