"""Document chunking strategies for knowledge ingestion."""

import re
from dataclasses import dataclass
from typing import Any


@dataclass
class Chunk:
    """Represents a document chunk."""

    content: str
    metadata: dict[str, Any]
    start_char: int
    end_char: int


class BaseChunker:
    """Base class for document chunkers."""

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk(self, text: str, metadata: dict[str, Any] | None = None) -> list[Chunk]:
        """Chunk text into pieces. Override in subclasses."""
        raise NotImplementedError


class RecursiveCharacterChunker(BaseChunker):
    """Recursive character-based chunking with separators."""

    def __init__(
        self, chunk_size: int = 1000, chunk_overlap: int = 200, separators: list[str] | None = None
    ):
        super().__init__(chunk_size, chunk_overlap)
        self.separators = separators or [
            "\n\n",  # Paragraphs
            "\n",  # Lines
            "。",  # Chinese period
            "！",  # Chinese exclamation
            "？",  # Chinese question
            ". ",  # English period
            "! ",  # English exclamation
            "? ",  # English question
            "; ",  # Semicolon
            ", ",  # Comma
            " ",  # Space
            "",  # Character
        ]

    def chunk(self, text: str, metadata: dict[str, Any] | None = None) -> list[Chunk]:
        """Recursively split text by separators."""
        if not text.strip():
            return []

        metadata = metadata or {}
        chunks = self._split_text(text, self.separators)
        return self._create_chunks(chunks, metadata)

    def _split_text(self, text: str, separators: list[str]) -> list[str]:
        """Recursively split text by separators."""
        if not separators:
            return [
                text[i : i + self.chunk_size]
                for i in range(0, len(text), self.chunk_size - self.chunk_overlap)
            ]

        separator = separators[0]
        remaining_separators = separators[1:]

        if separator == "":
            return [
                text[i : i + self.chunk_size]
                for i in range(0, len(text), self.chunk_size - self.chunk_overlap)
            ]

        splits = text.split(separator)
        chunks = []
        current_chunk = ""

        for split in splits:
            # Add separator back except for last split
            if split != splits[-1]:
                split_with_sep = split + separator
            else:
                split_with_sep = split

            if len(current_chunk) + len(split_with_sep) <= self.chunk_size:
                current_chunk += split_with_sep
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = split_with_sep

        if current_chunk:
            chunks.append(current_chunk.strip())

        # Recursively split oversized chunks
        final_chunks = []
        for chunk in chunks:
            if len(chunk) > self.chunk_size:
                final_chunks.extend(self._split_text(chunk, remaining_separators))
            else:
                final_chunks.append(chunk)

        return final_chunks

    def _create_chunks(self, texts: list[str], metadata: dict[str, Any]) -> list[Chunk]:
        """Create Chunk objects with position tracking."""
        chunks = []
        char_offset = 0

        for text in texts:
            if not text.strip():
                continue

            chunk = Chunk(
                content=text.strip(),
                metadata=metadata.copy(),
                start_char=char_offset,
                end_char=char_offset + len(text),
            )
            chunks.append(chunk)
            char_offset += len(text) + 1  # +1 for separator

        return chunks


class MarkdownChunker(BaseChunker):
    """Markdown-aware chunking preserving header structure."""

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        super().__init__(chunk_size, chunk_overlap)
        self.header_pattern = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)

    def chunk(self, text: str, metadata: dict[str, Any] | None = None) -> list[Chunk]:
        """Chunk markdown preserving header hierarchy."""
        if not text.strip():
            return []

        metadata = metadata or {}
        sections = self._split_by_headers(text)
        chunks = []

        for section in sections:
            section_chunks = self._chunk_section(section, metadata)
            chunks.extend(section_chunks)

        return chunks

    def _split_by_headers(self, text: str) -> list[dict[str, Any]]:
        """Split markdown by headers, preserving hierarchy."""
        matches = list(self.header_pattern.finditer(text))
        sections = []

        if not matches:
            return [{"level": 0, "title": "", "content": text, "headers": []}]

        for i, match in enumerate(matches):
            level = len(match.group(1))
            title = match.group(2).strip()
            start = match.end()

            if i + 1 < len(matches):
                end = matches[i + 1].start()
            else:
                end = len(text)

            content = text[start:end].strip()
            # Track header hierarchy
            headers = []
            for m in matches[: i + 1]:
                headers.append({"level": len(m.group(1)), "title": m.group(2).strip()})

            sections.append(
                {"level": level, "title": title, "content": content, "headers": headers}
            )

        return sections

    def _chunk_section(self, section: dict[str, Any], base_metadata: dict[str, Any]) -> list[Chunk]:
        """Chunk a section, preserving header context."""
        content = section["content"]
        if not content:
            return []

        # Build context header
        header_context = " > ".join([h["title"] for h in section["headers"]])
        full_content = f"{header_context}\n\n{content}" if header_context else content

        # Use recursive chunker for content
        chunker = RecursiveCharacterChunker(self.chunk_size, self.chunk_overlap)
        sub_chunks = chunker.chunk(full_content, base_metadata)

        # Enhance metadata with header info
        for chunk in sub_chunks:
            chunk.metadata.update(
                {
                    "section_title": section["title"],
                    "section_level": section["level"],
                    "header_path": header_context,
                }
            )

        return sub_chunks


class CodeChunker(BaseChunker):
    """Code-aware chunking for technical documentation."""

    def __init__(self, chunk_size: int = 1500, chunk_overlap: int = 300):
        super().__init__(chunk_size, chunk_overlap)
        self.code_block_pattern = re.compile(r"```(\w+)?\n(.*?)\n```", re.DOTALL)

    def chunk(self, text: str, metadata: dict[str, Any] | None = None) -> list[Chunk]:
        """Chunk preserving code blocks."""
        if not text.strip():
            return []

        metadata = metadata or {}
        chunks = []

        # Extract code blocks first
        code_blocks = []
        last_end = 0

        for match in self.code_block_pattern.finditer(text):
            # Text before code block
            if match.start() > last_end:
                before_text = text[last_end : match.start()]
                chunks.extend(self._chunk_text(before_text, metadata))

            # Code block itself
            lang = match.group(1) or "text"
            code = match.group(2)
            code_metadata = metadata.copy()
            code_metadata.update({"is_code_block": True, "language": lang})
            chunks.extend(self._chunk_text(f"```{lang}\n{code}\n```", code_metadata))

            last_end = match.end()

        # Remaining text
        if last_end < len(text):
            chunks.extend(self._chunk_text(text[last_end:], metadata))

        return chunks

    def _chunk_text(self, text: str, metadata: dict[str, Any]) -> list[Chunk]:
        """Chunk plain text using recursive chunker."""
        chunker = RecursiveCharacterChunker(self.chunk_size, self.chunk_overlap)
        return chunker.chunk(text, metadata)


def get_chunker(
    strategy: str = "recursive", chunk_size: int = 1000, chunk_overlap: int = 200
) -> BaseChunker:
    """Factory function to get chunker by strategy."""
    if strategy == "recursive":
        return RecursiveCharacterChunker(chunk_size, chunk_overlap)
    elif strategy == "markdown":
        return MarkdownChunker(chunk_size, chunk_overlap)
    elif strategy == "code":
        return CodeChunker(chunk_size, chunk_overlap)
    else:
        raise ValueError(f"Unknown chunker strategy: {strategy}")
