import time
from pathlib import Path
from statistics import median
from code_context_mcp.semantic import prepare, semantic_search
from code_context_mcp.text_index import search

cases = [
    ("Where does the app turn uploaded documents into searchable passages?", "backend/services/rag/chunking_service.py", 3),
    ("How does the backend identify the signed-in person from their token?", "backend/services/auth/auth_services.py", 14),
    ("Where are previous chat turns for a document loaded?", "backend/services/documents/message_service.py", 28),
    ("How do we retrieve passages relevant to a question?", "backend/services/rag/vectorstore_service.py", 24),
    ("Where do we find the video identifier from a link?", "backend/services/rag/youtube_service.py", 14),
    ("Where are revision cards generated using the source material?", "backend/services/rag/flashcard_service.py", 71),
    ("split_documents", "backend/services/rag/chunking_service.py", 3),
    ("StudyMate", "README.md", 1),
]
index = Path(".data/index.sqlite3").resolve()
def hit(results, expected_path, line):
    return next((i for i, (path, start, end, *_) in enumerate(results[:5], 1)
                 if path == expected_path and start <= line <= end), None)

def benchmark(label, retrieve):
    ranks = []
    durations = []
    for query, path, line in cases:
        start = time.perf_counter()
        results = retrieve(index, query)
        durations.append((time.perf_counter() - start) * 1000)
        ranks.append(hit(results, path, line))
    print(f"{label}: {sum(rank is not None for rank in ranks)}/{len(cases)} top-five hits")
    print(f"Ranks: {ranks}. Median: {median(durations):.2f} ms.")


if __name__ == "__main__":
    start = time.perf_counter()
    count, reused = prepare(index)
    print(f"{'Reused' if reused else 'Embedded'} {count} chunks in {time.perf_counter() - start:.2f}s.")
    semantic_search(index, cases[0][0])
    benchmark("Keyword", search)
    benchmark("Semantic", semantic_search)
    benchmark("Hybrid", lambda path, query: semantic_search(path, query, hybrid=True))
