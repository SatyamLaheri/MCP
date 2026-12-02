"""Serve the repository index over MCP stdio."""

import argparse
import asyncio
from pathlib import Path
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from . import knowledge, overview, semantic, text_index

Category = Literal["source", "config", "docs", "other"]


def refresh_repository(config_path: Path, index_path: Path, update_embeddings: bool) -> dict[str, Any]:
    text_index.build_index(config_path, index_path)
    status = text_index.index_status(index_path)
    if not update_embeddings:
        return {**status, "semantic": semantic.embedding_status(index_path)}
    try:
        embeddings = semantic.refresh_embeddings(index_path)
    except Exception as error:
        # The text refresh has committed. Report the embedding failure alongside it.
        embeddings = {**semantic.embedding_status(index_path), "error": str(error)}
    return {**status, "semantic": embeddings}


def create_server(config_path: Path) -> FastMCP:
    config_path = config_path.resolve()
    server = FastMCP(
        "Code Context",
        instructions="Search the saved local repository index. Refresh explicitly when needed.",
    )

    @server.tool(structured_output=True, annotations=ToolAnnotations(readOnlyHint=True))
    async def search_code(
        query: str,
        path: str | None = None,
        language: str | None = None,
        category: Category | None = None,
        mode: Literal["keyword", "semantic", "hybrid"] = "keyword",
    ) -> dict[str, Any]:
        """Search indexed text. Keyword is the default. Semantic and hybrid require prepared embeddings."""
        index_path = text_index.get_index_path(config_path)
        if mode == "keyword":
            rows = text_index.search(index_path, query, path, language, category, metadata=True)
        else:
            rows = await asyncio.to_thread(
                semantic.semantic_search, index_path, query, path, language, category,
                hybrid=mode == "hybrid", metadata=True,
            )
        return {"matches": [
            {
                "path": file_path, "start_line": start, "end_line": end, "snippet": snippet,
                "chunk_id": chunk_id, "symbol": symbol, "kind": kind,
                "language": lang, "category": group,
            }
            for file_path, start, end, snippet, chunk_id, symbol, kind, lang, group in rows
        ]}

    @server.tool(structured_output=True, annotations=ToolAnnotations(readOnlyHint=True))
    def get_chunk(chunk_id: str) -> dict[str, Any]:
        """Retrieve the complete indexed code and metadata for a search_code chunk ID."""
        return text_index.get_chunk(text_index.get_index_path(config_path), chunk_id)

    @server.tool(structured_output=True, annotations=ToolAnnotations(readOnlyHint=True))
    def get_symbol(
        name: str, path: str | None = None, language: str | None = None,
    ) -> dict[str, Any]:
        """Find exact symbol names or qualified names such as Item.get."""
        rows = text_index.lookup_symbol(
            text_index.get_index_path(config_path), name, path, language,
        )
        return {"matches": [
            {
                "path": file_path, "start_line": start, "end_line": end,
                "language": lang, "kind": kind, "qualified_name": qualified_name,
                "signature": signature, "documentation": documentation,
            }
            for file_path, start, end, lang, kind, qualified_name, signature, documentation in rows
        ]}

    @server.tool(structured_output=True, annotations=ToolAnnotations(readOnlyHint=True))
    def get_related_code(
        path: str | None = None,
        symbol: str | None = None,
        kind: Literal["imports", "contains"] | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Find imports or symbol containment by path fragment or exact symbol name."""
        rows = text_index.related_code(
            text_index.get_index_path(config_path),
            path=path, symbol=symbol, kind=kind, limit=limit,
        )
        return {"relationships": [
            {
                "path": file_path, "kind": relation, "source_symbol": owner,
                "target": target, "start_line": start, "end_line": end, "evidence": evidence,
            }
            for file_path, relation, owner, target, start, end, evidence in rows
        ]}

    @server.tool(structured_output=True, annotations=ToolAnnotations(readOnlyHint=True))
    def index_status() -> dict[str, Any]:
        """Show the last successful refresh, Git revision, counts, and any refresh error."""
        index_path = text_index.get_index_path(config_path)
        status = text_index.index_status(index_path) if index_path.is_file() else {}
        return {
            "ready": bool(status.get("last_refresh")),
            **status,
            "semantic": semantic.embedding_status(index_path),
        }

    @server.tool(structured_output=True, annotations=ToolAnnotations(destructiveHint=False, openWorldHint=False))
    async def reindex_repository(update_embeddings: bool = True) -> dict[str, Any]:
        """Refresh changed code and embeddings. Set update_embeddings=false for a text-only refresh."""
        index_path = text_index.get_index_path(config_path)
        return await asyncio.to_thread(refresh_repository, config_path, index_path, update_embeddings)

    @server.tool(structured_output=True, annotations=ToolAnnotations(readOnlyHint=True))
    def get_change_impact(symbol: str, path: str | None = None, limit: int = 20) -> dict[str, Any]:
        """Find potential Python callers, subclasses, and imports with source evidence."""
        return knowledge.change_impact(text_index.get_index_path(config_path), symbol, path, limit)

    @server.tool(structured_output=True, annotations=ToolAnnotations(destructiveHint=False, openWorldHint=False))
    def store_note(note: str, source_path: str | None = None, revision: str | None = None) -> dict[str, Any]:
        """Store a repository note with an optional source path and revision."""
        return knowledge.store_note(text_index.get_index_path(config_path), note, source_path, revision)

    @server.tool(structured_output=True, annotations=ToolAnnotations(readOnlyHint=True))
    def search_notes(query: str = "", limit: int = 20) -> dict[str, Any]:
        """Find saved notes by text or source path, newest first."""
        return {"notes": knowledge.search_notes(text_index.get_index_path(config_path), query, limit)}

    @server.tool(structured_output=True, annotations=ToolAnnotations(readOnlyHint=True))
    def repository_summary() -> dict[str, Any]:
        """Summarize indexed languages, top-level directories, and project manifests."""
        return overview.repository_summary(text_index.get_index_path(config_path))

    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Code Context MCP over stdio")
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    args = parser.parse_args()
    try:
        text_index.get_index_path(args.config.resolve())
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Cannot load MCP config: {error}\n")
    # Load native embedding libraries before stdio starts its worker threads.
    try:
        semantic.dependencies()
    except ValueError:
        pass  # Keyword search works without the optional semantic extra.
    create_server(args.config).run(transport="stdio")


if __name__ == "__main__":
    main()
