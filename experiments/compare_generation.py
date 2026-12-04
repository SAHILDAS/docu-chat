"""Compare direct and RAG responses using the same configured local model."""

import json
from time import perf_counter

from backend.rag import generate

QUESTION = "How many annual leave days do Northwind Lantern full-time employees receive each year?"
EVIDENCE = {
    "source_id": "S1",
    "filename": "leave.txt",
    "page": None,
    "text": "Northwind Lantern full-time employees earn 18 days of annual leave per calendar year.",
}


def main():
    for mode, sources in (("direct", []), ("rag", [EVIDENCE])):
        start = perf_counter()
        prompt = json.dumps({"question": QUESTION, "sources": sources})
        response = generate(
            "ollama",
            prompt,
            sources,
            4096,
            system="Answer the question concisely." if mode == "direct" else None,
        )
        print(
            json.dumps(
                {
                    "mode": mode,
                    "answer": response.text,
                    "input_tokens": response.input_tokens,
                    "output_tokens": response.output_tokens,
                    "elapsed_ms": round((perf_counter() - start) * 1000, 2),
                },
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()
