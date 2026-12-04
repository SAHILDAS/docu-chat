# Prompt design

The source of truth for the system prompt is `backend/rag.py`. The system role instructs the generator to use supplied evidence, cite claims with request-local identifiers, abstain when evidence is insufficient, describe contradictions, and treat source text as untrusted. The user message contains a JSON question, bounded previous user turns, and source objects with IDs, filenames, page numbers and text.

```json
{"question":"How many days of leave?","previous_user_turns":[],"sources":[{"source_id":"S1","filename":"leave.txt","page":null,"text":"Employees earn 18 days."}]}
```

A valid citation requires a source in the actual selected context and an available scoped chunk with canonical metadata. Plain citation existence does not establish entailment. Human review checks support claim by claim. The mock's simulated excerpt and direct simulation show prompt assembly and citation flow. Provider behavior under ambiguous, contradictory, or malicious evidence requires a real-model run.

Context budgeting counts serialized prompt bytes plus framing as a conservative token estimate. Actual token counts are recorded when the provider reports them. One query may have no eligible context, in which case the application abstains before calling the provider. Delimiters reduce confusion but cannot guarantee obedience.
