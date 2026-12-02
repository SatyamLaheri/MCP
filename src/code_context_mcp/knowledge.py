"""Repository-scoped notes and evidence for potential Python change impact."""

import ast
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import PurePosixPath

from . import text_index


def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = dotted(node.value)
        if parent:
            return f"{parent}.{node.attr}"
    return None


def python_references(source):
    try:
        tree = ast.parse(source)
    except (SyntaxError, RecursionError, ValueError):
        return
    bindings = {}
    for node in tree.body:
        if isinstance(node, ast.Import) or isinstance(node, ast.ImportFrom) and node.level == 0:
            for alias in node.names:
                if alias.name != "*":
                    if isinstance(node, ast.ImportFrom):
                        bindings[alias.asname or alias.name] = f"{node.module}.{alias.name}"
                    else:
                        head = alias.name.split(".")[0]
                        bindings[alias.asname or head] = alias.name if alias.asname else head

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name != "*":
                    module = node.module if not node.level else None
                    yield ("reference", alias.name, module, node.lineno, node.end_lineno,
                           ast.get_source_segment(source, node))
            continue
        if isinstance(node, ast.Call):
            targets = [("call", node.func)]
        elif isinstance(node, ast.ClassDef):
            targets = [("inherits", base.value if isinstance(base, ast.Subscript) else base)
                       for base in node.bases]
        else:
            continue
        for kind, target in targets:
            name = dotted(target)
            if name:
                head, separator, tail = name.partition(".")
                expanded = bindings.get(head, head) + separator + tail
                module, _, symbol = expanded.rpartition(".")
                if not module and not isinstance(target, ast.Name):
                    continue
                yield (kind, symbol, module if head in bindings else None,
                       target.lineno, target.end_lineno, ast.get_source_segment(source, target))


def module_matches(path, module):
    parts = list(PurePosixPath(path).with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    module_parts = module.split(".")
    return len(parts) >= len(module_parts) and parts[-len(module_parts):] == module_parts


def change_impact(index_path, symbol, path=None, limit=20):
    if not symbol.strip() or not 1 <= limit <= 100:
        raise ValueError("Provide a symbol and a limit from 1 to 100.")
    targets = text_index.lookup_symbol(index_path, symbol, path, "python")
    with text_index.read_index(index_path) as db:
        if text_index.read_status(db).get("index_format") != text_index.INDEX_FORMAT:
            raise ValueError("Refresh the index to enable change-impact lookup.")
        db.row_factory = sqlite3.Row
        name = symbol.rsplit(".", 1)[-1]
        rows = db.execute("""
            SELECT r.path, r.kind, r.module, r.start_line, r.end_line, r.evidence,
                   (SELECT s.qualified_name FROM symbols AS s
                    WHERE s.path = r.path AND s.start_line <= r.start_line
                      AND s.end_line >= r.end_line
                    ORDER BY s.end_line - s.start_line, length(s.qualified_name) DESC
                    LIMIT 1) AS affected_symbol
            FROM impact_references AS r WHERE r.target_name = ?
            ORDER BY path, start_line, end_line, kind, evidence
        """, (name,)).fetchall()

    definitions = [{"path": row[0], "start_line": row[1], "qualified_name": row[5]} for row in targets]
    matches = []
    if targets:
        for row in rows:
            matched = [target for target in definitions if row["module"] and
                       module_matches(target["path"], row["module"])]
            if row["module"] and not matched:
                continue
            matches.append({
                **dict(row),
                "confidence": "module_match" if len(matched) == 1 else "name_only",
                "candidate_definitions": matched or definitions,
                "uncertain": True,
            })
    matches.sort(key=lambda row: row["confidence"] != "module_match")
    return {"language": "python", "definitions": definitions, "potential_impacts": matches[:limit]}


NOTES_SCHEMA = """
CREATE TABLE IF NOT EXISTS repository_notes (
    id INTEGER PRIMARY KEY, repository_root TEXT NOT NULL, note TEXT NOT NULL,
    source_path TEXT, revision TEXT, created_at TEXT NOT NULL
)
"""


def store_note(index_path, note, source_path=None, revision=None):
    note = note.strip()
    if not note or len(note) > 10000:
        raise ValueError("Provide a note between 1 and 10,000 characters.")
    if source_path is not None:
        normalized = PurePosixPath(source_path.replace(chr(92), "/"))
        if normalized.is_absolute() or ".." in normalized.parts or ":" in source_path or not normalized.parts:
            raise ValueError("Use a repository-relative source path.")
        source_path = normalized.as_posix()
    if not index_path.is_file():
        raise ValueError("Build the repository index before storing notes.")
    with closing(sqlite3.connect(index_path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        status = text_index.read_status(db)
        root = status.get("repository_root")
        if not root:
            raise ValueError("Build the repository index before storing notes.")
        db.execute(NOTES_SCHEMA)
        created = datetime.now(timezone.utc).isoformat()
        revision = revision or status.get("commit")
        cursor = db.execute("""
            INSERT INTO repository_notes (repository_root, note, source_path, revision, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (root, note, source_path, revision, created))
        return {"id": cursor.lastrowid, "note": note, "source_path": source_path,
                "revision": revision, "created_at": created}


def search_notes(index_path, query="", limit=20):
    if not 1 <= limit <= 100:
        raise ValueError("The result limit must be between 1 and 100.")
    with text_index.read_index(index_path) as db:
        db.row_factory = sqlite3.Row
        status = text_index.read_status(db)
        exists = db.execute("""
            SELECT 1 FROM sqlite_master WHERE name = 'repository_notes' AND type = 'table'
        """).fetchone()
        if not exists:
            return []
        return [dict(row) for row in db.execute("""
            SELECT id, note, source_path, revision, created_at
            FROM repository_notes WHERE repository_root = ?
                AND (instr(lower(note), lower(?)) > 0
                     OR instr(lower(coalesce(source_path, '')), lower(?)) > 0)
            ORDER BY id DESC LIMIT ?
        """, (status.get("repository_root"), query.strip(), query.strip(), limit))]
