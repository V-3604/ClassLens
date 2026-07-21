"""Render the self-contained ClassLens teacher report and editable Markdown plan."""

from __future__ import annotations

import re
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
    """Present illustrative IDs as stable, privacy-preserving learner labels."""
    if student_id.startswith("learner-"):
        try:
            index = int(student_id.removeprefix("learner-")) - 1
            if 0 <= index < len(DISPLAY_LEARNERS):
                return DISPLAY_LEARNERS[index]
        except ValueError:
            pass
    return student_id


def _take_group(text: str, start: int) -> tuple[str, int]:
    """Return a braced LaTex group beginning at ``start`` and its ending index."""
    if start >= len(text) or text[start] != "{":
        return "", start
    depth = 0
    for index in range(start, len(text)):
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:index], index + 1
    return text[start + 1:], len(text)


def _latex_fragment(text: str) -> str:
    """Render a compact, safe subset of LaTex used in Algebra-1 item stems."""
    rendered: list[str] = []
    index = 0
    commands = {
        r"\leq": "&le;",
        r"\le": "&le;",
        r"\geq": "&ge;",
        r"\ge": "&ge;",
        r"\times": "&times;",
        r"\div": "&divide;",
        r"\cdot": "&middot;",
    }
    while index < len(text):
        if text.startswith(r"\frac", index):
            numerator, after_numerator = _take_group(text, index + len(r"\frac"))
            denominator, after_denominator = _take_group(text, after_numerator)
            if after_numerator == index + len(r"\frac") or after_denominator == after_numerator:
                rendered.append(escape(r"\frac"))
                index += len(r"\frac")
                continue
            rendered.append(
                '<span class="frac"><span class="num">'
                f"{_latex_fragment(numerator)}</span><span class=\"den\">"
                f"{_latex_fragment(denominator)}</span></span>"
            )
            index = after_denominator
            continue
        command = next((item for item in commands if text.startswith(item, index)), None)
        if command is not None:
            rendered.append(f'<span class="op">{commands[command]}</span>')
            index += len(command)
            continue
        if text.startswith(r"\text", index):
            content, after_content = _take_group(text, index + len(r"\text"))
            rendered.append(escape(content))
            index = after_content
            continue
        character = text[index]
        if character in "_^":
            if index + 1 < len(text) and text[index + 1] == "{":
                content, after_content = _take_group(text, index + 1)
            else:
                content = text[index + 1:index + 2]
                after_content = index + 2
            tag = "sub" if character == "_" else "sup"
            rendered.append(f"<{tag}>{_latex_fragment(content)}</{tag}>")
            index = after_content
            continue
        if character == "\\":
            if index + 1 < len(text) and text[index + 1] in " ,!":
                index += 2
                continue
            rendered.append(escape(character))
        elif character.isalpha():
            rendered.append(f'<span class="mvar">{escape(character)}</span>')
        elif character == "*":
            rendered.append('<span class="op">&times;</span>')
        elif character == "/":
            rendered.append('<span class="op">&divide;</span>')
        elif character == "-":
            rendered.append('<span class="op">&minus;</span>')
        elif character in "+=":
            rendered.append(f'<span class="op">{escape(character)}</span>')
        else:
            rendered.append(escape(character))
        index += 1
    return "".join(rendered)


def latex_to_html(latex: str) -> str:
    """Convert supported LaTex math to the report's inline, dependency-free HTML."""
    clean = latex.strip()
    clean = re.sub(r"^\\\((.*)\\\)$", r"\1", clean, flags=re.DOTALL)
    clean = re.sub(r"^\\\[(.*)\\\]$", r"\1", clean, flags=re.DOTALL)
    clean = re.sub(r"\)\s*\(", ") * (", clean)
    return f'<span class="math">{_latex_fragment(clean)}</span>'


def _plain_with_math(text: str) -> str:
    """Escape prose while typesetting compact arithmetic expressions inside it."""
    expression = re.compile(r"(?:\(?-?\d+(?:\.\d+)?\)?\s*[*/]\s*\(?-?\d+(?:\.\d+)?\)?)+")
    parts: list[str] = []
    cursor = 0
    for match in expression.finditer(text):
        parts.append(escape(text[cursor:match.start()]))
        parts.append(latex_to_html(match.group(0)))
        cursor = match.end()
    parts.append(escape(text[cursor:]))
    return "".join(parts)


