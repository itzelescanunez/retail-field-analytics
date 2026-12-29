"""
Generador determinista de datos sintéticos.

Todas las empresas, marcas, cadenas, personas, tiendas y cifras son inventadas.
Los parámetros se eligieron a mano: no se ajustaron a ningún dataset real.
Los estados y ciudades son geografía pública; las tiendas se colocan al azar.

Uso:  python -m etl.generar_datos_sinteticos [--semilla 42]
"""
import argparse
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from config import CLIENTES, CLIENTES_SELL_OUT

FECHA_INI, FECHA_FIN = date(2026, 1, 1), date(2026, 6, 30)
PROMOTORES_POR_CLIENTE = 20
PDV_TOTAL = 240

# ciudad, lat, lon, estado canónico y variantes "sucias" de captura
CIUDADES = [
    ("Cuauhtémoc", 19.433, -99.146, "Ciudad de México", ["CDMX", "Distrito Federal", "Ciudad de MÃ©xico"]),
    ("Monterrey", 25.675, -100.310, "Nuevo León", ["NUEVO LEON", "Nuevo LeÃ³n"]),
    ("Guadalajara", 20.670, -103.350, "Jalisco", ["JALISCO"]),
    ("Puebla", 19.043, -98.198, "Puebla", ["PUEBLA"]),
    ("Mérida", 20.967, -89.623, "Yucatán", ["YUCATAN", "YucatÃ¡n"]),
    ("Querétaro", 20.588, -100.390, "Querétaro", ["QUERETARO", "QuerÃ©taro"]),
]
CADENAS = [
    ("Súper Lindero", ["SUPER LINDERO", "LINDERO"]),
    ("Mercado Cobalto", ["MERCADO COBALTO"]),
    ("Bodega Trébol", ["BODEGA TREBOL"]),
    ("Club Meridiano", ["CLUB MERIDIANO "]),
    ("Tiendas Palmar", ["TIENDAS PALMAR"]),
]
NOMBRES = ["Alba", "Bruno", "Celia", "Darío", "Elena", "Fabián", "Gala", "Hugo", "Irene",
           "Joel", "Karla", "Leo", "Mara", "Nicolás", "Olga", "Pablo", "Rita", "Saúl"]
APELLIDOS = ["Arce", "Bosque", "Campo", "Duarte", "Estrella", "Fuentes", "Granados",
             "Huerta", "Islas", "Jardín", "Lago", "Montes", "Nieves", "Olmos", "Prado"]
# marca: (peso de visitas, % planograma, % agotado, % preagotado)
MARCAS = {
    "Brisal Natural": (0.40, 0.78, 0.09, 0.05),
    "Granja Clara": (0.30, 0.70, 0.13, 0.07),
    "Avena Luna": (0.18, 0.85, 0.06, 0.04),
    "Verde Raíz": (0.12, 0.62, 0.17, 0.08),
}
CATEGORIAS = {"Yogur": 32, "Bebida vegetal": 48, "Queso": 75, "Granola": 60}
CANALES = [(1, "Autoservicio", "Moderno"), (2, "Club de precio", "Moderno"),
           (3, "Tradicional", "Tradicional")]
PRODUCTOS_SELL_OUT = ["Leche Entera 1 L", "Leche Ligera 1 L", "Yogur Natural 900 g", "Yogur Fresa 220 g",
                      "Queso Fresco 400 g", "Queso Rallado 200 g", "Crema 450 ml", "Mantequilla 90 g",
                      "Bebida Cacao 236 ml", "Postre Vainilla 125 g"]


def _dias_laborables():
    n = (FECHA_FIN - FECHA_INI).days + 1
    return [d for d in (FECHA_INI + timedelta(i) for i in range(n)) if d.weekday() < 6]


