"""
Document Processor — Parses various document formats and splits into chunks.

Supported formats:
    - PDF (PyPDF2)
    - Word (.docx) (python-docx)
    - Excel (.xlsx) (openpyxl)
    - TXT / CSV / Markdown / JSON (direct read)
"""
import csv
import io
import json
import logging
import os
from dataclasses import dataclass
from typing import List, Optional

logger = logging.getLogger(__name__)


@dataclass
class DocumentChunk:
    """A chunk of text from a document."""
    content: str
    chunk_index: int
    metadata: dict


class DocumentProcessor:
    """
    Parses document files and splits them into overlapping chunks
    suitable for embedding generation.
    """

    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 50):
        """
        Args:
            chunk_size: Target chunk size in tokens (approx 4 chars per token).
            chunk_overlap: Overlap between consecutive chunks in tokens.
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        # Approximate characters per token
        self._chars_per_token = 4

    def process(self, file_path: str, file_type: str) -> List[DocumentChunk]:
        """
        Process a document file and return a list of text chunks.

        Args:
            file_path: Path to the file to process
            file_type: File type (pdf, docx, xlsx, txt, csv)

        Returns:
            List of DocumentChunk objects
        """
        logger.info(f"📄 Processing {file_type} file: {file_path}")

        raw_text = self._extract_text(file_path, file_type)

        if not raw_text or not raw_text.strip():
            logger.warning(f"No text extracted from {file_path}")
            return []

        chunks = self._split_into_chunks(raw_text)

        file_name = os.path.basename(file_path)
        result = []
        for i, chunk_text in enumerate(chunks):
            result.append(DocumentChunk(
                content=chunk_text,
                chunk_index=i,
                metadata={
                    "source": file_name,
                    "file_type": file_type,
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                },
            ))

        logger.info(f"✅ Extracted {len(result)} chunks from {file_name}")
        return result

    def _extract_text(self, file_path: str, file_type: str) -> str:
        """Extract text from document based on its type."""
        extractors = {
            "pdf": self._extract_pdf,
            "docx": self._extract_docx,
            "xlsx": self._extract_xlsx,
            "txt": self._extract_txt,
            "csv": self._extract_csv,
        }

        extractor = extractors.get(file_type)
        if not extractor:
            raise ValueError(f"Unsupported file type: {file_type}")

        return extractor(file_path)

    def _extract_pdf(self, file_path: str) -> str:
        """Extract text from PDF using PyPDF2."""
        try:
            from PyPDF2 import PdfReader

            reader = PdfReader(file_path)
            pages = []
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    pages.append(text)

            return "\n\n".join(pages)

        except ImportError:
            logger.error("PyPDF2 not installed. Install with: pip install PyPDF2")
            raise
        except Exception as e:
            logger.error(f"Failed to extract PDF text: {e}")
            raise

    def _extract_docx(self, file_path: str) -> str:
        """Extract text from Word document using python-docx."""
        try:
            from docx import Document

            doc = Document(file_path)
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]

            # Also extract text from tables
            for table in doc.tables:
                for row in table.rows:
                    cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if cells:
                        paragraphs.append(" | ".join(cells))

            return "\n\n".join(paragraphs)

        except ImportError:
            logger.error("python-docx not installed. Install with: pip install python-docx")
            raise
        except Exception as e:
            logger.error(f"Failed to extract DOCX text: {e}")
            raise

    def _extract_xlsx(self, file_path: str) -> str:
        """Extract text from Excel using openpyxl."""
        try:
            from openpyxl import load_workbook

            wb = load_workbook(file_path, read_only=True)
            texts = []

            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                texts.append(f"--- Sheet: {sheet_name} ---")

                for row in ws.iter_rows(values_only=True):
                    cells = [str(cell) for cell in row if cell is not None]
                    if cells:
                        texts.append(" | ".join(cells))

            wb.close()
            return "\n".join(texts)

        except ImportError:
            logger.error("openpyxl not installed. Install with: pip install openpyxl")
            raise
        except Exception as e:
            logger.error(f"Failed to extract XLSX text: {e}")
            raise

    def _extract_txt(self, file_path: str) -> str:
        """Extract text from plain text files (TXT, MD, JSON)."""
        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()

            # If JSON, pretty-print for better chunking
            if file_path.lower().endswith(".json"):
                try:
                    data = json.loads(content)
                    content = json.dumps(data, indent=2, ensure_ascii=False)
                except json.JSONDecodeError:
                    pass

            return content

        except Exception as e:
            logger.error(f"Failed to read text file: {e}")
            raise

    def _extract_csv(self, file_path: str) -> str:
        """Extract text from CSV files."""
        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                reader = csv.reader(f)
                rows = []
                for row in reader:
                    rows.append(" | ".join(row))

            return "\n".join(rows)

        except Exception as e:
            logger.error(f"Failed to read CSV file: {e}")
            raise

    def _split_into_chunks(self, text: str) -> List[str]:
        """
        Split text into overlapping chunks.

        Uses a simple character-based approach with paragraph-awareness:
        1. Try to split at paragraph boundaries
        2. If paragraphs are too long, split at sentence boundaries
        3. Apply overlap between consecutive chunks
        """
        char_limit = self.chunk_size * self._chars_per_token
        overlap_chars = self.chunk_overlap * self._chars_per_token

        # Split into paragraphs
        paragraphs = text.split("\n\n")
        paragraphs = [p.strip() for p in paragraphs if p.strip()]

        chunks = []
        current_chunk = ""

        for paragraph in paragraphs:
            # If adding this paragraph exceeds the limit
            if len(current_chunk) + len(paragraph) + 2 > char_limit:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                    # Start new chunk with overlap from the end of the last chunk
                    overlap_text = current_chunk[-overlap_chars:] if len(current_chunk) > overlap_chars else ""
                    current_chunk = overlap_text

                # If a single paragraph is too long, split it
                if len(paragraph) > char_limit:
                    sub_chunks = self._split_long_paragraph(paragraph, char_limit, overlap_chars)
                    chunks.extend(sub_chunks[:-1])
                    current_chunk = sub_chunks[-1] if sub_chunks else ""
                else:
                    current_chunk += "\n\n" + paragraph if current_chunk else paragraph
            else:
                current_chunk += "\n\n" + paragraph if current_chunk else paragraph

        if current_chunk.strip():
            chunks.append(current_chunk.strip())

        return chunks

    def _split_long_paragraph(
        self, text: str, char_limit: int, overlap_chars: int
    ) -> List[str]:
        """Split a long paragraph into chunks at sentence boundaries."""
        import re

        sentences = re.split(r'(?<=[.!?])\s+', text)
        chunks = []
        current = ""

        for sentence in sentences:
            if len(current) + len(sentence) + 1 > char_limit:
                if current:
                    chunks.append(current.strip())
                    overlap = current[-overlap_chars:] if len(current) > overlap_chars else ""
                    current = overlap + " " + sentence
                else:
                    # Single sentence exceeds limit, force split
                    chunks.append(sentence[:char_limit])
                    current = sentence[char_limit - overlap_chars:]
            else:
                current += " " + sentence if current else sentence

        if current.strip():
            chunks.append(current.strip())

        return chunks
