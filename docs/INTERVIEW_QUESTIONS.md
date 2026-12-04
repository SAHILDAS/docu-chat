# RAG interview questions and answers

## Foundations

1. **What is RAG?** Retrieve relevant records and pass them into a model request to support the answer.
2. **What is parametric knowledge?** Patterns encoded in model weights during training.
3. **What is non-parametric knowledge?** External information accessed during inference, such as indexed document passages.
4. **How does RAG differ from fine-tuning?** RAG changes inputs at inference. Fine-tuning updates weights to change model behavior.
5. **How does pretraining differ from fine-tuning?** Pretraining learns general capabilities from broad data. Fine-tuning adapts those capabilities using a targeted dataset.
6. **When would you use long-context prompting?** For a small enough corpus where including the full text is reliable, affordable, and easier than maintaining an index.
7. **What is context engineering?** Choosing, structuring and budgeting the information delivered with a request.
8. **What is prompt engineering?** Designing instructions and examples to steer a model toward the required behavior and output.
9. **How can a RAG answer remain stale?** The external documents can be outdated, and index publication may lag updates.
10. **Why use a synthetic corpus?** It provides reproducible private facts, distractors, and known relevance judgments without exposing real records.
11. **What is grounded generation?** Producing factual claims that follow from the supplied evidence.
12. **What is an abstention?** An explicit response that available evidence is insufficient to answer.
13. **What is OCR?** Recognition of text from image pixels, often needed for scanned pages.
14. **Why preserve page metadata?** It makes citations inspectable and helps locate the original evidence.
15. **Why can extraction scramble a table?** Cell positioning can encode relationships that a flat reading sequence loses.
16. **What is a vector embedding?** A learned numeric representation useful for similarity and other downstream operations.
17. **What is cosine similarity?** The dot product divided by the product of vector magnitudes.
18. **Why normalize vectors?** L2 normalization lets dot-product search produce the same order as cosine similarity.
19. **Are cosine scores confidence probabilities?** They measure geometric similarity and require separate calibration for probabilistic interpretation.
20. **What does Top-K control?** How many ranked evidence candidates are retained.

## Implementation and evaluation

21. **Why add overlap?** It preserves content that crosses chunk boundaries, at a cost in repeated storage and context.
22. **Why use token windows?** The encoder truncates on tokenizer limits, so token windows enforce input length directly.
23. **What is recursive chunking?** Prefer larger semantic boundaries such as paragraphs, then finer boundaries, then a fixed window.
24. **What is semantic chunking?** Split text near topic shifts inferred from local semantic similarity.
25. **How does parent-child retrieval work?** Retrieve precise short chunks and use the corresponding larger parent spans to give the generator context.
26. **What is sparse retrieval?** Retrieval over lexical feature vectors, typically with most vocabulary dimensions absent for any given text.
27. **How does BM25 work?** It rewards matching rare terms and accounts for term frequency saturation and document length.
28. **What is RRF?** Sum reciprocal ranks with a rank offset to combine result lists without reconciling raw score scales.
29. **How does a cross-encoder rerank?** It jointly encodes the query and each candidate for a more expensive pairwise relevance score.
30. **What does MMR do?** It balances candidate relevance with dissimilarity to previously selected results.
31. **What is query rewriting?** Transform a query into a standalone form while preserving the underlying intent.
32. **What is query expansion?** Add related terms or search variants to increase retrieval coverage.
33. **What is HyDE?** Generate a hypothetical answer document and embed it as a retrieval query.
34. **Why reserve output tokens?** Input and output share the configured model window and an oversized prompt can truncate the answer.
35. **What makes a citation valid?** It maps to an eligible, current source the application sent with the request.
36. **What makes a citation supported?** The cited passage supplies evidence for the particular claim.
37. **What does Recall@K measure?** The fraction of relevant labeled evidence retrieved within the cutoff.
38. **What does Precision@K measure?** The proportion of the K ranked slots that contain relevant results, given the stated duplicate policy.
39. **What does MRR measure?** The mean inverse rank of the first relevant result, with missing results contributing zero.
40. **How do faithfulness and answer relevance differ?** Faithfulness grades evidence support. Answer relevance grades alignment with the question.

## System design scenarios

41. **How would you design retrieval for a million documents?** Define corpus update and latency targets, batch indexing, partition or filter by ownership, compare approximate indexes against exact samples, and monitor recall and tail latency.
42. **How would you pick a chunk size?** Compare configurations on labeled evidence, inspect boundary errors, and measure recall, prompt size, and end-to-end quality.
43. **Why can higher Top-K hurt quality?** It can admit distractors, redundant passages, and conflicts that consume context.
44. **How do you distinguish retrieval from generation failures?** Check whether relevant evidence entered the model context before grading the answer.
45. **How do you evaluate without reference answers?** Review claim support, citation coverage, and relevance with a consistent human rubric, optionally assisted by a calibrated judge.
46. **How do you prevent tenant leakage?** Authorize scope at every route, enforce tenant filters before ranking, include ownership in cache keys, and test cross-tenant requests.
47. **How do you handle conflicting sources?** Preserve version metadata, retrieve both when relevant, and cite each side while identifying the currently applicable version where known.
48. **How do you update one document safely?** Commit a complete new chunk generation atomically and invalidate derived index state for that corpus version.
49. **How do you prevent deleted content from appearing in later answers?** Remove searchable vectors, invalidate caches, recheck in-flight results, and mark historical citations unavailable.
50. **How do you check that a citation supports the claim?** Extract individual claims, inspect their linked passages, and grade support using human review or a calibrated entailment method.
51. **How do you reduce latency and token use?** Reuse loaded models, batch ingestion, bound candidate count, remove overlapping context, and benchmark the stage consuming the most time.
52. **How do you handle embedded prompt injection?** Treat evidence as data, avoid granting model actions, constrain outputs and data access, and evaluate with adversarial examples.
53. **How would you support changing employee policies?** Track versions and effective dates, index changed records only, and validate freshness at query time.
54. **How do naive, advanced, modular and agentic RAG differ?** Naive RAG usually retrieves and generates directly. Advanced RAG adds optimizations such as reranking. Modular RAG composes interchangeable stages. Agentic RAG delegates some retrieval decisions to a goal-driven model loop.
55. **How do you prevent a model judge from becoming ground truth?** Use a labeled calibration sample, multiple reviewers where practical, documented agreement measures, and representative manual spot checks.
56. **What should the MVP tell a user about private data?** State where uploads, embeddings and chat histories are stored, when network calls occur, and which historical data remains after source deletion.