def generar_puntos_venta(rng):
    filas = []
    for i in range(PDV_TOTAL):
        municipio, lat, lon, estado, sucios = CIUDADES[i % len(CIUDADES)]
        cadena_id = int(rng.choice(len(CADENAS), p=[.30, .25, .20, .10, .15]))
        cadena, variantes = CADENAS[cadena_id]
        filas.append({
            "id": 5000 + i,
            "sucursal": f"{cadena} {municipio} {i // len(CIUDADES) + 1:02d}",
            "cadena_id": cadena_id + 1,
            # 25% de los registros llegan con captura inconsistente
            "cadena_str": str(rng.choice(variantes)) if rng.random() < .25 else cadena,
            "estado_str": str(rng.choice(sucios)) if rng.random() < .25 else estado,
            "municipio_str": municipio,
            "latitud": lat + rng.normal(0, .035),
            "longitud": lon + rng.normal(0, .035),
        })
    return pd.DataFrame(filas)


def generar_personal(rng):
    combinaciones = [f"{n} {a} {b}" for n in NOMBRES for a in APELLIDOS for b in APELLIDOS if a != b]
    nombres = iter(rng.permutation(combinaciones))
    usuarios, cuadrillas = [], []
    for cliente in CLIENTES:
        for c, ciudad in enumerate(CIUDADES):
            cuadrillas.append({"id": cliente * 100 + c, "cliente_id": cliente,
                               "ruta": f"Ruta {cliente}-{c + 1:02d}", "entidad": ciudad[3],
                               "region": "Demo", "plaza": ciudad[0]})
        for p in range(PROMOTORES_POR_CLIENTE):
            username = f"SUP{cliente}{p:02d}" if p < 2 else f"PRO{cliente}{p:02d}"
            usuarios.append({"id": cliente * 1000 + p, "username": username,
                             "user_real_name": str(next(nombres)), "cliente_id": cliente,
                             "cuadrilla_id": cliente * 100 + p % len(CIUDADES)})
        # Cuenta de sistema: los dashboards deben excluirla
        usuarios.append({"id": cliente * 1000 + 999, "username": "auditor.demo",
                         "user_real_name": "Cuenta de Sistema", "cliente_id": cliente,
                         "cuadrilla_id": cliente * 100})
    return pd.DataFrame(usuarios), pd.DataFrame(cuadrillas)


def generar_actividad(rng, usuarios, pdv):
    """Visitas planeadas y realizadas, con check-in GPS, y jornadas diarias."""
    por_ciudad = {c: pdv.iloc[c::len(CIUDADES)].to_dict("records") for c in range(len(CIUDADES))}
    dias = _dias_laborables()
    visitas, jornadas = [], []
    for u in usuarios.to_dict("records"):
        tiendas = por_ciudad[u["cuadrilla_id"] % 100]
        cumplimiento = rng.uniform(.68, .97)
        hora_base = rng.normal(7.9, .35)
        gps_malo = rng.random() < .10
        for dia in dias:
            ausente = rng.random() < .03
            jornadas.append({"cliente_id": u["cliente_id"], "usuario_id": u["id"], "fecha": dia,
                             "ausencia_id": int(rng.integers(1, 4)) if ausente else None})
            n = int(rng.integers(4, 8))
            reloj = datetime.combine(dia, datetime.min.time()) + timedelta(
                hours=float(np.clip(rng.normal(hora_base, .3), 6.5, 10)))
            for t in rng.choice(len(tiendas), n, replace=False):
                tienda = tiendas[t]
                hecha = not ausente and rng.random() < cumplimiento
                fila = {"cliente_id": u["cliente_id"], "usuario_id": u["id"],
                        "cuadrilla_id": u["cuadrilla_id"], "fecha_planeada": dia,
                        "punto_venta_id": tienda["id"], "fecha_real_inicio": None,
                        "fecha_real_final": None,
                        "is_no_planeada": int(hecha and rng.random() < .07),
                        "is_tarea": int(rng.random() < .30),
                        "latitude_pdv": tienda["latitud"], "longitude_pdv": tienda["longitud"],
                        "latitude_check_in": None, "longitude_check_in": None}
                if hecha:
                    fin = reloj + timedelta(minutes=float(rng.uniform(45, 100)))
                    # Mayoría cerca de la tienda; unos pocos check-ins anómalos
                    azar = rng.random()
                    metros = (rng.uniform(1100, 6000) if azar < (.15 if gps_malo else .02)
                              else rng.uniform(320, 950) if azar < (.35 if gps_malo else .08)
                              else rng.uniform(5, 200))
                    ang = rng.uniform(0, 2 * np.pi)
                    fila.update({
                        "fecha_real_inicio": reloj, "fecha_real_final": fin,
                        "latitude_check_in": tienda["latitud"] + metros * np.sin(ang) / 111320,
                        "longitude_check_in": tienda["longitud"] + metros * np.cos(ang)
                        / (111320 * np.cos(np.radians(tienda["latitud"]))),
                    })
                    reloj = fin + timedelta(minutes=float(rng.uniform(10, 35)))
                visitas.append(fila)
    jornada = pd.DataFrame(jornadas)
    jornada["ausencia_id"] = jornada["ausencia_id"].astype("Int64")
    act = pd.DataFrame(visitas)
    act.insert(0, "id", np.arange(1, len(act) + 1))
    return act, jornada


