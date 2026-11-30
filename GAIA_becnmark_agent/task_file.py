from pathlib import Path

import requests
from huggingface_hub import hf_hub_download


API_URL = "https://agents-course-unit4-scoring.hf.space"
FILES_DIR = Path(__file__).parent / "task_files"


def get_task_file(task_id: str, file_name: str) -> str | None:
    """Download a question's attachment (scoring API first, GAIA dataset as fallback) and return its local path."""
    if not file_name:
        return None

    FILES_DIR.mkdir(exist_ok=True)
    local_path = FILES_DIR / file_name
    if local_path.exists():
        return str(local_path)

    response = requests.get(f"{API_URL}/files/{task_id}", timeout=60)
    if response.ok:
        local_path.write_bytes(response.content)
        return str(local_path)

    try:
        return hf_hub_download(
            repo_id="gaia-benchmark/GAIA",
            repo_type="dataset",
            filename=f"2023/validation/{file_name}",
            local_dir=FILES_DIR,
        )
    except Exception as e:
        print(f"Could not download {file_name}: {e}")
        return None
