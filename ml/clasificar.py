"""Aplica el clasificador de intención entrenado a preguntas nuevas (OE4 → OE5).

Lo usa el panel de métricas para agrupar las preguntas reales por intención.
El modelo se entrena con `entrenar_clasificador.py` y se guarda en
`modelos/clasificador_intencion.joblib`.
"""

from __future__ import annotations

from functools import lru_cache

import joblib

from embeddings import ML_DIR, embed

MODEL_FILE = ML_DIR / "modelos" / "clasificador_intencion.joblib"


@lru_cache(maxsize=1)
def cargar_clasificador() -> dict:
    return joblib.load(MODEL_FILE)


def predecir_intencion(preguntas: list[str]) -> list[str]:
    if not preguntas:
        return []
    artefacto = cargar_clasificador()
    entrada = embed(preguntas) if artefacto["tipo"] == "embeddings" else preguntas
    return list(artefacto["modelo"].predict(entrada))
