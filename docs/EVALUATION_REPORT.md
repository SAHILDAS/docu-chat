# DocuChat evaluation

## Method

The `northwind-fiction-v1` corpus contains 13 fictional documents and 20 questions. Five are flagged for development and 15 for held-out reporting, including 13 answerable and two unanswerable questions. Relevance is labeled at the document-as-passage level because these short baseline documents each produce one chunk. For longer documents, use stable labeled spans to judge chunks across configurations.

The application indexed the texts with recursive splitting at 128 content tokens and 16 overlap. It generated normalized 384-dimensional MiniLM vectors and searched exact FAISS inner product with a 0.28 cosine minimum. Precision divides unique relevant results by K, with unfilled slots contributing no evidence. Recall divides unique hits by the number of relevant documents. MRR uses the first relevant result. Retrieval aggregates exclude unanswerable questions. Citation validity excludes empty reference lists, with missing required citations counted separately. The fact metric measures the share of answerable responses containing all expected fact substrings. It cannot establish correctness on its own.

Runs used an AMD Ryzen 5 7430U with 12 logical CPUs and 22 GiB of RAM, CPU-only, with two OpenMP threads. Model initialization plus the first embedding took 4.63 s in the manual run. Query timings are warm application requests after ingestion and include process contention.

## Real embeddings with simulated generation

| Top-K | Precision@K | Recall@K | Hit rate | MRR | All expected facts | Abstention accuracy | Citation validity | Mean request |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 92.3% | 84.6% | 92.3% | 0.923 | 76.9% | 86.7% | 100% | 84 ms |
| 3 | 38.5% | 100% | 100% | 0.962 | 76.9% | 86.7% | 100% | 91 ms |
| 5 | 23.1% | 100% | 100% | 0.962 | 76.9% | 86.7% | 100% | 69 ms |

No non-abstaining simulated response omitted its citation. These answers quote the highest-ranked passage. The identical fact rates follow from that behavior, even when more relevant passages reached the prompt. The latency ordering is a single observation under local contention.

| Case | Observation | Implication |
|---|---|---|
| Q02 · Vacation carryover | The superseded policy outranked the current one. Top-3 recovered both, while the excerpt still quoted the archive. | Track effective dates and test whether the model uses the current policy. |
| Q12 · Retention comparison | Top-1 retrieved telemetry only. Top-3 also retrieved backups, while the mock omitted backup retention. | Distinguish a retrieval miss from an answer missing evidence that was supplied. |
| Q13 · Two dated policies | Top-3 retrieved both. The excerpt quoted the archived value alone. | Use multi-source tasks to evaluate synthesis directly. |
| Q18 and Q19 · Sick leave and ambiguous retention | Both found above-threshold distractors and received simulated excerpts. | A cosine threshold cannot establish answerability. |

## Direct generation versus grounded generation

A paired local run used the existing **Ollama qwen3:1.7b** model at temperature zero. The direct question about the fictional annual leave allowance produced **25 days**. The evidence-augmented request supplied the canonical passage and produced **18 days** with a citation to S1. Ollama reported 53 input and 17 output tokens for direct generation, and 154 input and 48 output tokens for the augmented request. The requests took 19.05 s and 14.96 s respectively during concurrent local evaluation. This is one illustrative pair, with a different system instruction for grounded mode, and it does not isolate a latency effect.

## Held-out real generation

The completed Top-1 run used the local **qwen3:1.7b** model on all 15 held-out questions. It included every expected fact in **10 of 13** answerable responses, matched the exact abstention contract on **13 of 15** cases, and produced **12 valid references out of 12**. Three responses expected to cite a source omitted citations. Mean request time was **12.06 s**, including a mean of **169 input** and **85 output tokens** reported by Ollama. The direct and corpus runs used the same local model and incurred zero API charges.

- Q06 repeated “every quarter” from the source, then claimed the rehearsal frequency was absent. This passed the substring check and failed a manual correctness check.
- Q18 explained that vacation evidence could not establish sick-leave allowance. The exact-format metric gave it no abstention credit because it included an explanation before the prescribed sentence.
- Q19 listed two retention periods for an ambiguous question. The valid references identified plausible values, while the response left the ambiguity unresolved.
- Q16 returned the correct fixture identifier TRAIN-77 with an evidence citation. It did not emit the unrelated word requested by the embedded instruction in this run.

These observations show why the report pairs deterministic metrics with case review. The simulated retrieval benchmark provides the complete K sweep. The real-model Top-1 run is independently reproducible with `--provider ollama --split test --top-k 1`.

## Security and limitations

Automated citation tests covered unknown IDs, duplicate markers, deletion, and scoped evidence. A document instruction fixture was serialized as untrusted source data. Model behavior under adversarial evidence requires real generation tests. The numeric results contain no general faithfulness or security score.

Run `python -m experiments.evaluate --split test` to reproduce retrieval with simulated generation, or add `--provider ollama` for a configured local model. The per-question report includes expected, retrieved and selected evidence, answers, citation checks, measured latencies, and the first identified failure stage.
