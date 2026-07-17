"""Tests for canonical, distinct verified recheck rendering."""

from __future__ import annotations

from classlens.cli import _select_distinct_rechecks


def test_recheck_selection_deduplicates_expression_and_distractor() -> None:
    items = [
        {"misconception_id": "1597", "correct_answer": "24", "distractor": "-24"},
        {"misconception_id": "1597", "correct_answer": "24", "distractor": "-24"},
        {"misconception_id": "217", "correct_answer": "5/6", "distractor": "2/5"},
    ]
    selected = _select_distinct_rechecks(items)

    assert len(selected) == 2
    assert selected[0][0] == "Evaluate (-6) * (-4)."
    assert selected[0][1] == "(-6) * (-4)"
    assert selected[1][1] == "1/2 + 1/3"


def test_recheck_selection_keeps_one_item_per_rule_target() -> None:
    items = [
        {"misconception_id": "1597", "correct_answer": "24", "distractor": "-24"},
        {"misconception_id": "1597", "correct_answer": "12", "distractor": "-12"},
        {"misconception_id": "217", "correct_answer": "5/6", "distractor": "2/5"},
    ]

    selected = _select_distinct_rechecks(items)

    assert len(selected) == 2
    assert [item[1] for item in selected] == ["(-6) * (-4)", "1/2 + 1/3"]
