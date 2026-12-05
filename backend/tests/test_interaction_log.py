import asyncio
import json

import pytest

from app.analytics import interaction_log
from app.analytics.interaction_log import Interaction, record_interaction, scrub_personal_data
from app.services import chat_stream


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Escríbeme a ana.perez@ejemplo.com", "Escríbeme a [email]"),
        ("Mi móvil es +34 612 345 678", "Mi móvil es [telefono]"),
        ("Soy 12345678Z, ¿me contratas?", "Soy [documento], ¿me contratas?"),
        ("Mira https://ejemplo.com/perfil", "Mira [url]"),
        ("¿Qué experiencia tiene Borja en 2024?", "¿Qué experiencia tiene Borja en 2024?"),
    ],
)
def test_scrub_personal_data(text, expected):
    assert scrub_personal_data(text) == expected


def test_answered_requires_ok_status_and_no_empty_tool():
    assert Interaction("q", "ok", 10, tools=["get_skills"]).answered
    assert not Interaction("q", "ok", 10, tools=["get_languages"], empty_tools=["get_languages"]).answered
    assert not Interaction(
        "q", "ok", 10, tools=["get_languages", "get_contact"], empty_tools=["get_languages"]
    ).answered
    assert not Interaction("q", "ok", 10).answered
    assert not Interaction("q", "error", 10, tools=["get_skills"]).answered


def test_record_interaction_writes_scrubbed_jsonl(tmp_path, monkeypatch):
    log_file = tmp_path / "interactions.jsonl"
    monkeypatch.setattr(interaction_log.settings, "MONGODB_URI", "")
    monkeypatch.setattr(interaction_log.settings, "INTERACTIONS_FILE", str(log_file))

    record_interaction(Interaction("Contacto: ana@x.com", "ok", 1200, tools=["get_contact"]))

    document = json.loads(log_file.read_text(encoding="utf-8"))
    assert document["question"] == "Contacto: [email]"
    assert document["answered"] is True
    assert "ip" not in document


def test_stream_records_one_interaction(monkeypatch):
    async def fake_stream(prompt, system_instruction=None):
        yield {"type": "started"}
        yield {"type": "tool_call", "tool": "get_skills"}
        yield {"type": "tool_done", "tool": "get_skills", "empty": False}
        yield {"type": "tool_done", "tool": "get_languages", "empty": True}
        yield {"type": "done", "response": {"language": "es", "widgets": [{"type": "skills"}]}}
        # Tras "done" no debe registrarse nada más que esta única interacción.

    recorded: list[Interaction] = []
    monkeypatch.setattr(chat_stream, "stream_answer_events", fake_stream)
    monkeypatch.setattr(chat_stream, "record_interaction", recorded.append)

    async def consume():
        return [event async for event in chat_stream.stream_chat_events("¿Qué sabe hacer?")]

    events = asyncio.run(consume())

    assert [event["type"] for event in events][-1] == "done"
    assert len(recorded) == 1
    interaction = recorded[0]
    assert interaction.status == "ok"
    assert interaction.language == "es"
    assert interaction.tools == ["get_skills", "get_languages"]
    assert interaction.empty_tools == ["get_languages"]
    assert interaction.widget_types == ["skills"]
    assert not interaction.answered  # idiomas vino vacío
