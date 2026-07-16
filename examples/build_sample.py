"""Create the illustrative 30-student ClassLens sample from official Eedi items.

Run from the repository root after downloading ``data/train.csv``:
``python examples/build_sample.py``.
The resulting rows are deliberately composed demonstration data, never claimed as student
histories. They are static sample inputs so the API-backed report can later be regenerated from
the local cache.
"""

from __future__ import annotations

import csv
from pathlib import Path


SOURCE_IDS = ("27", "29", "38", "86", "189")
WRONG_COUNTS = {"27": {"B": 14}, "29": {"A": 6, "D": 4}, "38": {"B": 10}, "86": {"A": 4, "B": 4}, "189": {"D": 10}}


def main() -> int:
    """Write the reproducible sample question and composed response CSVs."""
    root = Path(__file__).resolve().parents[1]
    train_path = root / "data" / "train.csv"
    with train_path.open(encoding="utf-8-sig", newline="") as source:
        source_rows = {row["QuestionId"]: row for row in csv.DictReader(source) if row["QuestionId"] in SOURCE_IDS}
    if set(source_rows) != set(SOURCE_IDS):
        raise RuntimeError("Expected sample question IDs were not found in data/train.csv.")
    question_path = root / "examples" / "sample_questions.csv"
    response_path = root / "examples" / "sample_class.csv"
    with question_path.open("w", encoding="utf-8", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=["question_id", "text", "correct_answer", "option_a", "option_b", "option_c", "option_d", "standard"])
        writer.writeheader()
        for question_id in SOURCE_IDS:
            row = source_rows[question_id]
            writer.writerow({
                "question_id": question_id,
                "text": row["QuestionText"],
                "correct_answer": row["CorrectAnswer"],
                "option_a": row["AnswerAText"],
                "option_b": row["AnswerBText"],
                "option_c": row["AnswerCText"],
                "option_d": row["AnswerDText"],
                "standard": row["ConstructName"],
            })
    with response_path.open("w", encoding="utf-8", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=["student_id", "question_id", "chosen_answer", "explanation"])
        writer.writeheader()
        for question_id in SOURCE_IDS:
            row = source_rows[question_id]
            answers: list[str] = []
            for answer, count in WRONG_COUNTS[question_id].items():
                answers.extend([answer] * count)
            answers.extend([row["CorrectAnswer"]] * (30 - len(answers)))
            for index, answer in enumerate(answers, start=1):
                writer.writerow({"student_id": f"learner-{index:02d}", "question_id": question_id, "chosen_answer": answer, "explanation": ""})
    print(f"Wrote {question_path} and {response_path} for 30 illustrative learners.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
