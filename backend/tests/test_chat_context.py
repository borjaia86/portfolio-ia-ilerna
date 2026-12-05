from datetime import date

from app.services.chat_context import build_agent_prompt


def test_prompt_incluye_la_fecha_de_hoy():
    prompt = build_agent_prompt("¿Dónde trabaja?", today=date(2026, 12, 5))
    assert "## TODAY'S DATE\n2026-12-05" in prompt
    assert prompt.rstrip().endswith("¿Dónde trabaja?")


def test_prompt_mantiene_el_contexto_de_sesion():
    prompt = build_agent_prompt("¿Y su formación?", shown_widget_types=["experience"], today=date(2026, 12, 5))
    assert "ALREADY visible on the dashboard: experience" in prompt
    assert prompt.index("DASHBOARD CONTEXT") < prompt.index("TODAY'S DATE") < prompt.index("VISITOR QUESTION")
