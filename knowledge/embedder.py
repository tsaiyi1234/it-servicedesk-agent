"""Text embedding utilities using Vertex AI or Sentence Transformers."""

import logging
from typing import Any

from config import get_settings

logger = logging.getLogger(__name__)


class Embedder:
    """Unified interface for text embeddings."""

    def __init__(self):
        self.settings = get_settings()
        self._model = None
        self._use_vertex = False

    def _init_model(self):
        """Lazy initialization of embedding model."""
        if self._model is None:
            try:
                # Try Vertex AI first
                from vertexai.language_models import TextEmbeddingModel

                self._model = TextEmbeddingModel.from_pretrained(
                    self.settings.vertex_ai.embedding_model
                )
                self._use_vertex = True
                logger.info(
                    "Using Vertex AI embeddings", model=self.settings.vertex_ai.embedding_model
                )
            except Exception as e:
                logger.warning(
                    "Vertex AI embedding not available, falling back to SentenceTransformers",
                    error=str(e),
                )
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(self.settings.vertex_ai.embedding_model)
                self._use_vertex = False
                logger.info(
                    "Using SentenceTransformers embeddings",
                    model=self.settings.vertex_ai.embedding_model,
                )

    def embed_text(self, text: str) -> list[float]:
        """Embed a single text."""
        self._init_model()

        if self._use_vertex:
            embeddings = self._model.get_embeddings([text])
            return embeddings[0].values
        else:
            return self._model.encode(text).tolist()

    def embed_batch(self, texts: list[str], batch_size: int = 100) -> list[list[float]]:
        """Embed multiple texts in batches."""
        self._init_model()

        if not texts:
            return []

        all_embeddings = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]

            if self._use_vertex:
                embeddings = self._model.get_embeddings(batch)
                batch_embeddings = [e.values for e in embeddings]
            else:
                batch_embeddings = self._model.encode(batch).tolist()

            all_embeddings.extend(batch_embeddings)

            if i + batch_size < len(texts):
                logger.debug(
                    "Embedded batch",
                    batch=i // batch_size + 1,
                    total=(len(texts) + batch_size - 1) // batch_size,
                )

        return all_embeddings

    def embed_documents(self, documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Embed documents with content field."""
        texts = [doc.get("content", "") for doc in documents]
        embeddings = self.embed_batch(texts)

        for doc, embedding in zip(documents, embeddings):
            doc["embedding"] = embedding

        return documents

    def similarity(self, embedding1: list[float], embedding2: list[float]) -> float:
        """Calculate cosine similarity between two embeddings."""
        import numpy as np

        vec1 = np.array(embedding1)
        vec2 = np.array(embedding2)

        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return float(dot_product / (norm1 * norm2))


# Singleton
_embedder: Embedder | None = None


def get_embedder() -> Embedder:
    """Get or create embedder singleton."""
    global _embedder
    if _embedder is None:
        _embedder = Embedder()
    return _embedder


# Convenience functions
async def embed_text(text: str) -> list[float]:
    """Embed a single text (async wrapper)."""
    return get_embedder().embed_text(text)


async def embed_batch(texts: list[str]) -> list[list[float]]:
    """Embed multiple texts (async wrapper)."""
    return get_embedder().embed_batch(texts)
