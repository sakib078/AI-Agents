import argparse
import json
import time
from pathlib import Path

import requests

from Agent import run_agent
from task_file import API_URL, get_task_file


ANSWERS_FILE = Path(__file__).parent / "answers.json"
TRACE_FILE = Path(__file__).parent / "trace.json"


def load_json(path: Path) -> dict:
    """Load a JSON file as a dict (empty if it doesn't exist yet)."""

    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def save_json(path: Path, data: dict) -> None:
    """Write a dict to a JSON file."""

    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    """Run the agent on every course question, skipping ones already answered unless --only is given."""

    parser = argparse.ArgumentParser(description="Run the GAIA agent on the course questions.")
    parser.add_argument("--only", nargs="+", help="run only these task_ids (re-runs them even if cached)")
    args = parser.parse_args()

    questions = requests.get(f"{API_URL}/questions", timeout=60).json()
    answers = load_json(ANSWERS_FILE)
    traces = load_json(TRACE_FILE)

    for q in questions:
        task_id = q["task_id"]
        if args.only and task_id not in args.only:
            continue
        if task_id in answers and not args.only:
            print(f"[cached] {task_id}: {answers[task_id]}")
            continue

        print(f"[running] {task_id}: {q['question'][:80]!r}")
        file_path = get_task_file(task_id, q["file_name"])
        start = time.time()
        answer, steps = run_agent(q["question"], file_path)

        traces[task_id] = {
            "question": q["question"],
            "file": file_path,
            "answer": answer,
            "seconds": round(time.time() - start, 1),
            "tools_used": [call["name"] for step in steps for call in step.get("tool_calls", [])],
            "steps": steps,
        }
        save_json(TRACE_FILE, traces)

        if not answer:
            print(f"[error] {task_id}: {steps[-1].get('text', '')[:150] if steps else 'no steps'}")
            continue

        answers[task_id] = answer
        save_json(ANSWERS_FILE, answers)
        print(f"[done] {task_id}: {answer}  ({len(steps)} steps)")

    print(f"\n{len(answers)} of {len(questions)} questions answered -> {ANSWERS_FILE.name}, trace -> {TRACE_FILE.name}")


if __name__ == "__main__":
    main()
