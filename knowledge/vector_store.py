"""ChromaDB vector store wrapper for knowledge base."""

import logging
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings

from config import get_settings
from knowledge.embedder import get_embedder

logger = logging.getLogger(__name__)


class VectorStore:
    """ChromaDB vector store for knowledge base."""

    def __init__(self):
        self.settings = get_settings()
        self.chroma_settings = self.settings.chromadb
        self._client: chromadb.AsyncClient | None = None
        self._collection = None
        self._embedder = get_embedder()

    @property
    def client(self) -> chromadb.AsyncClient:
        """Lazy initialization of ChromaDB client."""
        if self._client is None:
            self._client = chromadb.AsyncClient(
                path=self.chroma_settings.persist_directory,
                settings=ChromaSettings(
                    anonymized_telemetry=self.chroma_settings.anonymized_telemetry, allow_reset=True
                ),
            )
        return self._client

    async def initialize(self) -> None:
        """Initialize or get collection."""
        self._collection = await self.client.get_or_create_collection(
            name=self.chroma_settings.collection_name,
            metadata={"hnsw:space": self.chroma_settings.distance_metric},
        )
        count = await self._collection.count()
        logger.info(
            "Vector store initialized", collection=self.chroma_settings.collection_name, count=count
        )

    async def add_documents(self, documents: list[dict[str, Any]]) -> int:
        """Add documents to the vector store."""
        if self._collection is None:
            await self.initialize()

        if not documents:
            return 0

        # Prepare data
        ids = []
        texts = []
        metadatas = []
        embeddings = []

        for doc in documents:
            doc_id = doc.get("id") or doc.get("doc_id")
            if not doc_id:
                import uuid

                doc_id = str(uuid.uuid4())

            ids.append(doc_id)
            texts.append(doc.get("content", ""))
            embeddings.append(
                doc.get("embedding") or self._embedder.embed_text(doc.get("content", ""))
            )

            metadata = {
                "id": doc_id,
                "title": doc.get("title", "Untitled"),
                "category": doc.get("category", "general"),
                "subcategory": doc.get("subcategory"),
                "tags": doc.get("tags", []),
                "source_url": doc.get("source_url"),
                "source_type": doc.get("source_type", "manual"),
                "author": doc.get("author"),
                **doc.get("metadata", {}),
            }
            metadatas.append(metadata)

        # Add in batches
        batch_size = 100
        total_added = 0

        for i in range(0, len(ids), batch_size):
            batch_ids = ids[i : i + batch_size]
            batch_texts = texts[i : i + batch_size]
            batch_metadatas = metadatas[i : i + batch_size]
            batch_embeddings = embeddings[i : i + batch_size]

            await self._collection.add(
                ids=batch_ids,
                documents=batch_texts,
                metadatas=batch_metadatas,
                embeddings=batch_embeddings,
            )
            total_added += len(batch_ids)
            logger.debug("Added batch", batch=i // batch_size + 1, size=len(batch_ids))

        logger.info("Documents added to vector store", count=total_added)
        return total_added

    async def search(
        self,
        query: str,
        top_k: int = 5,
        where: dict[str, Any] | None = None,
        where_document: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Semantic search with optional metadata filtering."""
        if self._collection is None:
            await self.initialize()

        # Generate query embedding
        query_embedding = self._embedder.embed_text(query)

        results = await self._collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where,
            where_document=where_document,
            include=["documents", "metadatas", "distances"],
        )

        formatted_results = []
        if results["documents"] and results["documents"][0]:
            for doc, metadata, distance in zip(
                results["documents"][0], results["metadatas"][0], results["distances"][0]
            ):
                # Convert distance to similarity (cosine: 1 - distance)
                similarity = 1.0 - distance
                formatted_results.append(
                    {
                        "content": doc,
                        "metadata": metadata,
                        "similarity": similarity,
                        "distance": distance,
                    }
                )

        return formatted_results

    async def get_document(self, doc_id: str) -> dict[str, Any] | None:
        """Get document by ID."""
        if self._collection is None:
            await self.initialize()

        results = await self._collection.get(ids=[doc_id], include=["documents", "metadatas"])

        if not results["documents"] or not results["documents"][0]:
            return None

        return {"content": results["documents"][0], "metadata": results["metadatas"][0]}

    async def delete_documents(self, ids: list[str]) -> int:
        """Delete documents by IDs."""
        if self._collection is None:
            await self.initialize()

        await self._collection.delete(ids=ids)
        logger.info("Documents deleted", count=len(ids))
        return len(ids)

    async def list_categories(self) -> dict[str, list[str]]:
        """List all unique categories and subcategories."""
        if self._collection is None:
            await self.initialize()

        results = await self._collection.get(include=["metadatas"])
        categories = set()
        subcategories = set()

        for metadata in results["metadatas"]:
            if metadata.get("category"):
                categories.add(metadata["category"])
            if metadata.get("subcategory"):
                subcategories.add(metadata["subcategory"])

        return {"categories": sorted(categories), "subcategories": sorted(subcategories)}

    async def get_stats(self) -> dict[str, Any]:
        """Get collection statistics."""
        if self._collection is None:
            await self.initialize()

        count = await self._collection.count()
        categories = await self.list_categories()

        return {
            "total_documents": count,
            "categories": categories["categories"],
            "subcategories": categories["subcategories"],
            "collection_name": self.chroma_settings.collection_name,
        }

    async def reset(self) -> None:
        """Reset the entire collection."""
        try:
            await self.client.delete_collection(self.chroma_settings.collection_name)
        except Exception:
            pass  # Collection might not exist

        self._collection = None
        await self.initialize()
        logger.warning("Vector store collection reset")


# Singleton
_vector_store: VectorStore | None = None


def get_vector_store() -> VectorStore:
    """Get or create vector store singleton."""
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStore()
    return _vector_store
