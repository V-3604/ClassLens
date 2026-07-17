"""Run the seeded three-arm Eedi diagnosis ablation.

Arms share a fixed held-out row order: local embedding retrieval, GPT-5.6 reranking over that
same local pool, and GPT-5.6 hypothesis-assisted retrieval followed by reranking. The JSONL
output preserves candidates and outcomes for each arm so the reported lift is auditable.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from tqdm.auto import tqdm

from .mapper import hypothesize_misconceptions, map_response, retrieve_candidates
from .models import BenchmarkResult, Misconception, Question, StudentResponse
from .taxonomy import Taxonomy


CANDIDATE_K = 25


def _correct_at(ids: list[str], gold_id: str, k: int) -> bool:
    """Return whether the gold taxonomy ID is present in the first k ranked IDs."""
    return gold_id in ids[:k]


def run_benchmark(
    heldout_path: Path,
    taxonomy: Taxonomy,
    *,
    limit: int | None = None,
    seed: int = 0,
    use_rerank: bool = True,
    use_hypothesis: bool = True,
    hypothesis_count: int = 1,
    rerank_limit: int | None = None,
    retrieval_mode: str = "dense",
    candidate_k: int = CANDIDATE_K,
    rows_out: Path | None = None,
) -> BenchmarkResult:
    """Measure the local, rerank, and hypothesis-plus-rerank arms on held-out Eedi pairs."""
    # The hypothesis arm ends in GPT reranking, so disabling reranking must also make a
    # retrieval-only benchmark wholly local and safe to run without an API key.
    if not use_rerank:
        use_hypothesis = False
    if rerank_limit is not None and rerank_limit < 0:
        raise ValueError("rerank_limit must be non-negative.")
    if candidate_k < CANDIDATE_K:
        raise ValueError(f"candidate_k must be at least {CANDIDATE_K} to measure recall@25.")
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
    embedding_at_1 = embedding_at_3 = embedding_recall_at_25 = 0
    rerank_at_1 = rerank_at_3 = rerank_embedding_at_1 = 0
    hypothesis_at_1 = hypothesis_at_3 = hypothesis_recall_at_25 = 0
    rerank_items = 0
    hypothesis_items = 0
    for row_index, row in enumerate(tqdm(rows, desc="Benchmark", unit="item")):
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
        embedding_candidates: list[tuple[Misconception, float]] = retrieve_candidates(
            response, question, taxonomy, k=candidate_k, retrieval_mode=retrieval_mode
        )
        embedding_ids = [item.misconception_id for item, _ in embedding_candidates]
        evaluate_rerank = use_rerank and (rerank_limit is None or row_index < rerank_limit)
        rerank_ids: list[str] = []
        if evaluate_rerank:
            rerank_match = map_response(
                response,
                question,
                taxonomy,
                use_rerank=True,
                candidates=embedding_candidates,
            )
            rerank_ids = rerank_match.candidate_ids
            rerank_items += 1
        hypotheses: list[str] = []
        hypothesis_ids: list[str] = []
        hypothesis_rerank_ids: list[str] = []
        if use_hypothesis:
            hypotheses = hypothesize_misconceptions(response, question, count=hypothesis_count)
            hypothesis_candidates = retrieve_candidates(
                response,
                question,
                taxonomy,
                k=candidate_k,
                hypotheses=hypotheses,
                retrieval_mode=retrieval_mode,
            )
            hypothesis_ids = [item.misconception_id for item, _ in hypothesis_candidates]
            hypothesis_match = map_response(
                response,
                question,
                taxonomy,
                use_rerank=True,
                candidates=hypothesis_candidates,
                hypothesis="\n".join(hypotheses),
            )
            hypothesis_rerank_ids = hypothesis_match.candidate_ids
            hypothesis_items += 1
        embedding_at_1 += int(_correct_at(embedding_ids, gold_id, 1))
        embedding_at_3 += int(_correct_at(embedding_ids, gold_id, 3))
        embedding_recall_at_25 += int(_correct_at(embedding_ids, gold_id, CANDIDATE_K))
        if evaluate_rerank:
            rerank_embedding_at_1 += int(_correct_at(embedding_ids, gold_id, 1))
            rerank_at_1 += int(_correct_at(rerank_ids, gold_id, 1))
            rerank_at_3 += int(_correct_at(rerank_ids, gold_id, 3))
        if use_hypothesis:
            hypothesis_at_1 += int(_correct_at(hypothesis_rerank_ids, gold_id, 1))
            hypothesis_at_3 += int(_correct_at(hypothesis_rerank_ids, gold_id, 3))
            hypothesis_recall_at_25 += int(_correct_at(hypothesis_ids, gold_id, CANDIDATE_K))
        outcomes.append(
            {
                "question_id": question.question_id,
                "gold_misconception_id": gold_id,
                "embedding": {"candidate_ids": embedding_ids, "correct_at_1": _correct_at(embedding_ids, gold_id, 1)},
                "rerank": {
                    "evaluated": evaluate_rerank,
                    "candidate_ids": rerank_ids,
                    "correct_at_1": _correct_at(rerank_ids, gold_id, 1) if evaluate_rerank else None,
                },
                "hypotheses": hypotheses,
                "hypothesis_retrieval": {"candidate_ids": hypothesis_ids, "correct_at_1": _correct_at(hypothesis_ids, gold_id, 1)},
                "hypothesis_rerank": {"candidate_ids": hypothesis_rerank_ids, "correct_at_1": _correct_at(hypothesis_rerank_ids, gold_id, 1)},
            }
        )
    if rows_out is not None:
        rows_out.parent.mkdir(parents=True, exist_ok=True)
        rows_out.write_text("".join(json.dumps(outcome) + "\n" for outcome in outcomes), encoding="utf-8")
    total = len(rows)
    return BenchmarkResult(
        n_items=total,
        accuracy_at_1_embed_only=embedding_at_1 / total,
        accuracy_at_3_embed_only=embedding_at_3 / total,
        accuracy_at_1_with_rerank=rerank_at_1 / rerank_items if rerank_items else 0.0,
        accuracy_at_3_with_rerank=rerank_at_3 / rerank_items if rerank_items else 0.0,
        accuracy_at_1_with_hypothesis_rerank=hypothesis_at_1 / hypothesis_items if hypothesis_items else 0.0,
        accuracy_at_3_with_hypothesis_rerank=hypothesis_at_3 / hypothesis_items if hypothesis_items else 0.0,
        recall_at_25_embed_only=embedding_recall_at_25 / total,
        recall_at_25_with_hypothesis=hypothesis_recall_at_25 / total if use_hypothesis else 0.0,
        embedding_model=taxonomy.embedding_model_name,
        n_items_rerank=rerank_items,
        n_items_hypothesis_rerank=hypothesis_items,
        correct_at_1_embed_only=embedding_at_1,
        correct_at_3_embed_only=embedding_at_3,
        correct_at_1_embed_for_rerank=rerank_embedding_at_1,
        correct_at_1_with_rerank=rerank_at_1,
        correct_at_3_with_rerank=rerank_at_3,
        correct_at_1_with_hypothesis_rerank=hypothesis_at_1,
        correct_at_3_with_hypothesis_rerank=hypothesis_at_3,
    )


def run_retrieval_ablation(
    heldout_path: Path,
    taxonomy: Taxonomy,
    *,
    limit: int | None = None,
    seed: int = 0,
    candidate_k: int = CANDIDATE_K,
    hypothesis_count: int | None = None,
) -> dict[str, float]:
    """Measure free dense, lexical, and fused recall, with an optional cached hypothesis arm."""
    if candidate_k < CANDIDATE_K:
        raise ValueError(f"candidate_k must be at least {CANDIDATE_K} to measure recall@25.")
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
    correct = {"dense": 0, "lexical": 0, "fused": 0, "fused_hypothesis": 0}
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
        for mode in ("dense", "lexical", "hybrid"):
            candidates = retrieve_candidates(
                response, question, taxonomy, k=candidate_k, retrieval_mode=mode
            )
            key = "fused" if mode == "hybrid" else mode
            correct[key] += int(_correct_at([item.misconception_id for item, _ in candidates], gold_id, CANDIDATE_K))
        if hypothesis_count is not None:
            hypotheses = hypothesize_misconceptions(response, question, count=hypothesis_count)
            candidates = retrieve_candidates(
                response,
                question,
                taxonomy,
                k=candidate_k,
                hypotheses=hypotheses,
                retrieval_mode="hybrid",
            )
            correct["fused_hypothesis"] += int(
                _correct_at([item.misconception_id for item, _ in candidates], gold_id, CANDIDATE_K)
            )
    denominator = len(rows)
    return {
        "dense": correct["dense"] / denominator,
        "lexical": correct["lexical"] / denominator,
        "fused": correct["fused"] / denominator,
        "fused_hypothesis": (
            correct["fused_hypothesis"] / denominator if hypothesis_count is not None else 0.0
        ),
    }
