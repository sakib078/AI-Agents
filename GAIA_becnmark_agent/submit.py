import json
from pathlib import Path

import requests
from huggingface_hub import whoami

from task_file import API_URL


ANSWERS_FILE = Path(__file__).parent / "answers.json"
SPACE_NAME = "gaia-agent"


def main() -> None:
    """Submit answers.json to the course scoring API and print the score it returns."""

    username = whoami()["name"]
    agent_code = f"https://huggingface.co/spaces/{username}/{SPACE_NAME}/tree/main"
    answers = json.loads(ANSWERS_FILE.read_text(encoding="utf-8"))
    payload = {
        "username": username,
        "agent_code": agent_code,
        "answers": [{"task_id": task_id, "submitted_answer": answer} for task_id, answer in answers.items()],
    }

    print(f"Submitting {len(answers)} answers as {username} (code: {agent_code})")
    response = requests.post(f"{API_URL}/submit", json=payload, timeout=120)
    print(f"HTTP {response.status_code}")
    try:
        print(json.dumps(response.json(), indent=2))
    except ValueError:
        print(response.text)


if __name__ == "__main__":
    main()
