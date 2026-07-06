"""
retriever.py — Semantic retrieval over the eComBot ChromaDB knowledge base (Day 05-06)
----------------------------------------------------------------------------------------
Embeds a user query using the same model as embed_catalog.py, then returns
the top-k most similar chunks from the persistent ChromaDB collection.

Public API:
    retrieve(query, n_results) → list[{"text": str, "score": float, "metadata": dict}]
    collection_ready()         → bool

If the collection has not been built yet, retrieve() returns an empty list and
logs a warning. Run  python -m src.rag.embed_catalog  to build the index first.

Hallucination guard:
    The caller (support_agent.py) checks whether results are returned. If the
    list is empty or the top score is below MIN_SCORE, the agent is instructed
    to say it does not have grounded information on the topic.
"""

import logging
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv()

import litellm
litellm.suppress_debug_info = True

from src.config.settings import settings

log = logging.getLogger(__name__)

# Minimum cosine similarity score to consider a result useful.
# Below this threshold the retrieval is treated as "no match".
MIN_SCORE = 0.30

_collection = None


def _get_collection():
    """Lazy-load the ChromaDB collection (cached after first call)."""
    global _collection
    if _collection is not None:
        return _collection
    try:
        import chromadb
        client = chromadb.PersistentClient(
            path=str(ROOT / settings.chroma_persist_dir)
        )
        _collection = client.get_collection(settings.rag_collection)
        log.info(
            "ChromaDB collection '%s' loaded (%d docs).",
            settings.rag_collection,
            _collection.count(),
        )
        return _collection
    except Exception as exc:
        log.warning(
            "ChromaDB collection not available: %s. "
            "Run  python -m src.rag.embed_catalog  to build the index.",
            exc,
        )
        return None


def collection_ready() -> bool:
    """Return True if the ChromaDB collection exists and has documents."""
    col = _get_collection()
    return col is not None and col.count() > 0


def _embed_query(query: str) -> list[float]:
    """Embed a single query string using the same model as embed_catalog."""
    response = litellm.embedding(
        model=settings.embedding_model,
        input=[query],
        api_key=os.getenv("OPENROUTER_API_KEY"),
        api_base="https://openrouter.ai/api/v1",
    )
    return response["data"][0]["embedding"]


def retrieve(
    query: str,
    n_results: int | None = None,
) -> list[dict]:
    """
    Retrieve the most relevant knowledge-base chunks for a query.

    Args:
        query:     The user's question or intent.
        n_results: Number of chunks to return; defaults to settings.rag_top_k.

    Returns:
        A list of dicts, each with:
          - text     (str)   the chunk text
          - score    (float) cosine similarity, higher is more relevant
          - metadata (dict)  source_file, doc_type, title, category, etc.
        Returns an empty list if the collection is empty or retrieval fails.
    """
    if n_results is None:
        n_results = settings.rag_top_k

    col = _get_collection()
    if col is None or col.count() == 0:
        return []

    if not query or not query.strip():
        return []

    try:
        query_embedding = _embed_query(query.strip())
        results = col.query(
            query_embeddings=[query_embedding],
            n_results=min(n_results, col.count()),
            include=["documents", "distances", "metadatas"],
        )
    except Exception as exc:
        log.warning("Retrieval failed: %s", exc)
        return []

    # ChromaDB returns distances (lower = more similar) — convert to scores
    docs = results.get("documents", [[]])[0]
    dists = results.get("distances", [[]])[0]
    metas = results.get("metadatas", [[]])[0]

    output = []
    for text, dist, meta in zip(docs, dists, metas):
        # Cosine distance → similarity score in [0, 1]
        score = max(0.0, 1.0 - dist)
        if score >= MIN_SCORE:
            output.append({"text": text, "score": round(score, 3), "metadata": meta})

    return output