def _stem_html(stem: str) -> str:
    """Render every question stem, moving delimited LaTex into display math blocks."""
    pattern = re.compile(r"\\\[(.*?)\\\]|\\\((.*?)\\\)", re.DOTALL)
    parts: list[str] = []
    prose_buffer: list[str] = []
    cursor = 0

    def flush_prose(css_class: str = "q-text") -> None:
        nonlocal prose_buffer
        if prose_buffer:
            parts.append(f'<p class="{css_class}">{"".join(prose_buffer)}</p>')
        prose_buffer = []

    for match in pattern.finditer(stem):
        prose_buffer.append(_plain_with_math(stem[cursor:match.start()]))
        math = match.group(1) if match.group(1) is not None else match.group(2)
        is_display = match.group(1) is not None or any(
            marker in math for marker in (r"\frac", "=", "_", r"\le", r"\ge")
        )
        if is_display:
            flush_prose("q-text" if not parts else "q-note")
            parts.append(f'<div class="math-display">{latex_to_html(math)}</div>')
        else:
            prose_buffer.append(latex_to_html(math))
        cursor = match.end()
    prose_buffer.append(_plain_with_math(stem[cursor:]))
    flush_prose("q-note" if parts else "q-text")
    return "".join(parts) or '<p class="q-text">Question text unavailable.</p>'


def _rich_math_text(text: str) -> str:
    """Typeset delimited math and ordinary arithmetic in cached reteach prose."""
    chunks = re.split(r"(\\\[.*?\\\]|\\\(.*?\\\))", text, flags=re.DOTALL)
    rendered: list[str] = []
    for chunk in chunks:
        if chunk.startswith(r"\(") and chunk.endswith(r"\)"):
            rendered.append(latex_to_html(chunk[2:-2]))
        elif chunk.startswith(r"\[") and chunk.endswith(r"\]"):
            rendered.append(latex_to_html(chunk[2:-2]))
        else:
            rendered.append(_plain_with_math(chunk))
    return "".join(rendered)


def _design_assets() -> tuple[str, str]:
    """Load the reviewed dark design's exact CSS and progressive-enhancement script."""
    source = Path(__file__).with_name("report_design.html").read_text(encoding="utf-8")
    css = source.split("<style>", maxsplit=1)[1].split("</style>", maxsplit=1)[0]
    script = source.split("<script>", maxsplit=1)[1].split("</script>", maxsplit=1)[0]
    return css, script


