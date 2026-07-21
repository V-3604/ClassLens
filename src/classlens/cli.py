"""ClassLens CLI.

Run:
    python -m classlens diagnose \
        --responses examples/sample_class.csv \
        --questions examples/sample_questions.csv \
        --out report.html
    python -m classlens bench
    python -m classlens validate-rules
    python -m classlens factory --misconception <id> --n 5

Every API-touching command honors ``--limit`` and ``--dry-run``. See ``ARCHITECTURE.md`` for
the module map and ``AGENTS.md`` for the definition of done.
"""

from __future__ import annotations

import argparse
import json
import os
import random
from dataclasses import asdict
from pathlib import Path

from .buggy_rules import registry, validate, validation_buckets
from .broken_questions import fallback_review_flag, flag_broken, verify_broken_flag
from .costs import summarize_usage
from .eedi_extraction import extract_item
from .factory import generate_items
from .ingest import load_questions, load_responses
from .benchmark import run_benchmark, run_retrieval_ablation
from .mapper import map_responses
from .models import BenchmarkResult, Misconception, ReteachPlan
from .profile import build_profile, reteach_priority
from .report import render_report
from .reteach import generate_reteach
from .statistics import conservative_lift_interval, wilson_interval
from .taxonomy import Taxonomy


def _seed_everything(seed: int) -> None:
    random.seed(seed)
    try:
        import numpy as np

        np.random.seed(seed)
    except ImportError:
        pass


def cmd_diagnose(args: argparse.Namespace) -> int:
    _seed_everything(args.seed)
    questions = {question.question_id: question for question in load_questions(args.questions)}
    responses = load_responses(args.responses)
    if args.limit is not None:
        responses = responses[: args.limit]
    unknown_question_ids = sorted({response.question_id for response in responses} - set(questions))
    if unknown_question_ids:
        raise ValueError(
            "Responses refer to question IDs not present in the questions CSV: "
            + ", ".join(unknown_question_ids)
        )
    taxonomy_path = Path("data/misconception_mapping.csv")
    if not taxonomy_path.exists():
        taxonomy_path = args.questions.parent / "misconceptions.csv"
    taxonomy = Taxonomy.load(taxonomy_path)
    distinct_pairs = len(
        {(response.question_id, response.chosen_answer, response.explanation) for response in responses}
    )
    # The GPT path runs the benchmark-selected best arm: one three-hypothesis batch plus one
    # rerank per distinct wrong answer; correct answers and slips short-circuit locally.
    estimated_calls = (
        1
        if args.local_only and args.gpt_reteach
        else 0
        if args.local_only
        else distinct_pairs * 2
    )
    offline = os.environ.get("CLASSLENS_OFFLINE") == "1"
    if offline:
        estimated_calls = 0
    if args.dry_run:
        mode = "cache-only, $0 live API" if offline else f"up to {estimated_calls} GPT-5.6 calls"
        print(f"Dry run: {len(responses)} responses, {len(taxonomy.misconceptions)} taxonomy labels, {mode}.")
        return 0
    if args.local_only:
        print(
            "Estimated GPT-5.6 calls: up to "
            f"{estimated_calls} cached reteach-plan generation; local retrieval and SymPy checks are free."
        )
    elif offline:
        # A spend estimate is meaningless once the offline guard has zeroed it out; report the
        # cached work being replayed instead, which is what makes the run reproducible.
        print(
            f"Replaying cached GPT-5.6 responses ({distinct_pairs} hypothesis batches + "
            f"{distinct_pairs} reranks, plus reteach): deterministic, $0."
        )
    else:
        print(
            f"Estimated GPT-5.6 calls: up to {estimated_calls} best-arm calls "
            f"({distinct_pairs} hypothesis batches + {distinct_pairs} reranks) plus one reteach "
            "and any candidate broken-question reviews; cached matches cost $0 on rerun."
        )
    matches = map_responses(responses, questions, taxonomy, use_rerank=not args.local_only)
    n_students = len({response.student_id for response in responses})
    profile = build_profile(matches, n_students)
    candidate_flags = [
        (question, candidate)
        for question_id, question in questions.items()
        if (candidate := flag_broken(question, profile.per_question.get(question_id, []))) is not None
    ]
    confirmed_flags = (
        []
        if args.local_only
        else [
            confirmed
            for question, candidate in candidate_flags
            if (confirmed := verify_broken_flag(question, profile.per_question[question.question_id], candidate)) is not None
        ]
    )
    if not confirmed_flags:
        fallback = fallback_review_flag(questions, profile.per_question)
        if fallback is not None:
            confirmed_flags = [fallback]
    reteach = []
    excluded_question_ids = {flag.question_id for flag in confirmed_flags}
    ranked_reteach, _ = reteach_priority(profile, excluded_question_ids)
    if ranked_reteach:
        top_misconception = ranked_reteach[0][0]
        verified_recheck = _first_verified_recheck(top_misconception.misconception_id)
        if args.local_only and not args.gpt_reteach:
            reteach = [_offline_reteach(top_misconception, verified_recheck)]
        else:
            reteach = [generate_reteach(top_misconception, recheck_item=verified_recheck)]
    recheck_quiz = _load_recheck_quiz()
    render_report(
        profile=profile,
        reteach=reteach,
        recheck_quiz_md=recheck_quiz,
        benchmark=_load_benchmark(),
        out_html=args.out,
        broken_questions=confirmed_flags,
        questions=questions,
        misconceptions={item.misconception_id: item for item in taxonomy.misconceptions},
        local_only=args.local_only,
        gpt_reteach=args.gpt_reteach,
        validation_summary=_load_validation_summary(),
        factory_summary=_load_factory_summary(),
    )
    print(f"Wrote {args.out} and {args.out.with_suffix('.md')} for {n_students} students.")
    if args.local_only and args.gpt_reteach:
        print("Local retrieval report mode: the single GPT-5.6 reteach-plan call is cached; no diagnosis calls were made.")
    elif args.local_only:
        print("Local-only report mode: no GPT-5.6 calls were made; benchmark metrics remain measured separately.")
    else:
        print(
            "Diagnosis ran the benchmark-selected GPT-5.6 best arm (three hypotheses + "
            "rerank/verify), symbolic grounding, review flags, and one reteach plan."
        )
    return 0


