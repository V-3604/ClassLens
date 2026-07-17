"""Render the self-contained ClassLens teacher report and editable Markdown plan."""

from __future__ import annotations

from collections import Counter
from html import escape
from pathlib import Path

from .models import BenchmarkResult, BrokenQuestionFlag, ClassProfile, Misconception, Question, ReteachPlan
from .profile import reteach_priority
from .statistics import conservative_lift_interval, wilson_interval


DISPLAY_LEARNERS = (
    "Amina C.", "Brandon L.", "Carmen R.", "DeShawn P.", "Elena M.", "Farah K.",
    "Gavin T.", "Hana S.", "Isaac W.", "Jules N.", "Kai B.", "Lena G.",
    "Mateo D.", "Nora H.", "Omar J.", "Priya V.", "Quinn A.", "Riley F.",
    "Sofia E.", "Theo I.", "Uma O.", "Victor Z.", "Willow Y.", "Xavier Q.",
    "Yara X.", "Zane U.", "Avery P.", "Blake C.", "Casey R.", "Drew M.",
)


def _display_learner(student_id: str) -> str:
    """Present illustrative sample IDs as stable, privacy-preserving natural learner labels."""
    if student_id.startswith("learner-"):
        try:
            index = int(student_id.removeprefix("learner-")) - 1
            if 0 <= index < len(DISPLAY_LEARNERS):
                return DISPLAY_LEARNERS[index]
        except ValueError:
            pass
    return student_id


def _metric_card(label: str, value: str, detail: str, accent: str = "") -> str:
    """Return one concise report metric card."""
    return (
        f'<article class="metric {accent}"><p>{escape(label)}</p><strong>{escape(value)}</strong>'
        f"<small>{escape(detail)}</small></article>"
    )


def _benchmark_section(benchmark: BenchmarkResult | None) -> tuple[str, str]:
    """Return dashboard and Markdown benchmark summaries from measured result fields."""
    if benchmark is None:
        text = "No measured benchmark is available yet."
        return f'<section class="panel"><h2>Measured diagnosis quality</h2><p>{text}</p></section>', text
    embed_ci = wilson_interval(benchmark.correct_at_1_embed_only, benchmark.n_items)
    best_ci = wilson_interval(
        benchmark.correct_at_1_with_hypothesis_rerank, benchmark.n_items_hypothesis_rerank
    )
    best_at_3_ci = wilson_interval(
        benchmark.correct_at_3_with_hypothesis_rerank, benchmark.n_items_hypothesis_rerank
    )
    lift_ci = conservative_lift_interval(
        benchmark.correct_at_1_with_hypothesis_rerank,
        benchmark.correct_at_1_embed_only,
        benchmark.n_items,
    )
    lift = benchmark.hypothesis_lift_at_1
    cards = "".join(
        [
            _metric_card(
                "Local retrieval @1",
                f"{benchmark.accuracy_at_1_embed_only:.1%}",
                f"95% CI {embed_ci[0]:.1%}–{embed_ci[1]:.1%}; n={benchmark.n_items}",
            ),
            _metric_card(
                "GPT-5.6 best arm @1",
                f"{benchmark.accuracy_at_1_with_hypothesis_rerank:.1%}",
                f"95% CI {best_ci[0]:.1%}–{best_ci[1]:.1%}; n={benchmark.n_items_hypothesis_rerank}",
                "accent",
            ),
            _metric_card(
                "GPT-5.6 best arm @3",
                f"{benchmark.accuracy_at_3_with_hypothesis_rerank:.1%}",
                f"95% CI {best_at_3_ci[0]:.1%}–{best_at_3_ci[1]:.1%}; n={benchmark.n_items_hypothesis_rerank}",
                "accent",
            ),
            _metric_card(
                "Measured lift @1",
                f"{lift:+.1%}",
                f"Conservative 95% CI {lift_ci[0]:+.1%}–{lift_ci[1]:+.1%}",
                "accent",
            ),
        ]
    )
    supplementary = (
        f"Supplementary rerank-only decomposition: {benchmark.accuracy_at_1_with_rerank:.1%} @1 / "
        f"{benchmark.accuracy_at_3_with_rerank:.1%} @3 on n={benchmark.n_items_rerank}; it is not "
        "the headline comparison because it uses the smaller cached calibration subset."
    )
    html = (
        '<section class="panel"><div class="section-head"><div><p class="eyebrow">REAL EEDI HOLD-OUT</p>'
        "<h2>Measured diagnosis quality</h2></div>"
        f'<span class="badge">n = {benchmark.n_items}</span></div><div class="metrics">{cards}</div>'
        f'<p class="fineprint">{escape(supplementary)}</p></section>'
    )
    markdown = (
        f"Best three-hypothesis + GPT-5.6 arm (n={benchmark.n_items}): "
        f"{benchmark.accuracy_at_1_with_hypothesis_rerank:.1%} @1 (95% CI {best_ci[0]:.1%}–{best_ci[1]:.1%}) "
        f"and {benchmark.accuracy_at_3_with_hypothesis_rerank:.1%} @3 (95% CI {best_at_3_ci[0]:.1%}–{best_at_3_ci[1]:.1%}). "
        f"Against local retrieval ({benchmark.accuracy_at_1_embed_only:.1%} @1; 95% CI {embed_ci[0]:.1%}–{embed_ci[1]:.1%}), "
        f"the measured lift is {lift:+.1%} (conservative 95% CI {lift_ci[0]:+.1%}–{lift_ci[1]:+.1%}).\n\n"
        f"Supplementary rerank-only decomposition: {benchmark.accuracy_at_1_with_rerank:.1%} @1 / "
        f"{benchmark.accuracy_at_3_with_rerank:.1%} @3 on n={benchmark.n_items_rerank}; it is not the headline comparison."
    )
    return html, markdown


