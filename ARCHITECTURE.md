# ClassLens — architecture

CLI in, class report out (HTML + Markdown). All modules live in `src/classlens/`. Module boundaries below are a suggestion; restructure if a cleaner design emerges, but keep concerns separated and keep the **diagnosis engine reusable** — the benchmark, the factory round-trip, and the recheck cycle all call it.

## Data flow
```
                 questions.csv + responses.csv
                          │  ingest.py
                          ▼
                 [Question], [StudentResponse]
                          │  taxonomy.py  (load Eedi; build + cache local embedding index)
                          ▼
   ┌── diagnosis engine (reused everywhere) ─────────────────────────┐
   │  for each distinct (question, wrong-answer):                     │
   │    mapper.py: hybrid local top-25 candidates → GPT-5.6 rerank   │
   │    verify.py: SymPy correctness (slip vs misconception)          │
   │  → MisconceptionMatch                                            │
   └─────────────────────────────────────────────────────────────────┘
        │                         │                         │
        ▼                         ▼                         ▼
 profile.py               benchmark.py               factory.py
 (aggregate → ClassProfile) (held-out Eedi:           (GPT-5.6 stem → SymPy answer →
        │                    acc@1/@3, embed vs        buggy_rules distractor →
        ▼                    +GPT-5.6 lift)            round-trip re-diagnose → accept/reject)
 broken_questions.py                                          │
        │                                              buggy_rules.py
        ▼                                              (executable misconceptions;
 reteach.py (GPT-5.6: worked example +                  validate: reproduce real
 counterexample + practice + recheck item               Eedi distractor)
 drawn from the verified factory)                             │
        │                                                     │
        └──────────────► recheck loop (diagnose → verified recheck quiz → re-diagnose)
                          │  report.py
                          ▼
                 report.html  +  reteach.md
```

