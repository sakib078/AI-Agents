from pathlib import Path

from huggingface_hub import HfApi

from submit import SPACE_NAME


CODE_FILES = [
    "Agent.py", "tools.py", "task_file.py", "run.py", "score.py", "submit.py", "publish_space.py",
    "plan.md", "README.md", "pyproject.toml", "uv.lock", ".gitignore",
]


def main() -> None:
    """Create the public HF Space (if needed) and upload only the agent code files."""

    api = HfApi()
    repo_id = f"{api.whoami()['name']}/{SPACE_NAME}"
    api.create_repo(repo_id, repo_type="space", space_sdk="static", private=False, exist_ok=True)
    api.upload_folder(
        folder_path=Path(__file__).parent,
        repo_id=repo_id,
        repo_type="space",
        allow_patterns=CODE_FILES,
        commit_message="Upload GAIA agent code",
    )
    print("Uploaded:", sorted(api.list_repo_files(repo_id, repo_type="space")))
    print("Code link:", f"https://huggingface.co/spaces/{repo_id}/tree/main")


if __name__ == "__main__":
    main()
