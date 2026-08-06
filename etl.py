"""
etl.py
------
Proceso ETL: extrae products, users y carts desde la API interna,
los transforma y los une en la tabla maestra ('merged') que consume
el dashboard.

Tanto app.py como tu notebook (si lo sigues usando para exploración)
pueden importar y llamar a get_master_table(), así nunca hay dos
versiones distintas de la misma lógica:

    from etl import get_master_table
    df = get_master_table()
"""

import ast
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

# URL base de la API. Configurable por variable de entorno para no
# hardcodear localhost si en la entrevista corre en otro host/puerto:
#   export ETL_API_BASE_URL="http://localhost:8000"
BASE_URL = os.environ.get("ETL_API_BASE_URL", "http://localhost:8000")

# Carpeta donde viven api_server.py y generate_data.py — misma carpeta
# que este archivo (etl.py), no depende de desde dónde se ejecute.
PROJECT_DIR = Path(__file__).resolve().parent
API_SERVER_SCRIPT = PROJECT_DIR / "api_server.py"
GENERATE_DATA_SCRIPT = PROJECT_DIR / "generate_data.py"

# Cuánto esperar (segundos) a que la API responda tras levantarla,
# y cada cuánto reintentar el health check mientras tanto.
STARTUP_TIMEOUT = 20
POLL_INTERVAL = 0.5

# Rating promedio de la base de datos, usado para imputar ratings
# faltantes (ver justificación original más abajo).
DEFAULT_RATING = 3.84

_api_process = None  # referencia al subproceso de la API, si lo iniciamos nosotros


def _is_api_up() -> bool:
    """Health check rápido: True si la API ya responde."""
    try:
        resp = requests.get(f"{BASE_URL}/health", timeout=2)
        return resp.status_code == 200
    except requests.exceptions.RequestException:
        return False


def _ensure_api_running() -> None:
    """Si la API no está viva, la levanta: primero genera los datos
    (generate_data.py) y luego arranca el servidor (api_server.py) en
    segundo plano, esperando hasta que /health responda.

    Se ejecuta solo en arranque en frío — si la API ya responde, esta
    función no hace nada (no vuelve a correr generate_data.py ni
    lanza un segundo servidor).
    """
    global _api_process

    if _is_api_up():
        return  # ya está corriendo, no tocar nada

    if not API_SERVER_SCRIPT.exists():
        raise RuntimeError(
            f"No se encontró {API_SERVER_SCRIPT}. Ajusta la constante "
            f"API_SERVER_SCRIPT en etl.py si el archivo vive en otra ruta."
        )

    # 1) Generar los datos que sirve la API (solo en este arranque en frío)
    if GENERATE_DATA_SCRIPT.exists():
        print(f"[etl] Generando datos con {GENERATE_DATA_SCRIPT.name}...")
        result = subprocess.run(
            [sys.executable, str(GENERATE_DATA_SCRIPT)],
            cwd=PROJECT_DIR, capture_output=True, text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"generate_data.py falló (código {result.returncode}):\n{result.stderr}"
            )
    else:
        print(f"[etl] Aviso: no se encontró {GENERATE_DATA_SCRIPT.name}, se omite.")

    # 2) Levantar la API en segundo plano (no bloqueante)
    print(f"[etl] Iniciando {API_SERVER_SCRIPT.name} en segundo plano...")
    _api_process = subprocess.Popen(
        [sys.executable, str(API_SERVER_SCRIPT)],
        cwd=PROJECT_DIR,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 3) Esperar a que /health responda antes de seguir
    waited = 0.0
    while waited < STARTUP_TIMEOUT:
        if _is_api_up():
            print(f"[etl] API lista después de {waited:.1f}s.")
            return
        time.sleep(POLL_INTERVAL)
        waited += POLL_INTERVAL

    raise RuntimeError(
        f"La API no respondió en {BASE_URL}/health tras {STARTUP_TIMEOUT}s "
        f"de haber iniciado {API_SERVER_SCRIPT.name}. Revisa si el script "
        f"tiene otro puerto/ruta de health, o si tarda más en arrancar."
    )


def _fetch(endpoint: str, params: dict, key: str) -> list:
    """Llama un endpoint de la API y retorna la lista bajo `key`.

    Centraliza el manejo de errores de red/HTTP para los 3 endpoints
    (products, users, carts) en un solo lugar.
    """
    try:
        resp = requests.get(f"{BASE_URL}{endpoint}", params=params, timeout=15)
        resp.raise_for_status()
    except requests.exceptions.RequestException as e:
        raise RuntimeError(
            f"No se pudo conectar a la API en {BASE_URL}{endpoint}. "
            f"Verifica que el servicio esté corriendo. Detalle: {e}"
        ) from e

    payload = resp.json()
    if key not in payload:
        raise RuntimeError(
            f"La respuesta de {endpoint} no contiene la clave '{key}'. "
            f"Claves recibidas: {list(payload.keys())}"
        )
    return payload[key]


