# examples/

Small, self-contained sample inputs for ClassLens.

- `sample_questions.csv` — 7 official Eedi Algebra-1 diagnostic questions plus one blind-verified
  ClassLens factory recheck item (`R1`).
- `sample_class.csv` — 240 deliberately composed responses from 30 anonymized learner IDs.
- `build_sample.py` — rebuilds both CSVs from `data/train.csv` after the official dataset is
  downloaded.

The official release contains item/distractor labels, not row-level student histories. These rows
are therefore an illustrative classroom composition, never raw student data. Every wrong answer is
a real human-authored Eedi distractor carrying an official gold misconception label; the fixed
learner assignment exercises cross-question aggregation, SymPy slip detection, teacher-review
flagging, and the verified recheck loop.

`sample_report.html` and `sample_report.md` are the committed static demo report, diagnosed with
the benchmark-selected GPT-5.6 best arm (three cached hypotheses + hybrid retrieval + rerank).
Open the HTML directly for the zero-setup artifact. Every GPT call behind the committed report is
cached in `.cache/llm`, so regenerating it is free; set `CLASSLENS_OFFLINE=1` to guarantee any
cache miss fails before a live API call. Do not fabricate headline metrics: they come from real
`bench`, `validate-rules`, and `factory` runs.
