import re
from typing import Optional


class TextChunker:

    def __init__(
        self,
        chunk_size: int = 1000,
        overlap: int = 150,
        min_chunk_size: int = 100,
    ):
        if chunk_size <= 0:
            raise ValueError("Chunk size must be positive.")

        if overlap < 0 or overlap >= chunk_size:
            raise ValueError(
                "Overlap must be non-negative and smaller than chunk size."
            )

        if min_chunk_size < 0 or min_chunk_size > chunk_size:
            raise ValueError("Invalid minimum chunk size.")

        self.chunk_size = chunk_size
        self.overlap = overlap
        self.min_chunk_size = min_chunk_size

    def split_into_pages(self, text: str):
        pattern = r"\[PAGE\s+(\d+)\]\s*"

        matches = list(re.finditer(pattern, text))

        if not matches:
            return [(None, text.strip())]

        pages = []

        for index, match in enumerate(matches):
            start = match.end()

            end = (
                matches[index + 1].start()
                if index + 1 < len(matches)
                else len(text)
            )

            page_number = int(match.group(1))
            page_text = text[start:end].strip()

            if page_text:
                pages.append((page_number, page_text))

        return pages

    def split_page(
        self,
        text: str,
        page_number: Optional[int] = None,
    ):
        text = text.strip()

        if not text:
            return []

        if len(text) <= self.chunk_size:
            return [{
                "content": text,
                "page_number": page_number,
            }]

        paragraphs = re.split(r"\n\s*\n", text)

        chunks = []
        current = ""

        for paragraph in paragraphs:
            paragraph = paragraph.strip()

            if not paragraph:
                continue

            # Split oversized paragraphs into smaller pieces.
            if len(paragraph) > self.chunk_size:
                if current:
                    chunks.append(current)
                    current = ""

                pieces = self.split_oversized_text(paragraph)
                chunks.extend(pieces)
                continue

            candidate = (
                f"{current}\n\n{paragraph}"
                if current else paragraph
            )

            if len(candidate) <= self.chunk_size:
                current = candidate
            else:
                if current:
                    chunks.append(current)

                current = self.create_overlap(current) + paragraph

                if len(current) > self.chunk_size:
                    chunks.extend(
                        self.split_oversized_text(current)
                    )
                    current = ""

        if current.strip():
            chunks.append(current.strip())

        return [
            {
                "content": chunk,
                "page_number": page_number,
            }
            for chunk in chunks
            if chunk.strip()
        ]

    def create_overlap(self, previous: str):
        if not previous or self.overlap == 0:
            return ""

        overlap_text = previous[-self.overlap:]

        # Prefer starting overlap at a word boundary.
        first_space = overlap_text.find(" ")

        if first_space >= 0:
            overlap_text = overlap_text[first_space + 1:]

        return overlap_text.strip() + " " if overlap_text else ""

    def split_oversized_text(self, text: str):
        chunks = []
        start = 0

        while start < len(text):
            end = min(
                start + self.chunk_size,
                len(text),
            )

            if end < len(text):
                boundary = text.rfind(" ", start, end)

                if boundary > start:
                    end = boundary

            chunk = text[start:end].strip()

            if chunk:
                chunks.append(chunk)

            if end >= len(text):
                break

            start = max(
                end - self.overlap,
                start + 1,
            )

        return chunks

    def chunk_document(self, text: str):
        pages = self.split_into_pages(text)

        chunks = []

        for page_number, page_text in pages:
            page_chunks = self.split_page(
                page_text,
                page_number,
            )

            chunks.extend(page_chunks)

        return [
            {
                "chunk_index": index,
                "content": item["content"],
                "page_number": item["page_number"],
                "character_count": len(item["content"]),
            }
            for index, item in enumerate(chunks)
        ]