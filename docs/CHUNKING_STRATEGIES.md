# Chunking strategies

Fixed windows use the embedding tokenizer and move by chunk size minus overlap. Recursive windows prefer paragraph and sentence boundaries within the current window, then fall back to a fixed boundary. Character and word splitting can be simpler, but encoder limits are expressed in tokens. Paragraph-only splitting can create oversized inputs when the original paragraph is long.

The MiniLM cap is 256 wordpieces, including special tokens. DocuChat allows 8–254 content tokens and retains PDF page and normalized text offsets. Document-wide overlap can cross page boundaries in other designs. This implementation sets boundaries per page to keep citations simple.

The manual four-format experiment produced two chunks for each of the tested strategies. The fixed 12/2 window split the word “Backups” at a subword boundary. The recursive 16/3 configuration closed the top chunk at the preceding sentence. Both found the 18-day leave sentence. The PDF sample also introduced a newline inside “21 days,” showing how extraction can affect boundaries and downstream metrics.

Semantic chunking can detect topic changes using embedding distances. Hierarchical chunking stores multiple levels, and parent-child retrieval can match a short child while supplying a larger parent for context. Larger context can preserve exceptions and also increase irrelevant text and token usage. Compare task-specific measurements before selecting settings.
