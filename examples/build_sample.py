"""Create the illustrative 30-student ClassLens sample from official Eedi items.

Run from the repository root after downloading ``data/train.csv``:
``python examples/build_sample.py``.

Seven questions are official Eedi diagnostic items copied verbatim from ``data/train.csv``;
the eighth (``R1``) is a blind-verified ClassLens factory recheck item. The response rows are
a deliberately composed classroom, never claimed as real student histories: each wrong answer
is a real human-authored Eedi distractor, assigned to fixed learner IDs so the class profile
exercises cross-question aggregation, SymPy slip detection, and the verified recheck loop.
"""

from __future__ import annotations

import csv
from pathlib import Path


EEDI_QUESTION_IDS = ("695", "960", "136", "328", "511", "1190", "351")

FACTORY_RECHECK_QUESTION = {
    "question_id": "R1",
    "text": "Evaluate (-6) * (-4).",
    "correct_answer": "A",
    "option_a": "24",
    "option_b": "-24",
    "option_c": "0",
    "option_d": "48",
    "standard": "Verified factory recheck: negative times negative",
}

# question_id -> {chosen_answer: learner indices}. Every real distractor below carries an
# official Eedi gold misconception label; overlaps across questions are intentional so
# prevalence counts distinct learners, not repeated responses.
WRONG_ASSIGNMENTS: dict[str, dict[str, list[int]]] = {
    "695": {"C": [1, 4, 7, 12, 19, 23], "A": [2, 9, 28]},
    "960": {"D": [3, 5, 11, 16, 22, 27], "C": [6, 13, 25]},
    "136": {"A": [1, 2, 3, 8, 14, 17, 21]},
    "328": {"B": [4, 7, 10, 15, 20, 26], "C": [5, 18, 29]},
    "511": {"B": [2, 6, 9, 24, 30]},
    "1190": {"A": [1, 3, 8, 13, 17, 22, 28, 30]},
    "351": {"B": [5, 10, 14, 18, 21, 25, 29]},
    "R1": {"B": [4, 11, 16, 19, 23, 27], "24.0": [15]},
}

N_LEARNERS = 30


def main() -> int:
    """Write the reproducible sample question and composed response CSVs."""
    root = Path(__file__).resolve().parents[1]
    train_path = root / "data" / "train.csv"
    if not train_path.exists():
        raise FileNotFoundError(
            "data/train.csv not found. Download the Eedi release as documented in data/README.md."
        )
    with train_path.open(encoding="utf-8-sig", newline="") as source:
        source_rows = {
            row["QuestionId"]: row
            for row in csv.DictReader(source)
            if row["QuestionId"] in EEDI_QUESTION_IDS
        }
    if set(source_rows) != set(EEDI_QUESTION_IDS):
        raise RuntimeError("Expected sample question IDs were not found in data/train.csv.")
    field_names = [
        "question_id", "text", "correct_answer", "option_a", "option_b", "option_c",
        "option_d", "standard",
    ]
    question_rows: list[dict[str, str]] = []
    for question_id in EEDI_QUESTION_IDS:
        row = source_rows[question_id]
        question_rows.append(
            {
                "question_id": question_id,
                "text": row["QuestionText"],
                "correct_answer": row["CorrectAnswer"],
                "option_a": row["AnswerAText"],
                "option_b": row["AnswerBText"],
                "option_c": row["AnswerCText"],
                "option_d": row["AnswerDText"],
                "standard": row["ConstructName"],
            }
        )
    question_rows.append(dict(FACTORY_RECHECK_QUESTION))

    question_path = root / "examples" / "sample_questions.csv"
    with question_path.open("w", encoding="utf-8", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=field_names)
        writer.writeheader()
        writer.writerows(question_rows)

    response_path = root / "examples" / "sample_class.csv"
    with response_path.open("w", encoding="utf-8", newline="") as destination:
        writer = csv.DictWriter(
            destination, fieldnames=["student_id", "question_id", "chosen_answer", "explanation"]
        )
        writer.writeheader()
        for question in question_rows:
            question_id = question["question_id"]
            assignment = WRONG_ASSIGNMENTS[question_id]
            chosen_by_learner = {
                learner: answer for answer, learners in assignment.items() for learner in learners
            }
            for learner in range(1, N_LEARNERS + 1):
                writer.writerow(
                    {
                        "student_id": f"learner-{learner:02d}",
                        "question_id": question_id,
                        "chosen_answer": chosen_by_learner.get(learner, question["correct_answer"]),
                        "explanation": "",
                    }
                )
    n_responses = len(question_rows) * N_LEARNERS
    print(f"Wrote {question_path} and {response_path}: {N_LEARNERS} learners, {n_responses} responses.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
