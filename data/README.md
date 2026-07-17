# data/

Holds the Eedi misconception dataset. Everything here except this README is gitignored — do not commit the data.

## Get it
1. Accept the competition rules on Kaggle: https://www.kaggle.com/competitions/eedi-mining-misconceptions-in-mathematics
2. Download with the Kaggle CLI (needs `~/.kaggle/kaggle.json` API token):
   ```
   pip install kaggle
   kaggle competitions download -c eedi-mining-misconceptions-in-mathematics -p data/
   # then unzip into data/
   ```

## Downloaded official files
- `misconception_mapping.csv` — 2,587 named misconception labels (`MisconceptionId`, `MisconceptionName`).
- `train.csv` — 1,869 diagnostic questions, four answer options, the correct option, and labels for 4,370 question–wrong-answer distractor pairs.
- `test.csv` — unlabeled competition questions. Do not use it for ClassLens accuracy claims.
- `sample_submission.csv` — Kaggle submission format; not used by ClassLens.

The release contains diagnostic items and labeled distractors, not row-level student histories or free-text explanations. ClassLens benchmarks its diagnosis engine on held-out labeled item/distractor pairs. The teacher-facing demo class is an explicitly illustrative composition of these pairs, not a claim about raw individual student records.

## Held-out benchmark split
Carve a fixed held-out slice of labeled (question, wrong-answer → misconception) pairs to `data/heldout.jsonl` (gitignored). It must be disjoint from anything used to tune prompts or to pick the ~15 executable-misconception rules. All reported accuracy numbers come from this slice only, so keep it stable and reproducible (seed the split).

## License / disclosure
The official Kaggle page lists **Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)**. This repository does not redistribute the files: `data/` is gitignored. Disclose the source and license in the Devpost submission, and use it only within those terms.

## Demo fixture
The committed judge fixture is built from a small, disclosed illustrative composition of official Eedi diagnostic item/distractor pairs. Open `examples/sample_report.html` as the zero-setup static artifact. A clean clone cannot run the CLI from this fixture alone: every pipeline command needs the Kaggle download above (at minimum `misconception_mapping.csv`, plus the appropriate prepared data for benchmark, factory, or validation). GPT-backed commands also need either a local cache or an API key.
