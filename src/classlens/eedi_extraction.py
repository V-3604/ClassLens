"""GPT-5.6 extraction of a narrow symbolic representation from official Eedi items."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .llm import complete


def extract_item(row: dict[str, Any]) -> dict[str, str]:
    """Extract a rule-compatible expression and the displayed wrong-answer value."""
    prompt_template = (Path(__file__).parents[2] / "prompts" / "extraction.md").read_text(encoding="utf-8")
    raw = complete(
        f"{prompt_template}\n\nOfficial question context:\n{row['question_text']}\n"
        f"Labeled wrong answer: {row['wrong_answer']}",
        temperature=0.0,
        reasoning_effort="medium",
    )
    try:
        result = json.loads(raw)
    except json.JSONDecodeError as error:
        raise RuntimeError("Eedi extraction did not return valid JSON.") from error
    expression = str(result.get("expression", "")).strip()
    distractor = str(result.get("distractor", "")).strip()
    if not expression or not distractor:
        raise RuntimeError("Eedi extraction must return non-empty expression and distractor fields.")
    return {
        "misconception_id": str(row["misconception_id"]),
        "expression": expression,
        "distractor": distractor,
    }