## Modules
- `models.py` — dataclasses: `Question`, `StudentResponse`, `Misconception`, `MisconceptionMatch`, `ClassProfile`, `BrokenQuestionFlag`, `ReteachPlan`, plus new: `BuggyRule`, `RuleValidationResult`, `GeneratedItem`, `FactoryResult`, `BenchmarkResult`. Extend as needed.
- `llm.py` — thin GPT-5.6 client wrapper: `complete()` for reasoning/generation. Reads `OPENAI_API_KEY`. Disk cache keyed by input hash. `temperature=0` where determinism matters. Confirm model id from the GPT-5.6 docs.
- `ingest.py` — parse questions + responses CSV into dataclasses. MC (chosen option) is the reliable core; accept an optional free-response/explanation column.
- `taxonomy.py` — load the Eedi misconception list; compute + cache **local** embeddings (`.npy`); `retrieve(query, k)` returns top-k candidate misconceptions by cosine. No API cost.
- `mapper.py` — the diagnosis engine. For a wrong answer: build a query from question + chosen answer (+ explanation), retrieve candidates, then GPT-5.6 reranks/verifies -> `MisconceptionMatch` with confidence. Dedupe identical (question, wrong-answer) pairs before calling. Prompt: `prompts/rerank.md`. Keep this a clean reusable function; everything else calls it. The runtime GPT path of `diagnose` (`map_response_best_arm`) runs the benchmark-selected best arm: three cached hypotheses + hybrid retrieval fusion + rerank; correct answers and SymPy-equivalent slips short-circuit locally.
- `verify.py` — SymPy grounding: for computable items, is the chosen answer actually wrong, and does the error match the candidate misconception? Distinguish careless slip from genuine misconception. Returns `None` when not symbolically checkable.
- `buggy_rules.py` — **executable misconceptions.** A registry of ~15 buggy Algebra-1 rules, each `apply(expr) -> wrong_result` (SymPy). Examples: negative-not-distributed `-(a+b) -> -a+b`; exponent-over-sum `(a+b)**2 -> a**2+b**2`; add-num-and-denom `a/b + c/d -> (a+c)/(b+d)`; left-to-right `2+3*4 -> 20`. `validate(rule, eedi_items)` -> `RuleValidationResult` with the distractor-reproduction rate (does running the rule on a real Eedi stem labeled with that misconception reproduce the real distractor). Needs GPT-5.6 stem->SymPy extraction (prompt: `prompts/extraction.md`) for items not already machine-readable.
- `factory.py` — GPT-5.6 generates a stem targeting a misconception (prompt: `prompts/item_gen.md`); SymPy computes the correct answer; `buggy_rules` generates the distractor; then **round-trip verification** calls the diagnosis engine blind on (stem, distractor) — accept iff it maps back to the intended misconception, else reject and regenerate (bounded retries). A target absent from local retrieval is an explicit `retrieval_miss` rejection; it is never injected into the candidate pool. `FactoryResult` logs accepted/rejected, rejection reasons, and retrieval recall.
- `benchmark.py` — evaluate the diagnosis engine on a **held-out** Eedi split: accuracy@1/@3 and recall@25 for three arms—embedding-only retrieval, GPT-5.6 rerank, and cached GPT-5.6 hypothesis plus rerank. Emits `BenchmarkResult` + a `.jsonl` of per-item outcomes. This is the "GPT-5.6 is non-decorative" proof.
- `profile.py` — aggregate matches into a `ClassProfile`: misconceptions ranked by prevalence, affected-student lists, per-question breakdown.
- `broken_questions.py` — flag items whose wrong answers cluster on valid/ambiguous reasoning rather than a misconception. GPT-5.6 + the match distribution. Cut-first target: degrade to a heuristic if behind.
- `reteach.py` — GPT-5.6 generates the `ReteachPlan` for the top misconception(s): worked example, the counterexample that breaks it, 3 targeted practice problems, and a recheck item **drawn from the verified factory** (pre-verified). Editable Markdown.
- `report.py` — render the `ClassProfile` + `ReteachPlan` + verified recheck quiz + the headline numbers into a self-contained static **HTML** report (inline CSS; small PNG/inline-SVG charts, e.g. via matplotlib) and write the Markdown reteach plan. The report is the product face — invest in it.
- `cli.py` — argparse entry (`python -m classlens ...`): `diagnose`, `bench`, `factory`, `validate-rules`. `--limit N`, `--dry-run`, `--seed`, `--out`.

## Retrieval design
BAAI `bge-large-en-v1.5` local embeddings over the ~2,500 Eedi misconception strings -> a model-keyed cached `.npy`. Its required query instruction is applied to searches, not the taxonomy corpus. A free TF-IDF lexical index retrieves exact misconception terminology; dense and lexical rank lists are fused with reciprocal-rank fusion into a 25-label pool. The selected hypothesis arm has GPT-5.6 write three distinct taxonomy-style misconception sentences, embeds each locally, and fuses their rank lists with the raw-query hybrid pool. No API cost is spent on embeddings; GPT-5.6 only hypothesizes and reranks the small candidate pool.

## Where GPT-5.6 is called (keep minimal + cached)
1. `mapper` rerank/verify — per distinct (question, wrong-answer) pair.
2. `buggy_rules` / `factory` — stem->SymPy extraction; factory stem generation.
3. `broken_questions` — one call per suspicious item.
4. `reteach` — one call per top misconception; one class-summary call.
Cache all by input hash so re-runs cost nothing.

## Benchmark split discipline
Hold out a fixed slice of labeled Eedi (question, wrong-answer -> misconception) pairs, disjoint from anything used to tune prompts or pick the executable-misconception set. Report accuracy on the held-out slice only. Save the split (`data/heldout.jsonl`, gitignored) so numbers are reproducible.

## Inputs (CSV shapes, finalize in ingest.py)
- `questions.csv`: `question_id, text, correct_answer, [options...], [standard]`
- `responses.csv`: `student_id, question_id, chosen_answer, [explanation]`
Keep it forgiving: a teacher's export is the source of truth for question wording.