def _benchmark_html(benchmark: BenchmarkResult | None) -> str:
    """Bind real benchmark measurements into the reviewed headline panel."""
    if benchmark is None:
        return '<p class="fineprint">No measured benchmark is available yet.</p>'
    baseline_ci = wilson_interval(benchmark.correct_at_1_embed_only, benchmark.n_items)
    best_ci = wilson_interval(
        benchmark.correct_at_1_with_hypothesis_rerank, benchmark.n_items_hypothesis_rerank
    )
    lift_ci = conservative_lift_interval(
        benchmark.correct_at_1_with_hypothesis_rerank,
        benchmark.correct_at_1_embed_only,
        benchmark.n_items,
    )
    best_at_1 = benchmark.accuracy_at_1_with_hypothesis_rerank * 100
    best_at_3 = benchmark.accuracy_at_3_with_hypothesis_rerank * 100
    baseline = benchmark.accuracy_at_1_embed_only * 100
    lift = benchmark.hypothesis_lift_at_1 * 100
    top_three_extension = max(best_at_3 - best_at_1, 0.0)
    return f'''<!-- DATA: benchmark metrics (BenchmarkResult) -->
  <div class="panel measure reveal grow" style="--d:.12s">
    <div class="measure-head"><div><p class="eyebrow">Real Eedi hold-out</p><p class="measure-title">Measured diagnosis quality</p></div><span class="chip accent num">n = {benchmark.n_items}</span></div>
    <div class="stats">
      <div class="stat"><p class="label">GPT-5.6 best arm @1</p><p class="value num"><span class="count" data-target="{best_at_1:.1f}">{best_at_1:.1f}</span>%</p><p class="ci">95% CI {best_ci[0]:.1%}&ndash;{best_ci[1]:.1%}; n={benchmark.n_items_hypothesis_rerank}</p></div>
      <div class="stat"><p class="label">GPT-5.6 best arm @3</p><p class="value num"><span class="count" data-target="{best_at_3:.1f}">{best_at_3:.1f}</span>%</p><p class="ci">95% CI {wilson_interval(benchmark.correct_at_3_with_hypothesis_rerank, benchmark.n_items_hypothesis_rerank)[0]:.1%}&ndash;{wilson_interval(benchmark.correct_at_3_with_hypothesis_rerank, benchmark.n_items_hypothesis_rerank)[1]:.1%}; n={benchmark.n_items_hypothesis_rerank}</p></div>
      <div class="stat lift"><p class="label">Measured lift @1 (pts)</p><p class="value num">+<span class="count" data-target="{lift:.1f}">{lift:.1f}</span></p><p class="ci">Conservative 95% CI {lift_ci[0]*100:+.1f} to {lift_ci[1]*100:+.1f} pts</p></div>
    </div>
    <div class="compare grow">
      <div class="bar-row"><div class="bar-label"><strong>Local retrieval</strong><br>embedding retrieval alone</div><div class="bar-track"><div class="bar-fill gray" style="width:{baseline:.1f}%"></div></div><div class="bar-val num"><span class="count" data-target="{baseline:.1f}">{baseline:.1f}</span>%<small>@1 &middot; CI {baseline_ci[0]:.1%}&ndash;{baseline_ci[1]:.1%}</small></div></div>
      <div class="bar-row"><div class="bar-label"><strong>GPT-5.6 best arm</strong><br>three-hypothesis rerank + verify</div><div class="bar-track"><div class="bar-fill soft" style="left:calc({best_at_1:.1f}% + 2px);width:calc({top_three_extension:.1f}% - 2px);--d:.28s"></div><div class="bar-fill" style="width:{best_at_1:.1f}%"></div></div><div class="bar-val num"><span class="count" data-target="{best_at_1:.1f}">{best_at_1:.1f}</span>%<small>@3 {best_at_3:.1f}%</small></div></div>
      <div class="lift-row" aria-hidden="true"><span></span><div class="lift-bracket"><span class="lift-span" style="left:{baseline:.1f}%;width:{lift:.1f}%"><em><b>+{lift:.1f} pts</b> GPT-5.6 lift</em></span></div><span></span></div>
      <div class="scale-row" aria-hidden="true"><span></span><div class="scale"><span>0</span><span>25</span><span>50</span><span>75</span><span>100%</span></div><span></span></div>
      <div class="key"><span><i style="background:var(--accent)"></i>correct in top 1</span><span><i style="background:var(--accent-soft)"></i>correct in top 3</span><span><i style="background:var(--mark-gray)"></i>local baseline</span></div>
    </div>
    <p class="fineprint">Supplementary rerank-only decomposition: {benchmark.accuracy_at_1_with_rerank:.1%} @1 / {benchmark.accuracy_at_3_with_rerank:.1%} @3 on n={benchmark.n_items_rerank}; it is not the headline comparison because it uses the smaller cached calibration subset.</p>
  </div>'''


