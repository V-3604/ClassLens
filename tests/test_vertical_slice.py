"""Tests for the first runnable ClassLens vertical slice."""

import os
from pathlib import Path

import pytest

from classlens.cli import main
from classlens.benchmark import run_benchmark
from classlens.ingest import load_questions, load_responses
from classlens.mapper import map_response
from classlens.models import ReteachPlan
from classlens.profile import build_profile
from classlens.prepare_eedi import load_labeled_pairs, write_splits
from classlens.taxonomy import Taxonomy


def _write_fixture_files(tmp_path: Path) -> tuple[Path, Path, Path]:
    questions = tmp_path / "questions.csv"
    responses = tmp_path / "responses.csv"
    taxonomy = tmp_path / "misconceptions.csv"
    questions.write_text(
        "question_id,text,correct_answer,option_a,option_b\n"
        "q1,What is 2 + 3 * 4?,14,14,20\n",
        encoding="utf-8",
    )
    responses.write_text(
        "student_id,question_id,chosen_answer,explanation\n"
        "s1,q1,20,Added before multiplying\n"
        "s2,q1,14,\n",
        encoding="utf-8",
    )
    taxonomy.write_text(
        "misconception_id,misconception_name\n"
        "m1,Uses left to right calculation instead of order of operations\n"
        "m2,Does not distribute a negative sign\n",
        encoding="utf-8",
    )
    return questions, responses, taxonomy


def test_load_and_retrieve(tmp_path: Path) -> None:
    questions_path, responses_path, taxonomy_path = _write_fixture_files(tmp_path)
    question = load_questions(questions_path)[0]
    wrong_response = load_responses(responses_path)[0]
    taxonomy = Taxonomy.load(taxonomy_path)
    match = map_response(wrong_response, question, taxonomy)
    assert match.misconception is not None
    assert match.misconception.misconception_id == "m1"
    profile = build_profile([match], n_students=1)
    assert profile.ranked_misconceptions[0][1] == 1.0


def test_retrieval_resolves_option_letter_to_answer_text(tmp_path: Path) -> None:
    questions_path, responses_path, taxonomy_path = _write_fixture_files(tmp_path)
    question = load_questions(questions_path)[0]
    wrong_response = load_responses(responses_path)[0]
    taxonomy = Taxonomy.load(taxonomy_path)
    from classlens.mapper import retrieve_candidates

    candidates = retrieve_candidates(wrong_response, question, taxonomy)
    assert candidates[0][0].misconception_id == "m1"
    assert len(candidates) == 2
    lexical_candidates = taxonomy.retrieve_lexical_scored("order operations", k=2)
    assert lexical_candidates[0][0].misconception_id == "m1"


def test_diagnose_writes_html_and_markdown(tmp_path: Path, monkeypatch: object) -> None:
    questions_path, responses_path, _ = _write_fixture_files(tmp_path)
    output_path = tmp_path / "report.html"
    def local_matches(responses: object, questions: object, taxonomy: Taxonomy, use_rerank: bool) -> object:
        return [
            map_response(response, questions[response.question_id], taxonomy, use_rerank=False)
            for response in responses
        ]
    monkeypatch.setattr("classlens.cli.map_responses", local_matches)
    monkeypatch.setattr(
        "classlens.cli.generate_reteach",
        lambda misconception, *, recheck_item: ReteachPlan(
            misconception=misconception,
            worked_example="Worked example",
            counterexample="Counterexample",
            practice_problems=["One", "Two", "Three"],
            recheck_item="Verified item",
        ),
    )
    assert main([
        "diagnose",
        "--questions", str(questions_path),
        "--responses", str(responses_path),
        "--out", str(output_path),
    ]) == 0
    assert output_path.exists()
    assert output_path.with_suffix(".md").exists()


