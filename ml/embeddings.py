"""Embeddings de Gemini con caché en disco (OE4).

Convierte preguntas en vectores con `gemini-embedding-001`. Cada texto ya
calculado se guarda en `ml/cache/embeddings.npz`, así que volver a entrenar o
abrir el panel no gasta cuota de la capa gratuita.

Se usa desde `entrenar_clasificador.py`, `agrupar_temas.py` y el panel de
Streamlit.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

ML_DIR = Path(__file__).resolve().parent
CACHE_DIR = ML_DIR / "cache"

MODEL = "gemini-embedding-001"
DIMENSIONS = 768  # suficiente para clasificar frases cortas y 4 veces más ligero que 3072
BATCH_SIZE = 50
RETRYABLE_CODES = {429, 500, 503, 504}

# La clave vive en backend/.env (o en el entorno, en Streamlit Cloud).
load_dotenv(ML_DIR.parent / "backend" / ".env")


def _client() -> genai.Client:
    return genai.Client(api_key=os.environ["GEMINI_API_KEY"])


def _cache_file(task_type: str) -> Path:
    # Un archivo por tipo de tarea: Gemini optimiza el vector según el uso
    # (CLASSIFICATION para el clasificador, CLUSTERING para k-means).
    return CACHE_DIR / f"embeddings_{task_type.lower()}.npz"


def _load_cache(task_type: str) -> dict[str, np.ndarray]:
    path = _cache_file(task_type)
    if not path.exists():
        return {}
    data = np.load(path, allow_pickle=False)
    return dict(zip(data["texts"].tolist(), data["vectors"]))


def _save_cache(task_type: str, cache: dict[str, np.ndarray]) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    texts = list(cache)
    np.savez_compressed(_cache_file(task_type), texts=np.array(texts), vectors=np.stack([cache[t] for t in texts]))


def _embed_batch(client: genai.Client, texts: list[str], task_type: str, max_retries: int = 5) -> list[np.ndarray]:
    config = types.EmbedContentConfig(task_type=task_type, output_dimensionality=DIMENSIONS)
    for attempt in range(max_retries + 1):
        try:
            result = client.models.embed_content(model=MODEL, contents=texts, config=config)
            return [np.asarray(e.values, dtype=np.float32) for e in result.embeddings]
        except genai_errors.APIError as error:
            if error.code not in RETRYABLE_CODES or attempt == max_retries:
                raise
            delay = 2 * 2**attempt
            print(f"  embeddings: error {error.code}, reintento en {delay}s")
            time.sleep(delay)
    raise RuntimeError("inalcanzable")


def embed(texts: list[str], task_type: str = "CLASSIFICATION") -> np.ndarray:
    """Devuelve una matriz (n_textos × DIMENSIONS) con vectores normalizados (norma 1)."""

    cache = _load_cache(task_type)
    missing = list(dict.fromkeys(t for t in texts if t not in cache))
    if missing:
        client = _client()
        for start in range(0, len(missing), BATCH_SIZE):
            batch = missing[start : start + BATCH_SIZE]
            for text, vector in zip(batch, _embed_batch(client, batch, task_type)):
                cache[text] = vector / np.linalg.norm(vector)
        _save_cache(task_type, cache)
    return np.stack([cache[t] for t in texts])