def _validation_html(summary: dict[str, int] | None) -> str:
    """Bind the executable-rule coverage funnel to the reviewed verification panel."""
    if summary is None or not summary["eligible"]:
        return '<article class="panel"><p class="fineprint">Validation summary unavailable.</p></article>'
    eligible = summary["eligible"]
    accepted = summary["grammar_matched"]
    reproduced = summary["strict_reproduced"]
    coverage = accepted / eligible
    fidelity = reproduced / accepted if accepted else 0.0
    strict = reproduced / eligible
    return f'''<!-- DATA: validation summary (eligible / grammar_matched / strict_reproduced) -->
    <article class="panel grow"><p class="eyebrow">Executable-misconception validation</p><h3>Can a named rule reproduce the real distractor?</h3>
      <div class="equation"><div class="eq-term"><p class="value num">{coverage:.1%}</p><p class="label">Grammar coverage</p><p class="detail">{accepted}/{eligible} eligible Eedi items</p></div><span class="eq-op">&times;</span><div class="eq-term"><p class="value num">{fidelity:.1%}</p><p class="label">In-grammar fidelity</p><p class="detail">{reproduced}/{accepted} accepted extractions</p></div><span class="eq-op">=</span><div class="eq-term"><p class="value accented num"><span class="count" data-target="{strict * 100:.1f}">{strict * 100:.1f}</span>%</p><p class="label">Strict reproduction</p><p class="detail">{reproduced}/{eligible} = coverage &times; fidelity</p></div></div>
      <div class="funnel"><div class="funnel-row"><div class="meta"><span>Eligible Eedi items</span><b>{eligible}</b></div><div class="bar-track"><div class="bar-fill gray" style="width:100%"></div></div></div><div class="funnel-row"><div class="meta"><span>Accepted by a rule grammar</span><b>{accepted}</b></div><div class="bar-track"><div class="bar-fill soft" style="width:{coverage:.1%};--d:.15s"></div></div></div><div class="funnel-row"><div class="meta"><span>Rule reproduces the real distractor</span><b>{reproduced}</b></div><div class="bar-track"><div class="bar-fill" style="width:{strict:.1%};--d:.3s"></div></div></div></div>
      <p class="fineprint">Coverage (accepted by a rule grammar) times fidelity (reproduced after acceptance) equals the strict rate. Grammar misses remain in the strict denominator.</p></article>'''


def _factory_html(factory_summary: tuple[int, int, int] | None) -> str:
    """Bind real accepted and rejected factory attempts to the waffle chart."""
    if factory_summary is None:
        return '<article class="panel"><p class="fineprint">Factory summary unavailable.</p></article>'
    accepted, attempts, rejected = factory_summary
    cells = "".join(
        f'<div class="cell{cell_class}" style="--i:{index}"></div>'
        for index in range(attempts)
        for cell_class in (" rej" if index >= accepted else "",)
    )
    rate = accepted / attempts if attempts else 0.0
    return f'''<!-- DATA: factory summary (accepted / attempts / rejected) -->
    <article class="panel grow"><p class="eyebrow">Factory round-trip</p><h3>Every recheck item survives a blind round trip &mdash; or is rejected</h3><div class="waffle" role="img" aria-label="{attempts} factory attempts: {accepted} accepted, {rejected} rejected">{cells}</div><div class="key"><span><i style="background:var(--accent)"></i>accepted &middot; {accepted}</span><span><i style="background:transparent;box-shadow:0 0 0 1.5px var(--line-2) inset"></i>rejected &middot; {rejected}</span></div><div class="factory-stat"><span class="value num"><span class="count" data-target="{rate * 100:.1f}">{rate * 100:.1f}</span>%</span><span class="detail">round-trip acceptance ({accepted}/{attempts}) across executable misconception targets; {rejected} attempts were visibly rejected.</span></div><p class="fineprint">GPT-5.6 writes the stem, SymPy computes the correct answer, an executable buggy-math rule generates the distractor, and the diagnosis engine must map that distractor back to the intended misconception blind &mdash; or the item is rejected and regenerated.</p></article>'''


def _ranked_html(
    ranked: list[tuple[Misconception, float]], affected_students: dict[str, list[str]]
) -> str:
    """Render affected-student ranking in the reviewed class-pattern layout."""
    if not ranked:
        return "<p class=\"fineprint\">No misconception matches were found.</p>"
    maximum = max(len(affected_students[item.misconception_id]) for item, _ in ranked)
    rows = []
    for index, (misconception, prevalence) in enumerate(ranked, start=1):
        students = affected_students[misconception.misconception_id]
        width = len(students) / maximum * 100
        names = ", ".join(_display_learner(student) for student in students)
        rows.append(
            f'<li><span class="rank-no num">{index}</span><div class="rank-head"><strong>{escape(misconception.text)}</strong><span class="rank-count">{len(students)} students &middot; {prevalence:.0%}</span></div><div class="bar-track"><div class="bar-fill" style="width:{width:.1f}%;--d:{(index - 1) * .1:.1f}s"></div></div><small>{escape(names)}</small></li>'
        )
    return f'<ol class="ranked">{"".join(rows)}</ol>'


