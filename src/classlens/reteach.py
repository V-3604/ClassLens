"""Generate editable, misconception-specific reteach plans via GPT-5.6."""

from __future__ import annotations

import json
from pathlib import Path

from .llm import complete
from .models import Misconception, ReteachPlan


def generate_reteach(misconception: Misconception, *, recheck_item: str = "Use a verified factory item.") -> ReteachPlan:
    """Return a structured, editable reteach plan for one named misconception."""
    prompt_template = (Path(__file__).parents[2] / "prompts" / "reteach.md").read_text(encoding="utf-8")
    raw = complete(
        f"{prompt_template}\n\nMisconception ID: {misconception.misconception_id}\n"
        f"Misconception: {misconception.text}",
        temperature=0.0,
        reasoning_effort="medium",
    )
    try:
        result = json.loads(raw)
        practice = result["practice_problems"]
    except (KeyError, TypeError, json.JSONDecodeError) as error:
        raise RuntimeError("Reteach generation did not return the required JSON fields.") from error
    if not isinstance(practice, list) or len(practice) != 3:
        raise RuntimeError("Reteach generation must return exactly three practice problems.")
    return ReteachPlan(
        misconception=misconception,
        worked_example=str(result["worked_example"]),
        counterexample=str(result["counterexample"]),
        practice_problems=[str(problem) for problem in practice],
        recheck_item=recheck_item,
    )
