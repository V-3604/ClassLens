# ClassLens

Turn a class's wrong answers into tomorrow's lesson — and verify the fix before a student sees it.

ClassLens takes a class's responses to an Algebra-1 diagnostic quiz and maps each wrong answer to a **named misconception** (grounded in the Eedi misconception taxonomy), with **measured accuracy on held-out official Eedi diagnostic item–distractor mappings**. It then encodes the class's top misconceptions as **executable buggy-math rules**, and runs a **factory** that manufactures a **verified recheck quiz** provably targeting them. Output: a class report (static HTML), an editable reteach plan (Markdown), and the recheck quiz.

Built with **Codex** and **GPT-5.6** for OpenAI Build Week. Track: **Education**.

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
- Retrieval calibration, fixed 75-item held-out Eedi slice, seed 47, measured 2026-07-15: the selected BAAI BGE-large hybrid local pool reaches **53.3% recall@25**; its GPT-5.6 Luna rerank reaches **30.7% / 41.3%** accuracy@1/@3 (**+24.0 points @1** over its 6.7% / 24.0% retrieval baseline). The final cached three-hypothesis arm reaches **64.0% recall@25** and **34.7% / 52.0%** accuracy@1/@3 (**+28.0 points @1** over retrieval). The 75-item retrieval ablation is: dense BGE-base 50.7%, lexical TF-IDF 46.7%, BGE-base hybrid 53.3%, BGE-large hybrid 53.3%, BGE-large hybrid plus one hypothesis 61.3%, and BGE-large hybrid plus three hypotheses 64.0%. Increasing the candidate pool to 50 left recall@25 at 64.0%, so the selected pool remains 25 to avoid rerank dilution. This is a calibration, not the final full-set result; Phase 2 will report confidence intervals.
- Executable-misconception distractor reproduction: **6.0% (6/100)** on a seeded, 100-item official-Eedi development calibration (not a full eligible-set estimate). This is a strict narrow-grammar reproduction measure, not a claim of broad curriculum coverage.
- Factory round-trip acceptance: **18.8% (3/16)** over five executable misconception targets; 13 attempts were visibly rejected. Blind local retrieval hit the intended target on 3 of 9 viable attempts and missed it on 6, which is now surfaced rather than hidden by target injection.

### Executable-rule calibration (n=100, seed 47)

| Rule | Reproduced / eligible | Rate |
| --- | ---: | ---: |
| same-operation-not-inverse | 0 / 11 | 0.0% |
| left-to-right priority | 1 / 11 | 9.1% |
| negative-times-negative | 2 / 10 | 20.0% |
| first-term-only expansion | 0 / 7 | 0.0% |
| multiply-by-index | 0 / 5 | 0.0% |
| add-fraction-denominators | 3 / 5 | 60.0% |
| positive-negative-is-positive | 0 / 8 | 0.0% |
| add-instead-of-expand | 0 / 5 | 0.0% |
| subtraction-is-commutative | 0 / 8 | 0.0% |
| double-instead-of-square | 0 / 13 | 0.0% |
| division-is-commutative | 0 / 7 | 0.0% |
| add-instead-of-multiply | 0 / 3 | 0.0% |
| reverse-inequality | 0 / 7 | 0.0% |

## How GPT-5.6 is used
The retrieval-only baseline is local and never calls an API. GPT-5.6 writes three cached misconception hypotheses for the strongest retrieval arm, then reranks and verifies the fixed local candidate pool against each specific question and wrong answer; the held-out benchmark measures all three arms. Later runtime roles are structured stem extraction, factory-item generation, reteach generation, class summaries, and broken-question detection. Calls are cached by model, prompt, and reasoning effort; GPT-5.6 reasoning models do not accept a temperature parameter, so deterministic roles use its fixed default behavior. The default runtime model is `gpt-5.6-luna` for cost-disciplined batch diagnosis; `gpt-5.6-terra` is reserved for a small final comparison or difficult verification cases.

## How Codex was used
Running dev-log (required by the hackathon):

- 2026-07-14 — Codex implemented the first end-to-end vertical slice: forgiving teacher-CSV ingest, offline local taxonomy retrieval, a deterministic retrieval-only diagnosis baseline, class-level aggregation, and self-contained HTML/Markdown report generation. It chose a local lexical fallback when the embedding model is unavailable so the committed judge demo can run with no network or API key; sentence-transformer embeddings remain the preferred path when installed.
- 2026-07-14 — Codex added the central GPT-5.6 layer: a disk-cached Responses API wrapper, structured candidate reranking that cannot select an unretrieved taxonomy label, deduplication of repeated class answers, and a held-out benchmark harness that writes inspectable per-item outcomes for the embedding-only versus GPT-5.6 ablation.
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

## Setup
```
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install -e .        # makes `python -m classlens` runnable
cp .env.example .env    # then add your own OPENAI_API_KEY
```
ClassLens reads `OPENAI_API_KEY` from your environment (or a local `.env`, which is gitignored). No key is bundled with this repo — bring your own.

## Get the data
See `data/README.md` — download the Eedi misconception dataset from Kaggle (accept the competition rules first). Data is gitignored.

## Usage
```
# Diagnose a class -> HTML report + Markdown reteach plan
python -m classlens diagnose --responses examples/sample_class.csv --questions examples/sample_questions.csv --out report.html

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
`examples/` contains a small illustrative class (30 anonymized learner IDs, 5 official Eedi questions, and 150 composed responses), a cached report (`sample_report.html` / `.md`), and a verified recheck item. The official competition release contains item/distractor labels, not row-level student histories; the composition is therefore clearly labeled as illustrative rather than claimed as raw individual-response data. Re-running the sample now uses cached GPT-5.6 responses and costs **zero API calls**.

## Demo video
TO FILL — public YouTube link.

## Disclosures
- Uses the official Eedi "Mining Misconceptions in Mathematics" Kaggle competition release: 1,869 diagnostic questions, 4,370 labeled distractor pairs, and a 2,587-label misconception taxonomy. Dataset license and scope are recorded in `data/README.md`; used per its terms.

## License
MIT. See `LICENSE`.
