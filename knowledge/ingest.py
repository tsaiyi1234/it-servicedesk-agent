"""Knowledge base ingestion pipeline."""

import asyncio
import logging
from pathlib import Path
from typing import Any

from config import get_settings
from knowledge.chunker import BaseChunker, get_chunker
from knowledge.embedder import get_embedder
from knowledge.vector_store import get_vector_store

logger = logging.getLogger(__name__)


class DocumentProcessor:
    """Process various document formats into text."""

    SUPPORTED_EXTENSIONS = {
        ".md": "markdown",
        ".txt": "text",
        ".pdf": "pdf",
        ".docx": "docx",
        ".html": "html",
        ".json": "json",
    }

    def __init__(self):
        self.settings = get_settings()

    def extract_text(self, file_path: Path) -> str:
        """Extract text from file based on extension."""
        suffix = file_path.suffix.lower()

        if suffix == ".md" or suffix == ".txt":
            return file_path.read_text(encoding="utf-8")

        elif suffix == ".pdf":
            return self._extract_pdf(file_path)

        elif suffix == ".docx":
            return self._extract_docx(file_path)

        elif suffix == ".html":
            return self._extract_html(file_path)

        elif suffix == ".json":
            return self._extract_json(file_path)

        else:
            logger.warning("Unsupported file type", extra={"file": str(file_path), "suffix": suffix})
            return ""

    def _extract_pdf(self, file_path: Path) -> str:
        """Extract text from PDF."""
        try:
            import pypdf

            reader = pypdf.PdfReader(file_path)
            text_parts = []
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)
            return "\n\n".join(text_parts)
        except ImportError:
            logger.error("pypdf not installed, cannot extract PDF")
            return ""
        except Exception:
            logger.exception("PDF extraction failed", extra={"file": str(file_path)})
            return ""

    def _extract_docx(self, file_path: Path) -> str:
        """Extract text from DOCX."""
        try:
            from docx import Document

            doc = Document(file_path)
            text_parts = []
            for para in doc.paragraphs:
                if para.text.strip():
                    text_parts.append(para.text)
            return "\n\n".join(text_parts)
        except ImportError:
            logger.error("python-docx not installed, cannot extract DOCX")
            return ""
        except Exception:
            logger.exception("DOCX extraction failed", extra={"file": str(file_path)})
            return ""

    def _extract_html(self, file_path: Path) -> str:
        """Extract text from HTML."""
        try:
            from bs4 import BeautifulSoup

            html = file_path.read_text(encoding="utf-8")
            soup = BeautifulSoup(html, "html.parser")

            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()

            return soup.get_text(separator="\n", strip=True)
        except ImportError:
            logger.error("beautifulsoup4 not installed, cannot extract HTML")
            return ""
        except Exception:
            logger.exception("HTML extraction failed", extra={"file": str(file_path)})
            return ""

    def _extract_json(self, file_path: Path) -> str:
        """Extract text from JSON (assumes content field or stringifies)."""
        import json

        try:
            data = json.loads(file_path.read_text(encoding="utf-8"))

            # If it's a list of objects with content field
            if isinstance(data, list):
                texts = []
                for item in data:
                    if isinstance(item, dict):
                        if "content" in item:
                            texts.append(str(item["content"]))
                        elif "text" in item:
                            texts.append(str(item["text"]))
                        else:
                            texts.append(json.dumps(item, ensure_ascii=False))
                    else:
                        texts.append(str(item))
                return "\n\n".join(texts)

            # Single object
            elif isinstance(data, dict):
                if "content" in data:
                    return str(data["content"])
                elif "text" in data:
                    return str(data["text"])
                else:
                    return json.dumps(data, ensure_ascii=False, indent=2)

            return json.dumps(data, ensure_ascii=False, indent=2)
        except Exception:
            logger.exception("JSON extraction failed", extra={"file": str(file_path)})
            return ""


