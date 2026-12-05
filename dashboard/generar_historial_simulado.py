"""Genera un histórico SIMULADO de interacciones para probar el panel (OE5).

El panel necesita bastantes preguntas para que sus métricas y el agrupamiento
con k-means tengan sentido, y el histórico real de desarrollo apenas tiene
unas pocas. Este script crea un histórico ficticio con la MISMA estructura que
escribe el backend (app/analytics/interaction_log.py), a partir del conjunto
sintético de preguntas de ml/data/preguntas_sinteticas.csv.

Los datos son inventados: sirven para enseñar el panel, no para medir nada.
El panel indica siempre cuándo está mostrando el histórico simulado.

Uso (desde la raíz del proyecto):
    backend\\.venv\\Scripts\\python dashboard\\generar_historial_simulado.py
"""

from __future__ import annotations

import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PREGUNTAS = RAIZ / "ml" / "data" / "preguntas_sinteticas.csv"
SALIDA = Path(__file__).resolve().parent / "datos_simulados" / "historial_simulado.jsonl"

TOTAL = 320
INICIO = datetime(2026, 11, 6, tzinfo=timezone.utc)
DIAS = 28
SEMILLA = 2026  # misma semilla → mismo histórico en cada ejecución

# Herramientas y bloques visuales que usa el agente según la intención.
# Cada opción: (herramientas, tipos de widget, peso).
RESPUESTAS = {
    "experiencia": [
        (["get_experience"], ["experience"], 6),
        (["get_experience", "get_timeline"], ["experience", "timeline"], 2),
    ],
    "formacion": [
        (["get_education"], ["education"], 5),
        (["get_education", "get_certifications"], ["education", "certifications"], 3),
    ],
    "proyectos": [
        (["get_projects"], ["projects"], 7),
        (["get_projects", "get_skills"], ["projects", "technology-cloud"], 2),
    ],
    "habilidades": [
        (["get_skills"], ["skills"], 5),
        (["get_soft_skills"], ["soft-skills"], 2),
        (["get_languages"], ["languages"], 2),
    ],
    "contacto": [
        (["get_contact"], ["contact"], 8),
        (["get_languages", "get_contact"], ["languages", "contact"], 1),
    ],
    "fuera_de_ambito": [
        ([], ["text"], 1),
    ],
}

# Peso de cada intención en el tráfico simulado (lo más preguntado arriba).
PESO_INTENCION = {
    "experiencia": 26,
    "proyectos": 22,
    "habilidades": 20,
    "formacion": 14,
    "contacto": 10,
    "fuera_de_ambito": 8,
}


def leer_preguntas() -> dict[str, list[tuple[str, str]]]:
    por_intencion: dict[str, list[tuple[str, str]]] = {}
    with PREGUNTAS.open(encoding="utf-8") as archivo:
        for fila in csv.DictReader(archivo):
            por_intencion.setdefault(fila["intencion"], []).append((fila["pregunta"], fila["idioma"]))
    return por_intencion


def momento(rng: random.Random) -> datetime:
    """Fecha y hora con más tráfico entre semana y en horario de tarde."""
    while True:
        dia = INICIO + timedelta(days=rng.randrange(DIAS))
        if dia.weekday() < 5 or rng.random() < 0.45:
            break
    hora = min(23, max(7, round(rng.gauss(17, 3.5))))
    return dia.replace(hour=hora, minute=rng.randrange(60), second=rng.randrange(60))


def interaccion(rng: random.Random, por_intencion: dict[str, list[tuple[str, str]]]) -> dict:
    intencion = rng.choices(list(PESO_INTENCION), weights=list(PESO_INTENCION.values()))[0]
    pregunta, idioma = rng.choice(por_intencion[intencion])
    opciones = RESPUESTAS[intencion]
    tools, widgets, _ = rng.choices(opciones, weights=[o[2] for o in opciones])[0]
    tools, widgets = list(tools), list(widgets)

    status = "ok"
    empty_tools: list[str] = []
    latencia = rng.lognormvariate(8.1, 0.38)  # mediana ≈ 3,3 s

    sorteo = rng.random()
    if sorteo < 0.03:  # fallo del modelo tras agotar reintentos
        status, idioma, widgets = "error", None, []
        latencia = rng.uniform(9_000, 16_000)
    elif sorteo < 0.08 and tools:  # la herramienta no tenía datos para responder
        empty_tools = [tools[0]]
        widgets = ["text"]

    return {
        "question": pregunta,
        "status": status,
        "latency_ms": int(latencia),
        "language": idioma,
        "tools": tools,
        "empty_tools": empty_tools,
        "widget_types": widgets,
        "timestamp": momento(rng).isoformat(),
        "answered": status == "ok" and bool(tools) and not empty_tools,
        "simulated": True,
    }


def main() -> None:
    rng = random.Random(SEMILLA)
    por_intencion = leer_preguntas()
    registros = sorted((interaccion(rng, por_intencion) for _ in range(TOTAL)), key=lambda r: r["timestamp"])
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    with SALIDA.open("w", encoding="utf-8") as archivo:
        for registro in registros:
            archivo.write(json.dumps(registro, ensure_ascii=False) + "\n")
    print(f"{len(registros)} interacciones simuladas en {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
