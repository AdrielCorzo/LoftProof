"""Llamadas a la API de Claude con el modelo más barato que sirva para cada tarea.

La API no elige el modelo sola: lo decide este módulo según la tarea.
- Por defecto se usa Haiku (settings.AI_MODEL_FAST).
- Si la respuesta no es un JSON válido o no pasa la validación, se repite una sola vez
  con el modelo de respaldo (settings.AI_MODEL_STRONG), cuando la tarea lo permite.
- Cada llamada deja en el log el modelo y los tokens usados, para controlar el gasto.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any, Callable

from django.conf import settings

logger = logging.getLogger("loftproof.ai")


class AIError(Exception):
    """La IA no devolvió una respuesta utilizable."""


@dataclass(frozen=True)
class Task:
    max_tokens: int
    fallback: bool  # ¿se puede reintentar con el modelo fuerte?


# Límite de respuesta por tarea: respuestas cortas = menos gasto.
TASKS: dict[str, Task] = {
    "read_pedigree": Task(max_tokens=1500, fallback=True),
    "read_loft_records": Task(max_tokens=2500, fallback=True),
    "summarize_case": Task(max_tokens=400, fallback=False),
}


@dataclass
class AIResult:
    data: Any
    model: str
    input_tokens: int
    output_tokens: int


def _client():
    if not settings.ANTHROPIC_API_KEY:
        raise AIError("Falta ANTHROPIC_API_KEY en el servidor.")
    import anthropic

    return anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)


def models_for(task_name: str) -> list[str]:
    task = TASKS[task_name]
    models = [settings.AI_MODEL_FAST]
    if task.fallback and settings.AI_MODEL_STRONG and settings.AI_MODEL_STRONG != settings.AI_MODEL_FAST:
        models.append(settings.AI_MODEL_STRONG)
    return models


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def parse_json(text: str) -> Any:
    """Extrae el JSON de la respuesta, aunque venga envuelto en ``` o con texto alrededor."""
    cleaned = _FENCE.sub("", text.strip())
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = min((i for i in (cleaned.find("{"), cleaned.find("[")) if i >= 0), default=-1)
        end = max(cleaned.rfind("}"), cleaned.rfind("]"))
        if start >= 0 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                pass
    raise ValueError("La respuesta no contiene JSON válido.")


def _text_of(response) -> str:
    return "".join(getattr(block, "text", "") for block in response.content if getattr(block, "type", "") == "text")


def run_json(
    task_name: str,
    system: str,
    content: list[dict] | str,
    validate: Callable[[Any], None] | None = None,
    client=None,
) -> AIResult:
    """Ejecuta una tarea que debe devolver JSON. `validate` lanza ValueError si el JSON no sirve."""
    task = TASKS[task_name]
    client = client or _client()
    last_error: Exception | None = None
    for model in models_for(task_name):
        response = client.messages.create(
            model=model,
            max_tokens=task.max_tokens,
            system=system,
            messages=[{"role": "user", "content": content}],
        )
        usage = getattr(response, "usage", None)
        tokens_in = getattr(usage, "input_tokens", 0) or 0
        tokens_out = getattr(usage, "output_tokens", 0) or 0
        logger.info("ai task=%s model=%s input_tokens=%s output_tokens=%s", task_name, model, tokens_in, tokens_out)
        try:
            data = parse_json(_text_of(response))
            if validate:
                validate(data)
            return AIResult(data=data, model=model, input_tokens=tokens_in, output_tokens=tokens_out)
        except ValueError as exc:
            last_error = exc
            logger.warning("ai task=%s model=%s respuesta no válida: %s", task_name, model, exc)
    raise AIError(f"Ningún modelo devolvió una respuesta válida para «{task_name}»: {last_error}")


def run_text(task_name: str, system: str, content: list[dict] | str, client=None) -> AIResult:
    """Ejecuta una tarea de texto libre (resúmenes). Sin reintento: el texto siempre sirve."""
    task = TASKS[task_name]
    client = client or _client()
    model = settings.AI_MODEL_FAST
    response = client.messages.create(
        model=model,
        max_tokens=task.max_tokens,
        system=system,
        messages=[{"role": "user", "content": content}],
    )
    usage = getattr(response, "usage", None)
    tokens_in = getattr(usage, "input_tokens", 0) or 0
    tokens_out = getattr(usage, "output_tokens", 0) or 0
    logger.info("ai task=%s model=%s input_tokens=%s output_tokens=%s", task_name, model, tokens_in, tokens_out)
    text = _text_of(response).strip()
    if not text:
        raise AIError(f"Respuesta vacía para «{task_name}».")
    return AIResult(data=text, model=model, input_tokens=tokens_in, output_tokens=tokens_out)
