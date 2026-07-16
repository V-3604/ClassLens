# ClassLens — Codex build guide

You are Codex building **ClassLens** (this repo). Self-contained; do not depend on anything outside this folder.

## What you are building
A benchmarked, self-verifying Algebra-1 misconception engine. CLI in, class report out (static HTML + editable Markdown). Full spec + data flow: `ARCHITECTURE.md`. One-line + rationale: `README.md`. It has five parts (canonical names — do not rename):
1. **diagnosis engine** — local-embedding retrieval + GPT-5.6 rerank/verify -> named misconception per wrong answer (grounded in the Eedi taxonomy).
2. **benchmark** — held-out real Eedi ablation: embedding-only vs +GPT-5.6-rerank; report accuracy@1/@3. This measures that GPT-5.6 is doing real work.
3. **executable misconceptions** — the top ~15 computable Algebra-1 misconceptions as buggy SymPy transforms; validated by whether running the rule on real Eedi stems reproduces the real human-authored distractor.
4. **factory** — GPT-5.6 generates a new item stem for a misconception; SymPy computes the correct answer; the buggy rule generates the distractor; round-trip verification (blind re-diagnosis) accepts/rejects.
5. **recheck loop + report** — one real cycle (diagnose -> verified recheck quiz -> re-diagnose), rendered to an HTML report + Markdown reteach plan.

## Rules that matter most
- **This is the primary build thread.** Build the core here so the `/feedback` Session ID represents the real work. Run `/feedback` near submission and give the user the Session ID.
- **GPT-5.6 must be meaningful at runtime, and PROVEN so.** The benchmark ablation (embedding-only vs +GPT-5.6) is the proof — build it and report the lift. GPT-5.6 roles: rerank/verify, stem->SymPy extraction, factory item generation, reteach, class summary, broken-question detection. Confirm the exact model id at https://developers.openai.com/api/docs/guides/latest-model?model=gpt-5.6
- **Three measured numbers are the point** — surface them in the report and README: (1) diagnosis accuracy@1/@3 + GPT-5.6 lift; (2) executable-misconception distractor-reproduction rate; (3) factory round-trip acceptance rate. These are real numbers on real Eedi data, not estimates.
- **Never commit an API key.** Read `OPENAI_API_KEY` from env / gitignored `.env` (`python-dotenv`). `.env.example` holds a placeholder only. This repo is public.
- **Keep a running dev-log** in `README.md` -> "How Codex was used" and "How GPT-5.6 is used": where Codex accelerated the work, key decisions, how GPT-5.6 is integrated. Required by the hackathon; update as you build, not at the end.
- **Commits: never add `Co-Authored-By` or any AI-attribution trailer.** (Documenting Codex/GPT-5.6 usage in `README.md` is separate and required — keep it.)
- **Stay in scope.** Build only the pipeline in `ARCHITECTURE.md`. Out of scope: other subjects; any GUI/web/mobile app; LMS integrations; auth; hosting; OCR; storage/dashboards; simulated-semester / longitudinal mastery tracking / material-effectiveness attribution (a rejected direction).

## Code conventions (match these)
- Python, 4-space indent. **Type hints on every function signature.** Prefer `dataclasses` over dicts for structured data. `pathlib.Path`, not `os.path`. f-strings, not `.format()`.
- Descriptive names (`question_id`, not `qid`); short names OK only for math (`X`, `y`, `lr`).
- Every script has a `main()` and `if __name__ == "__main__": raise SystemExit(main())`. CLI via `argparse`. Module docstring explains purpose + run command.
- Separate concerns into functions: data loading, retrieval, model calls, aggregation, generation, reporting. Keep the diagnosis engine reusable — the benchmark, factory round-trip, and recheck all call it.
- Reproducibility: seed everything (`random`, `numpy`, any model seed); log the seed. GPT-5.6 calls at `temperature=0` where determinism matters.
- File formats: `.npy` for embedding arrays, `.jsonl` for record-per-line outputs (matches, benchmark rows, factory log), `.csv` for tabular, `.md` for the reteach plan, `.html` for the report.
- Comment only non-obvious intent/trade-offs, not line-by-line narration. No emojis anywhere (code, comments, output, docs).
- Error messages specific and actionable (e.g. `"eedi_misconceptions.csv not found in data/. See data/README.md."`).
- Do not silently catch-and-continue; let failures surface.
- Any command that hits the API or iterates a dataset must support `--limit N` and, where sensible, `--dry-run`, and print a cost estimate before a batch of API calls.

## Cost discipline (credits are limited; runtime API bills the account SEPARATELY from the $100 Codex credits)
- Retrieval uses **local embeddings** (sentence-transformers) — no API cost. GPT-5.6 only for rerank/verify + extraction + generation.
- **Cache every GPT-5.6 call to disk keyed by a hash of (model, prompt, system, temperature)** so re-runs are free. Write the cache on the first pass.
- Dedupe identical (question, wrong-answer) pairs across students before calling.
- Develop/tune prompts on a small fixed slice (15-30 items); run the full held-out benchmark only 2-3 times total.
- Keep the demo dataset small (one class, ~30 students, ~5 questions).
- Commit **pre-generated cached outputs** so judges run with zero API calls (see `examples/`).

## CLI subcommands (argparse; `python -m classlens <cmd>`)
- `diagnose --responses ... --questions ... --out report.html` — full pipeline -> HTML report + Markdown reteach. The MVP command.
- `bench --split data/heldout.jsonl [--ablation]` — report accuracy@1/@3 for embedding-only vs +GPT-5.6-rerank.
- `factory --misconception <id> --n K` — generate + verify recheck items; print acceptance rate; write accepted items.
- `validate-rules` — run executable misconceptions against labeled Eedi stems; print distractor-reproduction rate.
All API-touching commands: `--limit N`, `--dry-run`, `--seed`.

## Definition of done (MVP — all real, no simulation)
1. `python -m classlens diagnose --responses examples/sample_class.csv --questions examples/sample_questions.csv --out report.html` produces an HTML report with: ranked class misconceptions (named, grounded), affected-student lists, at least one flagged broken question, a reteach plan for the top misconception, and a **verified recheck quiz**.
2. `python -m classlens bench` prints diagnosis accuracy@1/@3 and the GPT-5.6 lift on held-out real Eedi.
3. `python -m classlens validate-rules` prints the executable-misconception distractor-reproduction rate.
4. `python -m classlens factory` produces verified items and prints the round-trip acceptance rate (including at least one rejection).
Then layer stretch features from `DECISIONS.md` if time remains. If behind, follow the cut list in `DECISIONS.md` — never cut the vertical slice.
