# Code Context MCP Server

Code Context is a local Model Context Protocol (MCP) server that gives coding assistants a persistent, searchable index of a source repository. An assistant can ask a plain-language question, find the relevant function, retrieve its complete indexed source, and inspect related code. The same SQLite index and project notes can be reused across chat sessions.

The project was demonstrated with **StudyMate AI in VS Code Copilot Chat**. StudyMate is the example repository used in the demo. Code Context is the separate Python application that scans and searches it.

## Why build this?

A coding assistant can discover a repository by opening files and searching text. In a new session it may repeat much of that work. Code Context saves source locations, symbols, code chunks, embeddings, relationships, and user notes so an assistant can request specific context when it needs it.

For example, a developer can ask where StudyMate gets the identifier from a YouTube link. The assistant can search by meaning, open the complete `extract_video_id` function, and find a potential caller with a file and line number. That gives the developer both the implementation and a concrete place to inspect when changing it.

## Quick start

### 1. Install the application

Open a terminal in the directory containing `pyproject.toml`. Use Python 3.11 or newer. Git must be on `PATH` when indexing a Git repository.

**Windows PowerShell**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[semantic]"
```

**macOS or Linux**

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -e '.[semantic]'
```

If you only need keyword search and navigation, use `-e .`. The `semantic` extra installs FastEmbed. The first embedding preparation may download model files. Embedding and similarity search run locally.

### 2. Choose the repository to search

Run the setup command after installation. Paste the folder path of the project you want to search when asked. This can be any local repository.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m code_context_mcp.setup
```

**macOS or Linux**

```bash
./.venv/bin/python -m code_context_mcp.setup
```

The command creates a local `config.toml` with the repository path, default exclusions, and an index at `.data/index.sqlite3`. You can also pass a path directly with `--repo "path/to/your/repository"`. To choose another repository later while keeping the first one, rerun setup with `--config config.second.toml` and paste the new path. The new config gets a separate index. You can edit an existing config by hand. Setup preserves existing files. Use the chosen configuration path in all later commands.

Relative repository and index paths in the configuration are resolved from the config's directory. Exclusions are repository-relative and apply to descendants of excluded directories.

### 3. Build the index and try a search

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m code_context_mcp.text_index --config config.toml build
.\.venv\Scripts\python.exe -m code_context_mcp.semantic --config config.toml prepare
.\.venv\Scripts\python.exe -m code_context_mcp.text_index --config config.toml status
.\.venv\Scripts\python.exe -m code_context_mcp.text_index --config config.toml search "replace with a term from your repo"
```

**macOS or Linux**

```bash
./.venv/bin/python -m code_context_mcp.text_index --config config.toml build
./.venv/bin/python -m code_context_mcp.semantic --config config.toml prepare
./.venv/bin/python -m code_context_mcp.text_index --config config.toml status
./.venv/bin/python -m code_context_mcp.text_index --config config.toml search "replace with a term from your repo"
```

Skip `semantic prepare` for a keyword-only install. The initial embedding run can take minutes on a CPU. Later runs reuse saved vectors when the embedding input is unchanged. For a file-list preview, run `python -m code_context_mcp.scanner --config config.toml` with the virtual environment's Python.

### 4. Run the server from VS Code

Open **MCP: Open User Configuration** from the VS Code Command Palette. Add `code-context` under `servers`. Replace both example paths with the absolute paths on your system.

```json
{
  "servers": {
    "code-context": {
      "type": "stdio",
      "command": "/absolute/path/to/code-context/.venv/bin/python",
      "args": [
        "-m",
        "code_context_mcp.server",
        "--config",
        "/absolute/path/to/code-context/config.toml"
      ]
    }
  }
}
```

On Windows, the command path will look like `C:\\projects\\code-context\\.venv\\Scripts\\python.exe` in JSON, and the config path will look like `C:\\projects\\code-context\\config.toml`. The doubled backslashes are JSON escaping.

Open **MCP: List Servers**, select `code-context`, and start it. Open Copilot Chat in Agent mode and ask **?Call code-context's repository_summary and tell me which repository is indexed.?** VS Code launches the stdio server with the configured command. To use a different repository in VS Code, change the `--config` argument and restart the server.

## How it works

