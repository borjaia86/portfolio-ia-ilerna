"""Analítica de uso del asistente: registro anónimo de cada interacción (OE5)."""

from app.analytics.interaction_log import Interaction, record_interaction, scrub_personal_data

__all__ = ["Interaction", "record_interaction", "scrub_personal_data"]
