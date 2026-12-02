# Code Context MCP Server Recording Script

Paste **one prompt at a time**. Wait for the answer, expand **Search Tools**, and read the **Say** paragraph before moving on. The main demo uses three prompts. The first prompt intentionally makes two tool calls because the second tool uses a value returned by the first.

## Before you start recording

- Open StudyMate AI in VS Code with Copilot Chat in Agent mode.
- Open `backend/services/rag/youtube_service.py` beside the chat. Keep lines 14?23 visible if they still match your checkout.
- Confirm `code-context` is running and the StudyMate index is ready. Open a fresh chat for the recording.
- Keep this script where you can read it. Read only the text under **Say** aloud. The prompts are for pasting into Copilot. The screen cues tell you where to point.
- The sample numbers and line ranges below come from the verified StudyMate run. Read the values on your screen if they differ.

## Introduction

**On screen:** Show the StudyMate editor and an empty Copilot chat.

**Say**

> Hi, I'm Satyam. I built a local Code Context MCP Server that lets a coding assistant reuse a saved index of a repository. My example repository is StudyMate AI. The server stores searchable code chunks, their source locations, embeddings, and project knowledge in SQLite. I'm going to show how Copilot uses my tools to find a function, retrieve its full code, and identify a place to check before editing it.

## Prompt 1 ? Find and open the function

**Paste into Copilot**

> Use my code-context MCP server. Call search_code in semantic mode with the path filter youtube_service.py and the question ?Where does StudyMate extract a video ID from a YouTube link?? Show the matching symbol, file, line range, and chunk_id. Then pass that exact chunk_id to get_chunk and show the complete indexed function.

**On screen:** Wait for the answer. Expand **Search Tools**. Open the `search_code` call first, then the `get_chunk` call. Point to the function returned in chat and compare it with your editor.

**Say**

> My first tool call is search code. Copilot sends my question, selects semantic mode, and limits the search to YouTube service. Semantic mode turns the question into a numeric representation called an embedding. The server compares it with the saved code embeddings and returns ranked matches.
>
> The match I want is extract video ID in YouTube service, at lines 14 through 19. The search result includes the symbol name, the source location, a preview, and a chunk ID. That long ID identifies the exact indexed piece of code.
>
> Now look at the second tool call, get chunk. Copilot takes the chunk ID from the search result and sends it straight back to the server. The server uses that ID to look up the complete chunk in SQLite. This is the full function you see in chat, and here is the matching code in the editor.

## Prompt 2 ? Check what might be affected by a change

**Paste into Copilot**

> Use code-context's get_change_impact tool for the symbol extract_video_id. Show the potential caller, file path, source line, and evidence. Include the confidence label if the tool returns one.

**On screen:** Wait for the answer. Expand `get_change_impact` and point to `load_youtube_document` and the call at line 23.

**Say**

> For this call, Copilot sends the symbol name extract video ID. The tool returns a potential impact with a file, line, and source evidence. Here it points to load YouTube document, which calls extract video ID at line 23.
>
> If I change what this function returns, this call site is a place I should inspect. The tool labels it as a candidate because it uses indexed evidence to infer relationships in Python. I can open the exact line and see how the caller uses the value.

## Prompt 3 ? Refresh the index

**Paste into Copilot**

> Call code-context's reindex_repository tool once. Show how many files were updated, unchanged, or removed, and how many embedding vectors were reused and generated.

**On screen:** Wait for the result. Expand `reindex_repository` and point to the file and embedding counts.

**Say**

> This tool refreshes the code index and embeddings in a single call. It checks which files changed and prepares embeddings for chunks that need them. In this run, the code was unchanged. The server reused 645 vectors and generated zero. That means the assistant can continue using semantic search without re-embedding the whole repository.

## Closing

**Say**

> To recap, I asked a plain-English question, found the relevant function, opened its complete indexed source, and found a place to check before changing it. Copilot did that through my Code Context MCP Server. The index also survives between sessions, so the assistant can reuse the same context. Thanks for watching.

## Optional ? Show index status before Prompt 1

**Paste into Copilot**

> Call code-context's index_status tool and show semantic.ready, embedded_chunks, and missing_chunks.

**Say**

> This call checks the saved index. Semantic search is ready because all 645 chunks have embeddings and zero are missing. Now I'll use that index to find a function.

## Optional ? Show a saved note before closing

**Paste into a new Copilot chat**

> Call code-context's search_notes tool for extract_video_id. Show the full note, its ID, and its source path.

**Say**

> I saved a note earlier about how load YouTube document calls extract video ID before loading the transcript. This is a new chat, and search notes found the same observation and its source path in SQLite. I can refer to it in a future session.
