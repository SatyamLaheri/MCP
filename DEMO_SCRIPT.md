# Code Context MCP Server ? 8?10 Minute Demo Script

**Target recording length:** about 9 minutes, including tool responses and time to point at the results. Read the **Say** paragraphs aloud. Paste only the **Copilot prompt** blocks. Send one prompt at a time, wait for its results, expand the tool trace, and explain what you see.

## Before recording

- Open StudyMate AI in VS Code. Set Copilot Chat to Agent mode and start the local `code-context` MCP server.
- Open `backend/services/rag/youtube_service.py` next to the chat. In the verified checkout, `extract_video_id` is on lines 14?19 and its call in `load_youtube_document` is on line 23.
- Open the Code Context README and `config.toml` in separate tabs so you can switch to them during the walkthrough.
- Rehearse the prompts once. Check that semantic search is ready and that `search_notes` can find the note about `extract_video_id`. If the note is absent, ask Copilot to store it before recording.
- Keep this script off-screen. The counts and line numbers below are from the verified StudyMate run. Use the values displayed in your recording if they differ.

| Time | What to show |
|---|---|
| 0:00?0:55 | Introduce the problem and project |
| 0:55?2:05 | Show the architecture and repository config |
| 2:05?3:10 | Show the repository summary and index status |
| 3:10?5:25 | Find a function by meaning and retrieve its full code |
| 5:25?6:45 | Show an import and a potential caller |
| 6:45?7:40 | Retrieve a saved note in a new chat |
| 7:40?8:40 | Refresh the index and explain the counts |
| 8:40?9:10 | Close the demo |

## 0:00?0:55 ? Introduce the project

**On screen:** Open the README at the title. Then switch to StudyMate with Copilot Chat visible.

**Say**

> Hi, I'm Satyam. This is my Code Context MCP Server. When you open a new chat with a coding assistant, it may spend time searching the same files and rediscovering how the project works. My project prepares a searchable index that the assistant can reuse across sessions.
>
> For this demo, StudyMate AI is the repository I'm searching. Copilot is where I ask my questions. Code Context is the server I built. MCP is the protocol Copilot uses to call my server's tools and receive structured results. I'll start with a plain-English question and show how it leads to the exact function and its caller.

## 0:55?2:05 ? Explain the system

**On screen:** Show the repository and index settings in `config.toml`. Then show the architecture diagram in the README preview.

**Say**

> This configuration tells my server which repository to read and where to save the index. Here, the repository root points to StudyMate, and the index is a SQLite database. The scanner reads eligible text files and skips excluded folders such as node modules.
>
> For supported languages, I use Tree-sitter to recognize functions, methods, and classes. If a function spans several dozen lines, it can still be saved as a single searchable chunk. The server also indexes documentation and other eligible text using line-based chunks. SQLite saves the code, its path and line range, and the vectors used for semantic search. Once that's prepared, Copilot can ask my server for a small, relevant piece of the project.

## 2:05?3:10 ? Show what was indexed

**Copilot prompt**

> Use the code-context MCP server. First call repository_summary and show the repository name, two main directories, and manifest paths. Then call index_status and show the indexed file count, semantic.ready, embedded_chunks, and missing_chunks.

**On screen:** Expand `repository_summary` and `index_status`. Point to the directories, one manifest, and the semantic readiness fields.

**Say**

> The first tool reads the saved file list and tells me what was indexed. It found StudyMate's backend and frontend folders, plus the Python requirements file and the frontend package file. The second tool tells me the state of the index. Here it shows 67 files and confirms that all 645 chunks have embeddings, with zero missing. An embedding is a numeric representation of text that my server uses to compare a question with saved code.

## 3:10?5:25 ? Find and open a function

**Copilot prompt**

> Call code-context's search_code in semantic mode to answer: ?Where does StudyMate extract a video ID from a YouTube link?? Use the path filter youtube_service.py. Show the matching symbol, source path, line range, and chunk_id. Then pass that exact chunk_id to get_chunk and show the complete indexed function.

