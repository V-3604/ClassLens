"""Create reproducible development and held-out Eedi pair splits.

Run ``python -m classlens.prepare_eedi --train data/train.csv`` after downloading the official
Kaggle competition files. The split is grouped by question ID so no distractor from a held-out
question can leak into prompt development.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class EediPair:
    """One labeled official Eedi question–wrong-answer pair."""

    question_id: str
    question_text: str
    correct_answer: str
    wrong_answer: str
    misconception_id: str
    construct_name: str
    subject_name: str


def _normalise_misconception_id(value: str) -> str:
    """Match Kaggle's float-like training IDs to the integer mapping-file IDs."""
    stripped = value.strip()
    return stripped[:-2] if stripped.endswith(".0") else stripped


def load_labeled_pairs(train_path: Path) -> list[EediPair]:
    """Flatten the wide official train CSV into one record per labeled distractor."""
    if not train_path.exists():
        raise FileNotFoundError(f"Official Eedi train file not found: {train_path}")
    with train_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    pairs: list[EediPair] = []
    for row in rows:
        for answer_letter in "ABCD":
            misconception_id = _normalise_misconception_id(
                row[f"Misconception{answer_letter}Id"]
            )
            if not misconception_id:
                continue
            question_context = (
                f"Subject: {row['SubjectName'].strip()}\n"
                f"Construct: {row['ConstructName'].strip()}\n"
                f"Question: {row['QuestionText'].strip()}\n"
                + "\n".join(
                    f"Option {letter}: {row[f'Answer{letter}Text'].strip()}"
                    for letter in "ABCD"
                )
            )
            pairs.append(
                EediPair(
                    question_id=row["QuestionId"],
                    question_text=question_context,
                    correct_answer=row["CorrectAnswer"].strip(),
                    wrong_answer=row[f"Answer{answer_letter}Text"].strip(),
                    misconception_id=misconception_id,
                    construct_name=row["ConstructName"].strip(),
                    subject_name=row["SubjectName"].strip(),
                )
            )
    if not pairs:
        raise ValueError(f"No labeled distractors found in {train_path}.")
    return pairs


def write_splits(
    pairs: list[EediPair],
    output_directory: Path,
    *,
    heldout_fraction: float,
    seed: int,
) -> tuple[int, int]:
    """Write question-grouped development and held-out JSONL files."""
    if not 0.05 <= heldout_fraction <= 0.4:
        raise ValueError("heldout_fraction must be between 0.05 and 0.4.")
    question_ids = sorted({pair.question_id for pair in pairs})
    random.Random(seed).shuffle(question_ids)
    heldout_count = max(1, round(len(question_ids) * heldout_fraction))
    heldout_question_ids = set(question_ids[:heldout_count])
    heldout_pairs = [pair for pair in pairs if pair.question_id in heldout_question_ids]
    development_pairs = [pair for pair in pairs if pair.question_id not in heldout_question_ids]
    output_directory.mkdir(parents=True, exist_ok=True)
    for filename, split_pairs in (("heldout.jsonl", heldout_pairs), ("development.jsonl", development_pairs)):
        path = output_directory / filename
        path.write_text(
            "".join(json.dumps(asdict(pair), ensure_ascii=False) + "\n" for pair in split_pairs),
            encoding="utf-8",
        )
    return len(development_pairs), len(heldout_pairs)


def build_parser() -> argparse.ArgumentParser:
    """Build the standalone Eedi preparation command parser."""
    parser = argparse.ArgumentParser(description="Prepare reproducible Eedi development and held-out splits.")
    parser.add_argument("--train", type=Path, default=Path("data/train.csv"))
    parser.add_argument("--out-dir", type=Path, default=Path("data"))
    parser.add_argument("--heldout-fraction", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=47)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Prepare the downloaded official data and print the fixed split sizes."""
    args = build_parser().parse_args(argv)
    development_count, heldout_count = write_splits(
        load_labeled_pairs(args.train),
        args.out_dir,
        heldout_fraction=args.heldout_fraction,
        seed=args.seed,
    )
    print(f"Wrote {development_count} development and {heldout_count} held-out Eedi pairs (seed={args.seed}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