def _parse_literal(val):
    """Convierte strings tipo lista (ej. "[{...}]") a listas reales."""
    if isinstance(val, str):
        try:
            return ast.literal_eval(val)
        except (ValueError, SyntaxError):
            return []
    return val if isinstance(val, list) else []


def _load_products() -> pd.DataFrame:
    products = _fetch("/products", {"limit": 200}, "products")  # health indica 120 datos reales
    df = pd.DataFrame(products)

    # Se decide imputar ratings faltantes con el promedio general de la
    # base (no se encontró diferencia entre imputar por subgrupo vs.
    # general). Stock faltante se deja en 1 para poder operar
    # matemáticamente en proyecciones sin descartar el registro.
    try:
        df.fillna(value={"rating": DEFAULT_RATING, "stock": 1}, inplace=True)
    except Exception as e:
        print(f"Error while replacing NaNs: {e}")

    df = df[["id", "title", "category", "brand", "price", "discountPercentage",
              "sku", "stock", "rating", "reviews"]]

    df["priceSegment"] = np.where(
        df["price"] < 50, "Economy",
        np.where(df["price"] > 200, "Premium",
        np.where(df["price"] >= 50, "Mid", "Sin Clasificar"))
    )
    return df


def _load_users() -> pd.DataFrame:
    users = _fetch("/users", {"limit": 120}, "users")  # health indica 100 datos reales
    df = pd.DataFrame(users)
    # No se toma 'email', por lo que no se consideran los nulls de esa columna.
    return df[["id", "firstName", "lastName", "country", "retailerType"]]


def _load_carts() -> pd.DataFrame:
    carts = _fetch("/carts", {"limit": 250}, "carts")  # health indica 200 datos reales
    df_carts = pd.DataFrame(carts)

    df_carts["products"] = df_carts["products"].apply(_parse_literal)
    # explode() conserva el índice original duplicado (una fila por cada
    # producto del carrito, todas con el mismo índice de origen). Hay que
    # resetearlo a un índice único ANTES de concatenar, o pandas no puede
    # alinear este DataFrame con df_products_desanidado (que sí tiene
    # índice único) y lanza "Reindexing only valid with uniquely valued
    # Index objects".
    df_exploded = df_carts.explode("products").dropna(subset=["products"]).reset_index(drop=True)
    df_products_desanidado = pd.json_normalize(df_exploded["products"])

    df_final = pd.concat([
        df_exploded[["id"]].rename(columns={"id": "id_principal"}),
        df_products_desanidado,
    ], axis=1)

    # Quantities faltantes: se asume el peor caso (1) en vez de perder el registro.
    df_final["quantity"] = df_final["quantity"].fillna(1)

    df_carts_final = pd.merge(
        df_final, df_carts, left_on="id_principal", right_on="id", how="left"
    )

    df_subset = df_carts_final[[
        "id_principal", "userId", "totalProducts", "id_x",
        "quantity", "price", "orderDate", "status", "channel",
    ]].copy()

    df_subset["revenue"] = df_subset["price"] * df_subset["quantity"]
    df_subset = df_subset.rename(columns={"id_x": "productId"})
    return df_subset


def get_master_table() -> pd.DataFrame:
    """Ejecuta el ETL completo (products, users, carts) y retorna la
    tabla maestra 'merged' que consume el dashboard.

    Antes de llamar a la API, se asegura de que esté corriendo — si no
    lo está, la levanta automáticamente (ver _ensure_api_running)."""

    _ensure_api_running()

    df_products = _load_products()
    df_users = _load_users()
    df_carts_subset = _load_carts()

    # Unimos carts + users + products
    merged = pd.merge(df_carts_subset, df_users, left_on="userId", right_on="id", how="left")
    merged = pd.merge(merged, df_products, left_on="productId", right_on="id", how="left")

    # Los dos merges dejan columnas duplicadas por colisión de nombres:
    # 'id' aparece en users y products (id_x = user id, id_y = product id,
    # ambos redundantes con userId/productId) y 'price' aparece en carts
    # (precio de la transacción) y products (precio de catálogo).
    merged = merged.rename(columns={"price_x": "price", "price_y": "catalogPrice"})
    merged = merged.drop(columns=["id_x", "id_y"], errors="ignore")

    merged["orderDate"] = pd.to_datetime(merged["orderDate"])

    return merged


if __name__ == "__main__":
    # Permite probar el ETL de forma aislada: python etl.py
    result = get_master_table()
    print(result.shape)
    print(result.columns.tolist())
    print(result.head())