def _validation_section(summary: dict[str, int] | None) -> tuple[str, str]:
    """Render strict and grammar-conditional executable-rule measurements."""
    if summary is None or not summary["eligible"]:
        return "", ""
    strict = summary["strict_reproduced"] / summary["eligible"]
    coverage = summary["grammar_matched"] / summary["eligible"]
    conditional = (
        summary["strict_reproduced"] / summary["grammar_matched"]
        if summary["grammar_matched"]
        else 0.0
    )
    detail = (
        "Coverage (accepted by a rule grammar) times fidelity (reproduced after acceptance) equals the "
        "strict rate. Grammar misses remain in the strict denominator."
    )
    html = (
        '<section class="panel"><p class="eyebrow">EXECUTABLE-MISCONCEPTION VALIDATION</p>'
        "<h2>Can a named rule reproduce the real distractor?</h2><div class=\"metrics\">"
        + _metric_card(
            "Grammar coverage",
            f"{coverage:.1%}",
            f"{summary['grammar_matched']}/{summary['eligible']} eligible Eedi items",
        )
        + _metric_card(
            "In-grammar fidelity",
            f"{conditional:.1%}",
            f"{summary['strict_reproduced']}/{summary['grammar_matched']} accepted extractions",
            "accent",
        )
        + _metric_card(
            "Strict reproduction",
            f"{strict:.1%}",
            f"{summary['strict_reproduced']}/{summary['eligible']} = coverage × fidelity",
            "accent",
        )
        + "</div>"
        f'<p class="fineprint">{escape(detail)}</p></section>'
    )
    markdown = (
        "## Executable-misconception validation\n\n"
        f"- Grammar coverage: **{coverage:.1%}** ({summary['grammar_matched']}/{summary['eligible']}).\n"
        f"- In-grammar fidelity: **{conditional:.1%}** "
        f"({summary['strict_reproduced']}/{summary['grammar_matched']}).\n"
        f"- Strict distractor reproduction: **{strict:.1%}** "
        f"({summary['strict_reproduced']}/{summary['eligible']}) = coverage × fidelity.\n\n{detail}\n"
    )
    return html, markdown


def _wrap_chart_label(text: str, max_characters: int = 58) -> list[str]:
    """Wrap taxonomy labels at word boundaries without dropping text."""
    lines: list[str] = []
    line = ""
    for word in text.split():
        proposed = f"{line} {word}".strip()
        if line and len(proposed) > max_characters:
            lines.append(line)
            line = word
        else:
            line = proposed
    if line:
        lines.append(line)
    return lines or [text]


def _prevalence_chart(
    ranked_misconceptions: list[tuple[Misconception, float]],
    affected_students: dict[str, list[str]],
) -> str:
    """Return an inline SVG bar chart with real affected-student counts."""
    if not ranked_misconceptions:
        return "<p>No misconception matches were found.</p>"
    maximum = max(len(affected_students[item.misconception_id]) for item, _ in ranked_misconceptions)
    rows: list[str] = []
    y = 20
    for misconception, _ in ranked_misconceptions[:6]:
        count = len(affected_students[misconception.misconception_id])
        width = round(520 * count / maximum)
        labels = _wrap_chart_label(misconception.text)
        label_svg = "".join(
            f'<tspan x="0" dy="{0 if index == 0 else 15}">{escape(label)}</tspan>'
            for index, label in enumerate(labels)
        )
        bar_y = y + 15 * len(labels) + 6
        rows.append(
            f'<text x="0" y="{y}" class="chart-label">{label_svg}</text><rect x="0" y="{bar_y}" '
            f'width="520" height="16" rx="8" class="chart-track"/><rect x="0" y="{bar_y}" '
            f'width="{width}" height="16" rx="8" class="chart-fill"/><text x="534" y="{bar_y + 13}" '
            f'class="chart-count">{count}</text>'
        )
        y = bar_y + 44
    return f'<svg class="chart" viewBox="0 0 575 {y}" role="img" aria-label="Students affected by misconception">{"".join(rows)}</svg>'