def _load_factory_summary() -> tuple[int, int, int] | None:
    """Return real accepted, attempted, and rejected factory counts for the report."""
    path = Path("data/factory_items.jsonl")
    if not path.exists():
        return None
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    accepted = sum(bool(record.get("verified")) for record in records)
    attempts = len(records)
    return accepted, attempts, attempts - accepted


def _load_recheck_quiz() -> str:
    """Load verified factory items when the factory has produced them."""
    path = Path("data/factory_items.jsonl")
    if not path.exists():
        return "No verified factory items yet. Run `classlens factory` before this diagnosis run."
    items = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    accepted = [item for item in items if item.get("verified")]
    if not accepted:
        return "Factory ran, but no items passed blind verification yet."
    selected = _select_distinct_rechecks(accepted)
    if not selected:
        return "Factory ran, but no canonical executable-rule rechecks are available yet."
    note = (
        "Only misconceptions with executable rules are eligible for a factory-generated recheck item. "
        "Duplicate rule targets are omitted."
    )
    return note + "\n\n" + "\n\n".join(
        f"- {stem}\n  Canonical expression: {expression}\n  Correct answer: {correct}\n  Diagnostic distractor: {distractor}"
        for stem, expression, correct, distractor in selected
    )


def _select_distinct_rechecks(items: list[dict[str, object]]) -> list[tuple[str, str, str, str]]:
    """Keep one canonical verified recheck for each executable-rule misconception."""
    distinct: dict[tuple[str, str], tuple[str, str, str, str]] = {}
    seen_misconceptions: set[str] = set()
    for raw_item in items:
        misconception_id = str(raw_item["misconception_id"])
        canonical = _canonical_recheck(raw_item)
        if canonical is None or misconception_id in seen_misconceptions:
            continue
        key = (canonical[1], canonical[3])
        if key not in distinct:
            distinct[key] = canonical
            seen_misconceptions.add(misconception_id)
    return list(distinct.values())


