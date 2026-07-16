"""Run the held-out Eedi retrieval-versus-GPT-5.6 diagnosis ablation."""

from __future__ import annotations

from pathlib import Path
import json
import random

from .mapper import map_response, retrieve_candidates
from .models import BenchmarkResult, Misconception, Question, StudentResponse
from .taxonomy import Taxonomy


def run_benchmark(
    heldout_path: Path,
    taxonomy: Taxonomy,
    *,
    limit: int | None = None,
    seed: int = 0,
    use_rerank: bool = True,
    rows_out: Path | None = None,
) -> BenchmarkResult:
    if not heldout_path.exists():
        raise FileNotFoundError(
            f"Held-out split not found at {heldout_path}. Build it from Eedi data as documented in data/README.md."
        )
    rows = [json.loads(line) for line in heldout_path.read_text(encoding="utf-8").splitlines() if line]
    random.Random(seed).shuffle(rows)
    if limit is not None:
        rows = rows[:limit]
    if not rows:
        raise ValueError(f"Held-out split contains no rows: {heldout_path}")
    outcomes: list[dict[str, object]] = []
    embed_at_1 = embed_at_3 = rerank_at_1 = rerank_at_3 = 0
    for row in rows:
        question = Question(
            question_id=str(row["question_id"]),
            text=str(row["question_text"]),
            correct_answer=str(row["correct_answer"]),
        )
        response = StudentResponse(
            student_id=str(row.get("student_id", "heldout")),
            question_id=question.question_id,
            chosen_answer=str(row["wrong_answer"]),
            explanation=str(row["explanation"]) if row.get("explanation") else None,
        )
        gold_id = str(row["misconception_id"])
        candidates: list[tuple[Misconception, float]] = retrieve_candidates(
            response, question, taxonomy, k=10
        )
        embed_ids = [item.misconception_id for item, _ in candidates]
        rerank_match = map_response(
            response,
            question,
            taxonomy,
            use_rerank=use_rerank,
            candidates=candidates,
        )
        rerank_ids = rerank_match.candidate_ids
        embed_at_1 += int(embed_ids[0] == gold_id)
        embed_at_3 += int(gold_id in embed_ids[:3])
        rerank_at_1 += int(bool(rerank_ids) and rerank_ids[0] == gold_id)
        rerank_at_3 += int(gold_id in rerank_ids[:3])
        outcomes.append(
            {
                "question_id": question.question_id,
                "gold_misconception_id": gold_id,
                "embed_candidate_ids": embed_ids,
                "rerank_candidate_ids": rerank_ids,
                "embed_correct_at_1": embed_ids[0] == gold_id,
                "rerank_correct_at_1": bool(rerank_ids) and rerank_ids[0] == gold_id,
            }
        )
    if rows_out is not None:
        rows_out.parent.mkdir(parents=True, exist_ok=True)
        rows_out.write_text(
            "".join(json.dumps(outcome) + "\n" for outcome in outcomes), encoding="utf-8"
        )
    total = len(rows)
    return BenchmarkResult(
        n_items=total,
        accuracy_at_1_embed_only=embed_at_1 / total,
        accuracy_at_3_embed_only=embed_at_3 / total,
        accuracy_at_1_with_rerank=rerank_at_1 / total,
        accuracy_at_3_with_rerank=rerank_at_3 / total,
    )
