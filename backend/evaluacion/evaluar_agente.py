"""Ejecuta el banco de preguntas contra el agente real y mide el % de aciertos (OE2).

Objetivo de la propuesta: el agente responde sin inventar datos al menos el
90 % del banco. Cada pregunta se lanza contra Gemini (con el mismo harness de
reintentos que usa la API) y se evalúa con `criterios.evaluar`.

Uso (desde backend/):
    .venv\\Scripts\\python -m evaluacion.evaluar_agente
    .venv\\Scripts\\python -m evaluacion.evaluar_agente --solo man-01 sin-02

Genera `evaluacion/resultados/informe.json` e `informe.md`. Espera unos
segundos entre preguntas para no agotar la cuota por minuto de la capa
gratuita (error 429).
"""

from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from app.ai.gemini_agent import generate_with_events
from app.prompts import SYSTEM_PROMPT
from evaluacion.criterios import ResultadoPregunta, evaluar

DIR = Path(__file__).resolve().parent
BANCO = DIR / "banco_preguntas.json"
RESULTADOS = DIR / "resultados"
OBJETIVO = 0.90
PAUSA_SEGUNDOS = 4


def ejecutar_pregunta(item: dict) -> ResultadoPregunta:
    herramientas: list[str] = []

    def on_event(event: dict) -> None:
        if event["type"] == "tool_call":
            herramientas.append(event["tool"])

    inicio = time.perf_counter()
    try:
        respuesta = generate_with_events(item["pregunta"], SYSTEM_PROMPT, on_event).model_dump()
    except Exception as error:  # noqa: BLE001 — un error cuenta como fallo, no detiene el banco
        resultado = ResultadoPregunta(item["id"], item["tipo"], item["pregunta"], False, [f"error: {error}"[:200]])
    else:
        resultado = evaluar(item, herramientas, respuesta)
    resultado.segundos = round(time.perf_counter() - inicio, 1)
    return resultado


def informe_markdown(resultados: list[ResultadoPregunta], tasa: float) -> str:
    por_tipo: dict[str, list[bool]] = defaultdict(list)
    for r in resultados:
        por_tipo[r.tipo].append(r.acierto)

    lineas = [
        "# Evaluación del agente con el banco de preguntas",
        "",
        f"Fecha: {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC · Aciertos: "
        f"**{sum(r.acierto for r in resultados)}/{len(resultados)} ({tasa:.0%})** · Objetivo: {OBJETIVO:.0%}",
        "",
        "| Tipo | Aciertos |",
        "|---|---|",
        *[f"| {tipo} | {sum(v)}/{len(v)} |" for tipo, v in por_tipo.items()],
        "",
        "| Id | Pregunta | Resultado | Herramientas | Segundos |",
        "|---|---|---|---|---|",
    ]
    for r in resultados:
        estado = "✅" if r.acierto else "❌ " + "; ".join(r.fallos)
        lineas.append(f"| {r.id} | {r.pregunta} | {estado} | {', '.join(r.herramientas_usadas) or '—'} | {r.segundos} |")
    return "\n".join(lineas) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solo", nargs="*", help="ids de pregunta a ejecutar (por defecto, todas)")
    parser.add_argument(
        "--repetir-errores",
        action="store_true",
        help="repite solo las preguntas que fallaron por un error de la API (no por la respuesta) "
        "en el último informe y combina el resultado con el resto",
    )
    parser.add_argument("--pausa", type=float, default=PAUSA_SEGUNDOS, help="segundos de espera entre preguntas")
    args = parser.parse_args()

    banco = json.loads(BANCO.read_text(encoding="utf-8"))
    anteriores: dict[str, ResultadoPregunta] = {}
    if args.repetir_errores:
        informe = json.loads((RESULTADOS / "informe.json").read_text(encoding="utf-8"))
        anteriores = {r["id"]: ResultadoPregunta(**r) for r in informe["resultados"]}
        con_error = {i for i, r in anteriores.items() if any(f.startswith("error:") for f in r.fallos)}
        banco = [item for item in banco if item["id"] in con_error]
    elif args.solo:
        banco = [item for item in banco if item["id"] in args.solo]

    nuevos: dict[str, ResultadoPregunta] = {}
    for i, item in enumerate(banco, start=1):
        resultado = ejecutar_pregunta(item)
        nuevos[item["id"]] = resultado
        marca = "OK " if resultado.acierto else "FALLO"
        print(f"[{i:2}/{len(banco)}] {marca} {item['id']:7} {resultado.segundos:5.1f}s  {'; '.join(resultado.fallos)}")
        if i < len(banco):
            time.sleep(args.pausa)

    resultados = list((anteriores | nuevos).values())
    tasa = sum(r.acierto for r in resultados) / len(resultados)
    print(f"\nAciertos: {sum(r.acierto for r in resultados)}/{len(resultados)} ({tasa:.1%}) · objetivo {OBJETIVO:.0%}")

    RESULTADOS.mkdir(exist_ok=True)
    (RESULTADOS / "informe.json").write_text(
        json.dumps(
            {"tasa_acierto": round(tasa, 4), "objetivo": OBJETIVO, "resultados": [asdict(r) for r in resultados]},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (RESULTADOS / "informe.md").write_text(informe_markdown(resultados, tasa), encoding="utf-8")
    print(f"Informe: {(RESULTADOS / 'informe.md').relative_to(DIR.parent)}")


if __name__ == "__main__":
    main()
