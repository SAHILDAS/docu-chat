# Learning notes

- PDF extraction added a newline within the phrase “21 days” while TXT and DOCX preserved it. Page metadata remained available.
- MiniLM produced a CPU embedding of shape `(1, 384)`. In the local manual run, model initialization and the first inference took about 4.63 seconds combined.
- A recursive chunk separated the policy statement from the unrelated backup sentence. The fixed-window example retained a partial next word. Retrieval found the answer-bearing sentence in both cases.
- Document hash deduplication scopes to each knowledge base. A successful reprocess changes chunk identities and makes old citations unavailable.
- A valid citation is an evidence pointer. The evaluator reports citation validity and required-citation omissions separately from support.
- Use [the evaluation report](EVALUATION_REPORT.md) to inspect how much multi-source recall changes with Top-K and whether low evidence yields abstention.
