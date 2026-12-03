# Code Context MCP Server ? 8?10 Minute Demo Script

**Target recording length:** 8?10 minutes. Read every **Say** section aloud. The timings are approximate and include tool responses and screen changes.

**For each prompt:** Paste the **Copilot prompt** into chat and press Enter. Immediately start reading **Say while waiting**. If Copilot finishes early, keep the answer on screen and finish that paragraph before you explain the result. Show the result first and read **Say after the answer**. Read the first line of **Then expand the tool trace and say**, open the trace, and continue. The screen cues are for you.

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

> Here?s what I just pasted in plain English: show me which project we?re searching, then tell me if it?s ready. I asked for two tools. The first, repository summary, should give us the project name, its main folders, and a couple of project setup files. The second, index status, should tell us how many files were indexed and whether any chunks are missing embeddings. When the answer comes back, I?ll check that it says StudyMate and that semantic search is ready.

**On screen:** Point to the answer first. Expand both calls after explaining the result.

**Say after the answer ? result first**

> The answer shows we?re looking at StudyMate. Its main folders are backend and frontend, and I can see the requirements file and package file. The index has 67 files, and all 645 chunks have embeddings. Zero missing chunks means I can try semantic search now.

**Then expand the tool trace and say**

> Now that we?ve seen the overview, let me show you the two calls Copilot made to get it.
>
> The first call, repository summary, returned the repository name, folders, and manifest paths. Index status returned the indexed file count and the embedding status. Both inputs show empty braces because the server already knows which repository to use from its configuration.
>
> Now that I know I?ve got the right repo and the index is ready, let?s find the code that extracts a YouTube video ID.

## 3:10?5:25 ? Find and open a function

**Copilot prompt**

> Call code-context's search_code in semantic mode to answer: ?Where does StudyMate extract a video ID from a YouTube link?? Use the path filter youtube_service.py. Show the matching symbol, source path, line range, and chunk_id. Then pass that exact chunk_id to get_chunk and show the complete indexed function.

**Say while waiting**

> What I?m asking is: where does StudyMate take a YouTube link and pull out the video ID? I told Copilot to search inside the YouTube service file, and I picked semantic mode because I?m describing what the code does. My server converts that question into numbers called an embedding and compares it with the embeddings it already saved for the code.
>
> I also asked Copilot to open the full function once it finds it. Watch for two calls. Search code should give us the function?s location and a chunk ID. Get chunk should receive that same ID and return the whole function. When the answer appears, I?ll point to the ID in both calls and check the returned code against the editor.

**On screen:** Show the returned function beside the editor first. After explaining the result, expand `search_code` and `get_chunk` and point to their inputs.

**Say after the answer ? result first**

> Here?s the answer. The server found extract video ID in YouTube service, at lines 14 through 19. Copilot shows the whole function. It tries the URL patterns, returns the captured ID when one matches, and returns None if none match. I can compare these six lines with the same function in my editor.

**Then expand the tool trace and say**

> Now that we?ve seen the function, let me show you the two calls Copilot made to find it and open its full source.
>
> In the first call, search code, Copilot sent the question, selected semantic mode, and used YouTube service as the path filter. The server returned a ranked match with the file, line range, preview, and chunk ID.
>
> Next is get chunk. Look at its input. It?s the same ID from the search result. My server used that ID to fetch the complete indexed function from SQLite, and Copilot showed it in the answer.
>
> Now I know where the function is. If I wanted to change what it returns, I?d want to see which code uses that value. Let?s look at that next.

## 5:25?6:45 ? Show relationships

**Copilot prompt**

> Use code-context's get_related_code with path youtube_service.py and kind imports. Show the module and line for each result. Then call get_change_impact for extract_video_id. Show the potential caller and its source evidence.

**Say while waiting**

> I just asked two questions about the code we found. First, what does the YouTube service file import? That gives me the libraries it uses. Second, if I change extract video ID, what other code might I need to check? That?s the change-impact call. I asked for the source lines because I want to open the actual call site and see how the caller uses the result.

