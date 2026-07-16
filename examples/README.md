# examples/

Small, self-contained sample inputs for ClassLens.

- `sample_questions.csv` — 5 Algebra-1 diagnostic questions from the official Eedi release.
- `sample_class.csv` — 150 deliberately composed responses from 30 anonymized learner IDs.
- `build_sample.py` — rebuilds those two CSVs from `data/train.csv` after the official dataset is downloaded.

The official release contains item/distractor labels, not row-level student histories. These rows
are therefore an illustrative classroom composition, never raw student data.

`sample_report.html` and `sample_report.md` are the cached demo report. The verified recheck
item is included in those files. Repeat demo runs use the local cache and make no API calls. Do
not fabricate headline metrics: they come from real `bench`, `validate-rules`, and `factory` runs.
