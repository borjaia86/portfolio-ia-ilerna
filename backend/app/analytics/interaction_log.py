"""Registro anónimo de las interacciones con el asistente (OE5).

Cada pregunta respondida (o fallida) genera un documento con lo mínimo
necesario para el análisis posterior: la pregunta sin datos personales, el
idioma, las herramientas que usó el agente, cuáles devolvieron datos vacíos,
el tiempo de respuesta y si terminó bien. No se guarda la IP ni ningún
identificador del visitante (minimización de datos, RGPD).

Destino:
- `MONGODB_URI` definida → colección de MongoDB Atlas (producción).
- sin ella → archivo JSONL local (`INTERACTIONS_FILE`), útil en desarrollo y
  para generar datos de prueba del pipeline.

El registro nunca puede romper el chat: cualquier fallo al guardar se anota
en el log del servidor y se descarta.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)

# Datos personales que un visitante podría escribir en su pregunta.
_PII_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[email]"),
    (re.compile(r"https?://\S+|www\.\S+"), "[url]"),
    (re.compile(r"\b[XYZxyz]?\d{7,8}[A-Za-z]\b"), "[documento]"),  # DNI / NIE
    (re.compile(r"(?:\+\d{1,3}[\s-]?)?(?:\d[\s-]?){9,}"), "[telefono]"),
]


def scrub_personal_data(text: str) -> str:
    """Sustituye emails, URLs, DNI/NIE y teléfonos por marcadores."""

    for pattern, placeholder in _PII_PATTERNS:
        text = pattern.sub(placeholder, text)
    return text.strip()


@dataclass
class Interaction:
    question: str
    status: str  # "ok" | "error"
    latency_ms: int
    language: str | None = None
    tools: list[str] = field(default_factory=list)
    empty_tools: list[str] = field(default_factory=list)
    widget_types: list[str] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @property
    def answered(self) -> bool:
        """Se considera respondida si terminó bien, consultó alguna herramienta
        y ninguna vino vacía. Si una vino vacía, a esa parte de la pregunta el
        agente solo puede contestar que no tiene datos (ej.: idiomas vacío
        aunque el contacto sí devuelva datos)."""

        return self.status == "ok" and bool(self.tools) and not self.empty_tools

    def to_document(self) -> dict[str, Any]:
        document = asdict(self)
        document["question"] = scrub_personal_data(self.question)
        document["answered"] = self.answered
        return document


@lru_cache(maxsize=1)
def _mongo_collection():
    from pymongo import MongoClient  # import diferido: solo hace falta en producción

    client = MongoClient(settings.MONGODB_URI, serverSelectionTimeoutMS=5000)
    return client[settings.MONGODB_DB][settings.MONGODB_COLLECTION]


def _write_jsonl(document: dict[str, Any]) -> None:
    path = Path(settings.INTERACTIONS_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(document, ensure_ascii=False) + "\n")


def record_interaction(interaction: Interaction) -> None:
    """Guarda la interacción. Bloqueante: llamarla con `asyncio.to_thread`."""

    if not settings.INTERACTIONS_ENABLED:
        return
    document = interaction.to_document()
    try:
        if settings.MONGODB_URI:
            _mongo_collection().insert_one(document)
        else:
            _write_jsonl(document)
    except Exception:  # noqa: BLE001 — el registro nunca debe tumbar el chat
        logger.warning("No se pudo registrar la interacción", exc_info=True)