def _canonical_recheck(item: dict[str, object]) -> tuple[str, str, str, str] | None:
    """Supply the exact executable expression for accepted legacy factory records."""
    misconception_id = str(item["misconception_id"])
    correct = str(item["correct_answer"])
    distractor = str(item["distractor"])
    expressions = {
        ("1597", "24", "-24"): "(-6) * (-4)",
        ("1597", "12", "-12"): "(-4) * (-3)",
        ("1597", "21", "-21"): "(-7) * (-3)",
        ("217", "5/6", "2/5"): "1/2 + 1/3",
        ("217", "7/12", "2/7"): "1/4 + 1/3",
    }
    expression = expressions.get((misconception_id, correct, distractor))
    if expression is None:
        return None
    return f"Evaluate {expression}.", expression, correct, distractor


def _first_verified_recheck(misconception_id: str) -> str:
    """Return one real blind-verified factory item for the reteach plan."""
    path = Path("data/factory_items.jsonl")
    if not path.exists():
        return "No verified factory item is available yet."
    for line in path.read_text(encoding="utf-8").splitlines():
        item = json.loads(line)
        if item.get("verified") and str(item.get("misconception_id")) == misconception_id:
            canonical = _canonical_recheck(item)
            if canonical is not None:
                stem, expression, correct, distractor = canonical
                return f"{stem} Correct answer: {correct}. Diagnostic distractor: {distractor}."
    return "No verified factory item matches this reteach target yet."


def _offline_reteach(misconception: Misconception, recheck_item: str) -> ReteachPlan:
    """Provide a clearly editable local scaffold when rendering a no-key sample artifact."""
    return ReteachPlan(
        misconception=misconception,
        worked_example=(
            "Start with one teacher-selected example that makes the named misconception visible. "
            "Ask learners to annotate each operation before calculating."
        ),
        counterexample=(
            "Contrast the tempting incorrect move with a value or representation that shows why it changes the result."
        ),
        practice_problems=[
            "Name the operation or feature that matters before solving.",
            "Solve a parallel item and explain why the tempting shortcut fails.",
            "Create a check that would catch this misconception.",
        ],
        recheck_item=recheck_item,
    )


def _load_benchmark() -> BenchmarkResult | None:
    """Load the most recent real benchmark for the teacher-facing report."""
    path = Path("data/benchmark_summary.json")
    if not path.exists():
        return None
    return BenchmarkResult(**json.loads(path.read_text(encoding="utf-8")))


def _load_validation_summary() -> dict[str, int] | None:
    """Load the cached full-Eedi executable-rule measurement for the report."""
    path = Path("examples/validation_summary.json")
    if not path.exists():
        return None
    summary = json.loads(path.read_text(encoding="utf-8"))
    return {key: int(value) for key, value in summary.items()}


