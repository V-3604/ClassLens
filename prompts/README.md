# prompts/

Versioned GPT-5.6 prompt templates, kept out of the Python so they are easy to iterate and review. One file per role:
- `rerank.md` — verify/rerank the retrieved misconception against a specific question + wrong answer (+ explanation). Used by the diagnosis engine and (blind) by the factory round-trip.
- `extraction.md` — parse a question stem into a SymPy-usable structured form (for executable misconceptions + the factory). Return machine-readable output; fail loudly if the stem is not parseable.
- `item_gen.md` — generate a new diagnostic item stem targeting a given misconception (the factory writes the stem; SymPy computes the answer; the buggy rule makes the distractor).
- `broken_question.md` — decide whether an item's wrong answers reflect a misconception or an ambiguous/defective question.
- `reteach.md` — generate the reteach plan (worked example, counterexample, practice, recheck) for a misconception.
- `class_summary.md` — plain-language class summary for the teacher.

Load these from `llm.py` / the relevant module. Version them (keep the prompt text stable within a benchmark run so cached results and reported numbers stay reproducible). Create them during the build.