```mermaid
flowchart LR
    Repo[Local repository] --> Scan[Scanner]
    Scan --> Parse[Language adapters and text fallback]
    Parse --> DB[(SQLite index)]
    DB --> Embed[Local embedding model]
    Embed --> DB
    DB --> MCP[Code Context MCP server]
    Chat[VS Code Copilot Chat] <-->|MCP over stdio| MCP
```

### Scanning and indexing

The scanner enumerates tracked files and eligible untracked files in Git repositories. Git ignore rules apply to untracked files, and the configured exclusions apply to all files. A plain directory can also be indexed. The scanner indexes eligible UTF-8 text, skips files over 1,000,000 bytes and files that contain null bytes, and checks that file paths stay within the configured repository.

Python, TypeScript, and JavaScript language adapters use Tree-sitter to identify named definitions and source ranges. The index stores recognized functions, methods, and classes as structural chunks. It uses line-based chunks for documentation, other eligible text, and source outside recognized definitions. A class chunk can overlap its method chunks so search can surface either the class or an individual method.

Each chunk has a `chunk_id` derived from its path, byte range, symbol metadata, and contents. A search result includes that ID, the repository-relative path, line range, a preview, language, category, and symbol information where available. `get_chunk` retrieves the full indexed source for the ID. If the code or location changes after a refresh, search again to obtain the current ID.

### Search modes

| Mode | How it works | Example |
|---|---|---|
| `keyword` | SQLite FTS5 ranks chunks by matching all supplied search terms. This is the default. | Find `extract_video_id` or a known error message. |
| `semantic` | FastEmbed runs BGE Small locally. It embeds the query and ranks indexed chunks by vector similarity. | Find the code that pulls a video identifier from a link. |
| `hybrid` | Combines the keyword and semantic rankings using reciprocal rank fusion. | Search for a concept that also contains an exact code term. |

Search supports optional path, language, and file category filters. Indexing and keyword search can work without the embedding dependency. Semantic and hybrid search need prepared embeddings.

### Storage and incremental refresh

The SQLite index stores files and content fingerprints, code chunks and metadata, symbols, relationships, Git and refresh information, and repository notes. Embeddings are stored as vector BLOBs keyed by model and a fingerprint of the embedding input. That input consists of the file path and chunk text, so an unchanged function can reuse its vector when its line numbers shift.

Use `reindex_repository` to refresh code and embeddings in one MCP call. It checks the current working tree, skips reprocessing unchanged files, replaces entries for edited files, and removes stale results for deleted files. A successful refresh reports the number of updated, unchanged, and removed files, plus the number of reused, migrated, and generated embedding vectors. Changes are visible after an explicit refresh.

The text refresh uses a database transaction. If a scan fails partway through, the previous successful text index stays available. If text refresh succeeds and embedding preparation fails, keyword search can use the newly refreshed text. The refresh response reports the embedding error, and `index_status` shows whether all current chunks have embeddings. Set `update_embeddings` to `false` for a text-only refresh.

### Relationships and persistent knowledge

Import and containment records retain source evidence. Import records show the module specifier written in the source. Python change-impact lookup surfaces potential callers, subclasses, and import references. Results are candidates with file and line evidence. A module match ranks ahead of a name-only match.

Notes are stored per indexed repository. A note can include a repository-relative source path and a revision. When a revision is omitted, the tool uses the indexed Git commit if available. Notes persist across index refreshes and assistant sessions.

## MCP tool reference

| Tool | Main inputs | What it returns |
|---|---|---|
| `search_code` | `query`, optional `mode`, `path`, `language`, `category` | Ranked previews, source ranges, symbol information, and chunk IDs. |
| `get_chunk` | `chunk_id` | Complete indexed text and metadata for the selected chunk. |
| `get_symbol` | `name`, optional `path` and `language` | Exact or qualified symbol matches with signatures and source locations. |
| `get_related_code` | `path` or `symbol`, optional `kind` and `limit` | Imports or containment with supporting source lines. |
| `get_change_impact` | `symbol`, optional `path` and `limit` | Potential Python references and affected symbols with evidence. |
| `repository_summary` | None | Languages, top-level directories, known manifests, and indexed Git revision. |
| `index_status` | None | Last successful refresh, file counts, and semantic readiness. |
| `reindex_repository` | Optional `update_embeddings`, defaults to `true` | Incremental refresh counts and embedding status. |
| `store_note` | `note`, optional `source_path` and `revision` | Saved note and its ID. |
| `search_notes` | Optional `query` and `limit` | Matching repository notes, newest first. |

