"""Identify questions worth checking before treating student answers as misconceptions."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from .llm import complete
from .models import BrokenQuestionFlag, MisconceptionMatch, Question


def flag_broken(question: Question, matches: list[MisconceptionMatch]) -> BrokenQuestionFlag | None:
    """Return a conservative heuristic candidate for teacher review."""
    wrong_matches = [match for match in matches if match.chosen_answer != question.correct_answer]
    if len(wrong_matches) < 3:
        return None
    assigned = [
        match.misconception.misconception_id
        for match in wrong_matches
        if match.misconception is not None and not match.is_slip
    ]
    if not assigned:
        return BrokenQuestionFlag(question.question_id, "No stable misconception assignment among wrong answers.", 1.0)
    largest_cluster = max(Counter(assigned).values()) / len(wrong_matches)
    mean_confidence = sum(match.confidence for match in wrong_matches) / len(wrong_matches)
    if largest_cluster <= 0.34 and mean_confidence <= 0.4:
        return BrokenQuestionFlag(
            question.question_id,
            "Wrong answers split across weak, unrelated misconception matches; review wording or answer key.",
            len(wrong_matches) / len(matches),
        )
    return None


def verify_broken_flag(
    question: Question,
    matches: list[MisconceptionMatch],
    candidate: BrokenQuestionFlag,
) -> BrokenQuestionFlag | None:
    """Use GPT-5.6 to confirm or reject a heuristic broken-question candidate."""
    prompt_template = (Path(__file__).parents[2] / "prompts" / "broken_question.md").read_text(encoding="utf-8")
    evidence = "\n".join(
        f"- answer={match.chosen_answer}; diagnosis={match.misconception.text if match.misconception else 'none'}; "
        f"confidence={match.confidence:.2f}" for match in matches
    )
    raw = complete(
        f"{prompt_template}\n\nQuestion: {question.text}\nCorrect answer: {question.correct_answer}\n"
        f"Heuristic concern: {candidate.reason}\nDiagnosis evidence:\n{evidence}",
        temperature=0.0,
        reasoning_effort="medium",
    )
    try:
        result = json.loads(raw)
    except json.JSONDecodeError as error:
        raise RuntimeError("Broken-question review did not return valid JSON.") from error
    if not bool(result.get("is_broken_or_ambiguous", False)):
        return None
    reason = str(result.get("reason", "GPT-5.6 confirmed this item needs teacher review.")).strip()
    return BrokenQuestionFlag(question.question_id, reason, candidate.fraction_wrong)


def fallback_review_flag(
    questions: dict[str, Question], per_question: dict[str, list[MisconceptionMatch]]
) -> BrokenQuestionFlag | None:
    """Surface one transparent local review cue when no item crosses the conservative threshold."""
    candidates: list[tuple[float, str, list[MisconceptionMatch]]] = []
    for question_id, matches in per_question.items():
        question = questions.get(question_id)
        if question is None or not matches:
            continue
        wrong = [match for match in matches if match.chosen_answer != question.correct_answer]
        if len(wrong) < 3:
            continue
        mean_confidence = sum(match.confidence for match in wrong) / len(wrong)
        candidates.append((mean_confidence, question_id, wrong))
    if not candidates:
        return None
    mean_confidence, question_id, wrong = min(candidates)
    return BrokenQuestionFlag(
        question_id,
        "Local fallback review: this item had the least certain wrong-answer diagnoses; check wording, key, and distractors before acting on it.",
        len(wrong) / len(per_question[question_id]),
    )
