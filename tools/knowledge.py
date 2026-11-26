"""Knowledge base RAG tools using ChromaDB."""

import logging
import time
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings
from sentence_transformers import SentenceTransformer

from config import (
    KnowledgeSearchParams,
    KnowledgeSearchResponse,
    KnowledgeSearchResult,
    ToolResult,
    get_settings,
)

logger = logging.getLogger(__name__)


class KnowledgeBase:
    """RAG knowledge base using ChromaDB and sentence transformers."""

    def __init__(self):
        self.settings = get_settings()
        self.chroma_settings = self.settings.chromadb
        self.knowledge_settings = self.settings.knowledge
        self._client = None
        self._collection = None
        self._embedder = None

    @property
    def client(self):
        if self._client is None:
            self._client = chromadb.PersistentClient(
                path=self.chroma_settings.persist_directory,
                settings=ChromaSettings(
                    anonymized_telemetry=self.chroma_settings.anonymized_telemetry,
                    allow_reset=True,
                ),
            )
        return self._client

    @property
    def embedder(self):
        if self._embedder is None:
            self._embedder = SentenceTransformer(self.settings.vertex_ai.embedding_model)
        return self._embedder

    def initialize(self):
        self._collection = self.client.get_or_create_collection(
            name=self.chroma_settings.collection_name,
            metadata={"hnsw:space": self.chroma_settings.distance_metric},
        )
        logger.info("Knowledge base initialized", extra={"collection": self.chroma_settings.collection_name})

    def search(self, params):
        start_time = time.time()
        if self._collection is None:
            self.initialize()
        query_embedding = self.embedder.encode(params.query).tolist()
        where_filter = {}
        if params.category:
            where_filter["category"] = params.category
        if params.subcategory:
            where_filter["subcategory"] = params.subcategory
        if params.tags:
            where_filter["tags"] = {"$in": params.tags}
        results = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=params.top_k,
            where=where_filter if where_filter else None,
            include=["documents", "metadatas", "distances"]
        )
        search_results = []
        if results["documents"] and results["documents"][0]:
            for i, (doc, metadata, distance) in enumerate(zip(
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0],
                strict=False,
            )):
                score = 1.0 - distance
                if score < params.similarity_threshold:
                    continue
                from config.schemas import KnowledgeDocument
                # Convert tags string back to list
                tags_str = metadata.get("tags", "")
                tags_list = [t.strip() for t in tags_str.split(",") if t.strip()] if tags_str else []
                
                document = KnowledgeDocument(
                    id=metadata.get("id", f"doc_{i}"),
                    title=metadata.get("title", "Untitled"),
                    content=doc,
                    category=metadata.get("category", "general"),
                    subcategory=metadata.get("subcategory"),
                    tags=tags_list,
                    source_url=metadata.get("source_url"),
                    source_type=metadata.get("source_type", "manual"),
                    author=metadata.get("author"),
                    metadata=metadata,
                )
                search_results.append(
                    KnowledgeSearchResult(
                        document=document,
                        score=score,
                        matched_chunks=[doc],
                    )
                )
        search_time_ms = (time.time() - start_time) * 1000
        return KnowledgeSearchResponse(
            results=search_results,
            total_found=len(search_results),
            query=params.query,
            search_time_ms=search_time_ms,
        )

    def get_document(self, doc_id):
        if self._collection is None:
            self.initialize()
        results = self._collection.get(
            ids=[doc_id],
            include=["documents", "metadatas"]
        )
        if not results["documents"] or not results["documents"][0]:
            return ToolResult(success=False, error=f"Document {doc_id} not found")
        from config.schemas import KnowledgeDocument
        metadata = results["metadatas"][0]
        document = KnowledgeDocument(
            id=metadata.get("id", doc_id),
            title=metadata.get("title", "Untitled"),
            content=results["documents"][0],
            category=metadata.get("category", "general"),
            subcategory=metadata.get("subcategory"),
            tags=metadata.get("tags", []),
            source_url=metadata.get("source_url"),
            source_type=metadata.get("source_type", "manual"),
            author=metadata.get("author"),
            metadata=metadata,
        )
        return ToolResult(success=True, data=document.model_dump(mode="json"))

    def list_categories(self):
        if self._collection is None:
            self.initialize()
        results = self._collection.get(include=["metadatas"])
        categories = set()
        subcategories = set()
        for metadata in results["metadatas"]:
            if metadata.get("category"):
                categories.add(metadata["category"])
            if metadata.get("subcategory"):
                subcategories.add(metadata["subcategory"])
        return ToolResult(
            success=True,
            data={
                "categories": sorted(categories),
                "subcategories": sorted(subcategories),
            },
        )

    def add_documents(self, documents):
        if self._collection is None:
            self.initialize()
        if not documents:
            return ToolResult(success=True, data={"added": 0})
        ids = [doc.get("id", f"doc_{i}") for i, doc in enumerate(documents)]
        texts = [doc["content"] for doc in documents]
        metadatas = [
            {
                "id": doc.get("id", f"doc_{i}"),
                "title": doc.get("title", "Untitled"),
                "category": doc.get("category", "general"),
                "subcategory": doc.get("subcategory") or "",
                "tags": doc.get("tags", "") or "",
                "source_url": doc.get("source_url") or "",
                "source_type": doc.get("source_type", "manual"),
                "author": doc.get("author") or "",
            }
            for i, doc in enumerate(documents)
        ]
        embeddings = self.embedder.encode(texts).tolist()
        self._collection.add(
            ids=ids,
            documents=texts,
            metadatas=metadatas,
            embeddings=embeddings,
        )
        logger.info("Documents added to knowledge base", extra={"count": len(documents)})
        return ToolResult(success=True, data={"added": len(documents)})


_knowledge_base = None

def get_knowledge_base():
    global _knowledge_base
    if _knowledge_base is None:
        _knowledge_base = KnowledgeBase()
    return _knowledge_base

async def search_knowledge_tool(query, category=None, subcategory=None, tags=None, top_k=5, similarity_threshold=0.7):
    kb = get_knowledge_base()
    params = KnowledgeSearchParams(query=query, category=category, subcategory=subcategory, tags=tags, top_k=top_k, similarity_threshold=similarity_threshold)
    result = kb.search(params)
    return ToolResult(success=True, data=result.model_dump(mode="json")).model_dump(mode="json")

async def get_knowledge_document_tool(doc_id):
    kb = get_knowledge_base()
    result = kb.get_document(doc_id)
    return result.model_dump(mode="json")

async def list_knowledge_categories_tool():
    kb = get_knowledge_base()
    result = kb.list_categories()
    return result.model_dump(mode="json")

KNOWLEDGE_TOOLS = [search_knowledge_tool, get_knowledge_document_tool, list_knowledge_categories_tool]