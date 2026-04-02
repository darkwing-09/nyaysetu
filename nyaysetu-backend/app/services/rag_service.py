"""
NyayaSetu RAG Service — FAISS-based retrieval over legal corpus.
Uses sentence-transformers for local embeddings (no API key needed for retrieval).
"""
import json
import os
import logging
import numpy as np

logger = logging.getLogger(__name__)

# Lazy-loaded globals
_index = None
_corpus_docs = None
_model = None

CORPUS_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "corpus", "legal_corpus.json")
INDEX_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "corpus", "legal.index")
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"  # Small, fast, 384-dim


def _load_model():
    """Lazy-load the sentence transformer model."""
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        logger.info(f"Loading embedding model: {EMBEDDING_MODEL_NAME}")
        _model = SentenceTransformer(EMBEDDING_MODEL_NAME)
        logger.info("Embedding model loaded.")
    return _model


def _load_corpus() -> list[dict]:
    """Load the legal corpus JSON."""
    global _corpus_docs
    if _corpus_docs is None:
        abs_path = os.path.abspath(CORPUS_PATH)
        with open(abs_path, "r") as f:
            _corpus_docs = json.load(f)
        logger.info(f"Loaded {len(_corpus_docs)} corpus documents from {abs_path}")
    return _corpus_docs


def _build_or_load_index():
    """Build FAISS index from corpus, or load from disk if exists."""
    global _index
    import faiss

    if _index is not None:
        return _index

    abs_index_path = os.path.abspath(INDEX_PATH)
    corpus = _load_corpus()

    if os.path.exists(abs_index_path):
        logger.info(f"Loading FAISS index from {abs_index_path}")
        _index = faiss.read_index(abs_index_path)
        return _index

    # Build index fresh
    logger.info("Building FAISS index from corpus...")
    model = _load_model()
    texts = [doc["content"] for doc in corpus]
    embeddings = model.encode(texts, show_progress_bar=False, normalize_embeddings=True)
    embeddings = np.array(embeddings, dtype=np.float32)

    dimension = embeddings.shape[1]
    _index = faiss.IndexFlatIP(dimension)  # Inner product (cosine sim on normalized vectors)
    _index.add(embeddings)

    # Save to disk
    faiss.write_index(_index, abs_index_path)
    logger.info(f"FAISS index built and saved: {_index.ntotal} vectors, dim={dimension}")

    return _index


def retrieve(query: str, top_k: int = 3) -> list[dict]:
    """
    Retrieve the top-k most relevant documents from the legal corpus.
    Returns list of dicts with 'title', 'content', 'section', 'score'.
    """
    try:
        model = _load_model()
        index = _build_or_load_index()
        corpus = _load_corpus()

        query_embedding = model.encode([query], normalize_embeddings=True)
        query_embedding = np.array(query_embedding, dtype=np.float32)

        scores, indices = index.search(query_embedding, top_k)

        results = []
        for i, idx in enumerate(indices[0]):
            if idx < len(corpus) and idx >= 0:
                doc = corpus[idx]
                results.append({
                    "title": doc["title"],
                    "content": doc["content"],
                    "section": doc["section"],
                    "category": doc.get("category", ""),
                    "score": float(scores[0][i])
                })

        return results

    except Exception as e:
        logger.error(f"RAG retrieval failed: {e}")
        return []