def _question_breakdown(
    profile: ClassProfile,
    questions: dict[str, Question],
    misconceptions: dict[str, Misconception],
    confidence_label: str,
) -> tuple[str, str]:
    """Render each question's top diagnosis and two transparent ranked alternates."""
    cards: list[str] = []
    markdown: list[str] = []
    for question_id, matches in profile.per_question.items():
        question = questions.get(question_id)
        title = question.text if question is not None else f"Question {question_id}"
        wrong = [
            match
            for match in matches
            if match.misconception is not None and not match.is_slip
        ]
        if not wrong:
            continue
        groups: dict[str, list[object]] = {}
        for match in wrong:
            key = f"{match.chosen_answer}|{match.candidate_ids[0] if match.candidate_ids else 'none'}"
            groups.setdefault(key, []).append(match)
        diagnosis_rows: list[str] = []
        markdown_rows: list[str] = []
        for group in groups.values():
            match = group[0]
            selected = match.misconception.text if match.misconception else "No stable misconception"
            alternates = [
                misconceptions[candidate_id].text
                for candidate_id in match.candidate_ids
                if candidate_id in misconceptions and candidate_id != (match.misconception.misconception_id if match.misconception else "")
            ][:2]
            alternate_html = "".join(f'<li>{escape(item)}</li>' for item in alternates) or "<li>None retained</li>"
            diagnosis_rows.append(
                '<div class="diagnosis"><div><span class="answer">Answer: '
                f"{escape(match.chosen_answer)}</span><strong>{escape(selected)}</strong>"
                f'<small>{escape(confidence_label)}: {match.confidence:.0%}; {len(group)} learner(s)</small></div>'
                f'<div class="alternates"><span>Ranked alternates</span><ol>{alternate_html}</ol></div></div>'
            )
            markdown_rows.append(
                f"- Answer `{match.chosen_answer}`: **{selected}** ({confidence_label} {match.confidence:.0%}; "
                f"{len(group)} learner(s)). Alternates: {', '.join(alternates) or 'none retained'}."
            )
        cards.append(
            f'<article class="question"><p class="eyebrow">QUESTION {escape(question_id)}</p><h3>{escape(title)}</h3>'
            f'<p class="question-meta">{len(wrong)} incorrect response(s)</p>{"".join(diagnosis_rows)}</article>'
        )
        markdown.append(f"### Question {question_id}: {title}\n" + "\n".join(markdown_rows))
    return "".join(cards) or "<p>No wrong-answer diagnoses were available.</p>", "\n\n".join(markdown)