**On screen:** Point to the import at line 3, then to the call in `load_youtube_document` at line 23.

**Say after the answer ? result first**

> The answer shows that YouTube service imports the YouTube transcript API on line 3. It also points to load YouTube document at line 23, where it calls extract video ID. That?s a place I?d inspect before changing what the function returns.

**Then expand the tool trace and say**

> Now let me open the tool trace so you can see where those two connections came from.
>
> The first call was related code. Copilot supplied YouTube service as the path and imports as the relationship type. The server returned a list of modules and their source lines.
>
> The second call was change impact. Copilot supplied extract video ID as the symbol. The server returned a potential caller and the source line that supports the match. It?s marked as a candidate, so I can check the call in the editor before making an edit.
>
> I saved a note about that relationship earlier. Let me open a new chat and show you how to get it back.

## 6:45?7:40 ? Show notes across chats

**On screen:** Open a new Copilot chat and keep the editor visible.

**Copilot prompt**

> Call code-context's search_notes with the query extract_video_id. Show the full saved note, its ID, and its source path.

**Say while waiting**

> In this new chat, I?ve asked Copilot to look up a note I saved earlier. I?m searching for the words extract video ID. I want to see the note itself, its number, and the source file I attached. What I?m checking here is whether I can get back an observation from an earlier session through my server.

**Say after the answer ? result first**

> There?s the note I saved earlier. It says load YouTube document calls extract video ID before loading the transcript. The answer also gives me the note number and the file I attached. Even in a fresh chat, I can get that clue back and know where to start looking.

**Then expand the tool trace and say**

> Now let me show you the tool call that brought that note back in this new chat.
>
> In the search notes call, Copilot sent extract video ID as the query. My server searched the notes stored in SQLite for this repository and returned the matching sentence, note ID, and source path.
>
> Before I close, let?s see what happens when I ask the server to refresh the index.

## 7:40?8:40 ? Show incremental refresh

**Copilot prompt**

> Call code-context's reindex_repository once. Show how many files were updated, unchanged, and removed, and how many embedding vectors were reused or generated.

**Say while waiting**

> What I just asked is: refresh the StudyMate index and tell me how much work you had to do. The server checks the eligible files against fingerprints saved from the last refresh. If a file changed, it updates the saved chunks for that file. It then checks which chunks still have the same embedding input and can reuse their vectors. Since I haven?t edited any files during this demo, I expect to see zero new vectors. We?ll check that in the answer.

**On screen:** Point to the counts in the answer first. Then expand the refresh call.

**Say after the answer ? result first**

> The refresh finished. The files were unchanged, and the server reused 645 vectors and generated zero. That means it checked the repository and was able to keep all the embeddings it had already saved.

**Then expand the tool trace and say**

> Now let me open the tool call that produced those refresh counts.
>
> Here?s reindex repository in the trace. Copilot sent empty braces, so the tool used its default behavior and refreshed both the text index and embeddings. The response reports what changed in the files and how many vectors were reused or generated. If I edit a function, this same call refreshes the code and prepares any missing embeddings.

## 8:40?9:10 ? Close

**On screen:** Return to the function in the editor with the search result or tool trace visible.

**Say**

> Let?s end where we started. I had a YouTube link and wanted to know how StudyMate gets the video ID. In one conversation, I went from that plain-English question to the exact function, its full source, and the line I?d check before changing it.
>
> The part that matters is what happens next time. A new chat can use the same saved index and notes. And when the repository changes, I can refresh the context without generating embeddings for every unchanged chunk.
>
> That?s what I built Code Context for: to help an assistant get from a question about the code to the evidence a developer needs to make a change. Thanks for watching.

## Timing tips

- Read the transitions while switching tabs or pointing to the editor. Take a beat before pasting the next prompt.
- If Copilot responds early, finish the waiting paragraph before opening the tool trace.
- If a response takes longer than expected, keep the tool trace visible. Shorten the notes section if you need to stay under 10 minutes.
