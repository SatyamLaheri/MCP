"""Build and query a persistent local text and symbol index."""

import argparse
import hashlib
import json
import re
import sqlite3
import subprocess
import tomllib
from bisect import bisect_right
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .languages import Import, adapter, classify
from .scanner import repository_root, scan

CHUNK_LINES = 20
RESULT_LIMIT = 10


def get_index_path(config_path: Path) -> Path:
    with config_path.open("rb") as config_file:
        config = tomllib.load(config_file)
    return (config_path.parent / config["index"]["path"]).resolve()


# Bump this when extraction or chunking rules change.
INDEX_FORMAT = 5


def git_revision(root: Path) -> tuple[str | None, str | None]:
    if not (root / ".git").exists():
        return None, None

    def read_revision(*args: str, missing_status: int) -> str | None:
        try:
            result = subprocess.run(
                ["git", *args], cwd=root, capture_output=True, check=False,
                stdin=subprocess.DEVNULL, timeout=15,
            )
        except subprocess.TimeoutExpired as error:
            raise OSError(f"Cannot read Git revision for {root}: Git timed out.") from error
        if result.returncode == 0:
            return result.stdout.decode("utf-8", errors="replace").strip()
        if result.returncode == missing_status:
            return None
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise OSError(f"Cannot read Git revision for {root}: {detail or result.returncode}")

    branch = read_revision("symbolic-ref", "--quiet", "--short", "HEAD", missing_status=1)
    commit = read_revision("rev-parse", "--verify", "--quiet", "HEAD", missing_status=1)
    return branch, commit


