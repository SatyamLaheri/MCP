"""Optional local semantic search over the saved text chunks."""

import argparse
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from .text_index import INDEX_FORMAT, RESULT_LIMIT, get_index_path, read_index, read_status, search

MODEL = "BAAI/bge-small-en-v1.5"
FORMAT = 1
CANDIDATES = 30
DIMENSIONS = 384
VECTOR_BYTES = DIMENSIONS * 4
MODEL_KEY = f"{MODEL}:{FORMAT}"
SCHEMA = '''
CREATE TABLE IF NOT EXISTS chunk_embeddings (
    model TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    vector BLOB NOT NULL,
    PRIMARY KEY (model, input_hash)
)
'''


def dependencies():
    try:
        import numpy as np
        from fastembed import TextEmbedding
    except ImportError as error:
        raise ValueError("Install the semantic extra with: pip install -e .[semantic]") from error
    return np, TextEmbedding


@lru_cache(maxsize=2)
def load_model(cache_dir: Path, offline: bool):
    _, model = dependencies()
    return model(MODEL, cache_dir=str(cache_dir), threads=2, local_files_only=offline)


def snapshot(db):
    if read_status(db).get("index_format") != INDEX_FORMAT:
        raise ValueError("Build the current text index before preparing or searching embeddings.")
    return db.execute("""
        SELECT t.path, t.start_line, t.end_line, t.content, f.language, f.category,
               d.chunk_id, d.symbol, d.kind
        FROM text_chunks AS t JOIN files AS f ON f.path = t.path
        JOIN chunk_details AS d ON d.rowid = t.rowid
        ORDER BY t.path, t.start_line, d.chunk_id
    """).fetchall()


def embedding_inputs(rows):
    inputs = {}
    keys = []
    for path, _, _, text, *_ in rows:
        passage = f"{path}\n{text}"
        key = hashlib.sha256(passage.encode("utf-8")).hexdigest()
        inputs[key] = passage
        keys.append(key)
    return inputs, keys


def saved_embeddings(db, *, include_vectors=True):
    exists = db.execute("""
        SELECT 1 FROM sqlite_master WHERE name = 'chunk_embeddings' AND type = 'table'
    """).fetchone()
    if not exists:
        return {}
    column = "vector" if include_vectors else "length(vector)"
    return dict(db.execute(f"""
        SELECT input_hash, {column} FROM chunk_embeddings
        WHERE model = ? AND length(vector) = ?
    """, (MODEL_KEY, VECTOR_BYTES)))


def legacy_vectors(index_path, rows, np):
    target = index_path.with_name(index_path.name + ".semantic.npz")
    if not target.is_file():
        return None
    digest = hashlib.sha256(json.dumps([MODEL, FORMAT, rows]).encode("utf-8")).hexdigest()
    try:
        with np.load(target, allow_pickle=False) as archive:
            vectors = archive["vectors"]
            if archive["digest"].item() == digest and vectors.shape == (len(rows), DIMENSIONS):
                return vectors
    except (OSError, ValueError, KeyError):
        pass
    return None


def embedding_status(index_path):
    status = {"ready": False, "model": MODEL, "embedded_chunks": 0, "missing_chunks": None}
    if not index_path.is_file():
        return status
    with read_index(index_path) as db:
        db.execute("BEGIN")
        if read_status(db).get("index_format") != INDEX_FORMAT:
            return status
        _, keys = embedding_inputs(snapshot(db))
        entries = saved_embeddings(db, include_vectors=False)
    embedded = sum(key in entries for key in keys)
    return {**status, "ready": embedded == len(keys), "embedded_chunks": embedded,
            "missing_chunks": len(keys) - embedded}


