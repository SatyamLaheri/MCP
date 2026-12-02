import argparse
import subprocess
import tomllib
from collections.abc import Iterator
from pathlib import Path

MAX_FILE_BYTES = 1_000_000


def candidate_paths(root: Path) -> Iterator[Path]:
    if not (root / ".git").exists():
        yield from root.rglob("*")
        return

    try:
        result = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=root,
            check=True,
            capture_output=True,
            stdin=subprocess.DEVNULL,
            timeout=15,
        )
    except subprocess.TimeoutExpired as error:
        raise OSError(f"Cannot scan {root}: git ls-files timed out.") from error
    except FileNotFoundError as error:
        raise OSError(f"Cannot scan {root}: Git executable was not found.") from error
    except subprocess.CalledProcessError as error:
        detail = error.stderr.decode("utf-8", errors="replace").strip()
        reason = detail or f"exit status {error.returncode}"
        raise OSError(f"Cannot scan {root}: git ls-files failed ({reason}).") from error
    except OSError as error:
        raise OSError(f"Cannot scan {root}: could not run Git ({error}).") from error
    for name in result.stdout.split(b"\0"):
        if name:
            yield root / name.decode("utf-8", errors="surrogateescape")


def repository_root(config_path: Path, config: dict) -> Path:
    root = (config_path.parent / config["repository"]["root"]).resolve()
    if not root.is_dir():
        raise ValueError(f"Repository root is not a directory: {root}")
    return root


def scan(config_path: Path, *, config: dict | None = None, strict: bool = False) -> Iterator[tuple[Path, str]]:
    config_path = config_path.resolve()
    if config is None:
        with config_path.open("rb") as config_file:
            config = tomllib.load(config_file)
    root = repository_root(config_path, config)

    exclusions = {
        Path(entry) for entry in config["repository"].get("exclude", [])
    }
    exclusions.add(Path(".git"))
    index_path = (config_path.parent / config["index"]["path"]).resolve()

    for path in candidate_paths(root):
        relative_path = path.relative_to(root)
        if relative_path in exclusions or any(
            parent in exclusions for parent in relative_path.parents
        ):
            continue

        try:
            resolved = path.resolve()
            if (
                not resolved.is_relative_to(root)
                or resolved == index_path
                or path.is_symlink()
                or not resolved.is_file()
            ):
                continue

            with resolved.open("rb") as source_file:
                content = source_file.read(MAX_FILE_BYTES + 1)

            if len(content) <= MAX_FILE_BYTES and b"\0" not in content:
                yield relative_path, content.decode("utf-8-sig")
        except (FileNotFoundError, UnicodeDecodeError):
            continue
        except OSError as error:
            if strict:
                raise OSError(f"Cannot read {path}: {error}") from error


def main() -> None:
    parser = argparse.ArgumentParser(description="Preview indexable repository files")
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    args = parser.parse_args()

    count = 0
    try:
        for count, (path, _) in enumerate(scan(args.config), start=1):
            if count <= 15:
                print(path.as_posix())
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Eligible text files: {count}")


if __name__ == "__main__":
    main()