"""
embed_catalog.py — Index the eComBot knowledge base into ChromaDB (Day 05-06)
------------------------------------------------------------------------------
Reads data/products.json and data/faq.json, embeds every document, and
upserts them into a persistent ChromaDB collection.

This script is run ONCE (or whenever the knowledge base changes):
    python -m src.rag.embed_catalog

The collection is stored on disk in CHROMA_PERSIST_DIR (.chroma_store by
default) and reused by retriever.py without re-embedding every run.

Design notes:
  - Same embedding model as retriever so distances are comparable.
  - Each chunk carries metadata (source_file, doc_type, category, title)
    for traceability back to the source document.
  - The collection is rebuilt cleanly on re-run (upsert = idempotent).
"""

import json
import logging
import os
import pathlib
import sys
import textwrap

# ── Path bootstrap ─────────────────────────────────────────────────────────
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv()

import litellm
litellm.suppress_debug_info = True

from src.config.settings import settings

log = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

DATA_DIR = ROOT / "data"

# ── Chunking ───────────────────────────────────────────────────────────────
CHUNK_SIZE = 400      # characters per chunk
CHUNK_OVERLAP = 80    # overlap to preserve context across boundaries


def _chunk_text(text: str) -> list[str]:
    """
    Split text into overlapping chunks of approximately CHUNK_SIZE characters.
    Tries to break at sentence boundaries to keep chunks readable.
    """
    if len(text) <= CHUNK_SIZE:
        return [text.strip()]

    chunks: list[str] = []
    sentences = text.replace("\n", " ").split(". ")
    current = ""
    for sentence in sentences:
        candidate = (current + ". " + sentence).strip() if current else sentence
        if len(candidate) <= CHUNK_SIZE:
            current = candidate
        else:
            if current:
                chunks.append(current.strip())
            # Carry overlap into next chunk
            overlap_start = max(0, len(current) - CHUNK_OVERLAP)
            current = current[overlap_start:].strip() + " " + sentence
    if current.strip():
        chunks.append(current.strip())
    return chunks or [text[:CHUNK_SIZE]]


# ── Embedding ──────────────────────────────────────────────────────────────

def _embed(texts: list[str]) -> list[list[float]]:
    """Embed a list of texts using LiteLLM → OpenRouter."""
    response = litellm.embedding(
        model=settings.embedding_model,
        input=texts,
        api_key=os.getenv("OPENROUTER_API_KEY"),
        api_base="https://openrouter.ai/api/v1",
    )
    return [item["embedding"] for item in response["data"]]


# ── Main indexing routine ──────────────────────────────────────────────────

def build_index() -> int:
    """
    Load all source documents, chunk them, embed, and upsert into ChromaDB.
    Returns the total number of chunks indexed.
    """
    import chromadb

    client = chromadb.PersistentClient(path=str(ROOT / settings.chroma_persist_dir))
    # Delete and recreate to ensure a clean rebuild
    try:
        client.delete_collection(settings.rag_collection)
        log.info("Existing collection '%s' deleted for rebuild.", settings.rag_collection)
    except Exception:
        pass
    collection = client.create_collection(settings.rag_collection)
    log.info("Collection '%s' created.", settings.rag_collection)

    sources = [
        (DATA_DIR / "products.json", "product"),
        (DATA_DIR / "faq.json", "faq"),
    ]

    total = 0
    for path, doc_type in sources:
        if not path.exists():
            log.warning("Source file not found: %s — skipping.", path)
            continue

        docs: list[dict] = json.loads(path.read_text(encoding="utf-8"))
        log.info("Indexing %d documents from %s …", len(docs), path.name)

        for doc in docs:
            chunks = _chunk_text(doc["content"])
            embeddings = _embed(chunks)
            ids = [f"{doc['id']}-chunk-{i}" for i in range(len(chunks))]
            metadatas = [
                {
                    "source_file": path.name,
                    "doc_type": doc_type,
                    "document_id": doc["id"],
                    "title": doc.get("title", ""),
                    "category": doc.get("category", ""),
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                }
                for i in range(len(chunks))
            ]
            collection.upsert(
                ids=ids,
                embeddings=embeddings,
                documents=chunks,
                metadatas=metadatas,
            )
            log.info("  %s → %d chunk(s)", doc["id"], len(chunks))
            total += len(chunks)

    log.info("Index complete: %d total chunks in '%s'.", total, settings.rag_collection)
    return total


if __name__ == "__main__":
    if not os.getenv("OPENROUTER_API_KEY"):
        print(
            "\n[ERROR] OPENROUTER_API_KEY is not set.\n"
            "Add it to your .env file before running the embed script.\n"
        )
        sys.exit(1)
    build_index()
