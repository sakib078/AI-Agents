import argparse
import json
from pathlib import Path

import requests

from Agent import answer_question
from task_file import API_URL, get_task_file


ANSWERS_FILE = Path(__file__).parent / "answers.json"


def load_answers() -> dict:
    """Load cached answers {task_id: answer} from answers.json (empty if it doesn't exist yet)."""

    if ANSWERS_FILE.exists():
        return json.loads(ANSWERS_FILE.read_text(encoding="utf-8"))
    return {}


def save_answers(answers: dict) -> None:
    """Write all answers to answers.json."""

    ANSWERS_FILE.write_text(json.dumps(answers, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    """Run the agent on every course question, skipping ones already answered unless --only is given."""

    parser = argparse.ArgumentParser(description="Run the GAIA agent on the course questions.")
    parser.add_argument("--only", nargs="+", help="run only these task_ids (re-runs them even if cached)")
    args = parser.parse_args()

    questions = requests.get(f"{API_URL}/questions", timeout=60).json()
    answers = load_answers()

    for q in questions:
        task_id = q["task_id"]
        if args.only and task_id not in args.only:
            continue
        if task_id in answers and not args.only:
            print(f"[cached] {task_id}: {answers[task_id]}")
            continue

        print(f"[running] {task_id}: {q['question'][:80]!r}")
        file_path = get_task_file(task_id, q["file_name"])
        try:
            answer = answer_question(q["question"], file_path)
        except Exception as e:
            print(f"[error] {task_id}: {e}")
            continue

        answers[task_id] = answer
        save_answers(answers)
        print(f"[done] {task_id}: {answer}")

    print(f"\n{len(answers)} of {len(questions)} questions answered -> {ANSWERS_FILE.name}")


if __name__ == "__main__":
    main()
