"""Tests for cached Eedi extraction parsing."""

from __future__ import annotations

from classlens.eedi_extraction import extract_item


def test_extraction_preserves_label_and_parses_model_json(monkeypatch: object) -> None:
    monkeypatch.setattr(
        "classlens.eedi_extraction.complete",
        lambda *args, **kwargs: '{"expression":"2+3*4","distractor":"20"}',
    )
    extracted = extract_item(
        {"misconception_id": "1507", "question_text": "Evaluate.", "wrong_answer": "20"}
    )
    assert extracted == {"misconception_id": "1507", "expression": "2+3*4", "distractor": "20"}
