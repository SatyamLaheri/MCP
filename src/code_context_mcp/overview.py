"""Build a repository overview from the saved index."""

from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

from .text_index import read_index, read_status

MANIFESTS = {
    "pyproject.toml": "Python", "setup.py": "Python", "setup.cfg": "Python",
    "pipfile": "Python", "requirements.txt": "Python", "environment.yml": "Conda",
    "package.json": "JavaScript / TypeScript", "deno.json": "Deno", "deno.jsonc": "Deno",
    "cargo.toml": "Rust", "go.mod": "Go", "pom.xml": "Maven",
    "build.gradle": "Gradle", "build.gradle.kts": "Gradle",
    "gemfile": "Ruby", "composer.json": "PHP", "package.swift": "Swift",
    "cmakelists.txt": "CMake", "dockerfile": "Docker",
    "compose.yaml": "Docker Compose", "compose.yml": "Docker Compose",
    "docker-compose.yml": "Docker Compose", "docker-compose.yaml": "Docker Compose",
}


def repository_summary(index_path: Path) -> dict:
    """Summarize the files from the last successful refresh."""
    with read_index(index_path) as db:
        db.execute("BEGIN")
        status = read_status(db)
        if not status.get("last_refresh"):
            raise ValueError("Build the repository index before requesting a summary.")
        files = db.execute("SELECT path, category, language FROM files ORDER BY path").fetchall()

    languages = defaultdict(list)
    directories = defaultdict(list)
    categories = Counter()
    manifests = []
    root_files = 0

    for path, category, language in files:
        categories[category] += 1
        if language:
            languages[language].append(path)
        parts = PurePosixPath(path).parts
        if len(parts) > 1:
            directories[parts[0]].append(path)
        else:
            root_files += 1

        filename = parts[-1].lower()
        ecosystem = MANIFESTS.get(filename)
        if ecosystem is None and filename.startswith("requirements-") and filename.endswith(".txt"):
            ecosystem = "Python"
        if ecosystem is None and filename.endswith((".csproj", ".fsproj", ".vbproj", ".sln")):
            ecosystem = ".NET"
        if ecosystem:
            manifests.append({"path": path, "ecosystem": ecosystem})

    return {
        "name": Path(status["repository_root"]).name,
        "repository_root": status["repository_root"],
        "branch": status.get("branch"),
        "commit": status.get("commit"),
        "last_refresh": status["last_refresh"],
        "indexed_files": len(files),
        "categories": dict(sorted(categories.items())),
        "languages": [
            {"language": language, "indexed_files": len(paths), "example_paths": paths[:3]}
            for language, paths in sorted(languages.items(), key=lambda item: (-len(item[1]), item[0]))
        ],
        "top_level_directories": [
            {"path": directory, "indexed_files": len(paths), "example_paths": paths[:3]}
            for directory, paths in sorted(directories.items())
        ],
        "root_files": root_files,
        "manifests": manifests,
    }
