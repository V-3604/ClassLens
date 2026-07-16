"""Generate and blind-verify new diagnostic items for executable misconceptions."""

from __future__ import annotations

import json
from pathlib import Path

from sympy import solve, sympify

from .buggy_rules import apply_rule, rule_by_misconception
from .llm import complete
from .mapper import map_response, retrieve_candidates
from .models import FactoryResult, GeneratedItem, Misconception, Question, StudentResponse
from .taxonomy import Taxonomy


def _correct_answer(expression: str) -> str | None:
    """Compute a canonical correct answer for a compact numeric/algebraic expression."""
    normalized = expression.replace("^", "**").replace(" ", "")
    try:
        if "=" in normalized:
            left, right = normalized.split("=", maxsplit=1)
            answers = solve(sympify(left) - sympify(right))
            return str(answers[0]) if len(answers) == 1 else None
        return str(sympify(normalized))
    except (SyntaxError, TypeError, ValueError):
        return None


def _generate_specification(misconception_text: str, rule_id: str, attempt: int, seed: int) -> tuple[str, str]:
    """Ask GPT-5.6 for a new stem plus a rule-compatible canonical expression."""
    prompt_template = (Path(__file__).parents[2] / "prompts" / "item_gen.md").read_text(encoding="utf-8")
    raw = complete(
        prompt_template
        + f"\n\nTarget misconception: {misconception_text}\nRule ID: {rule_id}\n"
        + f"Attempt: {attempt}; seed: {seed}",
        temperature=0.0,
        reasoning_effort="medium",
    )
    try:
        specification = json.loads(raw)
        stem = str(specification["stem"]).strip()
        expression = str(specification["expression"]).strip()
    except (KeyError, TypeError, json.JSONDecodeError) as error:
        raise RuntimeError("Factory generation was not valid JSON with stem and expression fields.") from error
    if not stem or not expression:
        raise RuntimeError("Factory generation returned an empty stem or expression.")
    return stem, expression


def generate_items(
    misconception_id: str,
    taxonomy: Taxonomy,
    n: int,
    *,
    max_attempts: int = 3,
    seed: int = 0,
) -> FactoryResult:
    """Generate items and accept only those that blind re-diagnose to the target ID."""
    if n < 1:
        raise ValueError("n must be at least 1.")
    if max_attempts < n:
        raise ValueError("max_attempts must be at least n so each requested item can be attempted.")
    rule = rule_by_misconception(misconception_id)
    if rule is None:
        raise ValueError(
            f"Misconception {misconception_id} has no executable rule. Choose one of: "
            + ", ".join(item.misconception_id for item in taxonomy.misconceptions if rule_by_misconception(item.misconception_id))
        )
    target = next(
        (item for item in taxonomy.misconceptions if item.misconception_id == misconception_id),
        None,
    )
    if target is None:
        raise ValueError(f"Misconception {misconception_id} is absent from the loaded taxonomy.")
    accepted: list[GeneratedItem] = []
    rejected: list[GeneratedItem] = []
    retrieval_hits = 0
    retrieval_misses = 0
    for attempt in range(1, max_attempts + 1):
        if len(accepted) >= n:
            break
        stem, expression = _generate_specification(target.text, rule.rule_id, attempt, seed)
        correct_answer = _correct_answer(expression)
        distractor = apply_rule(rule.rule_id, expression)
        if correct_answer is None or distractor is None or correct_answer == distractor:
            rejected.append(
                GeneratedItem(
                    misconception_id,
                    stem,
                    correct_answer or "unavailable",
                    distractor or "unavailable",
                    False,
                    attempt,
                    rejection_reason="invalid_rule_output",
                )
            )
            continue
        question = Question(
            question_id=f"factory-{misconception_id}-{seed}-{attempt}",
            text=f"{stem}\nCanonical expression: {expression}",
            correct_answer=correct_answer,
        )
        response = StudentResponse("factory", question.question_id, distractor)
        candidates = retrieve_candidates(response, question, taxonomy, retrieval_mode="hybrid")
        if all(candidate.misconception_id != target.misconception_id for candidate, _ in candidates):
            retrieval_misses += 1
            rejected.append(
                GeneratedItem(
                    misconception_id,
                    stem,
                    correct_answer,
                    distractor,
                    False,
                    attempt,
                    retrieval_hit=False,
                    rejection_reason="retrieval_miss",
                )
            )
            continue
        retrieval_hits += 1
        blind_match = map_response(
            response,
            question,
            taxonomy,
            use_rerank=True,
            candidates=candidates,
        )
        item = GeneratedItem(
            misconception_id=misconception_id,
            stem=stem,
            correct_answer=correct_answer,
            distractor=distractor,
            verified=blind_match.misconception is not None
            and blind_match.misconception.misconception_id == misconception_id,
            attempts=attempt,
            retrieval_hit=True,
            rejection_reason=None,
        )
        if item.verified:
            accepted.append(item)
        else:
            item.rejection_reason = "blind_rerank_mismatch"
            rejected.append(item)
    total = len(accepted) + len(rejected)
    return FactoryResult(
        misconception_id=misconception_id,
        accepted=accepted,
        rejected=rejected,
        acceptance_rate=len(accepted) / total if total else 0.0,
        n_retrieval_hits=retrieval_hits,
        n_retrieval_misses=retrieval_misses,
    )