def refresh_embeddings(index_path: Path) -> dict:
    np, _ = dependencies()
    with read_index(index_path) as db:
        db.execute("BEGIN")
        rows = snapshot(db)
        inputs, keys = embedding_inputs(rows)
        existing = saved_embeddings(db, include_vectors=False)
    missing = inputs.keys() - existing.keys()
    additions = {}
    migrated = 0
    generated = 0
    if missing:
        previous = legacy_vectors(index_path, rows, np)
        if previous is not None:
            for key, vector in zip(keys, previous, strict=True):
                if key in missing:
                    additions[key] = np.asarray(vector, dtype="<f4").tobytes()
            migrated = len(additions)
        else:
            model = load_model(index_path.parent / "models", False)
            ordered = [key for key in inputs if key in missing]
            vectors = model.passage_embed((inputs[key] for key in ordered), batch_size=16)
            for key, vector in zip(ordered, vectors, strict=True):
                vector = np.asarray(vector, dtype="<f4")
                if vector.shape != (DIMENSIONS,) or not np.isfinite(vector).all():
                    raise ValueError("The embedding model returned an invalid vector.")
                additions[key] = vector.tobytes()
            generated = len(additions)

    with closing(sqlite3.connect(index_path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        current, _ = embedding_inputs(snapshot(db))
        if current.keys() != inputs.keys():
            raise ValueError("The text index changed during embedding preparation. Run prepare again.")
        db.execute(SCHEMA)
        db.executemany("""
            INSERT OR REPLACE INTO chunk_embeddings VALUES (?, ?, ?)
        """, ((MODEL_KEY, key, vector) for key, vector in additions.items()))
        current_entries = saved_embeddings(db, include_vectors=False)
        if not inputs.keys() <= current_entries.keys():
            raise ValueError("Embeddings changed during preparation. Run prepare again.")
        db.executemany("""
            DELETE FROM chunk_embeddings WHERE model = ? AND input_hash = ?
        """, ((MODEL_KEY, key) for key in current_entries.keys() - inputs.keys()))
    return {
        "ready": True, "model": MODEL, "embedded_chunks": len(rows), "missing_chunks": 0,
        "reused_vectors": len(inputs) - migrated - generated,
        "migrated_vectors": migrated, "generated_vectors": generated,
    }


def prepare_detailed(index_path: Path):
    result = refresh_embeddings(index_path)
    return result["embedded_chunks"], result["migrated_vectors"], result["generated_vectors"]


def prepare(index_path: Path) -> tuple[int, bool]:
    count, migrated, generated = prepare_detailed(index_path)
    return count, not (migrated or generated)


def fuse(keyword, semantic):
    scores = {}
    rows = {}
    for ranking in (keyword, semantic):
        for rank, row in enumerate(ranking, start=1):
            key = row[4]
            rows.setdefault(key, row)
            scores[key] = scores.get(key, 0) + 1 / (60 + rank)
    return [rows[key] for key in sorted(scores, key=scores.__getitem__, reverse=True)]


def semantic_search(index_path: Path, query: str, path=None, language=None, category=None, *, hybrid=False, metadata=False):
    if not query.strip():
        raise ValueError("Enter a search query.")
    np, _ = dependencies()
    with read_index(index_path) as db:
        db.execute("BEGIN")
        rows = snapshot(db)
        _, keys = embedding_inputs(rows)
        entries = saved_embeddings(db)
    if any(key not in entries for key in keys):
        raise ValueError("Semantic index is missing or stale. Run python -m code_context_mcp.semantic prepare.")
    candidates = [
        i for i, (name, _, _, _, lang, group, *_) in enumerate(rows)
        if (path is None or path in name)
        and (language is None or language == lang)
        and (category is None or category == group)
    ]
    if not candidates:
        return []
    model = load_model(index_path.parent / "models", True)
    query_vector = next(model.query_embed(query))
    vectors = np.stack([np.frombuffer(entries[keys[i]], dtype="<f4") for i in candidates])
    ranked = np.argsort(-(vectors @ query_vector), kind="stable")[:CANDIDATES]
    results = []
    for i in ranked:
        name, start, end, content, lang, group, chunk_id, symbol, kind = rows[candidates[i]]
        excerpt = content[:800] + (" ..." if len(content) > 800 else "")
        results.append((name, start, end, excerpt, chunk_id, symbol, kind, lang, group))
    if hybrid:
        keyword = search(index_path, query, path, language, category, metadata=True) if re.search(r"[^\W_]", query) else []
        results = fuse(keyword, results)
    results = results[:RESULT_LIMIT]
    return results if metadata else [row[:4] for row in results]


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare or query local semantic search")
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare")
    for mode in ("semantic", "hybrid"):
        command = commands.add_parser(mode)
        command.add_argument("query")
    args = parser.parse_args()
    try:
        index_path = get_index_path(args.config.resolve())
        if args.command == "prepare":
            count, migrated, generated = prepare_detailed(index_path)
            print(f"{count} indexed chunks ready. Migrated {migrated} vectors, generated {generated} vectors.")
        else:
            for path, start, end, excerpt in semantic_search(index_path, args.query, hybrid=args.command == "hybrid"):
                print(f"{path}:{start}-{end}\n{excerpt}")
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
