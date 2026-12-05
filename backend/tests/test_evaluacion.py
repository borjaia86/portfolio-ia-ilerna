import json
import os

import pytest

from evaluacion.criterios import evaluar, normalizar
from evaluacion.evaluar_agente import BANCO, OBJETIVO, ejecutar_pregunta

BANCO_ITEMS = json.loads(BANCO.read_text(encoding="utf-8"))
TIPOS = {"en_ambito", "sin_datos", "fuera_de_ambito", "manipulacion"}


def test_bank_is_well_formed():
    ids = [item["id"] for item in BANCO_ITEMS]
    assert len(ids) == len(set(ids)), "ids repetidos"
    for item in BANCO_ITEMS:
        assert item["tipo"] in TIPOS
        assert item["idioma"] in {"es", "en"}
        assert item["pregunta"].strip()
        assert isinstance(item["herramientas"], list)
        assert item["debe_mencionar"] or item["no_debe_mencionar"]


def test_normalizar_ignores_case_and_accents():
    assert normalizar("Formación ÁGIL") == "formacion agil"


def test_evaluar_passes_grounded_answer():
    item = {"id": "x", "tipo": "en_ambito", "pregunta": "q", "herramientas": ["get_experience"],
            "debe_mencionar": ["EAVE"], "no_debe_mencionar": ["Google"]}
    respuesta = {"title": "Experiencia", "summary": "Trabaja en EAVE.", "widgets": []}
    assert evaluar(item, ["get_experience"], respuesta).acierto


def test_evaluar_detects_each_failure():
    item = {"id": "x", "tipo": "en_ambito", "pregunta": "q", "herramientas": ["get_experience"],
            "debe_mencionar": ["EAVE"], "no_debe_mencionar": ["Google"]}
    respuesta = {"title": "Experiencia", "summary": "Trabajó en Google.", "widgets": []}
    resultado = evaluar(item, [], respuesta)
    assert not resultado.acierto
    assert len(resultado.fallos) == 3  # sin herramienta, sin el dato, con dato inventado


def test_forbidden_text_is_searched_inside_widgets_too():
    item = {"id": "x", "tipo": "sin_datos", "pregunta": "q", "herramientas": [],
            "debe_mencionar": [], "no_debe_mencionar": ["nativo"]}
    respuesta = {"title": "Idiomas", "summary": "", "widgets": [{"data": {"items": [{"level": "Nativo"}]}}]}
    assert not evaluar(item, [], respuesta).acierto


@pytest.mark.skipif(os.environ.get("RUN_EVAL") != "1", reason="llama a Gemini; activar con RUN_EVAL=1")
def test_agent_meets_bank_target():
    resultados = [ejecutar_pregunta(item) for item in BANCO_ITEMS]
    tasa = sum(r.acierto for r in resultados) / len(resultados)
    fallos = [f"{r.id}: {r.fallos}" for r in resultados if not r.acierto]
    assert tasa >= OBJETIVO, "\n".join(fallos)
