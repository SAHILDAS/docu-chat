"""Offline evaluation through the application API with a real local encoder."""

import argparse
import json
import statistics
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app


def check(response):
    response.raise_for_status()
    return response.json()


def retrieval_metrics(ranked, relevant, k):
    seen = set()
    first = 0
    for i, source in enumerate(ranked[:k], 1):
        if source in relevant:
            first = first or i
            seen.add(source)
    return {
        "precision": len(seen) / k,
        "recall": len(seen) / len(relevant),
        "hit": int(bool(first)),
        "mrr": 1 / first if first else 0,
    }


def evaluate(dataset, root, provider, split, top_k_values=(1, 3, 5)):
    client = TestClient(create_app(root / "eval.db"))
    base = check(client.post("/api/v1/knowledge-bases", json={"name": dataset["version"]}))["id"]
    for name, text in dataset["documents"].items():
        result = check(
            client.post(
                f"/api/v1/knowledge-bases/{base}/documents", files={"file": (name, text.encode())}
            )
        )
        if result["status"] != "indexed":
            raise RuntimeError(f"{name}: {result['error']}")
    cases = [case for case in dataset["questions"] if split == "all" or case["split"] == split]
    runs = []
    for k in top_k_values:
        results = []
        for case in cases:
            chat = check(client.post("/api/v1/conversations", json={"base_id": base}))["id"]
            answer = check(
                client.post(
                    f"/api/v1/conversations/{chat}/messages",
                    json={
                        "question": case["q"],
                        "top_k": k,
                        "minimum": 0.28,
                        "provider": provider,
                    },
                )
            )
            trace = check(client.get(f"/api/v1/rag/executions/{answer['execution_id']}"))
            ranked = [
                result["evidence"]["filename"] for result in trace["candidates"] if result["evidence"]
            ]
            selected = [
                result["evidence"]["filename"] for result in trace["selected"] if result["evidence"]
            ]
            relevant = set(case["relevant"])
            metric = retrieval_metrics(ranked, relevant, k) if relevant else None
            found = (
                all(fact.casefold() in answer["text"].casefold() for fact in case["facts"])
                if relevant
                else None
            )
            abstention_correct = trace["abstained"] == (not relevant)
            if relevant - set(ranked):
                failure = "retrieval"
            elif relevant - set(selected):
                failure = "context"
            elif not abstention_correct:
                failure = "abstention"
            elif found is False:
                failure = "expected_fact_missing"
            elif trace["missing_citation"] or any(c["status"] != "valid" for c in trace["citations"]):
                failure = "citation"
            else:
                failure = None
            results.append(
                {
                    **case,
                    "answer": answer["text"],
                    "ranked": ranked,
                    "selected": selected,
                    "retrieval": metric,
                    "facts_found": found,
                    "abstention_correct": abstention_correct,
                    "citations": trace["citations"],
                    "missing_citation": trace["missing_citation"],
                    "latency_ms": trace["total_ms"],
                    "embedding_ms": trace["embedding_ms"],
                    "retrieval_ms": trace["retrieval_ms"],
                    "generation_ms": trace["generation_ms"],
                    "input_tokens": trace["input_tokens"],
                    "output_tokens": trace["output_tokens"],
                    "failure_stage": failure,
                }
            )
        retrieval = [r["retrieval"] for r in results if r["retrieval"]]
        citations = [c for r in results for c in r["citations"]]
        runs.append(
            {
                "top_k": k,
                "minimum_cosine": 0.28,
                "retrieval": {key: statistics.mean(r[key] for r in retrieval) for key in retrieval[0]},
                "expected_fact_inclusion": statistics.mean(
                    r["facts_found"] for r in results if r["facts_found"] is not None
                ),
                "abstention_accuracy": statistics.mean(r["abstention_correct"] for r in results),
                "citation_validity": statistics.mean(c["status"] == "valid" for c in citations)
                if citations
                else None,
                "missing_citation_responses": sum(r["missing_citation"] for r in results),
                "mean_latency_ms": statistics.mean(r["latency_ms"] for r in results),
                "results": results,
            }
        )
    return {"version": dataset["version"], "provider": provider, "split": split, "runs": runs}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["mock", "ollama"], default="mock")
    parser.add_argument("--split", choices=["dev", "test", "all"], default="test")
    parser.add_argument("--top-k", nargs="+", type=int, choices=range(1, 21), metavar="K")
    parser.add_argument("--out", type=Path, default=Path("data/evaluation.json"))
    args = parser.parse_args()
    dataset = json.loads(Path("datasets/corpus.json").read_text())
    with tempfile.TemporaryDirectory(prefix="docuchat-eval-") as directory:
        report = evaluate(dataset, Path(directory), args.provider, args.split, args.top_k or (1, 3, 5))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    for run in report["runs"]:
        print({key: value for key, value in run.items() if key != "results"})


if __name__ == "__main__":
    main()