Path filters accept repository-relative fragments with forward slashes. Search categories are `source`, `config`, `docs`, and `other`. See [LANGUAGE_SUPPORT.md](LANGUAGE_SUPPORT.md) for the language capability matrix.

## StudyMate demo

Show the VS Code chat and expand the tool calls after Copilot responds.

1. Ask Copilot to call `index_status`. In the verified StudyMate run, `semantic.ready` was `true`, with 645 embedded chunks and zero missing chunks.
2. Paste the prompt below. Copilot should call `search_code`, use the selected result's `chunk_id`, then call `get_chunk`.
3. Open `backend/services/rag/youtube_service.py` in the editor. Compare the displayed function with `extract_video_id` at lines 14?19 in the tested checkout.
4. Ask Copilot to call `get_change_impact` for `extract_video_id`. The tested index surfaced `load_youtube_document` at line 23 as a potential caller.
5. Ask Copilot to call `reindex_repository` and report embedding counts. On the unchanged StudyMate checkout, it reused 645 vectors and generated zero.

> Use the code-context MCP server to find where StudyMate extracts a YouTube video ID. Call search_code in semantic mode with the path filter youtube_service.py, then pass the matching chunk ID to get_chunk and show the complete function.

For a repository memory example, ask Copilot to use `search_notes` to find a note about `extract_video_id`. If you have no matching note, first use `store_note` to save an observation and its source path.

## Benchmark

[benchmark_studymate.py](benchmark_studymate.py) compares the three modes using eight preselected StudyMate queries with expected files and lines. A query counts as a hit if its expected source line appears in one of the first five results. Run the script from the project directory with the StudyMate index at `.data/index.sqlite3`.

```powershell
.\.venv\Scripts\python.exe benchmark_studymate.py
```

| Search mode | Top-five hits after structural chunking |
|---|---:|
| Keyword | 2 of 8 |
| Semantic | 5 of 8 |
| Hybrid | 5 of 8 |

These results describe the small StudyMate sample. They are separate from the initial embedding preparation time and may vary when the repository or queries change. The benchmark reports median query times for the current run.

## Project layout

| File | Responsibility |
|---|---|
| `src/code_context_mcp/scanner.py` | Enumerates eligible repository files and reads source text. |
| `src/code_context_mcp/languages.py` | Classifies files and extracts Tree-sitter symbols and imports. |
| `src/code_context_mcp/text_index.py` | Builds structural chunks, maintains the SQLite index, and provides keyword search and source retrieval. |
| `src/code_context_mcp/semantic.py` | Prepares SQLite embeddings and implements semantic and hybrid search. |
| `src/code_context_mcp/knowledge.py` | Stores repository notes and finds potential Python references. |
| `src/code_context_mcp/overview.py` | Summarizes the indexed repository. |
| `src/code_context_mcp/server.py` | Exposes MCP tools and orchestrates the combined refresh. |
| `pyproject.toml` | Declares package metadata and dependencies. |

## Troubleshooting

- **The server waits silently in PowerShell.** This is expected for a manually started stdio server. Let VS Code launch it through the MCP configuration.
- **Copilot cannot see a newly added tool.** Stop and start `code-context` in VS Code, then open a new Agent chat and check its tool list.
- **Semantic search reports missing or stale embeddings.** Call `reindex_repository` with embedding updates enabled, or run `semantic prepare` from PowerShell. Check the semantic status afterward.
- **A chunk ID is absent.** The indexed source may have changed. Repeat `search_code` to get a current ID.
- **A file is missing from results.** Check the configured repository root, Git ignore rules, exclusions, file size, and encoding. Use the scanner preview to check eligibility.
- **A refresh shows an error.** Check `index_status` for the last successful text refresh and read the error from the attempted refresh. For Git errors, check that Git is installed and the configured repository can be opened.

Keep the repository index, model files, local configuration, and virtual environment local when sharing the project. The SQLite database contains indexed source code and saved notes.