def _question_html(
    profile: ClassProfile,
    questions: dict[str, Question],
    misconceptions: dict[str, Misconception],
    flags: list[BrokenQuestionFlag],
    confidence_label: str,
) -> tuple[str, str]:
    """Render data-bound per-question diagnoses and Markdown evidence."""
    flagged = {flag.question_id for flag in flags}
    cards: list[str] = []
    markdown: list[str] = []
    for question_id, matches in profile.per_question.items():
        question = questions.get(question_id)
        wrong = [match for match in matches if match.misconception is not None and not match.is_slip]
        if not wrong:
            continue
        groups: dict[str, list[object]] = {}
        for match in wrong:
            key = f"{match.chosen_answer}|{match.candidate_ids[0] if match.candidate_ids else 'none'}"
            groups.setdefault(key, []).append(match)
        diagnosis_html: list[str] = []
        diagnosis_markdown: list[str] = []
        for group in groups.values():
            match = group[0]
            selected = match.misconception.text if match.misconception else "No stable misconception"
            alternatives = [
                misconceptions[candidate_id].text
                for candidate_id in match.candidate_ids
                if candidate_id in misconceptions
                and candidate_id != (match.misconception.misconception_id if match.misconception else "")
            ][:2]
            alternate_html = "".join(f"<li>{escape(item)}</li>" for item in alternatives) or "<li>None retained</li>"
            diagnosis_html.append(
                f'<div class="diagnosis"><div><span class="answer">Answer: {escape(match.chosen_answer)}</span><strong>{escape(selected)}</strong><span class="score">{escape(confidence_label)}: {match.confidence:.0%}; {len(group)} learner(s)</span></div><div class="alternates"><span>Ranked alternates</span><ol>{alternate_html}</ol></div></div>'
            )
            diagnosis_markdown.append(
                f"- Answer `{match.chosen_answer}`: **{selected}** ({confidence_label} {match.confidence:.0%}; {len(group)} learner(s)). Alternates: {', '.join(alternatives) or 'none retained'}."
            )
        title = question.text if question is not None else f"Question {question_id}"
        flag = ' <span class="chip flag">Flagged for review</span>' if question_id in flagged else ""
        cards.append(
            f'<!-- DATA: per-question diagnosis groups --><article class="panel question reveal"><div class="q-head"><span class="q-id">Question {escape(question_id)}</span><span class="q-meta">{len(wrong)} incorrect response(s){flag}</span></div>{_stem_html(title)}{"".join(diagnosis_html)}</article>'
        )
        markdown.append(f"### Question {question_id}: {title}\n" + "\n".join(diagnosis_markdown))
    return "".join(cards) or '<p class="fineprint">No wrong-answer diagnoses were available.</p>', "\n\n".join(markdown)


def _flags_html(flags: list[BrokenQuestionFlag]) -> str:
    """Render teacher-facing review flags without local implementation language."""
    if not flags:
        return '<li><strong>No automatic review flag</strong><span class="reason">Teacher review remains available for every question.</span></li>'
    return "".join(
        f'<li><strong>Question {escape(flag.question_id)}</strong><span class="reason">{escape(flag.reason)}</span><small>{flag.fraction_wrong:.0%} of recorded responses were incorrect</small></li>'
        for flag in flags
    )


