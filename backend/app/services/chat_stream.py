"""Servicio de chat con streaming SSE."""

import asyncio
import time
from collections.abc import AsyncIterator

from app.ai.gemini_agent import stream_answer_events
from app.analytics import Interaction, record_interaction
from app.prompts import SYSTEM_PROMPT
from app.services.chat_context import build_agent_prompt


async def stream_chat_events(
    question: str,
    *,
    shown_widget_types: list[str] | None = None,
    prior_questions: list[str] | None = None,
) -> AsyncIterator[dict]:
    prompt = build_agent_prompt(
        question,
        shown_widget_types=shown_widget_types,
        prior_questions=prior_questions,
    )

    started = time.perf_counter()
    interaction = Interaction(question=question, status="error", latency_ms=0)

    async for event in stream_answer_events(prompt, system_instruction=SYSTEM_PROMPT):
        if event["type"] == "tool_done":
            interaction.tools.append(event["tool"])
            if event.get("empty"):
                interaction.empty_tools.append(event["tool"])
        elif event["type"] == "done":
            response = event["response"]
            interaction.status = "ok"
            interaction.language = response.get("language")
            interaction.widget_types = [widget["type"] for widget in response.get("widgets", [])]
        yield event

    interaction.latency_ms = round((time.perf_counter() - started) * 1000)
    await asyncio.to_thread(record_interaction, interaction)
