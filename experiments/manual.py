"""Parse four formats and inspect a manual NumPy RAG query."""

import io
import json
from time import perf_counter

import pymupdf
from docx import Document

from backend.ingestion import MiniLM, parse, split
from backend.rag import Generation, build_context, generate, validate_citations

TEXT = "Northwind Lantern grants employees 18 vacation days per year. Backups are retained for 21 days."


def parsing_samples():
    doc = Document()
    doc.add_paragraph(TEXT)
    buffer = io.BytesIO()
    doc.save(buffer)
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_textbox((36, 36, 500, 180), TEXT)
        pdf_bytes = pdf.tobytes()
    return {
        "sample.txt": TEXT.encode(),
        "sample.md": ("# Handbook\n\n" + TEXT).encode(),
        "sample.docx": buffer.getvalue(),
        "sample.pdf": pdf_bytes,
    }


def main():
    for name, raw in parsing_samples().items():
        pages = parse(name, raw, experiments=True)
        print(name, pages)
    start = perf_counter()
    encoder = MiniLM()
    print(
        "Embedding shape", encoder.encode([TEXT]).shape, "cold seconds", round(perf_counter() - start, 3)
    )
    question = "How much vacation do employees get?"
    for strategy, size, overlap in [("fixed", 12, 2), ("recursive", 16, 3)]:
        chunks = split([(None, TEXT)], encoder.offsets, size, overlap, strategy)
        scores = encoder.encode([chunk.text for chunk in chunks]) @ encoder.encode([question])[0]
        rows = [
            {
                "id": str(i),
                "document_id": "manual",
                "filename": "sample.txt",
                **chunk.__dict__,
                "score": float(scores[i]),
            }
            for i, chunk in enumerate(chunks)
        ]
        ordered = sorted(rows, key=lambda row: -row["score"])
        sources, _, prompt = build_context(question, [], ordered, 4096)
        direct = Generation("Simulated direct run: private policy unavailable.")
        grounded = generate("mock", prompt, sources, 4096)
        print(
            json.dumps(
                {
                    "strategy": strategy,
                    "chunks": len(chunks),
                    "direct": direct.text,
                    "grounded": grounded.text,
                    "context": json.loads(prompt),
                    "citations": validate_citations(grounded.text, sources, {s["id"] for s in sources}),
                },
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()
