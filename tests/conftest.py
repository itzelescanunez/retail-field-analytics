import pytest

from etl.pipeline import ejecutar


@pytest.fixture(scope="session")
def datos(tmp_path_factory):
    """Datos sintéticos completos en una carpeta temporal."""
    base = tmp_path_factory.mktemp("parquet")
    ejecutar(base)
    return base
