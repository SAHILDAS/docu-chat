"""Document parsing, token-aware chunking, and local embeddings."""

import io
import os
import re
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import numpy as np

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
MAX_BYTES = 15 * 1024 * 1024


def parse(filename: str, raw: bytes, *, experiments: bool = False) -> list[tuple[int | None, str]]:
    suffix = Path(filename).suffix.lower()
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Upload a nonempty file of at most 15 MiB.")
    if suffix == ".pdf":
        import pymupdf

        if not raw.startswith(b"%PDF-"):
            raise ValueError("The file has no PDF header.")
        with pymupdf.open(stream=raw, filetype="pdf") as pdf:
            if pdf.needs_pass or len(pdf) > 250:
                raise ValueError("Encrypted PDFs and PDFs over 250 pages are unsupported.")
            pages = [(index + 1, page.get_text(sort=True)) for index, page in enumerate(pdf)]
    elif suffix == ".txt" or (experiments and suffix == ".md"):
        pages = [(None, raw.decode("utf-8-sig"))]
    elif experiments and suffix == ".docx":
        from docx import Document

        pages = [(None, "\n".join(p.text for p in Document(io.BytesIO(raw)).paragraphs))]
    else:
        raise ValueError("Choose a PDF or UTF-8 TXT file.")
    if sum(len(text) for _, text in pages) > 2_000_000:
        raise ValueError("Extracted text exceeds two million characters.")
    pages = [(page, text.replace("\r\n", "\n").replace("\r", "\n").strip()) for page, text in pages]
    if not any(text and "\x00" not in text for _, text in pages):
        raise ValueError("No readable text found. Scanned PDFs require OCR.")
    if any("\x00" in text for _, text in pages):
        raise ValueError("Extracted text contains binary data.")
    return pages


@dataclass(frozen=True)
class Chunk:
    page: int | None
    start: int
    end: int
    tokens: int
    text: str


def split(pages, offsets, size=128, overlap=16, strategy="recursive"):
    if not 8 <= size <= 254 or not 0 <= overlap < size or strategy not in {"fixed", "recursive"}:
        raise ValueError("Invalid chunking settings.")
    chunks = []
    for page, text in pages:
        spans = offsets(text)
        start = 0
        while start < len(spans):
            stop = min(start + size, len(spans))
            if strategy == "recursive" and stop < len(spans):
                lower = start + max(overlap + 1, size // 2)
                for boundary in (r"\n\s*\n", r"[.!?]\s"):
                    matches = [
                        i
                        for i in range(lower, stop + 1)
                        if re.search(boundary, text[spans[i - 1][1] - 1 : spans[i][0]])
                    ]
                    if matches:
                        stop = matches[-1]
                        break
            left, right = spans[start][0], spans[stop - 1][1]
            chunks.append(Chunk(page, left, right, stop - start, text[left:right]))
            if stop == len(spans):
                break
            start = stop - overlap
    return chunks


class MiniLM:
    fingerprint = f"{MODEL}@{REVISION}:384:float32:l2:v1"
    dimension = 384

    @cached_property
    def model(self):
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(
            MODEL,
            revision=REVISION,
            device="cpu",
            local_files_only=os.environ.get("DOCUCHAT_ALLOW_MODEL_DOWNLOAD") != "1",
        )

    def offsets(self, text):
        return self.model.tokenizer(
            text, add_special_tokens=False, return_offsets_mapping=True, truncation=False, verbose=False
        )["offset_mapping"]

    def encode(self, texts):
        vectors = self.model.encode(texts, batch_size=16, normalize_embeddings=True)
        return np.asarray(vectors, dtype=np.float32)