def _reteach_html(reteach: list[ReteachPlan]) -> str:
    """Render the cached GPT-5.6 reteach content in the design's action card."""
    if not reteach:
        return '<p class="fineprint">No reteach plan has been generated yet.</p>'
    return "".join(
        f'<!-- DATA: reteach plans (ReteachPlan list) --><article class="panel reteach"><p class="eyebrow">GPT-5.6 reteach plan</p><h3>{escape(plan.misconception.text)}</h3><h4>Worked example</h4><p>{_rich_math_text(plan.worked_example)}</p><h4>Counterexample</h4><p>{_rich_math_text(plan.counterexample)}</p><h4>Practice</h4><ol>{"".join(f"<li>{_rich_math_text(problem)}</li>" for problem in plan.practice_problems)}</ol><h4>Verified recheck</h4><p>{_rich_math_text(plan.recheck_item)}</p></article>'
        for plan in reteach
    )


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
    factory_summary: tuple[int, int, int] | None = None,
) -> None:
    """Write the reviewed dark self-contained HTML report and Markdown companion."""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    questions = questions or {}
    misconceptions = misconceptions or {
        misconception.misconception_id: misconception for misconception, _ in profile.ranked_misconceptions
    }
    flags = broken_questions or []
    ranked_reteach, reteach_students = reteach_priority(
        profile, {flag.question_id for flag in flags}
    )
    all_matches = [match for matches in profile.per_question.values() for match in matches]
    named = sum(match.misconception is not None and not match.is_slip for match in all_matches)
    slips = sum(match.is_slip for match in all_matches)
    confidence_label = "Retrieval match score" if local_only else "GPT-5.6 confidence"
    question_html, question_markdown = _question_html(
        profile, questions, misconceptions, flags, confidence_label
    )
    render_note = (
        "An illustrative composition of real Eedi answers, rendered in local-only mode. The measured GPT-5.6 hold-out evidence is shown below."
        if local_only
        else "An illustrative composition of real Eedi answers, diagnosed with the benchmark-selected GPT-5.6 best arm: three cached misconception hypotheses, hybrid retrieval, then rerank and verification."
    )
    benchmark_markdown = "No measured benchmark is available yet."
    if benchmark is not None:
        best_ci = wilson_interval(
            benchmark.correct_at_1_with_hypothesis_rerank, benchmark.n_items_hypothesis_rerank
        )
        benchmark_markdown = (
            f"GPT-5.6 best arm: **{benchmark.accuracy_at_1_with_hypothesis_rerank:.1%} @1** "
            f"(95% CI {best_ci[0]:.1%}-{best_ci[1]:.1%}) and "
            f"**{benchmark.accuracy_at_3_with_hypothesis_rerank:.1%} @3** on n={benchmark.n_items}; "
            f"measured lift over local retrieval: **{benchmark.hypothesis_lift_at_1:+.1%}**."
        )
    validation_markdown = "Validation summary unavailable."
    if validation_summary is not None and validation_summary["eligible"]:
        eligible = validation_summary["eligible"]
        accepted = validation_summary["grammar_matched"]
        reproduced = validation_summary["strict_reproduced"]
        validation_markdown = (
            f"Grammar coverage: **{accepted / eligible:.1%}** ({accepted}/{eligible}); "
            f"in-grammar fidelity: **{reproduced / accepted if accepted else 0.0:.1%}** "
            f"({reproduced}/{accepted}); strict reproduction: **{reproduced / eligible:.1%}** "
            f"({reproduced}/{eligible})."
        )
    factory_markdown = "Factory summary unavailable."
    if factory_summary is not None:
        accepted, attempts, rejected = factory_summary
        factory_markdown = (
            f"Blind factory round-trip acceptance: **{accepted / attempts if attempts else 0.0:.1%}** "
            f"({accepted}/{attempts}); **{rejected}** attempts were visibly rejected."
        )
    css, script = _design_assets()
    report_html = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>ClassLens &middot; class report</title><style>{css}</style></head>
