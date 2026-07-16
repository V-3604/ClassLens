"""Load teacher question and response CSV exports into typed records.

Run through ``python -m classlens diagnose --questions questions.csv --responses responses.csv``.
The loader accepts several common header spellings so a teacher does not need to reshape an
export before using ClassLens.
"""

from __future__ import annotations

import csv
from pathlib import Path

from .models import Question, StudentResponse


def _normalise_header(header: str) -> str:
    return "".join(character for character in header.lower() if character.isalnum())


def _read_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"CSV file has no header row: {path}")
        return [
            {
                _normalise_header(key): (value or "").strip()
                for key, value in row.items()
                if key is not None
            }
            for row in reader
        ]


def _value(row: dict[str, str], names: tuple[str, ...], path: Path) -> str:
    for name in names:
        value = row.get(name, "")
        if value:
            return value
    choices = ", ".join(names)
    raise ValueError(f"{path} is missing a non-empty required column value ({choices}).")


def load_questions(path: Path) -> list[Question]:
    """Parse questions with ``question_id``, text, answer, and optional answer options."""
    questions: list[Question] = []
    seen_question_ids: set[str] = set()
    for row in _read_rows(path):
        question_id = _value(row, ("questionid", "id", "question"), path)
        if question_id in seen_question_ids:
            raise ValueError(f"{path} contains duplicate question_id '{question_id}'.")
        seen_question_ids.add(question_id)
        options: dict[str, str] = {}
        for key, value in row.items():
            if not value:
                continue
            if key.startswith("option") and len(key) > len("option"):
                options[key[len("option") :].upper()] = value
            elif key.startswith("answer") and len(key) == len("answer") + 1:
                options[key[-1].upper()] = value
        questions.append(
            Question(
                question_id=question_id,
                text=_value(row, ("text", "questiontext", "stem", "question"), path),
                correct_answer=_value(row, ("correctanswer", "answer", "correct"), path),
                options=options,
                standard=row.get("standard") or row.get("ccss") or None,
            )
        )
    if not questions:
        raise ValueError(f"{path} contains no question rows.")
    return questions


def load_responses(path: Path) -> list[StudentResponse]:
    """Parse student answers with an optional written explanation column."""
    responses: list[StudentResponse] = []
    for row in _read_rows(path):
        responses.append(
            StudentResponse(
                student_id=_value(row, ("studentid", "student", "learnerid"), path),
                question_id=_value(row, ("questionid", "question", "itemid"), path),
                chosen_answer=_value(
                    row, ("chosenanswer", "answer", "response", "selectedoption"), path
                ),
                explanation=row.get("explanation") or row.get("reasoning") or None,
            )
        )
    if not responses:
        raise ValueError(f"{path} contains no response rows.")
    return responses
