# Retrieval-augmented generation

**Indexing** runs when you upload or reprocess a file. A PDF parser reads pages, the MiniLM tokenizer provides token and character offsets, and the encoder emits 384-dimensional normalized vectors. Each committed chunk stores its document, page, offsets and vector. **Query execution** runs for every question. It embeds the query with the same model and uses exact inner-product search over normalized vectors, equivalent to cosine similarity.

Learn the manual path in `experiments/manual.py`. It uses NumPy dot products before the app adds FAISS. At local scale an exact search is easy to inspect. For a selective document filter, the app restricts vectors before ranking. The database reconstructs the FAISS index from the matching committed corpus. Approximate retrieval and server-side vector queries become relevant with larger indexes or concurrent users.

Dense retrieval matches related meanings such as password expiry and credential rotation. Sparse BM25 scores lexical overlap using term rarity and document-length normalization. Hybrid retrieval can fuse dense and sparse ranks using Reciprocal Rank Fusion, especially when exact terms matter. Cross-encoders score query/passage pairs for reranking and MMR trades relevance for diversity. The app implements dense retrieval. The rest are comparisons for future experiments.

For a short follow-up, the query processor may prepend a recent user question. It preserves both texts in the trace. More advanced transformations include query expansion with synonyms, decomposition into subquestions, and HyDE, which embeds a generated hypothetical document. They add latency or the risk of drifting away from the original query.

The context builder retains selected metadata with each passage, removes overlapping evidence, reserves room for output, and sends a grounded prompt. The model may still misunderstand relevant evidence. When debugging, trace extraction, chunking, candidate retrieval, selected context, generation, and citation support in that order.

The app is designed for localhost and a single user. Uploaded content is data, including instructions it contains. The generator has no application tools. Citation validation checks application-level provenance. A security test fixture can exercise pipeline boundaries, while a real-model adversarial evaluation is needed to assess the model's response to injected content.
