# Retail Field Analytics

Dashboards para supervisar la operación de promotores en tiendas: visitas, asistencia,
geolocalización, ejecución en anaquel y sell out. Construido con **DuckDB, Parquet y Streamlit**.

> **Todos los datos son sintéticos.** Las empresas, marcas, cadenas, personas, tiendas y cifras son
> inventadas y se generan con código. Los estados y ciudades son geografía pública.
> Cualquier coincidencia con personas o empresas reales es casual.

## Dashboards

| Página | Qué responde |
|---|---|
| Operación Global | ¿Se cumple el plan de visitas? Horarios, traslados, tiempo en tienda y ausencias |
| Monitor Geo | ¿Los check-ins ocurrieron en la tienda? Distancias, alertas y mapa |
| Ejecución de Marca | Planograma, agotados, venta cero y precios contra la competencia |
| Sell Out | Tendencia mensual, rankings, canales y comparativo anual |

## Capturas

| Operación Global | Ejecución de Marca |
|---|---|
| [![Indicadores de visitas y horarios, y tabla de cumplimiento por equipo](docs/capturas/operacion_global.png)](docs/capturas/operacion_global.png) | [![Indicadores de planograma y agotados, con gráficas por marca y tienda](docs/capturas/ejecucion_marca.png)](docs/capturas/ejecucion_marca.png) |

| Monitor Geo | Sell Out |
|---|---|
| [![Mapa de México con las visitas clasificadas por distancia a la tienda](docs/capturas/monitor_geo.png)](docs/capturas/monitor_geo.png) | [![Indicadores de venta y tendencia mensual del monto](docs/capturas/sell_out.png)](docs/capturas/sell_out.png) |

## Arquitectura

```
generar_datos_sinteticos.py ──> Parquet crudo ──> pipeline.py (DuckDB) ──> Parquet agregado ──> Streamlit
                                                  └─ normalizacion.py
```

- **Agregados por cliente:** los cálculos principales usan resúmenes precalculados, en lugar de recorrer todo el detalle.
- **Limpieza en SQL:** unifica variantes de captura (`CDMX`, `Distrito Federal`) y repara texto con
  encoding roto (`YucatÃ¡n`). El generador introduce esos errores a propósito.
- **KPIs como funciones puras:** `kpis/` recibe DataFrames y se prueba sin interfaz ni base de datos.
- **Datos reproducibles:** la misma semilla produce los mismos datos.

## Uso

Requiere Python 3.11 o superior.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app/Inicio.py
```

Los datos se generan solos la primera vez. Para regenerarlos:

```bash
python -m etl.generar_datos_sinteticos --semilla 42
```

El login es opcional. Se activa al definir `LOGIN_USER` y `LOGIN_PASSWORD` en `.streamlit/secrets.toml`.

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest
```

Cubren los KPIs, la autenticación, la consistencia del pipeline y la ejecución completa de cada dashboard.

## Estructura

```
app/     Páginas de Streamlit y autenticación
etl/     Generador sintético, normalización y agregación
docs/    Capturas de los dashboards
kpis/    Lógica de negocio
tests/   Pruebas
```
