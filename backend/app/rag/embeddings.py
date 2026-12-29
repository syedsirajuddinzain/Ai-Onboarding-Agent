"""
Local, free embedding generation.

Primary path: sentence-transformers (`all-MiniLM-L6-v2` by default, 384
dims), fully offline once the model is downloaded once. This is the
supported, intended path — see README for the one-time model download.

Fallback path: if sentence-transformers / its model weights aren't
available (e.g. no internet on first run, or a constrained CI/sandbox
environment), we fall back to a deterministic hashing-based embedder so
retrieval still functions end-to-end for development and testing. This is
NOT semantically meaningful the way a real embedding model is — it is a
degraded-mode fallback, not a production embedding strategy — and the app
logs a clear warning whenever it's in use.
"""
import hashlib
import logging
import math

import numpy as np

from app.config import get_settings

settings = get_settings()
logger = logging.getLogger("app.rag.embeddings")


class EmbeddingProvider:
    def embed(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]


class SentenceTransformerEmbedder(EmbeddingProvider):
    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer  # imported lazily

        self.model = SentenceTransformer(model_name)

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = self.model.encode(texts, normalize_embeddings=True)
        return [v.tolist() for v in vectors]


class DeterministicFallbackEmbedder(EmbeddingProvider):
    """Hashing-trick embedder: tokens -> fixed-size vector via hashed
    buckets, L2-normalized. Deterministic, dependency-free, and gives
    "same words -> similar vectors" which is enough to demonstrate a real
    end-to-end retrieval pipeline (chunking -> embed -> pgvector search ->
    citation) without needing model downloads.

    To make keyword-driven matching actually usable (real embedding
    models handle "leave" vs "leaves" via subword tokenization; this
    fallback needs a cheap substitute), we: lowercase, strip stopwords,
    apply a minimal suffix stripper, and hash both unigrams and bigrams
    so short phrases like "casual leave" contribute a distinct signal.
    """

    _STOPWORDS = {
        "a", "an", "the", "is", "are", "was", "were", "be", "been", "am",
        "do", "does", "did", "i", "you", "your", "my", "me", "we", "our",
        "it", "its", "this", "that", "these", "those", "to", "of", "in",
        "on", "for", "and", "or", "but", "with", "as", "at", "by", "from",
        "get", "gets", "getting", "how", "what", "when", "where", "who",
        "many", "much", "can", "could", "should", "would", "will", "please",
    }

    def __init__(self, dim: int):
        self.dim = dim

    def _normalize_token(self, token: str) -> str:
        token = "".join(c for c in token.lower() if c.isalnum())
        if len(token) > 4:
            # Simple, order-sensitive suffix stripping. Only strips a
            # single trailing "s" (not "es"/"ies") so that "leaves" and
            # "leave" -- or "policies" and "policy" via the ies rule --
            # actually converge to the same stem instead of diverging
            # (an earlier version stripped "es" from "leaves" -> "leav",
            # which no longer matched "leave" in the source text at all).
            if token.endswith("ies"):
                token = token[:-3] + "y"
            elif token.endswith("ing") and len(token) > 6:
                token = token[:-3]
            elif token.endswith("s") and not token.endswith("ss"):
                token = token[:-1]
        return token

    def _tokens(self, text: str) -> list[str]:
        raw = [t for t in text.split() if any(c.isalnum() for c in t)]
        normalized = [self._normalize_token(t) for t in raw]
        return [t for t in normalized if t and t not in self._STOPWORDS]

    def _embed_one(self, text: str) -> list[float]:
        vec = np.zeros(self.dim, dtype=np.float64)
        tokens = self._tokens(text)
        # Unigrams (weight 1.0) + bigrams (weight 1.5, catches phrases
        # like "casual leave" / "pull request").
        grams = [(t, 1.0) for t in tokens]
        grams += [(f"{a}_{b}", 1.5) for a, b in zip(tokens, tokens[1:])]

        for gram, weight in grams:
            h = int(hashlib.md5(gram.encode("utf-8")).hexdigest(), 16)
            idx = h % self.dim
            # No sign cancellation: for a small, keyword-driven fallback
            # embedder, a signed hash trick destructively interferes on
            # collisions and hurts recall more than the collisions
            # themselves would. Plain non-negative counts behave like a
            # (lossy) bag-of-words vector, which is what we actually want
            # here as a keyword-overlap proxy.
            vec[idx] += weight

        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        return vec.tolist()

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]


_provider: EmbeddingProvider | None = None
_provider_lock = __import__("threading").Lock()


def _is_low_memory_container() -> bool:
    """Detect constrained cloud containers (e.g. Render 512MB Free Tier) so PyTorch OOM kills are avoided."""
    import os
    if os.environ.get("RENDER"):
        return True
    for cgroup_file in (
        "/sys/fs/cgroup/memory.max",
        "/sys/fs/cgroup/memory/memory.limit_in_bytes",
    ):
        try:
            with open(cgroup_file, "r", encoding="utf-8") as f:
                raw = f.read().strip()
            if raw.isdigit():
                mb = int(raw) / (1024 * 1024)
                if 0 < mb < 1100:
                    return True
        except OSError:
            pass
    return False


def embedding_backend_name() -> str:
    """Return active backend name without forcing a cold PyTorch model load on health checks."""
    if _provider is not None:
        return "sentence-transformers" if isinstance(_provider, SentenceTransformerEmbedder) else "lightweight-hash"
    mode = (settings.EMBEDDING_BACKEND or "auto").strip().lower()
    if mode == "lightweight" or (mode == "auto" and _is_low_memory_container()):
        return "lightweight-hash"
    return "sentence-transformers (warming)"


def expected_embedding_signature() -> str:
    """Compute target embedding signature without loading heavy PyTorch weights eagerly."""
    mode = (settings.EMBEDDING_BACKEND or "auto").strip().lower()
    if mode == "lightweight" or (mode == "auto" and _is_low_memory_container()):
        return f"hash:{settings.EMBEDDING_DIM}"
    if _provider is not None and not isinstance(_provider, SentenceTransformerEmbedder):
        return f"hash:{settings.EMBEDDING_DIM}"
    return f"st:{settings.EMBEDDING_MODEL}"


def embedding_signature() -> str:
    provider = get_embedding_provider()
    if isinstance(provider, SentenceTransformerEmbedder):
        return f"st:{settings.EMBEDDING_MODEL}"
    return f"hash:{settings.EMBEDDING_DIM}"


def get_embedding_provider() -> EmbeddingProvider:
    global _provider
    if _provider is not None:
        return _provider

    with _provider_lock:
        if _provider is not None:
            return _provider

        mode = (settings.EMBEDDING_BACKEND or "auto").strip().lower()
        if mode == "lightweight" or (mode == "auto" and _is_low_memory_container()):
            logger.info("Using lightweight DeterministicFallbackEmbedder (low-memory cloud mode)")
            _provider = DeterministicFallbackEmbedder(settings.EMBEDDING_DIM)
            return _provider

        try:
            _provider = SentenceTransformerEmbedder(settings.EMBEDDING_MODEL)
            logger.info("Using SentenceTransformerEmbedder(%s)", settings.EMBEDDING_MODEL)
        except Exception as exc:  # noqa: BLE001 - deliberately broad: any load failure -> fallback
            logger.warning(
                "sentence-transformers unavailable (%s). Falling back to the deterministic "
                "hashing embedder.",
                exc,
            )
            _provider = DeterministicFallbackEmbedder(settings.EMBEDDING_DIM)
        return _provider