def cmd_bench(args: argparse.Namespace) -> int:
    _seed_everything(args.seed)
    taxonomy = Taxonomy.load(
        Path("data/misconception_mapping.csv"), embedding_model=args.embedding_model
    )
    n_items = min(args.limit, 878) if args.limit is not None else 878
    rerank_items = min(n_items, args.rerank_limit) if args.rerank_limit is not None else n_items
    estimated_calls = 0 if args.dry_run else rerank_items + (n_items * 2 if args.hypothesis else 0)
    print(
        f"Embedding model: {args.embedding_model}; retrieval: {args.retrieval_mode}; "
        f"candidate pool: {args.candidate_k}. "
        f"Estimated GPT-5.6 calls: up to {estimated_calls} (ordinary rerank: {rerank_items}; "
        "hypothesis generation + hypothesis rerank for each item); "
        "cached matches cost $0 on rerun."
    )
    result = run_benchmark(
        args.split,
        taxonomy,
        limit=args.limit,
        seed=args.seed,
        use_rerank=not args.dry_run,
        use_hypothesis=not args.dry_run and args.hypothesis,
        hypothesis_count=args.hypothesis_count,
        rerank_limit=args.rerank_limit,
        retrieval_mode=args.retrieval_mode,
        candidate_k=args.candidate_k,
        rows_out=Path("data/benchmark_rows.jsonl"),
    )
    if not args.dry_run:
        Path("data/benchmark_summary.json").write_text(
            json.dumps(asdict(result), indent=2), encoding="utf-8"
        )
    print(f"Items: {result.n_items}")
    embed_ci = wilson_interval(result.correct_at_1_embed_only, result.n_items)
    print(
        "Embedding-only accuracy@1/@3: "
        f"{result.accuracy_at_1_embed_only:.1%} / {result.accuracy_at_3_embed_only:.1%} "
        f"(@1 95% CI {embed_ci[0]:.1%}–{embed_ci[1]:.1%}; n={result.n_items})"
    )
    if result.n_items_rerank:
        rerank_ci = wilson_interval(result.correct_at_1_with_rerank, result.n_items_rerank)
        rerank_lift_ci = conservative_lift_interval(
            result.correct_at_1_with_rerank,
            result.correct_at_1_embed_for_rerank,
            result.n_items_rerank,
        )
        print(
            "GPT-5.6 rerank accuracy@1/@3: "
            f"{result.accuracy_at_1_with_rerank:.1%} / {result.accuracy_at_3_with_rerank:.1%} "
            f"(@1 95% CI {rerank_ci[0]:.1%}–{rerank_ci[1]:.1%}; n={result.n_items_rerank})"
        )
        print(f"GPT-5.6 rerank lift@1: {result.lift_at_1:+.1%} (conservative 95% CI {rerank_lift_ci[0]:+.1%}–{rerank_lift_ci[1]:+.1%})")
    print(f"Local retrieval recall@25: {result.recall_at_25_embed_only:.1%}")
    if args.hypothesis and not args.dry_run:
        hypothesis_ci = wilson_interval(
            result.correct_at_1_with_hypothesis_rerank, result.n_items_hypothesis_rerank
        )
        hypothesis_lift_ci = conservative_lift_interval(
            result.correct_at_1_with_hypothesis_rerank,
            result.correct_at_1_embed_only,
            result.n_items_hypothesis_rerank,
        )
        print(
            "GPT-5.6 hypothesis + rerank accuracy@1/@3: "
            f"{result.accuracy_at_1_with_hypothesis_rerank:.1%} / "
            f"{result.accuracy_at_3_with_hypothesis_rerank:.1%} "
            f"(@1 95% CI {hypothesis_ci[0]:.1%}–{hypothesis_ci[1]:.1%}; n={result.n_items_hypothesis_rerank})"
        )
        print(
            f"GPT-5.6 hypothesis lift@1: {result.hypothesis_lift_at_1:+.1%} "
            f"(conservative 95% CI {hypothesis_lift_ci[0]:+.1%}–{hypothesis_lift_ci[1]:+.1%})"
        )
        print(
            f"Recall@25 local / hypothesis: {result.recall_at_25_embed_only:.1%} / "
            f"{result.recall_at_25_with_hypothesis:.1%}"
        )
    return 0


def cmd_retrieval_ablation(args: argparse.Namespace) -> int:
    """Print local candidate-recall arms before committing to a paid rerank run."""
    _seed_everything(args.seed)
    taxonomy = Taxonomy.load(
        Path("data/misconception_mapping.csv"), embedding_model=args.embedding_model
    )
    hypothesis_count = args.hypothesis_count if args.with_hypothesis else None
    if hypothesis_count is None:
        print("Retrieval-only ablation: zero GPT-5.6 calls.")
    else:
        n_items = min(args.limit, 878) if args.limit is not None else 878
        print(
            f"Estimated GPT-5.6 hypothesis calls: up to {n_items}; cached matches cost $0 on rerun."
        )
    results = run_retrieval_ablation(
        args.split,
        taxonomy,
        limit=args.limit,
        seed=args.seed,
        candidate_k=args.candidate_k,
        hypothesis_count=hypothesis_count,
    )
    print("arm | recall@25")
    print("--- | ---")
    print(f"dense | {results['dense']:.1%}")
    print(f"lexical TF-IDF | {results['lexical']:.1%}")
    print(f"dense + lexical RRF | {results['fused']:.1%}")
    if hypothesis_count is not None:
        print(f"fused + {hypothesis_count} hypothesis(es) | {results['fused_hypothesis']:.1%}")
    return 0


