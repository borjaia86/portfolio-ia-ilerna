"""ETL del histórico de interacciones para el panel de métricas (OE5).

Ciclo del dato:
1. Ingesta: documentos de MongoDB Atlas (producción) o líneas del archivo
   JSONL que escribe el backend en desarrollo.
2. Limpieza: tipos correctos, fechas en UTC, idioma desconocido marcado,
   preguntas vacías descartadas y duplicados exactos eliminados.
3. Transformación: una fila por interacción y una fila por herramienta usada.
4. Indicadores: los 4 KPI del panel (temas, herramientas, tiempos y
   preguntas sin respuesta).

Las funciones no dependen de Streamlit para poder probarlas por separado.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

COLUMNAS = ["timestamp", "question", "language", "status", "latency_ms", "tools", "empty_tools", "widget_types", "answered"]
OBJETIVO_LATENCIA_MS = 10_000  # OE3 de la propuesta: menos de 10 s en el 90 % de las preguntas


def cargar_jsonl(path: str | Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    registros = []
    with path.open(encoding="utf-8") as archivo:
        for linea in archivo:
            linea = linea.strip()
            if linea:
                try:
                    registros.append(json.loads(linea))
                except json.JSONDecodeError:
                    continue  # una línea corrupta no invalida el resto del histórico
    return registros


def cargar_mongodb(uri: str, base: str, coleccion: str) -> list[dict]:
    from pymongo import MongoClient

    cliente = MongoClient(uri, serverSelectionTimeoutMS=5000)
    return list(cliente[base][coleccion].find({}, {"_id": 0}))


@dataclass
class Calidad:
    """Resumen de calidad del histórico antes y después de limpiar."""

    filas_originales: int
    filas_validas: int
    duplicados: int
    preguntas_vacias: int
    sin_idioma: int


def limpiar(registros: list[dict]) -> tuple[pd.DataFrame, Calidad]:
    df = pd.DataFrame(registros)
    originales = len(df)
    for columna in COLUMNAS:
        if columna not in df:
            df[columna] = None
    df = df[COLUMNAS].copy()

    df["question"] = df["question"].fillna("").astype(str).str.strip()
    vacias = int((df["question"] == "").sum())
    df = df[df["question"] != ""]

    for columna in ["tools", "empty_tools", "widget_types"]:
        df[columna] = df[columna].apply(lambda valor: list(valor) if isinstance(valor, list) else [])

    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    df["latency_ms"] = pd.to_numeric(df["latency_ms"], errors="coerce")
    sin_idioma = int(df["language"].isna().sum())
    df["language"] = df["language"].fillna("desconocido")
    df["answered"] = df["answered"].fillna(False).astype(bool)

    clave = df["timestamp"].astype(str) + "|" + df["question"]
    duplicados = int(clave.duplicated().sum())
    df = df[~clave.duplicated()].sort_values("timestamp").reset_index(drop=True)

    return df, Calidad(originales, len(df), duplicados, vacias, sin_idioma)


def uso_herramientas(df: pd.DataFrame) -> pd.DataFrame:
    """KPI 2: veces que se usa cada herramienta y cuántas volvieron vacías."""

    filas = [
        {"herramienta": tool, "vacia": tool in vacias}
        for tools, vacias in zip(df["tools"], df["empty_tools"])
        for tool in tools
    ]
    if not filas:
        return pd.DataFrame(columns=["herramienta", "usos", "vacias"])
    return (
        pd.DataFrame(filas)
        .groupby("herramienta")
        .agg(usos=("vacia", "size"), vacias=("vacia", "sum"))
        .sort_values("usos", ascending=False)
        .reset_index()
    )


def tiempos_respuesta(df: pd.DataFrame) -> dict[str, float]:
    """KPI 3: percentiles de latencia de las respuestas correctas, en segundos."""

    ok = df.loc[df["status"] == "ok", "latency_ms"].dropna() / 1000
    if ok.empty:
        return {"p50": 0.0, "p90": 0.0, "max": 0.0, "bajo_objetivo": 0.0}
    return {
        "p50": round(float(ok.quantile(0.5)), 2),
        "p90": round(float(ok.quantile(0.9)), 2),
        "max": round(float(ok.max()), 2),
        "bajo_objetivo": round(float((ok * 1000 < OBJETIVO_LATENCIA_MS).mean()), 4),
    }


def sin_respuesta(df: pd.DataFrame) -> tuple[float, pd.DataFrame]:
    """KPI 4: porcentaje y lista de preguntas sin respuesta (error o datos vacíos)."""

    if df.empty:
        return 0.0, df
    pendientes = df[~df["answered"]]
    return round(len(pendientes) / len(df), 4), pendientes[["timestamp", "question", "status", "empty_tools"]]


def temas(intenciones: pd.Series) -> pd.DataFrame:
    """KPI 1: preguntas por intención predicha por el clasificador."""

    conteo = intenciones.value_counts().rename_axis("intencion").reset_index(name="preguntas")
    conteo["porcentaje"] = (conteo["preguntas"] / conteo["preguntas"].sum()).round(4)
    return conteo
