# Code Context MCP Server ? 8?10 Minute Demo Script

**Target recording length:** 8?10 minutes. Read every **Say** section aloud. The timings are approximate and include tool responses and screen changes.

**For each prompt:** Paste the **Copilot prompt** into chat and press Enter. Immediately start reading **Say while waiting**. If Copilot finishes early, keep the answer on screen and finish that paragraph before you explain the result. Then expand the tool trace and read **Say after the answer**. The screen cues are for you.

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

**On screen:** Show the Code Context README title, then switch to StudyMate in VS Code.

**Say**

> Hi, I?m Satyam. Let me show you something I built for working with a codebase in Copilot. Say I?ve just opened a new chat and I want to know how a YouTube link gets processed. The assistant can search through the repo, but when I start another chat, it might have to look through those same files again.
>
> My project gives Copilot a saved index it can ask directly. This is StudyMate, the app I?m going to search. In a minute, I?ll ask Copilot a question about it, and we?ll follow the answer all the way back to the source. Before I do that, let me show you how my server knows which repo to look at.

## 0:55?2:05 ? Explain the system

**On screen:** Show the repository and index settings in `config.toml`, then show the architecture diagram in the README preview.

**Say**

> This line is the repository path. I chose StudyMate when I set up the server. The other path points to the SQLite database where the index is saved. You can set this up with a different repo by running the setup command and pasting its folder path.
>
> Here?s what happens when I build the index. The scanner reads the eligible files. Tree-sitter finds the boundaries of functions, methods, and classes. So if a function is 39 lines long, I can save those lines together as one searchable chunk. For something like a README, the server can still search the text using line-based chunks.
>
> The database stores the code and where it came from. It also stores embeddings, which are numbers the server uses to compare a question with pieces of code. All of that lives locally, so I can reopen the same index in another session.
>
> Now let?s go back to Copilot. Before I try to find any code, I want to check two things: are we looking at StudyMate, and is its search index ready?

## 2:05?3:10 ? Show what was indexed

**Copilot prompt**

> Use the code-context MCP server. First call repository_summary and show the repository name, two main directories, and manifest paths. Then call index_status and show the indexed file count, semantic.ready, embedded_chunks, and missing_chunks.

**Say while waiting**

> I asked Copilot to make two calls. The first pulls a quick overview from the saved file list. The second checks the state of the index. For semantic search, the number I care about here is missing chunks. If that?s zero, the server has the embeddings it needs for the indexed code.

**On screen:** Expand both calls and point to the result.

**Say after the answer**

> There?s StudyMate, with its backend and frontend folders. We can also see the Python requirements file and the frontend package file. In the status result, semantic search is ready. This run has 67 indexed files and 645 chunks with embeddings.
>
> Now that I know I?m searching the right repo, let?s try a question I might actually ask while working on it. I know the app takes a YouTube link. I want to find the code that pulls out the video ID.

## 3:10?5:25 ? Find and open a function

**Copilot prompt**

> Call code-context's search_code in semantic mode to answer: ?Where does StudyMate extract a video ID from a YouTube link?? Use the path filter youtube_service.py. Show the matching symbol, source path, line range, and chunk_id. Then pass that exact chunk_id to get_chunk and show the complete indexed function.

**Say while waiting**

> I?ve asked for semantic mode because I can describe the behavior in plain English. Copilot sends that question to my server, along with the file filter you see here. The server turns the question into an embedding and compares it with the embeddings saved for the code. Chunks that match the meaning of the question come back first.
>
> I also asked Copilot to open the result. There are two separate calls to watch for. The search call tells us which chunk matches. The next call uses that chunk?s ID to read the full code from the database.

**On screen:** Expand `search_code` and point to its query, mode, and path filter. Expand `get_chunk`, point to its ID, then compare the returned function with the source in the editor.

**Say after the answer**

> Here it is. The search found extract video ID, in YouTube service, on lines 14 through 19. The file and the lines tell me where to look. This long ID identifies the exact chunk the server indexed.
>
> Now look at the input to get chunk. It?s the same ID. Copilot passes it automatically. My server uses the ID to look up the saved source in SQLite, and here?s the complete function in the answer. I?ve got the editor open on the same lines so you can compare them.
>
> Now I know where the function is. Say I wanted to change what it returns. Before I touch it, I?d want to see which code uses the value. Let?s ask the server for that next.

## 5:25?6:45 ? Show relationships

**Copilot prompt**

> Use code-context's get_related_code with path youtube_service.py and kind imports. Show the module and line for each result. Then call get_change_impact for extract_video_id. Show the potential caller and its source evidence.

**Say while waiting**

> I?m asking two questions about the code around this function. First, what does this file import? Second, where might a change to this function matter? I?ve asked for the source lines so I can go straight to the places the tool finds.

**On screen:** Point to the import at line 3, then to the call in `load_youtube_document` at line 23.

**Say after the answer**

> The first tool points me to the YouTube transcript API import on line 3. And down here, the change-impact tool found a call to extract video ID inside load YouTube document, at line 23. You can see the caller saves the return value in video ID.
>
> The tool marks this as a candidate because it works from evidence in the indexed Python code. It gives me a line to inspect. In this case, I can already see where I?d start checking if I changed the return value.
>
> That?s also a useful observation to keep around. I saved a note about this call earlier. Let me open a new chat and show you how I can get it back.

## 6:45?7:40 ? Show notes across chats

**On screen:** Open a new Copilot chat and keep the editor visible.

**Copilot prompt**

> Call code-context's search_notes with the query extract_video_id. Show the full saved note, its ID, and its source path.

**Say while waiting**

> This chat has a fresh conversation. I?ve given it a term to look up in the project?s saved notes. The note was written to SQLite when I called store note earlier, so the server can retrieve it from the same database.

**Say after the answer**

> There?s the note I saved. It says that load YouTube document calls extract video ID before loading the transcript. I also get the file path I attached. If I came back to debug YouTube links later, I could use that as a clue about where to start.
>
> There?s one more thing I want to show before I finish. We?ve been using a saved copy of the code. What happens when I ask the server to refresh it?

## 7:40?8:40 ? Show incremental refresh

**Copilot prompt**

> Call code-context's reindex_repository once. Show how many files were updated, unchanged, and removed, and how many embedding vectors were reused or generated.

**Say while waiting**

> The server reads the eligible files and compares a fingerprint of each file?s text with what?s stored. If a fingerprint changes, it rebuilds the search data for that file. When it gets to the embeddings, it only needs a new vector where the embedding input changed. So if I edit one function, the other chunks can keep their existing vectors as long as their inputs still match.

**On screen:** Expand the refresh call and point to the counts.

**Say after the answer**

> I haven?t changed the repo during this demo, and the result shows what I?d expect. The server reused 645 vectors and generated zero. It checked the repo without having to run every chunk through the embedding model again. The same call updates both the text index and the embeddings when there are changes.

## 8:40?9:10 ? Close

**On screen:** Return to the function in the editor with the search result or tool trace visible.

**Say**

> Let?s go back to where we started. I had a question about a YouTube link. Copilot used my server to find the function, open its complete source, and point me to a caller I could inspect. In a new chat, I got back a note I?d saved earlier. And when I refreshed the repo, the server could reuse the work it had already done.
>
> That?s what I built with Code Context. Thanks for watching.

## Timing tips

- Read the transitions while switching tabs or pointing to the editor. Take a beat before pasting the next prompt.
- If Copilot responds early, finish the waiting paragraph before opening the tool trace.
- If a response takes longer than expected, keep the tool trace visible. Shorten the notes section if you need to stay under 10 minutes.