def render_report(
    profile: ClassProfile,
    reteach: list[ReteachPlan],
    recheck_quiz_md: str,
    benchmark: BenchmarkResult | None,
    out_html: Path,
    broken_questions: list[BrokenQuestionFlag] | None = None,
    questions: dict[str, Question] | None = None,
    misconceptions: dict[str, Misconception] | None = None,
    local_only: bool = False,
    gpt_reteach: bool = False,
    validation_summary: dict[str, int] | None = None,
) -> None:
    """Write a polished standalone teacher report and a Markdown companion."""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    questions = questions or {}
    misconceptions = misconceptions or {
        misconception.misconception_id: misconception for misconception, _ in profile.ranked_misconceptions
    }
    markdown_path = out_html.with_suffix(".md")
    benchmark_html, benchmark_markdown = _benchmark_section(benchmark)
    validation_html, validation_markdown = _validation_section(validation_summary)
    flags = broken_questions or []
    excluded_question_ids = {flag.question_id for flag in flags}
    ranked_reteach, reteach_students = reteach_priority(profile, excluded_question_ids)
    prevalence_rows: list[str] = []
    markdown_rows: list[str] = []
    for misconception, prevalence in ranked_reteach:
        students = ", ".join(
            _display_learner(student) for student in reteach_students[misconception.misconception_id]
        )
        count = len(reteach_students[misconception.misconception_id])
        prevalence_rows.append(
            f'<li><strong>{escape(misconception.text)}</strong><span>{count} students · {prevalence:.0%}</span>'
            f"<small>{escape(students)}</small></li>"
        )
        markdown_rows.append(f"- **{misconception.text}** — {count} students ({prevalence:.0%}): {students}")
    confidence_label = "Retrieval match score" if local_only else "GPT-5.6 confidence"
    question_html, question_markdown = _question_breakdown(
        profile, questions, misconceptions, confidence_label
    )
    all_matches = [match for matches in profile.per_question.values() for match in matches]
    slips = sum(match.is_slip for match in all_matches)
    named = sum(match.misconception is not None and not match.is_slip for match in all_matches)
    flag_html = "".join(
        f'<li><strong>Question {escape(flag.question_id)}</strong><span>{escape(flag.reason)}</span>'
        f'<small>{flag.fraction_wrong:.0%} of recorded responses were incorrect</small></li>'
        for flag in flags
    ) or "<li><strong>No automatic review flag</strong><span>Teacher review remains available for every question.</span></li>"
    reteach_html = "".join(
        f'<article class="reteach"><p class="eyebrow">RETEACH TARGET</p><h3>{escape(plan.misconception.text)}</h3>'
        f'<h4>Worked example</h4><p>{escape(plan.worked_example)}</p><h4>Counterexample</h4><p>{escape(plan.counterexample)}</p>'
        f"<h4>Practice</h4><ol>{''.join(f'<li>{escape(problem)}</li>' for problem in plan.practice_problems)}</ol>"
        f'<h4>Verified recheck</h4><p>{escape(plan.recheck_item)}</p></article>'
        for plan in reteach
    ) or "<p>No reteach plan has been generated yet.</p>"
    reteach_markdown = "\n\n".join(
        f"## {plan.misconception.text}\n\n### Worked example\n{plan.worked_example}\n\n### Counterexample\n{plan.counterexample}\n\n"
        + "### Practice\n" + "\n".join(f"- {problem}" for problem in plan.practice_problems)
        + f"\n\n### Verified recheck\n{plan.recheck_item}"
        for plan in reteach
    ) or "No reteach plan has been generated yet."
    render_note = (
        "Diagnosis is rendered from local retrieval; the cached GPT-5.6 reteach plan below is the only runtime model call."
        if local_only and gpt_reteach
        else "This illustrative artifact was rendered in local-only mode; measured GPT-5.6 evidence is shown above."
        if local_only
        else "Runtime diagnoses use the cached GPT-5.6 rerank/verification path."
    )
    markdown = (
        "# ClassLens class report\n\n"
        f"Illustrative composition of real Eedi answers for {profile.n_students} learners. {render_note}\n\n## Measured diagnosis quality\n\n{benchmark_markdown}\n\n{validation_markdown}\n"
        "## Class misconception profile\n\n" + "\n".join(markdown_rows)
        + f"\n\n## Symbolic grounding\n\n- Named misconception diagnoses: {named}\n- Symbolically identified slips / non-misconception responses: {slips}\n"
        + f"\n## Per-question breakdown\n\n{question_markdown}\n\n## Teacher review flags\n\n"
        + "\n".join(f"- Question {flag.question_id}: {flag.reason}" for flag in flags)
        + f"\n\n## Reteach plan\n\n{reteach_markdown}\n\n## Recheck quiz\n\n{recheck_quiz_md}\n"
    )
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>ClassLens · class report</title>
<style>
:root{{--ink:#172033;--muted:#617084;--panel:#fff;--line:#dbe3eb;--navy:#143d59;--blue:#1376a5;--teal:#0d9b8a;--pale:#eef7fb;--amber:#b96800;--amber-bg:#fff4dd}}*{{box-sizing:border-box}}body{{margin:0;background:#f4f7fa;color:var(--ink);font:15px/1.5 Inter,Segoe UI,Arial,sans-serif}}main{{max-width:1180px;margin:auto;padding:32px 22px 54px}}.hero{{background:linear-gradient(120deg,#102e44,#176f8d);color:white;border-radius:20px;padding:34px 36px;margin-bottom:20px}}.hero h1{{font-size:38px;line-height:1;margin:6px 0 12px}}.hero p{{max-width:710px;margin:0;color:#d9edf5}}.eyebrow{{font-size:11px;font-weight:800;letter-spacing:.12em;margin:0;text-transform:uppercase;color:var(--blue)}}.hero .eyebrow{{color:#8de1de}}.panel,.question,.reteach{{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:24px;margin:18px 0;box-shadow:0 4px 12px #16324a0a}}h2{{margin:0 0 16px;font-size:23px}}h3{{margin:4px 0 8px;font-size:17px}}h4{{margin:17px 0 5px;font-size:13px;color:var(--navy)}}.section-head{{display:flex;align-items:center;justify-content:space-between;gap:12px}}.badge{{background:#dff3ef;color:#08756b;border-radius:99px;padding:5px 10px;font-size:12px;font-weight:800}}.metrics{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}}.metric{{border:1px solid var(--line);border-radius:12px;padding:14px;background:#fbfdff}}.metric.accent{{border-color:#a5ddd5;background:#f1fbf9}}.metric p,.metric small{{display:block;margin:0;color:var(--muted)}}.metric strong{{display:block;font-size:28px;margin:4px 0;color:var(--navy)}}.fineprint,.question-meta{{color:var(--muted);font-size:13px}}.split{{display:grid;grid-template-columns:1.1fr .9fr;gap:18px}}.chart{{width:100%;height:auto;overflow:visible}}.chart-label{{font-size:12px;fill:#263647}}.chart-track{{fill:#e7eef3}}.chart-fill{{fill:#1376a5}}.chart-count{{font-size:13px;font-weight:800;fill:#143d59}}.ranked-list,.flag-list{{list-style:none;margin:0;padding:0}}.ranked-list li,.flag-list li{{border-top:1px solid var(--line);padding:12px 0;display:grid;gap:3px}}.ranked-list li:first-child,.flag-list li:first-child{{border-top:0}}.ranked-list span,.flag-list span{{color:var(--blue);font-weight:700}}.ranked-list small,.flag-list small{{color:var(--muted)}}.question{{padding:20px}}.diagnosis{{display:grid;grid-template-columns:1fr 1fr;gap:14px;border-top:1px solid var(--line);padding-top:13px;margin-top:13px}}.diagnosis strong,.diagnosis small{{display:block}}.diagnosis small,.alternates span{{color:var(--muted);font-size:12px}}.answer{{font-size:12px;font-weight:800;color:var(--blue);display:block}}.alternates ol{{margin:4px 0 0;padding-left:18px;font-size:13px}}.recheck{{background:var(--amber-bg);border-color:#f0d59f}}.recheck h2{{color:#8b4b00}}.recheck pre{{white-space:pre-wrap;font:inherit;margin:0}}@media(max-width:800px){{main{{padding:16px}}.hero{{padding:28px 24px}}.metrics,.split,.diagnosis{{grid-template-columns:1fr}}.hero h1{{font-size:31px}}}}
</style></head><body><main>
<header class="hero"><p class="eyebrow">ClassLens · illustrative Eedi composition</p><h1>Turn wrong answers into tomorrow’s lesson.</h1><p>{profile.n_students} learners · named misconceptions, symbolic grounding, and a verified recheck loop.</p><p class="fineprint">{escape(render_note)}</p></header>
{benchmark_html}
{validation_html}
<section class="split"><article class="panel"><p class="eyebrow">CLASS PATTERN</p><h2>Who needs what next</h2>{_prevalence_chart(ranked_reteach, reteach_students)}</article><article class="panel"><p class="eyebrow">SYMPY GROUNDING</p><h2>What the system verified</h2><div class="metrics"><article class="metric"><p>Named misconceptions</p><strong>{named}</strong><small>responses with a named diagnosis</small></article><article class="metric"><p>Slips / no stable misconception</p><strong>{slips}</strong><small>not counted as reteach targets</small></article></div></article></section>
<section class="panel"><p class="eyebrow">RETEACH PRIORITY</p><h2>Misconceptions ranked by affected learners</h2><ul class="ranked-list">{"".join(prevalence_rows) or '<li>No misconception matches were found.</li>'}</ul></section>
<section><p class="eyebrow">EVIDENCE BY QUESTION</p><h2>Diagnosis breakdown</h2>{question_html}</section>
<section class="panel"><p class="eyebrow">TEACHER REVIEW</p><h2>Questions worth a second look</h2><ul class="flag-list">{flag_html}</ul></section>
<section><p class="eyebrow">ACTION PLAN</p><h2>Reteach plan</h2>{reteach_html}</section>
<section class="panel recheck"><p class="eyebrow">ROUND-TRIP CHECK</p><h2>Verified recheck quiz</h2><pre>{escape(recheck_quiz_md)}</pre></section>
</main></body></html>"""
    out_html.write_text(html, encoding="utf-8")
    markdown_path.write_text(markdown, encoding="utf-8")
