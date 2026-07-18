# ClassLens

Turn a class's wrong answers into tomorrow's lesson — and verify the fix before a student sees it.

ClassLens takes a class's responses to an Algebra-1 diagnostic quiz and maps each wrong answer to a **named misconception** (grounded in the Eedi misconception taxonomy), with **measured accuracy on held-out official Eedi diagnostic item–distractor mappings**. It then encodes the class's top misconceptions as **executable buggy-math rules**, and runs a **factory** that manufactures a **verified recheck quiz** provably targeting them. Output: a class report (static HTML), an editable reteach plan (Markdown), and the recheck quiz.

Built with **Codex** and **GPT-5.6** for OpenAI Build Week. Track: **Education**.

[![ClassLens class report — measured diagnosis quality on 716 held-out real Eedi pairs](examples/report_preview.png)](https://htmlpreview.github.io/?https://github.com/V-3604/ClassLens/blob/master/examples/sample_report.html)

> **Judge snapshot:** GPT-5.6 Luna’s selected three-hypothesis arm achieved **41.1% @1 / 55.4% @3** on n=716 real held-out Eedi pairs, a **+33.5-point audited @1 lift** over local retrieval. Executable rules achieved **41.1% grammar coverage × 67.0% in-grammar fidelity = 27.5% strict reproduction** (71/258), and the blind factory accepted **10/33 (30.3%)** items while visibly rejecting 23 attempts.

**See it with zero setup** — [view the live report](https://htmlpreview.github.io/?https://github.com/V-3604/ClassLens/blob/master/examples/sample_report.html) (no clone needed), or open the committed [`examples/sample_report.html`](examples/sample_report.html) directly. It is the pre-rendered judge-facing artifact; it does not run the pipeline or call an API.

> Status: all core CLI paths are implemented and locally tested. Retrieval has completed its held-out calibration; factory and executable-rule measurements are seeded, bounded real-Eedi calibrations.

## Why
Algebra 1 is the gatekeeper course, and teachers run the same daily loop — teach, quick-check, reteach — but cannot turn 150 exit-ticket responses into "what does this class actually misunderstand, and what do I reteach tomorrow" in a 20-minute prep. They see scores, not causes. ClassLens surfaces the causes, writes the reteach, and verifies the recheck questions actually target the diagnosed misconceptions.

## How it works
1. **Ingest** quiz questions + student responses from a CSV export.
2. **Diagnose** — for each wrong answer, retrieve candidate misconceptions from the Eedi taxonomy (local embeddings) and use GPT-5.6 to rerank/verify the best match against the specific question and answer.
3. **Ground** — verify computable items symbolically with SymPy, so correctness is checked, not guessed.
4. **Profile** — aggregate a class-level misconception profile ranked by prevalence, with the students affected by each.
5. **Flag broken questions** — where "wrong" answers reflect valid reasoning or ambiguity, flag the question, not the students.
6. **Reteach** — GPT-5.6 writes an editable plan per top misconception: a worked example, the counterexample that breaks it, targeted practice, and a recheck item.
7. **Verify the recheck** — the recheck items come from a factory: GPT-5.6 writes the stem, SymPy computes the correct answer, an executable buggy-math rule generates the distractor, and the diagnosis engine must map that distractor back to the intended misconception (blind) or the item is rejected and regenerated.

**Design principle:** ClassLens attaches to the invariant (misconceptions are curriculum-independent), not the variable (lesson plans, textbooks, formats). Bring your own questions in any format; it maps errors to a universal taxonomy. Narrow on subject, general across teachers.

## Measured results
On a held-out split of official Eedi question–wrong-answer–misconception pairs:
- Final seeded 716-item held-out Eedi evaluation, seed 47: BAAI BGE-large hybrid local retrieval reached **7.5% @1 / 20.0% @3** (95% CI @1 **5.8–9.7%**). The selected three-hypothesis + GPT-5.6 Luna rerank arm reached **41.1% @1 / 55.4% @3** (95% CIs **37.5–44.7%** / **51.8–59.0%**) with **63.8% recall@25**: a measured **+33.5-point @1 lift** with conservative 95% CI **+27.8 to +38.9 points**. The rerank-only arm is a clearly labeled supplementary n=75 decomposition (**30.7% / 41.3%** @1/@3), not the headline comparison. The earlier fixed 75-item retrieval calibration selected BGE-large hybrid plus three hypotheses (64.0% recall@25); k=50 did not improve that calibration, so the candidate pool remains 25.
- Executable-misconception distractor reproduction: **27.5% (71/258)** across the full eligible seeded official-Eedi development set, after widening only grammar recognition against the same cached 258 GPT extractions. Grammar coverage is **41.1% (106/258)** and in-grammar fidelity is **67.0% (71/106)**, so **coverage × fidelity = strict rate**. The strict rate remains the headline because parse misses are counted rather than hidden.
- Factory round-trip acceptance: **30.3% (10/33)** across three executable misconception targets; **23 attempts were visibly rejected**. Blind local retrieval hit the intended target on 10 of 26 viable attempts (38.5%) and missed it on 16, which is surfaced rather than hidden by target injection.

### Executable-rule validation (full eligible set, n=258, seed 47)

| Rule | Funnel: eligible -> in-grammar -> reproduced | Coverage | Fidelity | Strict rate |
| --- | ---: | ---: | ---: | ---: |
| same-operation-not-inverse | 41 -> 2 -> 1 | 4.9% | 50.0% | 2.4% |
| left-to-right priority | 27 -> 6 -> 5 | 22.2% | 83.3% | 18.5% |
| negative-times-negative | 24 -> 3 -> 3 | 12.5% | 100.0% | 12.5% |
| first-term-only expansion | 17 -> 7 -> 7 | 41.2% | 100.0% | 41.2% |
| multiply-by-index | 16 -> 10 -> 10 | 62.5% | 100.0% | 62.5% |
| add-fraction-denominators | 15 -> 9 -> 8 | 60.0% | 88.9% | 53.3% |
| positive-negative-is-positive | 15 -> 6 -> 4 | 40.0% | 66.7% | 26.7% |
| add-instead-of-expand | 12 -> 3 -> 1 | 25.0% | 33.3% | 8.3% |
| subtraction-is-commutative | 11 -> 4 -> 4 | 36.4% | 100.0% | 36.4% |
| double-instead-of-square | 31 -> 23 -> 13 | 74.2% | 56.5% | 41.9% |
| division-is-commutative | 17 -> 10 -> 5 | 58.8% | 50.0% | 29.4% |
| add-instead-of-multiply | 11 -> 8 -> 4 | 72.7% | 50.0% | 36.4% |
| reverse-inequality | 21 -> 15 -> 6 | 71.4% | 40.0% | 28.6% |

### Class-aggregation robustness

Class prevalence is calculated from distinct affected learners rather than repeated responses, and identical `(question, answer, explanation)` pairs are deduplicated before runtime mapping. The report keeps per-question evidence and symbolically identified slips separate from named misconceptions, so a repeated answer pattern cannot silently inflate a reteach target. The shipped class is explicitly an illustrative composition of real Eedi answers, not a claim of longitudinal student data.

## How GPT-5.6 is used
The retrieval-only baseline is local and never calls an API. GPT-5.6 writes three cached misconception hypotheses for the strongest retrieval arm, then reranks and verifies the fixed local candidate pool against each specific question and wrong answer; the held-out benchmark measures all three arms. Later runtime roles are structured stem extraction, factory-item generation, reteach generation, class summaries, and broken-question detection. Calls are cached by model, prompt, and reasoning effort; GPT-5.6 reasoning models do not accept a temperature parameter, so deterministic roles use its fixed default behavior. The default runtime model is `gpt-5.6-luna` for cost-disciplined batch diagnosis; `gpt-5.6-terra` is reserved for a small final comparison or difficult verification cases.

## How Codex was used
Running dev-log (required by the hackathon):

- 2026-07-14 — Codex implemented the first end-to-end vertical slice: forgiving teacher-CSV ingest, offline local taxonomy retrieval, a deterministic retrieval-only diagnosis baseline, class-level aggregation, and self-contained HTML/Markdown report generation. It chose a local lexical fallback when the embedding model is unavailable so the committed judge demo can run with no network or API key; sentence-transformer embeddings remain the preferred path when installed.
- 2026-07-14 — Codex added the central GPT-5.6 layer: a local-cache Responses API wrapper, structured candidate reranking that cannot select an unretrieved taxonomy label, deduplication of repeated class answers, and a held-out benchmark harness that writes inspectable per-item outcomes for the embedding-only versus GPT-5.6 ablation.
- 2026-07-15 — Codex prepared the official Eedi split (3,492 development and 878 held-out item/distractor pairs), normalized Kaggle's float-like label IDs, and corrected the benchmark ablation: both arms now share the same ten local candidates, accuracy@3 means the first three ranked candidates, and evaluation order is seeded. Early uncorrected numbers were discarded rather than reported.
- 2026-07-15 — Codex added a clear quota guard after the first held-out API run returned `insufficient_quota`: cached responses are preserved, repeat calls are halted until API billing is available, and the CLI now explains the recovery action instead of dumping an SDK traceback. Offline tests remain runnable without an API key.
- 2026-07-15 — Codex added prompt-free local token accounting for fresh GPT calls. `python -m classlens costs` reports input/output tokens and a conservative non-cached cost estimate; cached reruns remain free. Historical cached calls cannot be reconstructed because they predate this ledger.
- 2026-07-15 — Codex implemented the remaining offline core: 13 executable, Eedi-linked Algebra-1 misconception rules; a cached real-Eedi symbolic extraction path and distractor-reproduction validator; a GPT-generated, SymPy-grounded, blind-re-diagnosed factory; symbolic answer grounding; conservative broken-question review; editable reteach generation; and report integration. Live calls are intentionally deferred until a bounded API checkpoint.
- 2026-07-15 — The first 12-item real-Eedi rule-validation calibration cost $0.0226 on GPT-5.6 Luna. Codex fixed the validator to compare symbolic equivalents (for example, `1/4` and `3/12`) rather than raw strings; the cached rerun measured 1/12 (8.3%). This is calibration only, not a headline metric.
- 2026-07-15 — Codex corrected teacher-export handling: option letters such as `B` are now resolved to their actual answer text before retrieval and GPT-5.6 diagnosis. This prevents meaningless letter-only diagnoses in standard multiple-choice CSV exports.
- 2026-07-15 — Codex measured the non-decorative GPT-5.6 contribution on a fixed 75-item held-out Eedi slice: local retrieval reached 8.0% accuracy@1 and GPT-5.6 reranking reached 30.7%, a +22.7-point lift. The local conservative token ledger reported $0.3134 total tracked build spend at this checkpoint.
- 2026-07-15 — Codex completed Phase 1 retrieval calibration: it compared free local BGE-base and GTE-base embeddings on the same seeded held-out Eedi slice, selected BGE-base for its higher recall@25 (50.7% versus 41.3%), raised the shared candidate pool to 25, and added a cached GPT-5.6 misconception-hypothesis arm with reciprocal-rank fusion. The three-arm n=75 result is 6.7% -> 29.3% -> 29.3% at @1 and 13.3% -> 40.0% -> 48.0% at @3; hypothesis recall@25 is 60.0%. A bounded high-effort and top-three-selector calibration did not improve top-1 and was discarded.
- 2026-07-15 — Codex completed Phase 1.5 before the full paid benchmark: it added a free TF-IDF lexical arm, dense+lexical reciprocal-rank fusion, selectable k=25/k=50 pools, BGE-large model-keyed indexing, and a structured three-hypothesis GPT-5.6 arm. On the fixed n=75 Eedi slice, BGE-large hybrid plus three cached hypotheses produced the best recall@25 (64.0%) and the best measured diagnosis result (34.7% @1 / 52.0% @3). k=50 did not improve recall@25, so k=25 is retained. Local tracked runtime spend is $2.3625 at this checkpoint; the OpenAI dashboard remains authoritative.
- 2026-07-15 — Codex completed the budget-bounded Phase 3a/3b calibration: it removed the factory target-injection shortcut, made retrieval misses and invalid rule outputs visible rejection reasons, added multi-target factory logging, and ran five executable targets. The measured factory outcome is 3 accepted and 13 rejected attempts (18.8%). It also ran 100 real-Eedi extraction/validation attempts across all 13 executable rules, yielding a strict 6/100 reproduction rate with a documented per-rule table. Local tracked runtime spend is $2.5953 at this checkpoint; the OpenAI dashboard remains authoritative.

- 2026-07-16 — Codex completed the locked n=716 three-arm held-out Eedi benchmark. It added Wilson confidence intervals, partial-arm accounting so the supplementary rerank-only calibration remains visibly n=75, and cache-resumable progress output. The headline three-hypothesis + GPT-5.6 Luna arm reached 41.1% @1 / 55.4% @3, a +33.5-point lift over local retrieval with a conservative lift interval that excludes zero.
- 2026-07-16 — Codex rebuilt the static teacher report as a self-contained dashboard with real count bars, confidence intervals, per-question ranked alternatives, symbolic slip counts, a transparent local review fallback, and an offline sample-render mode. It then completed the bounded paid finish: 33 factory attempts across three targets and the full 258 eligible Eedi executable-rule validations, with all live calls cached.
- 2026-07-17 — Codex completed the final zero-cost polish: the report now pairs strict executable-rule reproduction (16/258, 6.2%) with the explicitly labeled grammar-conditional secondary rate (16/29, 55.2%); the illustrative class uses redistributed cached answer pairs plus one SymPy-detected equivalent-answer slip; and the five distinct factory rechecks each show their canonical expression. One cached GPT-5.6 Luna reteach-plan request for the report's actual top target added $0.0018 to the local upper-bound ledger; the subsequent offline rerun recorded no additional request.
- 2026-07-17 — Codex completed the clean-clone audit fix without an API call: it aligned the reteach test double with the current signature, made `use_rerank=False` disable the GPT hypothesis arm, added an offline guard test for that boundary, and skips the two explicitly live-GPT benchmark tests when no key is present. Setup, usage, zero-setup artifact, and pinned-dependency documentation were made explicit.
- 2026-07-17 — After the retrieval-only guard fix, Codex replayed the published seed-47 BGE-large hybrid embedding baseline on the same 716 held-out Eedi items with `CLASSLENS_OFFLINE=1` and no GPT client. It reproduced exactly 54/716 @1 (7.541899%) and 143/716 @3 (19.972067%), confirming the published 7.5% / 20.0% baseline and the reported +33.5-point lift were uncontaminated.
- 2026-07-17 — Codex used only the 258 already-cached Eedi extraction records to widen executable-rule grammar recognition for variables, decimal and mixed-number literals, bidirectional simple equations, Unicode/spacing variants, and unparenthesized negative factors; the buggy transforms themselves were unchanged. The offline validation funnel improved from 16/258 (6.2%) strict reproduction to 71/258 (27.5%), with 106/258 (41.1%) grammar coverage and 71/106 (67.0%) in-grammar fidelity. Per-rule failure buckets and three cached parse-miss examples are emitted to the local validation JSONL and the committed funnel artifact.
- 2026-07-17 — Codex performed a cache-only final-report audit with no API key. A required best-arm response was not present locally, so it deliberately retained the local-only sample rather than spend credits; all per-question values are now labeled retrieval match scores, while the separately measured GPT-5.6 benchmark remains visible. The report excludes teacher-review-flagged questions from reteach priority, keeps their evidence in the review section, wraps every prevalence label, and shows one canonical recheck per executable-rule target.
- 2026-07-17 — Codex repeated the GPT sample-cache audit with the full real wrong-answer option set. None of the sample questions had a cacheable wrong-answer rerank response, so the flagship report intentionally remains local-only rather than making an API call. The README now leads with the audited headline metrics and a no-clone live report link; the two-item recheck remains one canonical item per available executable-rule target.
- 2026-07-17 — Codex ported the reviewed dark, self-contained report design into the runtime renderer: every dashboard region is now bound to real pipeline data, offline rule-based math typesetting replaces external dependencies, and progressive motion remains optional. The illustrative report was regenerated using the already-cached GPT-5.6 reteach plan; no fresh API request was made.

## Setup

Python **3.10+** is required (`pyproject.toml` is tested with Python 3.11). On Windows, keep the
checkout path short or enable long-path support before installing the local `torch` dependency.

```
# Windows PowerShell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

# macOS/Linux equivalent: python3.11 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -e .
Copy-Item .env.example .env  # add OPENAI_API_KEY only for live GPT commands
```
ClassLens reads `OPENAI_API_KEY` from your environment (or a local `.env`, which is gitignored). No key is bundled with this repo — bring your own.

## Get the data
See `data/README.md` — download the Eedi misconception dataset from Kaggle (accept the competition rules first). Data is gitignored.

## Usage

Every CLI command below requires the Kaggle Eedi download described in `data/README.md` (at minimum,
the taxonomy; benchmark, validation, and factory commands also need their corresponding prepared splits).
For a zero-setup judge-facing artifact, open [`examples/sample_report.html`](examples/sample_report.html)
directly instead of rerunning the pipeline.

```
# Diagnose a class -> HTML report + Markdown reteach plan
python -m classlens diagnose --responses examples/sample_class.csv --questions examples/sample_questions.csv --out report.html

# Zero-cost visual refresh of the illustrative sample when its historical GPT cache is unavailable
python -m classlens diagnose --responses examples/sample_class.csv --questions examples/sample_questions.csv --out examples/sample_report.html --local-only

# Refresh with the one GPT-5.6 reteach plan; free only when that response is already cached
python -m classlens diagnose --responses examples/sample_class.csv --questions examples/sample_questions.csv --out examples/sample_report.html --local-only --gpt-reteach --seed 47

# Benchmark the diagnosis engine on held-out real Eedi data (accuracy@1/@3, GPT-5.6 lift)
python -m classlens bench

# Validate executable misconceptions against real Eedi distractors
python -m classlens validate-rules

# Generate + verify recheck items for a misconception
python -m classlens factory --misconception <id> --n 5
```
All commands that call the API support `--limit N` and `--dry-run`, and print a cost estimate first.

Suggested zero-cost planning checks:
```
python -m classlens validate-rules --dry-run --limit 12 --seed 47
python -m classlens factory --misconception 1507 --n 1 --limit 2 --dry-run --seed 47
```

After any fresh API run, inspect local token accounting with:
```
python -m classlens costs
```
The OpenAI billing dashboard remains the source of truth for charges; ClassLens records no prompt text in this ledger.

## Sample data (run it without the full dataset)
`examples/` contains a small illustrative class (30 anonymized learner IDs, 5 official Eedi questions, and 150 composed responses), a pre-rendered report (`sample_report.html` / `.md`), two canonical verified recheck items across two distinct executable-rule targets (duplicates are intentionally omitted), and the cached validation summary behind the report. The official competition release contains item/distractor labels, not row-level student histories; the composition is therefore clearly labeled as illustrative rather than claimed as raw individual-response data. The committed report is the zero-setup artifact; regenerating it requires the Eedi data and a local GPT cache. An uncached `--gpt-reteach` run can make an API call.

## Demo video
TO FILL — public YouTube link.

## Disclosures
- Uses the official Eedi "Mining Misconceptions in Mathematics" Kaggle competition release: 1,869 diagnostic questions, 4,370 labeled distractor pairs, and a 2,587-label misconception taxonomy. Dataset license and scope are recorded in `data/README.md`; used per its terms.

## License
MIT. See `LICENSE`.