def generar_ejecucion(rng, usuarios, pdv):
    """Auditoría de anaquel, venta cero y precios del cliente 1."""
    promotores = usuarios.query("cliente_id == 1 and username != 'auditor.demo'")["user_real_name"].to_numpy()
    tiendas = pdv.head(90).to_dict("records")
    canon = {i + 1: c[0] for i, c in enumerate(CADENAS)}
    estados = {c[0]: c[3] for c in CIUDADES}
    base = [{"cadena": canon[t["cadena_id"]], "punto_venta_id": t["id"], "punto_venta": t["sucursal"],
             "municipio": t["municipio_str"], "estado": estados[t["municipio_str"]]} for t in tiendas]
    productos = [(f"{cat} {marca}", marca, cat, precio * rng.uniform(.9, 1.2))
                 for marca in MARCAS for cat, precio in CATEGORIAS.items()]
    rivales = [(f"{cat} Marca Rival {r}", cat, precio * rng.uniform(.8, 1.1))
               for r in ("A", "B") for cat, precio in CATEGORIAS.items()]
    reporte, cero, precios = [], [], []
    for dia in _dias_laborables():
        for i in rng.choice(len(base), 35, replace=False):
            t = base[i]
            for marca, (peso, plano, agot, pre) in MARCAS.items():
                if rng.random() > peso * 2:
                    continue
                vis, sku = int(rng.integers(1, 3)), int(rng.integers(6, 15))
                a = int(rng.binomial(sku, agot))
                p = int(rng.binomial(sku - a, pre))
                reporte.append({**t, "marca": marca, "fecha": dia, "total_visitas": vis, "cant_sku": sku,
                                "cumple_planograma": int(rng.binomial(vis, plano)),
                                "visitas_con_agotados": min(vis, a), "cant_sku_agotados": a,
                                "visitas_con_preagotados": min(vis, p), "cant_sku_preagotados": p})
        for _ in range(int(rng.poisson(5))):
            prod = productos[int(rng.integers(len(productos)))]
            cero.append({**base[int(rng.integers(len(base)))], "marca": prod[1], "producto": prod[0],
                         "inventario": int(rng.integers(1, 30)), "ejecutada": int(rng.random() < .72),
                         "fecha": dia, "promotor": str(rng.choice(promotores))})
        for _ in range(20):
            propio = rng.random() < .55
            if propio:
                nombre, _m, cat, precio = productos[int(rng.integers(len(productos)))]
            else:
                nombre, cat, precio = rivales[int(rng.integers(len(rivales)))]
            precios.append({**base[int(rng.integers(len(base)))], "producto": nombre, "categoria": cat,
                            "precio": round(float(precio * rng.normal(1, .05)), 2),
                            "is_propio": int(propio), "fecha": dia, "promotor": str(rng.choice(promotores))})
    return pd.DataFrame(reporte), pd.DataFrame(cero), pd.DataFrame(precios)