@pytest.mark.skipif(not os.getenv("OPENAI_API_KEY"), reason="requires a live GPT-5.6 key")
def test_retrieval_only_benchmark(tmp_path: Path) -> None:
    _, _, taxonomy_path = _write_fixture_files(tmp_path)
    heldout_path = tmp_path / "heldout.jsonl"
    heldout_path.write_text(
        '{"question_id":"q1","question_text":"What is 2 + 3 * 4?","correct_answer":"14","wrong_answer":"20","misconception_id":"m1"}\n',
        encoding="utf-8",
    )
    result = run_benchmark(heldout_path, Taxonomy.load(taxonomy_path), use_rerank=False)
    assert result.n_items == 1
    assert result.accuracy_at_1_embed_only == 1.0
    assert result.recall_at_25_embed_only == 1.0
    assert result.accuracy_at_1_with_hypothesis_rerank == 0.0


def test_embedding_only_benchmark_never_calls_hypothesis(tmp_path: Path, monkeypatch: object) -> None:
    """A retrieval-only run must not cross the GPT boundary."""
    _, _, taxonomy_path = _write_fixture_files(tmp_path)
    heldout_path = tmp_path / "heldout.jsonl"
    heldout_path.write_text(
        '{"question_id":"q1","question_text":"What is 2 + 3 * 4?","correct_answer":"14","wrong_answer":"20","misconception_id":"m1"}\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "classlens.benchmark.hypothesize_misconceptions",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("local arm called GPT")),
    )

    result = run_benchmark(heldout_path, Taxonomy.load(taxonomy_path), use_rerank=False)

    assert result.n_items == 1
    assert result.accuracy_at_1_with_hypothesis_rerank == 0.0


@pytest.mark.skipif(not os.getenv("OPENAI_API_KEY"), reason="requires a live GPT-5.6 key")
def test_benchmark_can_cap_only_the_middle_rerank_arm(tmp_path: Path, monkeypatch: object) -> None:
    _, _, taxonomy_path = _write_fixture_files(tmp_path)
    heldout_path = tmp_path / "heldout.jsonl"
    heldout_path.write_text(
        '{"question_id":"q1","question_text":"What is 2 + 3 * 4?","correct_answer":"14","wrong_answer":"20","misconception_id":"m1"}\n'
        '{"question_id":"q2","question_text":"What is 2 + 3 * 4?","correct_answer":"14","wrong_answer":"20","misconception_id":"m1"}\n',
        encoding="utf-8",
    )
    monkeypatch.setattr("classlens.benchmark.hypothesize_misconceptions", lambda *args, **kwargs: ["order operations"])
    result = run_benchmark(
        heldout_path,
        Taxonomy.load(taxonomy_path),
        rerank_limit=1,
        use_rerank=True,
        use_hypothesis=True,
    )
    assert result.n_items_rerank == 1
    assert result.n_items_hypothesis_rerank == 2


def test_eedi_preparation_groups_question_pairs(tmp_path: Path) -> None:
    train_path = tmp_path / "train.csv"
    train_path.write_text(
        "QuestionId,ConstructName,SubjectName,CorrectAnswer,QuestionText,AnswerAText,AnswerBText,AnswerCText,AnswerDText,MisconceptionAId,MisconceptionBId,MisconceptionCId,MisconceptionDId\n"
        "1,Order operations,Arithmetic,A,What is 2+3*4?,14,20,9,12,,m1,m2,\n"
        "2,Negatives,Algebra,A,What is -(2+3)?,-5,1,5,-1,,m3,,m4\n",
        encoding="utf-8",
    )
    pairs = load_labeled_pairs(train_path)
    development_count, heldout_count = write_splits(pairs, tmp_path, heldout_fraction=0.4, seed=1)
    assert development_count + heldout_count == 4
    heldout_rows = (tmp_path / "heldout.jsonl").read_text(encoding="utf-8").splitlines()
    assert len({__import__("json").loads(row)["question_id"] for row in heldout_rows}) == 1