<body><div class="progress" aria-hidden="true"><span id="progress-fill"></span></div><header class="masthead"><div class="masthead-inner"><span class="wordmark"><i></i>ClassLens</span><!-- DATA: render meta --><span class="masthead-meta">Class report &middot; {profile.n_students} learners</span></div></header><main>
<section class="hero"><div class="reveal"><p class="eyebrow">ClassLens &middot; illustrative Eedi composition</p><h1>Turn wrong answers into tomorrow&rsquo;s lesson.</h1><p class="lede">{profile.n_students} learners &middot; named misconceptions, symbolic grounding, and a verified recheck loop.</p><p class="fineprint">{escape(render_note)}</p></div>{_benchmark_html(benchmark)}</section>
<section class="block reveal"><div class="section-head"><div><p class="eyebrow">Self-verification</p><h2>The system checks its own work</h2><p class="section-sub">Named misconceptions are compiled to executable buggy-math rules, and every generated recheck item must survive a blind round trip &mdash; or it is rejected.</p></div></div><div class="verify-grid">{_validation_html(validation_summary)}{_factory_html(factory_summary)}</div></section>
<section class="block reveal"><div class="section-head"><div><p class="eyebrow">Class pattern</p><h2>Who needs what next</h2><p class="section-sub">Misconceptions ranked by affected learners. Bars show real student counts, not estimates.</p></div></div><div class="class-grid"><article class="panel grow"><!-- DATA: ranked misconceptions + affected students -->{_ranked_html(ranked_reteach, reteach_students)}</article><article class="panel"><p class="eyebrow">SymPy grounding</p><h3>What the system verified</h3><div class="side-stats"><div class="side-stat"><p class="value num">{named}</p><p class="label">Named misconceptions</p><p class="detail">responses with a named diagnosis</p></div><div class="side-stat"><p class="value num">{slips}</p><p class="label">Slips / no stable misconception</p><p class="detail">not counted as reteach targets</p></div></div></article></div></section>
<section class="block reveal"><div class="section-head"><div><p class="eyebrow">Evidence by question</p><h2>Diagnosis breakdown</h2><p class="section-sub">Each wrong answer maps to a named misconception, with the ranked alternates the system considered shown in full.</p></div></div>{question_html}</section>
<section class="block reveal review"><div class="section-head"><div><p class="eyebrow" style="color:var(--amber)">Teacher review</p><h2>Questions worth a second look</h2></div></div><!-- DATA: broken-question flags --><div class="panel"><ul class="flag-list">{_flags_html(flags)}</ul></div></section>
<section class="block reveal"><div class="section-head"><div><p class="eyebrow">Action plan</p><h2>Reteach plan</h2></div></div>{_reteach_html(reteach)}</section>
<section class="block reveal recheck"><div class="section-head"><div><p class="eyebrow" style="color:var(--amber)">Round-trip check</p><h2>Verified recheck quiz</h2></div></div><!-- DATA: recheck quiz markdown --><div class="panel"><pre>{escape(recheck_quiz_md)}</pre></div></section>
<footer><span>ClassLens &middot; class report</span><span>Illustrative Eedi composition &middot; {profile.n_students} learners</span></footer></main><script>{script}</script></body></html>'''
    markdown = (
        "# ClassLens class report\n\n"
        f"{profile.n_students} learners. {render_note}\n\n"
        f"## Measured diagnosis quality\n\n{benchmark_markdown}\n\n"
        f"## Self-verification\n\n{validation_markdown}\n\n{factory_markdown}\n\n"
        "## Class misconception profile\n\n"
        + "\n".join(
            f"- **{item.text}** — {len(reteach_students[item.misconception_id])} students ({prevalence:.0%}): "
            + ", ".join(_display_learner(student) for student in reteach_students[item.misconception_id])
            for item, prevalence in ranked_reteach
        )
        + f"\n\n## Symbolic grounding\n\n- Named misconception diagnoses: {named}\n- Symbolically identified slips / non-misconception responses: {slips}\n\n## Per-question breakdown\n\n{question_markdown}\n\n## Teacher review flags\n\n"
        + "\n".join(f"- Question {flag.question_id}: {flag.reason}" for flag in flags)
        + "\n\n## Reteach plan\n\n"
        + "\n\n".join(
            f"## {plan.misconception.text}\n\n### Worked example\n{plan.worked_example}\n\n### Counterexample\n{plan.counterexample}\n\n### Practice\n"
            + "\n".join(f"- {problem}" for problem in plan.practice_problems)
            + f"\n\n### Verified recheck\n{plan.recheck_item}"
            for plan in reteach
        )
        + f"\n\n## Recheck quiz\n\n{recheck_quiz_md}\n"
    )
    out_html.write_text(report_html, encoding="utf-8")
    out_html.with_suffix(".md").write_text(markdown, encoding="utf-8")
