"""Create a local configuration for Code Context."""

import argparse
import json
from pathlib import Path

DEFAULT_EXCLUSIONS = [".git", ".venv", "node_modules", "build", "dist"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Choose a local repository to index")
    parser.add_argument("--config", type=Path, default=Path("config.toml"), help="New config file to create")
    parser.add_argument("--repo", help="Repository directory. If omitted, prompt for it.")
    args = parser.parse_args()
    config = args.config.expanduser().absolute()

    try:
        if config.exists():
            raise ValueError(f"{config} already exists. Edit it or choose another path with --config.")
        answer = args.repo if args.repo is not None else input("Paste the path to the repository you want to index: ")
        answer = answer.strip()
        if len(answer) >= 2 and answer[0] == answer[-1] and answer[0] in ("'", '"'):
            answer = answer[1:-1]
        if not answer:
            raise ValueError("Enter a repository path.")
        root = Path(answer).expanduser().resolve()
        if not root.is_dir():
            raise ValueError(f"Repository directory does not exist: {root}")

        index_name = "index" if config.name == "config.toml" else config.stem
        index = Path(".data") / f"{index_name}.sqlite3"
        contents = (
            "[repository]\n"
            f"root = {json.dumps(str(root), ensure_ascii=False)}\n"
            f"exclude = {json.dumps(DEFAULT_EXCLUSIONS)}\n\n"
            "[index]\n"
            f"path = {json.dumps(index.as_posix())}\n"
        )
        with config.open("x", encoding="utf-8") as output:
            output.write(contents)
    except (OSError, ValueError, EOFError) as error:
        parser.exit(1, f"Setup failed: {error}\n")

    print(f"Config: {config}")
    print(f"Repository: {root}")
    print(f"Index: {config.parent / index}")


if __name__ == "__main__":
    main()