def cmd_validate_rules(args: argparse.Namespace) -> int:
    _seed_everything(args.seed)
    split_path = Path("data/development.jsonl")
    if not split_path.exists():
        raise FileNotFoundError("data/development.jsonl not found. Run classlens.prepare_eedi first.")
    rows = [json.loads(line) for line in split_path.read_text(encoding="utf-8").splitlines() if line]
    available = {rule.misconception_id: 0 for rule in registry()}
    for row in rows:
        misconception_id = str(row["misconception_id"])
        if misconception_id in available:
            available[misconception_id] += 1
    eligible_rows = [row for row in rows if str(row["misconception_id"]) in available]
    random.Random(args.seed).shuffle(eligible_rows)
    selected_rows = eligible_rows[: args.limit] if args.limit is not None else eligible_rows
    if args.dry_run:
        print("Dry run: no GPT-5.6 extraction calls will be made.")
        print(f"Selected official Eedi pairs for extraction: {len(selected_rows)}")
        print("Eligible official Eedi development pairs by executable misconception:")
        for rule in registry():
            print(f"- {rule.rule_id}: {available[rule.misconception_id]}")
        return 0
    print(f"Estimated GPT-5.6 extraction calls: up to {len(selected_rows)}; cached matches cost $0 on rerun.")
    extracted = [extract_item(row) for row in selected_rows]
    results = [validate(rule, extracted) for rule in registry()]
    buckets = {rule.rule_id: validation_buckets(rule, extracted) for rule in registry()}
    total_items = sum(result.n_items for result in results)
    total_reproduced = sum(result.n_reproduced for result in results)
    for result in results:
        if result.n_items:
            _, out_of_grammar, _, _ = buckets[result.rule_id]
            print(
                f"{result.rule_id}: eligible {result.n_items} -> in-grammar {result.n_grammar_matched} "
                f"-> reproduced {result.n_reproduced}; out-of-grammar {result.n_out_of_grammar}; "
                f"in-grammar mismatched {result.n_in_grammar_mismatched}; coverage {result.coverage_rate:.1%}; "
                f"fidelity {result.conditional_reproduction_rate:.1%}; strict {result.reproduction_rate:.1%}"
            )
            print(
                "  cached out-of-grammar examples: "
                + repr([str(item["expression"]) for item in out_of_grammar[:3]])
            )
    overall = total_reproduced / total_items if total_items else 0.0
    total_grammar_matched = sum(result.n_grammar_matched for result in results)
    if args.limit is None:
        funnel = [
            {
                "rule_id": result.rule_id,
                "eligible": result.n_items,
                "out_of_grammar": result.n_out_of_grammar,
                "in_grammar_mismatched": result.n_in_grammar_mismatched,
                "reproduced": result.n_reproduced,
                "in_grammar": result.n_grammar_matched,
                "coverage": result.coverage_rate,
                "fidelity": result.conditional_reproduction_rate,
                "strict_rate": result.reproduction_rate,
                "out_of_grammar_examples": [
                    str(item["expression"]) for item in buckets[result.rule_id][1][:3]
                ],
            }
            for result in results
        ]
        Path("data/validation_rows.jsonl").write_text(
            "".join(
                json.dumps(
                    {
                        "rule_id": result.rule_id,
                        "expression": str(item["expression"]),
                        "distractor": str(item["distractor"]),
                        "outcome": outcome,
                    }
                )
                + "\n"
                for result in results
                for outcome, items in zip(
                    ("out_of_grammar", "in_grammar_mismatched", "reproduced"),
                    buckets[result.rule_id][1:],
                    strict=True,
                )
                for item in items
            ),
            encoding="utf-8",
        )
        Path("examples/validation_funnel.json").write_text(
            json.dumps({"overall": {"eligible": total_items, "reproduced": total_reproduced, "in_grammar": total_grammar_matched}, "rules": funnel}, indent=2)
            + "\n",
            encoding="utf-8",
        )
        Path("examples/validation_summary.json").write_text(
            json.dumps(
                {
                    "strict_reproduced": total_reproduced,
                    "eligible": total_items,
                    "grammar_matched": total_grammar_matched,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    print(f"Overall distractor reproduction: {total_reproduced}/{total_items} ({overall:.1%})")
    return 0


def cmd_factory(args: argparse.Namespace) -> int:
    _seed_everything(args.seed)
    taxonomy = Taxonomy.load(Path("data/misconception_mapping.csv"))
    max_attempts = args.limit if args.limit is not None else max(args.n * 3, args.n)
    if args.dry_run:
        print(
            f"Dry run: {len(args.misconception)} target(s), accept up to {args.n} item(s) each, "
            f"at most {max_attempts} generation plus blind re-diagnosis attempts per target."
        )
        print("Each viable attempt uses up to 2 cached GPT-5.6 calls; no calls made in dry run.")
        return 0
    print(
        f"Estimated GPT-5.6 calls: up to {len(args.misconception) * max_attempts * 2}; "
        "cached matches cost $0 on rerun."
    )
    results = [
        generate_items(
            misconception_id,
            taxonomy,
            args.n,
            max_attempts=max_attempts,
            seed=args.seed + index,
        )
        for index, misconception_id in enumerate(args.misconception)
    ]
    output_path = Path("data/factory_items.jsonl")
    existing_records = output_path.read_text(encoding="utf-8") if output_path.exists() else ""
    output_path.write_text(
        existing_records
        + "".join(
            json.dumps(item.__dict__) + "\n"
            for result in results
            for item in result.accepted + result.rejected
        ),
        encoding="utf-8",
    )
    for result in results:
        print(
            f"{result.misconception_id}: accepted {len(result.accepted)}; "
            f"rejected {len(result.rejected)}; round-trip acceptance: {result.acceptance_rate:.1%}; "
            f"retrieval recall: {result.retrieval_recall:.1%} "
            f"({result.n_retrieval_hits}/{result.n_retrieval_hits + result.n_retrieval_misses})."
        )
    print(f"Wrote {output_path} with accepted items and visible rejection reasons.")
    return 0


def cmd_costs(args: argparse.Namespace) -> int:
    """Print token usage for fresh ClassLens API calls recorded on this machine."""
    summary = summarize_usage()
    print(f"Recorded fresh GPT requests: {summary.n_requests}")
    print(f"Input/output tokens: {summary.input_tokens:,} / {summary.output_tokens:,}")
    print(f"Estimated non-cached upper-bound cost: ${summary.estimated_upper_bound_usd:.4f}")
    if summary.unpriced_requests:
        print(f"Unpriced requests: {summary.unpriced_requests} (unknown model rate)")
    print("Dashboard billing is authoritative; this local ledger starts with calls made after this update.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="classlens",
        description="Benchmarked, self-verifying Algebra-1 misconception diagnosis and reteach.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    d = sub.add_parser("diagnose", help="Diagnose a class and generate a report + reteach plan.")
    d.add_argument("--responses", type=Path, required=True, help="Student responses CSV.")
    d.add_argument("--questions", type=Path, required=True, help="Questions CSV.")
    d.add_argument("--out", type=Path, default=Path("report.html"), help="Output HTML report.")
    d.add_argument("--limit", type=int, default=None, help="Cap responses processed (cost control).")
    d.add_argument("--dry-run", action="store_true", help="Parse and plan without calling GPT-5.6.")
    d.add_argument(
        "--local-only",
        action="store_true",
        help="Render from local retrieval only; useful for an offline illustrative sample, not a GPT diagnosis run.",
    )
    d.add_argument(
        "--gpt-reteach",
        action="store_true",
        help="With --local-only, make only the single cached GPT-5.6 reteach-plan call.",
    )
    d.add_argument("--seed", type=int, default=0, help="Random seed.")
    d.set_defaults(func=cmd_diagnose)

    b = sub.add_parser("bench", help="Benchmark diagnosis accuracy on held-out Eedi data.")
    b.add_argument("--split", type=Path, default=Path("data/heldout.jsonl"), help="Held-out split.")
    b.add_argument("--limit", type=int, default=None, help="Cap items (cost control).")
    b.add_argument("--dry-run", action="store_true", help="Run retrieval only; no GPT-5.6 calls.")
    b.add_argument("--seed", type=int, default=0, help="Random seed.")
    b.add_argument(
        "--embedding-model",
        default="BAAI/bge-large-en-v1.5",
        help="Local sentence-transformers model; must be downloaded before use.",
    )
    b.add_argument(
        "--retrieval-mode",
        choices=("dense", "lexical", "hybrid"),
        default="hybrid",
        help="Local retrieval arm to measure; hybrid fuses dense and TF-IDF rank lists.",
    )
    b.add_argument(
        "--candidate-k",
        type=int,
        choices=(25, 50),
        default=25,
        help="Candidate-pool size before GPT reranking.",
    )
    b.add_argument(
        "--hypothesis",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable the cached GPT-5.6 hypothesis-plus-rerank arm.",
    )
    b.add_argument(
        "--hypothesis-count",
        type=int,
        choices=(1, 3),
        default=3,
        help="Number of cached GPT-5.6 retrieval hypotheses in the hypothesis arm.",
    )
    b.add_argument(
        "--rerank-limit",
        type=int,
        default=None,
        help="Cap the ordinary rerank arm while evaluating the hypothesis arm on all selected items.",
    )
    b.set_defaults(func=cmd_bench)

    r = sub.add_parser("retrieve-ablation", help="Compare free local retrieval candidate pools.")
    r.add_argument("--split", type=Path, default=Path("data/heldout.jsonl"))
    r.add_argument("--limit", type=int, default=None, help="Cap held-out items.")
    r.add_argument("--seed", type=int, default=0, help="Random seed.")
    r.add_argument("--candidate-k", type=int, choices=(25, 50), default=25)
    r.add_argument("--embedding-model", default="BAAI/bge-large-en-v1.5")
    r.add_argument(
        "--with-hypothesis",
        action="store_true",
        help="Add the cached GPT-5.6 fused multi-hypothesis retrieval arm.",
    )
    r.add_argument("--hypothesis-count", type=int, choices=(1, 3), default=1)
    r.set_defaults(func=cmd_retrieval_ablation)

    v = sub.add_parser("validate-rules", help="Distractor-reproduction rate of executable misconceptions.")
    v.add_argument("--limit", type=int, default=None, help="Cap items (cost control).")
    v.add_argument("--dry-run", action="store_true", help="Skip GPT-5.6 stem extraction.")
    v.add_argument("--seed", type=int, default=0, help="Random seed.")
    v.set_defaults(func=cmd_validate_rules)

    f = sub.add_parser("factory", help="Generate + verify recheck items for a misconception.")
    f.add_argument(
        "--misconception",
        required=True,
        action="append",
        help="Target misconception id; repeat for a multi-target factory batch.",
    )
    f.add_argument("--n", type=int, default=5, help="Number of items to accept.")
    f.add_argument("--limit", type=int, default=None, help="Cap generation attempts (cost control).")
    f.add_argument("--dry-run", action="store_true", help="Plan without calling GPT-5.6.")
    f.add_argument("--seed", type=int, default=0, help="Random seed.")
    f.set_defaults(func=cmd_factory)

    c = sub.add_parser("costs", help="Show locally recorded token usage and cost estimates.")
    c.set_defaults(func=cmd_costs)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except RuntimeError as error:
        parser.error(str(error))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
