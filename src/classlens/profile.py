"""Aggregate response-level matches into a class-level misconception profile."""

from __future__ import annotations

from .models import ClassProfile, Misconception, MisconceptionMatch


def build_profile(matches: list[MisconceptionMatch], n_students: int) -> ClassProfile:
    if n_students < 1:
        raise ValueError("n_students must be at least 1.")
    misconception_by_id = {}
    students_by_misconception: dict[str, set[str]] = {}
    per_question: dict[str, list[MisconceptionMatch]] = {}
    for match in matches:
        per_question.setdefault(match.question_id, []).append(match)
        if match.misconception is None:
            continue
        misconception = match.misconception
        misconception_by_id[misconception.misconception_id] = misconception
        students_by_misconception.setdefault(misconception.misconception_id, set()).add(match.student_id)
    ranked = sorted(
        (
            (misconception_by_id[misconception_id], len(student_ids) / n_students)
            for misconception_id, student_ids in students_by_misconception.items()
        ),
        key=lambda pair: (-pair[1], pair[0].text),
    )
    return ClassProfile(
        n_students=n_students,
        ranked_misconceptions=ranked,
        affected_students={key: sorted(value) for key, value in students_by_misconception.items()},
        per_question=per_question,
    )


def reteach_priority(
    profile: ClassProfile,
    excluded_question_ids: set[str],
) -> tuple[list[tuple[Misconception, float]], dict[str, list[str]]]:
    """Rank only diagnoses whose questions are not awaiting teacher review."""
    included_matches = [
        match
        for question_id, matches in profile.per_question.items()
        if question_id not in excluded_question_ids
        for match in matches
    ]
    filtered = build_profile(included_matches, profile.n_students)
    return filtered.ranked_misconceptions, filtered.affected_students
