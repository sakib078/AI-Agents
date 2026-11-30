import json
from pathlib import Path

from datasets import load_dataset


ANSWERS_FILE = Path(__file__).parent / "answers.json"
COURSE_QUESTIONS = 20


def main() -> None:
    """Compare answers.json with the GAIA validation answers (exact match) and print the score."""

    answers = json.loads(ANSWERS_FILE.read_text(encoding="utf-8"))
    validation = load_dataset("gaia-benchmark/GAIA", "2023_level1", split="validation", streaming=True)  # not saved to disk
    truth = {row["task_id"]: row["Final answer"] for row in validation}

    correct = 0
    for task_id, answer in answers.items():
        expected = truth.get(task_id, "?")
        is_correct = answer.strip() == expected.strip()
        correct += is_correct
        print(f"{'OK  ' if is_correct else 'MISS'} {task_id}  got: {answer!r}  expected: {expected!r}")

    print(f"\nScore: {correct}/{len(answers)} answered  ->  {correct / COURSE_QUESTIONS:.0%} of the {COURSE_QUESTIONS} course questions")


if __name__ == "__main__":
    main()