def prepare_index(db: sqlite3.Connection) -> None:
    db.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS text_chunks USING fts5(
            path UNINDEXED, start_line UNINDEXED, end_line UNINDEXED, content
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS files (
            path TEXT PRIMARY KEY, category TEXT NOT NULL, language TEXT
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS symbols (
            path TEXT NOT NULL, name TEXT NOT NULL, qualified_name TEXT NOT NULL,
            kind TEXT NOT NULL, signature TEXT NOT NULL, start_line INTEGER NOT NULL,
            end_line INTEGER NOT NULL, documentation TEXT
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS symbols_name ON symbols(name)")
    db.execute("CREATE INDEX IF NOT EXISTS symbols_qualified_name ON symbols(qualified_name)")
    db.execute("""
        CREATE TABLE IF NOT EXISTS relationships (
            path TEXT NOT NULL, kind TEXT NOT NULL, source_symbol TEXT,
            target TEXT NOT NULL, start_line INTEGER NOT NULL, end_line INTEGER NOT NULL,
            evidence TEXT NOT NULL
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS relationships_path ON relationships(path)")
    db.execute("""
        CREATE TABLE IF NOT EXISTS impact_references (
            path TEXT NOT NULL, kind TEXT NOT NULL, target_name TEXT NOT NULL,
            module TEXT, start_line INTEGER NOT NULL, end_line INTEGER NOT NULL,
            evidence TEXT NOT NULL
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS impact_references_target ON impact_references(target_name)")
    db.execute("CREATE INDEX IF NOT EXISTS impact_references_path ON impact_references(path)")
    if "content_hash" not in {column[1] for column in db.execute("PRAGMA table_info(files)")}:
        db.execute("ALTER TABLE files ADD COLUMN content_hash TEXT")
    db.execute("CREATE INDEX IF NOT EXISTS symbols_path ON symbols(path)")
    db.execute("""
        CREATE TABLE IF NOT EXISTS chunk_details (
            rowid INTEGER PRIMARY KEY, path TEXT NOT NULL, chunk_id TEXT UNIQUE NOT NULL,
            symbol TEXT, kind TEXT NOT NULL
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS chunk_details_path ON chunk_details(path)")


def remove_file(db: sqlite3.Connection, path: str) -> None:
    for table in ("text_chunks", "chunk_details", "symbols", "relationships", "impact_references", "files"):
        db.execute(f"DELETE FROM {table} WHERE path = ?", (path,))


def code_chunks(text, symbols):
    source = text.encode("utf-8")
    line_starts = [0, *(match.end() for match in re.finditer(b"\n", source))]

    def chunk(start, end, symbol, kind):
        return (
            bisect_right(line_starts, start),
            bisect_right(line_starts, end - 1),
            source[start:end].decode("utf-8"), symbol, kind, start, end,
        )

    def fallback(start, end):
        while start < end:
            stop_line = bisect_right(line_starts, start) + CHUNK_LINES - 1
            stop = min(end, line_starts[stop_line]) if stop_line < len(line_starts) else end
            if source[start:stop].strip():
                yield chunk(start, stop, None, "text")
            start = stop

    covered = 0
    spans = sorted(symbols, key=lambda symbol: (symbol.start_byte, -symbol.end_byte))
    seen = set()
    for symbol in spans:
        start, end = symbol.start_byte, symbol.end_byte
        key = (start, end, symbol.qualified_name, symbol.kind)
        if end <= start or key in seen:
            continue
        seen.add(key)
        if start > covered:
            yield from fallback(covered, start)
        yield chunk(start, end, symbol.qualified_name, symbol.kind)
        covered = max(covered, end)
    yield from fallback(covered, len(source))


def index_file(db: sqlite3.Connection, path: Path, text: str, digest: str) -> None:
    name = path.as_posix()
    category, language = classify(path)
    db.execute(
        "INSERT INTO files (path, category, language, content_hash) VALUES (?, ?, ?, ?)",
        (name, category, language, digest),
    )
    symbols = []
    parser = adapter(language, path.suffix.lower())
    if parser is not None:
        for item in parser.extract_metadata(text):
            if isinstance(item, Import):
                db.execute("INSERT INTO relationships VALUES (?, ?, ?, ?, ?, ?, ?)", (
                    name, "imports", item.scope, item.module,
                    item.start_line, item.end_line, item.statement,
                ))
                continue
            symbols.append(item)
            db.execute("INSERT INTO symbols VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (
                name, item.name, item.qualified_name, item.kind, item.signature,
                item.start_line, item.end_line, item.documentation,
            ))
            if item.parent is not None:
                db.execute("INSERT INTO relationships VALUES (?, ?, ?, ?, ?, ?, ?)", (
                    name, "contains", item.parent, item.qualified_name,
                    item.start_line, item.end_line, item.signature,
                ))

    for first, last, content, symbol, kind, start, end in code_chunks(text, symbols):
        key = json.dumps([name, start, end, symbol, kind, content]).encode("utf-8")
        chunk_id = hashlib.sha256(key).hexdigest()
        rowid = db.execute("INSERT INTO text_chunks VALUES (?, ?, ?, ?)", (
            name, first, last, content,
        )).lastrowid
        db.execute("INSERT INTO chunk_details VALUES (?, ?, ?, ?, ?)", (
            rowid, name, chunk_id, symbol, kind,
        ))

    if language == "python":
        from .knowledge import python_references

        db.executemany("INSERT INTO impact_references VALUES (?, ?, ?, ?, ?, ?, ?)", (
            (name, *reference) for reference in python_references(text)
        ))


def refresh(db: sqlite3.Connection, config_path: Path, previous: dict) -> dict:
    with config_path.open("rb") as config_file:
        config = tomllib.load(config_file)
    root = repository_root(config_path.resolve(), config)
    prepare_index(db)

    if previous.get("repository_root") != str(root) or previous.get("index_format") != INDEX_FORMAT:
        for table in ("text_chunks", "chunk_details", "symbols", "relationships", "impact_references", "files"):
            db.execute(f"DELETE FROM {table}")

    remaining = dict(db.execute("SELECT path, content_hash FROM files"))
    branch, commit = git_revision(root)
    seen = set()
    updated = unchanged = 0
    for path, source in scan(config_path, config=config, strict=True):
        name = path.as_posix()
        if name in seen:
            continue
        seen.add(name)
        known = name in remaining
        old_digest = remaining.pop(name, None)
        digest = hashlib.sha256(source.encode("utf-8")).hexdigest()
        if digest == old_digest:
            unchanged += 1
            continue
        if known:
            remove_file(db, name)
        index_file(db, path, source, digest)
        updated += 1

    for name in remaining:
        remove_file(db, name)
    if git_revision(root) != (branch, commit):
        raise OSError(f"Git revision changed during refresh for {root}. Run build again.")

    return {
        "repository_root": str(root),
        "index_format": INDEX_FORMAT,
        "branch": branch,
        "commit": commit,
        "last_refresh": datetime.now(timezone.utc).isoformat(),
        "last_error": None,
        "updated": updated,
        "unchanged": unchanged,
        "removed": len(remaining),
        "files": len(seen),
        "chunks": db.execute("SELECT count(*) FROM text_chunks").fetchone()[0],
        "symbols": db.execute("SELECT count(*) FROM symbols").fetchone()[0],
        "relationships": db.execute("SELECT count(*) FROM relationships").fetchone()[0],
        "impact_references": db.execute("SELECT count(*) FROM impact_references").fetchone()[0],
    }


def read_status(db: sqlite3.Connection) -> dict:
    table = db.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'refresh_status'"
    ).fetchone()
    if table:
        row = db.execute("SELECT data FROM refresh_status WHERE id = 1").fetchone()
        if row:
            return json.loads(row[0])
    return {}


def build_index(config_path: Path, index_path: Path) -> tuple[int, int]:
    index_path.parent.mkdir(parents=True, exist_ok=True)
    failure = None
    with closing(sqlite3.connect(index_path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS refresh_status (id INTEGER PRIMARY KEY, data TEXT NOT NULL)")
        previous = read_status(db)
        db.execute("SAVEPOINT refresh")
        try:
            status = refresh(db, config_path, previous)
        except Exception as error:
            db.execute("ROLLBACK TO refresh")
            status = {**previous, "last_error": str(error)}
            failure = error
        db.execute("RELEASE refresh")
        db.execute("INSERT OR REPLACE INTO refresh_status VALUES (1, ?)", (json.dumps(status),))

    if failure is not None:
        raise failure
    return status["chunks"], status["symbols"]


def index_status(index_path: Path) -> dict:
    with read_index(index_path) as db:
        return read_status(db)


def read_index(index_path: Path):
    if not index_path.is_file():
        raise ValueError("Index missing. Run the build command first.")
    return closing(sqlite3.connect(f"{index_path.resolve().as_uri()}?mode=ro", uri=True))


def search(index_path: Path, query: str, path=None, language=None, category=None, *, metadata=False):
    words = re.findall(r"[^\W_]+", query)
    if not words:
        raise ValueError("Enter a query with at least one letter or number.")

    expression = " AND ".join(f'"{word}"' for word in words)
    with read_index(index_path) as db:
        rows = db.execute("""
            SELECT t.path, t.start_line, t.end_line,
                   snippet(text_chunks, 3, '[', ']', ' ... ', 24),
                   d.chunk_id, d.symbol, d.kind, f.language, f.category
            FROM text_chunks AS t JOIN files AS f ON f.path = t.path
            JOIN chunk_details AS d ON d.rowid = t.rowid
            WHERE text_chunks MATCH ?
              AND (? IS NULL OR instr(t.path, ?) > 0)
              AND (? IS NULL OR f.language = ?)
              AND (? IS NULL OR f.category = ?)
            ORDER BY bm25(text_chunks), t.path, t.start_line, d.chunk_id
            LIMIT ?
        """, (expression, path, path, language, language, category, category, RESULT_LIMIT)).fetchall()
    return rows if metadata else [row[:4] for row in rows]


def get_chunk(index_path: Path, chunk_id: str) -> dict:
    if not re.fullmatch(r"[0-9a-f]{64}", chunk_id):
        raise ValueError("Use the chunk_id returned by search_code.")
    with read_index(index_path) as db:
        db.execute("BEGIN")
        if read_status(db).get("index_format") != INDEX_FORMAT:
            raise ValueError("Refresh the index with reindex_repository before retrieving chunks.")
        db.row_factory = sqlite3.Row
        row = db.execute("""
            SELECT d.chunk_id, t.path, t.start_line, t.end_line, t.content AS code,
                   d.symbol, d.kind, f.language, f.category
            FROM chunk_details AS d
            JOIN text_chunks AS t ON t.rowid = d.rowid
            JOIN files AS f ON f.path = t.path
            WHERE d.chunk_id = ?
        """, (chunk_id,)).fetchone()
    if row is None:
        raise ValueError("Chunk is absent from the current index. Run search_code again for a current chunk_id.")
    return dict(row)


def lookup_symbol(index_path: Path, name: str, path=None, language=None):
    with read_index(index_path) as db:
        return db.execute("""
            SELECT s.path, s.start_line, s.end_line, f.language, s.kind,
                   s.qualified_name, s.signature, s.documentation
            FROM symbols AS s JOIN files AS f ON f.path = s.path
            WHERE (s.name = ? OR s.qualified_name = ?)
              AND (? IS NULL OR instr(s.path, ?) > 0)
              AND (? IS NULL OR f.language = ?)
            ORDER BY s.path, s.start_line, s.qualified_name
        """, (name, name, path, path, language, language)).fetchall()


def related_code(index_path: Path, *, path=None, symbol=None, kind=None, limit=20):
    if not path and not symbol:
        raise ValueError("Provide a repository-relative path fragment or a symbol name.")
    if not 1 <= limit <= 100:
        raise ValueError("The result limit must be between 1 and 100.")
    with read_index(index_path) as db:
        if read_status(db).get("index_format") != INDEX_FORMAT:
            raise ValueError("Refresh the index with reindex_repository to enable relationships.")
        return db.execute("""
            SELECT r.path, r.kind, r.source_symbol, r.target,
                   r.start_line, r.end_line, r.evidence
            FROM relationships AS r
            WHERE (:path IS NULL OR instr(r.path, :path) > 0)
              AND (:kind IS NULL OR r.kind = :kind)
              AND (:symbol IS NULL OR EXISTS (
                  SELECT 1 FROM symbols AS s
                  WHERE s.path = r.path
                    AND (s.name = :symbol OR s.qualified_name = :symbol)
                    AND (s.qualified_name = r.source_symbol
                         OR (r.kind = 'contains' AND s.qualified_name = r.target))
              ))
            ORDER BY r.path, r.start_line, r.end_line, r.kind, r.target, r.source_symbol
            LIMIT :limit
        """, {"path": path, "symbol": symbol, "kind": kind, "limit": limit}).fetchall()


def main() -> None:
    parser = argparse.ArgumentParser(description="Build or query the repository index")
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build")
    commands.add_parser("status")
    search_command = commands.add_parser("search")
    search_command.add_argument("query")
    search_command.add_argument("--category", choices=["source", "config", "docs", "other"])
    symbol_command = commands.add_parser("symbol")
    symbol_command.add_argument("name")
    for command in (search_command, symbol_command):
        command.add_argument("--path", help="Repository-relative path fragment using /")
        command.add_argument("--language", help="Language name, such as python or typescript")
    args = parser.parse_args()

    try:
        config_path = args.config.resolve()
        index_path = get_index_path(config_path)
        if args.command == "build":
            chunks, symbols = build_index(config_path, index_path)
            status = index_status(index_path)
            print(f"Indexed {chunks} text chunks and {symbols} symbols in {index_path}")
            print(f'{status["updated"]} updated, {status["unchanged"]} unchanged, {status["removed"]} removed')
            return

        if args.command == "status":
            print(json.dumps(index_status(index_path), indent=2))
            return

        if args.command == "search":
            results = search(index_path, args.query, args.path, args.language, args.category)
            for path, start, end, excerpt in results:
                print(f"{path}:{start}-{end}")
                print(f"  {excerpt}")
        else:
            results = lookup_symbol(index_path, args.name, args.path, args.language)
            for path, start, end, language, kind, name, signature, docs in results:
                print(f"{path}:{start}-{end}  {language} {kind} {name}")
                print(f"  {signature}")
                if docs:
                    print(f"  {docs}")
        if not results:
            print("No matches.")
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