**On screen:** Expand `search_code`. Point to the question, mode, and path filter. Expand `get_chunk`, point to its ID, then compare the complete result with the source in the editor.

**Say while waiting**

> I'm describing what the code does in my own words. Copilot sends my question, the semantic search mode, and a path filter. Inside my server, the embedding model turns that question into numbers. The search compares those numbers with the saved code embeddings and ranks the matches.

**Say after the answer**

> Here is the first result I wanted. The symbol is extract video ID, in YouTube service, at lines 14 through 19. A search result includes a preview and a chunk ID. That long ID identifies this exact indexed piece of code.
>
> Here's the second call, get chunk. Its input is the ID from the search result. The server uses that ID to look up the complete code in SQLite and sends it back with the same location. Copilot passes the ID for me. I can open the file right here and see that the returned function matches the one in the editor.
>
> That is the main workflow. Semantic search identifies a relevant chunk, and the second call retrieves the full source once we know which chunk we want.

## 5:25?6:45 ? Show relationships

**Copilot prompt**

> Use code-context's get_related_code with path youtube_service.py and kind imports. Show the module and line for each result. Then call get_change_impact for extract_video_id. Show the potential caller and its source evidence.

**On screen:** Point to the import at line 3, then to the call in `load_youtube_document` at line 23.

**Say**

> The related-code tool returns import records with source locations. Here it points to the YouTube transcript API import on line 3. I can use that to see which library the file depends on.
>
> The change-impact tool answers a different question. If I change how extract video ID behaves, where else should I check? It found this call inside load YouTube document, on line 23. The server gives me the location and the source evidence. It labels the match as a candidate because this is an inference from indexed Python source. I can inspect how the caller uses the return value before editing.

## 6:45?7:40 ? Show notes across chats

**On screen:** Open a new Copilot chat. Keep the StudyMate editor visible.

**Copilot prompt**

> Call code-context's search_notes with the query extract_video_id. Show the full saved note, its ID, and its source path.

**Say**

> I saved this observation earlier through the store note tool: load YouTube document calls extract video ID before requesting the transcript. In this new chat, the search notes tool found the same sentence and its source path.
>
> The observation lives in the repository's SQLite database, so I can find it later. That's useful for keeping debugging clues or documenting why a piece of code works a particular way.

## 7:40?8:40 ? Show incremental refresh

**Copilot prompt**

> Call code-context's reindex_repository once. Show how many files were updated, unchanged, and removed, and how many embedding vectors were reused or generated.

**On screen:** Expand the refresh call and point to the reused and generated counts.

**Say**

> This call refreshes the text index and embeddings together. The server compares each eligible file's content fingerprint with the fingerprint saved last time. When a fingerprint differs, the server updates that file's saved code chunks. It reuses embeddings for chunks whose embedding input stayed the same.
>
> I left StudyMate unchanged for this recording. The result shows that all 645 vectors were reused and zero were generated. That means I can refresh the index without sending every existing chunk through the embedding model again.

## 8:40?9:10 ? Close

**On screen:** Return to the function in your editor, with the search result or tool trace visible if possible.

**Say**

> In this demo, one plain-English question led to the function, its complete source, and a place to check before changing it. I also retrieved a saved note in a new chat and showed how refresh reuses existing work. That's what the Code Context MCP Server adds to a coding assistant: searchable code and reusable project context. Thanks for watching.

## Timing tips

- If the recording is under eight minutes, keep the source and tool trace visible longer and walk through the search inputs, the returned chunk ID, and the same ID in the get-chunk call.
- If tool responses take longer than expected, shorten the architecture walkthrough or skip the saved-note section. Keep the semantic search and full-source retrieval sequence.
- If a tool fails during rehearsal, restart the MCP server and verify `index_status` before recording again.
