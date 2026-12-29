"""Datos crudos -> parquets agregados por cliente, con DuckDB."""
from pathlib import Path

import duckdb

from config import CLIENTES
from etl.generar_datos_sinteticos import generar
from etl.normalizacion import ESTADOS_NORM, sql_normalizar, sql_normalizar_cadena, sql_reparar_encoding

MARCADOR = ".listo"


def _copiar(con, consulta: str, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    ruta = str(destino).replace("'", "''")
    con.execute(f"COPY ({consulta}) TO '{ruta}' (FORMAT PARQUET, COMPRESSION SNAPPY)")


def actividad_dia(con, base: Path, cliente_id: int) -> None:
    """Una fila por promotor y día.

    Conserva las visitas no realizadas: sin ellas, el cumplimiento sería siempre 100%.
    """
    _copiar(con, f"""
        WITH d AS (
            SELECT
                cliente_id, usuario_id, fecha_planeada AS dia,
                COUNT(*)                                             AS total_visitas,
                COUNT(fecha_real_inicio)                             AS visitas_realizadas,
                COUNT(*) FILTER (is_no_planeada = 1)                 AS visitas_fuera_ruta,
                COUNT(fecha_real_inicio) FILTER (is_tarea = 1)       AS tareas_realizadas,
                COUNT(DISTINCT punto_venta_id)
                    FILTER (fecha_real_inicio IS NOT NULL)           AS pdvs_visitados,
                MIN(fecha_real_inicio)                               AS primer_checkin,
                MAX(fecha_real_final)                                AS ultimo_checkout,
                SUM(EPOCH(fecha_real_final - fecha_real_inicio)) / 3600.0 AS horas_en_pdv
            FROM actividad WHERE cliente_id = {int(cliente_id)}
            GROUP BY ALL
        )
        SELECT *,
            EPOCH(primer_checkin)  - EPOCH(dia::TIMESTAMP)           AS seg_inicio,
            EPOCH(ultimo_checkout) - EPOCH(dia::TIMESTAMP)           AS seg_fin,
            EPOCH(ultimo_checkout - primer_checkin) / 3600.0         AS horas_jornada
        FROM d ORDER BY dia, usuario_id
    """, base / "actividad_dia" / f"actividad_dia_{cliente_id}.parquet")


def actividad_geo(con, base: Path, cliente_id: int) -> None:
    """Check-ins con coordenadas y catálogos normalizados."""
    _copiar(con, f"""
        SELECT a.cliente_id, a.usuario_id, a.fecha_planeada AS dia, a.punto_venta_id,
               a.fecha_real_inicio AS hora_checkin,
               a.latitude_check_in AS lat_checkin, a.longitude_check_in AS lon_checkin,
               a.latitude_pdv AS lat_pdv, a.longitude_pdv AS lon_pdv,
               a.is_no_planeada AS es_fuera_ruta, pv.sucursal,
               {sql_normalizar_cadena('pv.cadena_str')} AS cadena,
               {sql_normalizar('pv.estado_str', ESTADOS_NORM)} AS estado,
               {sql_reparar_encoding('pv.municipio_str')} AS municipio,
               c.ruta, c.entidad
        FROM actividad a
        LEFT JOIN punto_venta pv ON pv.id = a.punto_venta_id
        LEFT JOIN cuadrilla c ON c.id = a.cuadrilla_id
        WHERE a.cliente_id = {int(cliente_id)} AND a.fecha_real_inicio IS NOT NULL
          AND a.latitude_check_in IS NOT NULL AND a.longitude_check_in IS NOT NULL
        ORDER BY dia, usuario_id, hora_checkin
    """, base / "geo" / f"actividad_geo_{cliente_id}.parquet")


def sell_out_mes(con, base: Path) -> None:
    _copiar(con, """
        SELECT cliente_id, anio, mes, canal_id, cadena_id, producto_id,
               SUM(monto) AS monto, SUM(piezas) AS piezas, COUNT(DISTINCT punto_venta_id) AS pdvs
        FROM detalle_sell_out GROUP BY ALL ORDER BY ALL
    """, base / "sell_out" / "sell_out_mes.parquet")


def ejecutar(base: Path, semilla: int = 42) -> None:
    base = Path(base)
    (base / MARCADOR).unlink(missing_ok=True)
    generar(base, semilla)
    con = duckdb.connect()
    for vista, carpeta in [("actividad", "global"), ("punto_venta", "global"),
                           ("cuadrilla", "global"), ("detalle_sell_out", "sell_out")]:
        ruta = str(base / carpeta / f"{vista}.parquet").replace("'", "''")
        con.execute(f"CREATE VIEW {vista} AS SELECT * FROM read_parquet('{ruta}')")
    for cliente_id in CLIENTES:
        actividad_dia(con, base, cliente_id)
        actividad_geo(con, base, cliente_id)
    sell_out_mes(con, base)
    con.close()
    (base / MARCADOR).touch()
