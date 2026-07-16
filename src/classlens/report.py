"""Render self-contained HTML and editable Markdown class reports."""

from __future__ import annotations

from html import escape
from pathlib import Path

from .models import BenchmarkResult, BrokenQuestionFlag, ClassProfile, ReteachPlan


def render_report(
    profile: ClassProfile,
    reteach: list[ReteachPlan],
    recheck_quiz_md: str,
    benchmark: BenchmarkResult | None,
    out_html: Path,
    broken_questions: list[BrokenQuestionFlag] | None = None,
) -> None:
    """Write a static teacher-facing HTML report plus an editable Markdown companion."""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    markdown_path = out_html.with_suffix(".md")
    rows: list[str] = []
    markdown_rows: list[str] = []
    for misconception, prevalence in profile.ranked_misconceptions:
        students = ", ".join(profile.affected_students[misconception.misconception_id])
        percent = round(prevalence * 100)
        rows.append(
            "<tr><td>"
            f"{escape(misconception.text)}</td><td><div class=\"bar\"><span style=\"width:{percent}%\"></span></div>{percent}%</td>"
            f"<td>{escape(students)}</td></tr>"
        )
        markdown_rows.append(f"- **{misconception.text}** — {percent}% ({students})")
    if not rows:
        rows.append("<tr><td colspan=\"3\">No misconception matches were found.</td></tr>")
        markdown_rows.append("- No misconception matches were found.")
    benchmark_text = "Not yet measured. Run `python -m classlens bench` after loading held-out Eedi data."
    if benchmark is not None:
        benchmark_text = (
            f"Embedding-only accuracy@1/@3: {benchmark.accuracy_at_1_embed_only:.1%} / "
            f"{benchmark.accuracy_at_3_embed_only:.1%}. GPT-5.6 rerank: "
            f"{benchmark.accuracy_at_1_with_rerank:.1%} / {benchmark.accuracy_at_3_with_rerank:.1%}. "
            f"Hypothesis + rerank: {benchmark.accuracy_at_1_with_hypothesis_rerank:.1%} / "
            f"{benchmark.accuracy_at_3_with_hypothesis_rerank:.1%}. "
            f"Recall@25 local / hypothesis: {benchmark.recall_at_25_embed_only:.1%} / "
            f"{benchmark.recall_at_25_with_hypothesis:.1%}. "
            f"Rerank lift@1: {benchmark.lift_at_1:+.1%}."
        )
    reteach_markdown = "\n\n".join(
        f"## {plan.misconception.text}\n\n{plan.worked_example}\n\n{plan.counterexample}\n\n"
        + "\n".join(f"- {problem}" for problem in plan.practice_problems)
        + f"\n\nVerified recheck item: {plan.recheck_item}"
        for plan in reteach
    ) or "No reteach plan has been generated yet."
    flags = broken_questions or []
    broken_markdown = "\n".join(
        f"- Question {flag.question_id}: {flag.reason} ({flag.fraction_wrong:.0%} wrong)" for flag in flags
    ) or "- No questions were flagged for teacher review."
    markdown = (
        "# ClassLens class report\n\n"
        f"Students analyzed: {profile.n_students}\n\n## Ranked misconceptions\n\n"
        + "\n".join(markdown_rows)
        + f"\n\n## Diagnosis benchmark\n\n{benchmark_text}\n\n## Reteach plan\n\n{reteach_markdown}\n"
        + f"\n## Questions for teacher review\n\n{broken_markdown}\n"
        + f"\n## Recheck quiz\n\n{recheck_quiz_md}\n"
    )
    html = f"""<!doctype html>
<html lang=\"en\"><head><meta charset=\"utf-8\"><title>ClassLens report</title>
<style>body{{font-family:Arial,sans-serif;max-width:1100px;margin:40px auto;padding:0 24px;color:#172033;background:#fafbfc}}h1{{color:#143d59}}table{{border-collapse:collapse;width:100%;background:white}}th,td{{border:1px solid #d8e1e8;padding:12px;text-align:left;vertical-align:top}}th{{background:#eaf3f8}}.bar{{display:inline-block;width:150px;height:10px;background:#e8eef2;margin-right:8px}}.bar span{{display:block;height:100%;background:#167a9b}}.note{{background:#fff4d6;padding:12px;border-left:4px solid #d68b00}}</style>
</head><body><h1>ClassLens</h1><p>Class misconception profile for <strong>{profile.n_students}</strong> students.</p>
<h2>What the class needs next</h2><table><thead><tr><th>Named misconception</th><th>Prevalence</th><th>Affected students</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<h2>Diagnosis benchmark</h2><p class=\"note\">{escape(benchmark_text)}</p>
<h2>Reteach plan</h2><pre>{escape(reteach_markdown)}</pre><h2>Questions for teacher review</h2><pre>{escape(broken_markdown)}</pre><h2>Recheck quiz</h2><pre>{escape(recheck_quiz_md)}</pre>
</body></html>"""
    out_html.write_text(html, encoding="utf-8")
    markdown_path.write_text(markdown, encoding="utf-8")