def generar_sell_out(rng, pdv):
    """Venta e inventario mensual por tienda y producto."""
    productos, venta, inventario = [], [], []
    for cliente, n_prod in zip(CLIENTES_SELL_OUT, (10, 6)):
        for k in range(n_prod):
            productos.append({"id": cliente * 100 + k, "cliente_id": cliente,
                              "nombre": PRODUCTOS_SELL_OUT[k] + (" (caja)" if cliente == 6 else ""),
                              "marca": "Nevara" if k % 3 else "Nevara Ligera", "status": int(k != 7),
                              "precio": round(float(rng.uniform(15, 90)) * (12 if cliente == 6 else 1), 2),
                              "canal_id": k % 3 + 1})
    catalogo = pd.DataFrame(productos)
    canal_de = {1: 1, 2: 1, 3: 3, 4: 2, 5: 3}
    for cliente, n_pdv in zip(CLIENTES_SELL_OUT, (80, 30)):
        for t in pdv.head(n_pdv).to_dict("records"):
            tamano = rng.lognormal(0, .4)
            for p in catalogo.query("cliente_id == @cliente").to_dict("records"):
                nivel = rng.uniform(20, 120) * tamano / (6 if cliente == 6 else 1)
                for m in range(42):  # ene-2023 a jun-2026
                    anio, mes = 2023 + m // 12, m % 12 + 1
                    if rng.random() < .04:
                        continue
                    estacional = 1 + .18 * np.sin(2 * np.pi * (mes - 3) / 12)
                    piezas = int(rng.poisson(nivel * estacional * 1.006 ** m))
                    precio = round(p["precio"] * 1.05 ** (anio - 2023), 2)
                    comun = {"cliente_id": cliente, "punto_venta_id": t["id"], "producto_id": p["id"],
                             "region": t["municipio_str"], "anio": anio, "mes": mes}
                    venta.append({**comun, "cadena_id": t["cadena_id"], "canal_id": canal_de[t["cadena_id"]],
                                  "piezas": piezas, "precio": precio, "venta": float(piezas),
                                  "monto": round(piezas * precio, 2)})
                    existencia = int(piezas * rng.uniform(.2, 1.8))
                    dias = round(existencia / max(piezas, 1) * 30, 1)
                    inventario.append({**comun, "existencia": existencia, "venta": float(piezas),
                                       "dias_inventario": dias, "is_sobre_inventario": int(dias > 45)})
    inv = pd.DataFrame(inventario)
    inv.insert(0, "id", np.arange(1, len(inv) + 1))
    return catalogo, pd.DataFrame(venta), inv


def generar(destino: Path, semilla: int = 42) -> None:
    rng = np.random.default_rng(semilla)
    pdv = generar_puntos_venta(rng)
    usuarios, cuadrillas = generar_personal(rng)
    actividad, jornada = generar_actividad(rng, usuarios, pdv)
    reporte, cero, precios = generar_ejecucion(rng, usuarios, pdv)
    catalogo, venta, inventario = generar_sell_out(rng, pdv)
    tablas = {
        "global/punto_venta": pdv, "global/user": usuarios.drop(columns="cuadrilla_id"),
        "global/cuadrilla": cuadrillas, "global/actividad": actividad, "global/jornada_diaria": jornada,
        "global/cadena": pd.DataFrame([{"id": i + 1, "nombre": c[1][0]} for i, c in enumerate(CADENAS)]),
        "ejecucion/reporte_marca_pdv": reporte, "ejecucion/venta_cero": cero, "ejecucion/precios": precios,
        "sell_out/producto": catalogo, "sell_out/detalle_sell_out": venta,
        "sell_out/detalle_inventario": inventario,
        "sell_out/canal": pd.DataFrame(CANALES, columns=["id", "nombre", "segmento"]),
    }
    for nombre, df in tablas.items():
        ruta = Path(destino) / f"{nombre}.parquet"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(ruta, index=False)


if __name__ == "__main__":
    from config import parquet_dir
    from etl.pipeline import ejecutar

    ap = argparse.ArgumentParser(description="Genera los datos sintéticos y sus agregados")
    ap.add_argument("--semilla", type=int, default=42)
    ejecutar(parquet_dir(), ap.parse_args().semilla)
    print(f"Datos listos en {parquet_dir()}")