class KnowledgeIngestionPipeline:
    """End-to-end knowledge base ingestion pipeline."""

    def __init__(self, chunker: BaseChunker | None = None, source_paths: list[str] | None = None):
        self.settings = get_settings()
        self.knowledge_settings = self.settings.knowledge
        self.processor = DocumentProcessor()
        self.chunker = chunker or get_chunker(
            strategy="markdown",
            chunk_size=self.knowledge_settings.chunk_size,
            chunk_overlap=self.knowledge_settings.chunk_overlap,
        )
        self.embedder = get_embedder()
        self.vector_store = get_vector_store()
        self.source_paths = source_paths or self.knowledge_settings.source_paths

    async def initialize(self) -> None:
        """Initialize vector store."""
        await self.vector_store.initialize()

    def discover_files(self) -> list[Path]:
        """Discover all supported files in source paths."""
        files = []
        for source_path in self.source_paths:
            path = Path(source_path)
            if not path.exists():
                logger.warning("Source path does not exist", extra={"path": str(source_path)})
                continue

            if path.is_file():
                if path.suffix.lower() in self.knowledge_settings.supported_extensions:
                    files.append(path)
            else:
                for ext in self.knowledge_settings.supported_extensions:
                    files.extend(path.rglob(f"*{ext}"))

        logger.info("Discovered files", count=len(files))
        return files

    def process_file(self, file_path: Path) -> list[dict[str, Any]]:
        """Process a single file into chunks with metadata."""
        logger.debug("Processing file", extra={"file": str(file_path)})

        # Extract text
        text = self.processor.extract_text(file_path)
        if not text.strip():
            logger.warning("No text extracted", extra={"file": str(file_path)})
            return []

        # Determine category from path
        relative_parts = file_path.parts
        category = "general"
        if len(relative_parts) > 1:
            category = relative_parts[-2]  # Parent folder as category

        # Base metadata
        base_metadata = {
            "source_file": str(file_path),
            "source_name": file_path.name,
            "category": category,
            "file_type": file_path.suffix.lower(),
        }

        # Chunk text
        chunks = self.chunker.chunk(text, base_metadata)

        # Convert to document format
        documents = []
        for i, chunk in enumerate(chunks):
            doc = {
                "id": f"{file_path.stem}_{i}",
                "content": chunk.content,
                "title": f"{file_path.stem} - Part {i + 1}",
                "metadata": chunk.metadata,
            }
            documents.append(doc)

        return documents

    async def embed_documents(self, documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Generate embeddings for documents."""
        texts = [doc["content"] for doc in documents]
        embeddings = self.embedder.embed_batch(texts)

        for doc, embedding in zip(documents, embeddings):
            doc["embedding"] = embedding

        return documents

    async def ingest_file(self, file_path: Path) -> int:
        """Process and ingest a single file."""
        documents = self.process_file(file_path)
        if not documents:
            return 0

        documents = await self.embed_documents(documents)
        added = await self.vector_store.add_documents(documents)
        return added

    async def run(self, force_reset: bool = False) -> dict[str, Any]:
        """Run full ingestion pipeline."""
        logger.info("Starting knowledge ingestion pipeline")

        if force_reset:
            await self.vector_store.reset()

        await self.initialize()

        files = self.discover_files()
        if not files:
            logger.warning("No files to ingest")
            return {"total_files": 0, "total_chunks": 0, "errors": []}

        total_chunks = 0
        errors = []

        # Process files in batches
        batch_size = self.knowledge_settings.batch_size

        for i in range(0, len(files), batch_size):
            batch = files[i : i + batch_size]
            logger.info("Processing batch", extra={"batch": i // batch_size + 1, "files": len(batch)})

            for file_path in batch:
                try:
                    chunks_added = await self.ingest_file(file_path)
                    total_chunks += chunks_added
                except Exception as e:
                    error_msg = f"Failed to ingest {file_path}: {e}"
                    logger.exception(f"Failed to ingest {file_path}: {e}", extra={"file": str(file_path)})
                    errors.append(error_msg)

        stats = await self.vector_store.get_stats()

        result = {
            "total_files": len(files),
            "total_chunks": total_chunks,
            "errors": errors,
            "stats": stats,
        }

        logger.info("Ingestion complete", extra=result)
        return result


async def main():
    """CLI entry point for ingestion."""
    import argparse

    parser = argparse.ArgumentParser(description="Knowledge Base Ingestion")
    parser.add_argument("--reset", action="store_true", help="Reset collection before ingestion")
    parser.add_argument(
        "--source", action="append", help="Source path (can be used multiple times)"
    )
    parser.add_argument("--chunk-size", type=int, default=1000, help="Chunk size")
    parser.add_argument("--chunk-overlap", type=int, default=200, help="Chunk overlap")
    parser.add_argument("--log-level", default="INFO", help="Log level")

    args = parser.parse_args()

    # Setup logging
    logging.basicConfig(
        level=args.log_level, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Override source paths if provided
    source_paths = args.source if args.source else None

    # Create custom chunker
    chunker = get_chunker(
        strategy="markdown", chunk_size=args.chunk_size, chunk_overlap=args.chunk_overlap
    )

    pipeline = KnowledgeIngestionPipeline(chunker=chunker, source_paths=source_paths)
    result = await pipeline.run(force_reset=args.reset)

    print(f"\n{'=' * 50}")
    print("INGESTION COMPLETE")
    print(f"{'=' * 50}")
    print(f"Files processed: {result['total_files']}")
    print(f"Chunks created:  {result['total_chunks']}")
    print(f"Errors:          {len(result['errors'])}")
    if result["errors"]:
        for err in result["errors"]:
            print(f"  - {err}")
    print(f"Total documents: {result['stats']['total_documents']}")


if __name__ == "__main__":
    asyncio.run(main())
