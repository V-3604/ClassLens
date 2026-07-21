"""Map a wrong answer to a misconception using the reusable retrieval core.

GPT-5.6 reranking is layered on top of this deterministic baseline in Day 2. Keeping the
retrieval result separate makes the benchmark's embedding-only ablation honest.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .llm import complete
from .models import Misconception, MisconceptionMatch, Question, StudentResponse
from .taxonomy import Taxonomy
from .verify import is_answer_wrong


def _selected_answer_text(response: StudentResponse, question: Question) -> str:
    """Resolve a teacher-exported option letter to the text the learner actually selected."""
    return question.options.get(response.chosen_answer, response.chosen_answer)


def build_retrieval_query(response: StudentResponse, question: Question) -> str:
    """Build the shared local-retrieval query from the actual selected answer text."""
    query_parts = [question.text, f"Student answer: {_selected_answer_text(response, question)}"]
    if response.explanation:
        query_parts.append(f"Student explanation: {response.explanation}")
    return "\n".join(query_parts)


def hypothesize_misconception(response: StudentResponse, question: Question) -> str:
    """Use GPT-5.6 to write one retrieval-oriented misconception hypothesis, cached on disk."""
    prompt_template = (Path(__file__).parents[2] / "prompts" / "hypothesize.md").read_text(
        encoding="utf-8"
    )
    hypothesis = complete(
        f"{prompt_template}\n\n{build_retrieval_query(response, question)}",
        temperature=0.0,
        reasoning_effort="low",
    ).strip()
    if not hypothesis:
        raise RuntimeError("GPT-5.6 returned an empty misconception hypothesis.")
    return hypothesis


def hypothesize_misconceptions(
    response: StudentResponse, question: Question, *, count: int
) -> list[str]:
    """Return one or more cached, diverse taxonomy-style hypotheses for local retrieval."""
    if count < 1:
        raise ValueError("hypothesis count must be at least 1.")
    if count == 1:
        return [hypothesize_misconception(response, question)]
    prompt_template = (Path(__file__).parents[2] / "prompts" / "hypothesize_multiple.md").read_text(
        encoding="utf-8"
    )
    raw_response = complete(
        f"{prompt_template}\n\n{build_retrieval_query(response, question)}\n\nCount: {count}",
        temperature=0.0,
        reasoning_effort="low",
    )
    try:
        hypotheses = json.loads(raw_response)
    except json.JSONDecodeError as error:
        repaired_response = re.sub(r'\\(?!["\\/bfnrtu])', r"\\\\", raw_response)
        try:
            hypotheses = json.loads(repaired_response)
        except json.JSONDecodeError as repaired_error:
            hypotheses = _parse_hypothesis_list_fallback(raw_response)
            if hypotheses is None:
                raise RuntimeError("GPT-5.6 multi-hypothesis response was not valid JSON.") from repaired_error
    if not isinstance(hypotheses, list):
        raise RuntimeError("GPT-5.6 multi-hypothesis response must contain a list.")
    normalized = [
        str(hypothesis)
        .replace("\t", r"\t")
        .replace("\f", r"\f")
        .replace("\b", r"\b")
        .strip()
        for hypothesis in hypotheses
    ]
    distinct = list(dict.fromkeys(hypothesis for hypothesis in normalized if hypothesis))
    if not distinct:
        raise RuntimeError("GPT-5.6 returned no usable misconception hypothesis.")
    return distinct[:count]


def _parse_hypothesis_list_fallback(raw_response: str) -> list[str] | None:
    """Recover a numbered or bulleted model list when its JSON wrapper is malformed."""
    without_fences = re.sub(r"```(?:json)?|```", "", raw_response, flags=re.IGNORECASE).strip()
    lines = [
        re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", line).strip().strip('"')
        for line in without_fences.splitlines()
    ]
    hypotheses = [line for line in lines if line]
    return hypotheses if hypotheses else None


def map_response(
    response: StudentResponse,
    question: Question,
    taxonomy: Taxonomy,
    *,
    use_rerank: bool = False,
    candidates: list[tuple[Misconception, float]] | None = None,
    hypothesis: str | None = None,
) -> MisconceptionMatch:
    if response.chosen_answer.strip() == question.correct_answer.strip():
        return MisconceptionMatch(
            student_id=response.student_id,
            question_id=response.question_id,
            chosen_answer=response.chosen_answer,
            misconception=None,
            confidence=1.0,
            rationale="Answer matches the supplied correct answer.",
        )
    symbolic_status = is_answer_wrong(response, question)
    if symbolic_status is False:
        return MisconceptionMatch(
            student_id=response.student_id,
            question_id=response.question_id,
            chosen_answer=response.chosen_answer,
            misconception=None,
            confidence=1.0,
            is_slip=True,
            rationale="SymPy found the selected answer equivalent to the supplied answer key.",
        )
    if candidates is None:
        candidates = retrieve_candidates(response, question, taxonomy)
    best, score = candidates[0]
    if use_rerank:
        return _rerank_response(response, question, candidates, hypothesis=hypothesis)
    return MisconceptionMatch(
        student_id=response.student_id,
        question_id=response.question_id,
        chosen_answer=response.chosen_answer,
        misconception=best,
        confidence=max(0.0, min(1.0, score)),
        rationale="Local retrieval baseline; GPT-5.6 verification is not enabled yet.",
        candidate_ids=[candidate.misconception_id for candidate, _ in candidates],
    )


def retrieve_candidates(
    response: StudentResponse,
    question: Question,
    taxonomy: Taxonomy,
    *,
    k: int = 25,
    hypothesis: str | None = None,
    hypotheses: list[str] | None = None,
    retrieval_mode: str = "dense",
) -> list[tuple[Misconception, float]]:
    """Retrieve a selectable local pool, optionally fusing a hypothesis search."""
    raw_candidates = _retrieve_by_mode(
        taxonomy, build_retrieval_query(response, question), k=k, retrieval_mode=retrieval_mode
    )
    if hypotheses is None:
        hypotheses = [hypothesis] if hypothesis else []
    if not hypotheses:
        return raw_candidates
    hypothesis_pools = [
        _retrieve_by_mode(taxonomy, item, k=k, retrieval_mode=retrieval_mode)
        for item in hypotheses
    ]
    return Taxonomy.fuse_ranked_candidates([raw_candidates, *hypothesis_pools], k=k)


def _retrieve_by_mode(
    taxonomy: Taxonomy, query: str, *, k: int, retrieval_mode: str
) -> list[tuple[Misconception, float]]:
    """Dispatch an explicit local retrieval arm without allowing a silent default change."""
    if retrieval_mode == "dense":
        return taxonomy.retrieve_dense_scored(query, k=k)
    if retrieval_mode == "lexical":
        return taxonomy.retrieve_lexical_scored(query, k=k)
    if retrieval_mode == "hybrid":
        return taxonomy.retrieve_hybrid_scored(query, k=k)
    raise ValueError("retrieval_mode must be one of: dense, lexical, hybrid.")


def fuse_candidate_pools(
    raw_candidates: list[tuple[Misconception, float]],
    hypothesis_candidates: list[tuple[Misconception, float]],
    *,
    k: int,
) -> list[tuple[Misconception, float]]:
    """Fuse two rank lists with reciprocal-rank fusion into one fixed-size candidate pool."""
    return Taxonomy.fuse_ranked_candidates([raw_candidates, hypothesis_candidates], k=k)


def _rerank_response(
    response: StudentResponse,
    question: Question,
    candidates: list[tuple[object, float]],
    *,
    hypothesis: str | None = None,
) -> MisconceptionMatch:
    """Use GPT-5.6 to verify and rank the local candidate set for one wrong answer."""
    prompt_template = (Path(__file__).parents[2] / "prompts" / "rerank.md").read_text(
        encoding="utf-8"
    )
    candidate_rows = "\n".join(
        f"- {candidate.misconception_id}: {candidate.text}" for candidate, _ in candidates
    )
    prompt = (
        f"{prompt_template}\n\nQuestion: {question.text}\nCorrect answer: {question.correct_answer}\n"
        f"Student selected: {response.chosen_answer}\n"
        f"Student answer text: {_selected_answer_text(response, question)}\n"
        f"Student explanation: {response.explanation or 'None supplied'}\n\nCandidates:\n{candidate_rows}"
    )
    if hypothesis:
        prompt = f"{prompt}\n\nRetrieval hypothesis: {hypothesis}"
    raw_response = complete(prompt, temperature=0.0, reasoning_effort="medium")
    try:
        result = json.loads(raw_response)
    except json.JSONDecodeError as error:
        # The scored fields are simple JSON; a rationale can contain unescaped LaTex. Drop
        # only that optional field rather than treating a valid classification as a failure.
        repaired_response = re.sub(
            r'"rationale"\s*:\s*"(?:[^"\\]|\\.)*"',
            '"rationale": ""',
            raw_response,
            flags=re.DOTALL,
        )
        try:
            result = json.loads(repaired_response)
        except json.JSONDecodeError as repaired_error:
            raise RuntimeError(
                "GPT-5.6 rerank response was not valid JSON after safe escape repair. "
                "Inspect its cache entry."
            ) from repaired_error
    candidate_by_id = {candidate.misconception_id: candidate for candidate, _ in candidates}
    ranked_candidate_ids = [
        candidate_id
        for candidate_id in result.get("ranked_candidate_ids", [])
        if candidate_id in candidate_by_id
    ]
    selected_id = result.get("misconception_id")
    if selected_id is not None and selected_id not in candidate_by_id:
        raise RuntimeError("GPT-5.6 selected a misconception outside the retrieved candidate set.")
    if selected_id and selected_id not in ranked_candidate_ids:
        ranked_candidate_ids.insert(0, selected_id)
    for candidate, _ in candidates:
        if candidate.misconception_id not in ranked_candidate_ids:
            ranked_candidate_ids.append(candidate.misconception_id)
    confidence = float(result.get("confidence", 0.0))
    return MisconceptionMatch(
        student_id=response.student_id,
        question_id=response.question_id,
        chosen_answer=response.chosen_answer,
        misconception=candidate_by_id.get(selected_id),
        confidence=max(0.0, min(1.0, confidence)),
        is_slip=bool(result.get("is_slip", False)),
        rationale=str(result.get("rationale", "GPT-5.6 rerank/verification.")),
        candidate_ids=ranked_candidate_ids,
    )


BEST_ARM_HYPOTHESIS_COUNT = 3
BEST_ARM_RETRIEVAL_MODE = "hybrid"


def map_response_best_arm(
    response: StudentResponse,
    question: Question,
    taxonomy: Taxonomy,
) -> MisconceptionMatch:
    """Diagnose one response with the benchmark-selected best arm.

    This is the measured 41.1% @1 configuration from the held-out Eedi benchmark: hybrid
    dense+lexical retrieval fused with three cached GPT-5.6 misconception hypotheses, then
    GPT-5.6 rerank/verify over the fused candidate pool. Correct answers and SymPy-equivalent
    slips short-circuit locally before any GPT call.
    """
    if response.chosen_answer.strip() == question.correct_answer.strip():
        return map_response(response, question, taxonomy, use_rerank=False)
    if is_answer_wrong(response, question) is False:
        return map_response(response, question, taxonomy, use_rerank=False)
    hypotheses = hypothesize_misconceptions(
        response, question, count=BEST_ARM_HYPOTHESIS_COUNT
    )
    candidates = retrieve_candidates(
        response,
        question,
        taxonomy,
        hypotheses=hypotheses,
        retrieval_mode=BEST_ARM_RETRIEVAL_MODE,
    )
    return map_response(
        response,
        question,
        taxonomy,
        use_rerank=True,
        candidates=candidates,
        hypothesis="\n".join(hypotheses),
    )


def map_responses(
    responses: list[StudentResponse],
    questions: dict[str, Question],
    taxonomy: Taxonomy,
    *,
    use_rerank: bool,
) -> list[MisconceptionMatch]:
    """Map responses while deduplicating identical wrong-answer API calls across students."""
    cached_matches: dict[tuple[str, str, str | None], MisconceptionMatch] = {}
    matches: list[MisconceptionMatch] = []
    for response in responses:
        question = questions[response.question_id]
        key = (response.question_id, response.chosen_answer, response.explanation)
        source_match = cached_matches.get(key)
        if source_match is None:
            if use_rerank:
                source_match = map_response_best_arm(response, question, taxonomy)
            else:
                source_match = map_response(response, question, taxonomy, use_rerank=False)
            cached_matches[key] = source_match
        matches.append(
            MisconceptionMatch(
                student_id=response.student_id,
                question_id=response.question_id,
                chosen_answer=response.chosen_answer,
                misconception=source_match.misconception,
                confidence=source_match.confidence,
                is_slip=source_match.is_slip,
                rationale=source_match.rationale,
                candidate_ids=source_match.candidate_ids,
            )
        )
    return matches
