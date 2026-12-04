# DocuChat

DocuChat is Project 04/25 of the 90-Day AI Engineering Challenge. It demonstrates how a document assistant can answer questions about private or changing material using external evidence. The web app lets you upload a PDF or TXT file, ask questions, open citations, and inspect exactly which passages reached the model.

It is a local, CPU-only **Generative AI and information retrieval** application with a conventional RAG pipeline. The default generator is a deterministic simulator. Configure a local Ollama model for actual generation.

| Layer | Technology |
|---|---|
| API and persistence | Python 3.12, FastAPI, SQLite |
| Evidence retrieval | Sentence Transformers MiniLM, FAISS cosine search |
| Generation | Deterministic mock, opt-in local Ollama |
| Interface | React, TypeScript, Vite, Markdown |
| Verification | Pytest, Ruff, Vitest, synthetic corpus, Docker Compose and CI configuration |

```mermaid
flowchart LR
    D["PDF or TXT"] --> P["Parse, chunk, embed"]
    P --> S[("SQLite")]
    S --> F["FAISS exact cosine search"]
    Q["Question and recent turns"] --> F
    F --> C["Deduplicate and budget context"]
    C --> G["Mock or local Ollama"]
    G --> V["Validate citations"]
    V --> UI["Answer, evidence, and trace"]
```

## Run the demo

Use Python 3.12, uv, and Node 24. Run the following from the repository root.

```bash
uv sync --locked --python 3.12
npm --prefix frontend ci
npm --prefix frontend run build
export HF_HOME="$PWD/.cache/huggingface"
export OMP_NUM_THREADS=2
DOCUCHAT_ALLOW_MODEL_DOWNLOAD=1 uv run python -c 'from backend.ingestion import MiniLM; print(MiniLM().encode(["setup"]).shape)'
DOCUCHAT_WEB_ROOT=frontend/dist uv run uvicorn backend.main:app --factory --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`, create a knowledge base, upload [leave.txt](datasets/sample_documents/leave.txt), and ask **How many annual leave days do full-time employees get?** Open the citation, then select **Execution** to see ranking, context and timings.

## Screenshot and walkthrough

![DocuChat chat with the execution inspector open](docs/screenshots/chat.png)

[Watch the short video walkthrough (MP4)](docs/screenshots/walkthrough.mp4)

The video shows how to create a knowledge base, upload the sample leave policy, ask about annual leave, and open the citation and execution inspector. Follow the [local setup instructions](docs/RUNNING_INSTRUCTIONS.md) to try the same workflow.

## Learn and verify

- [Running instructions](docs/RUNNING_INSTRUCTIONS.md)
- [Architecture and schema](docs/ARCHITECTURE.md)
- [RAG architecture](docs/RAG_ARCHITECTURE.md)
- [AI concepts](docs/AI_CONCEPTS.md) and [interview questions](docs/INTERVIEW_QUESTIONS.md)
- [Chunking strategies](docs/CHUNKING_STRATEGIES.md) and [prompt design](docs/PROMPT_DESIGN.md)
- [Measured evaluation results](docs/EVALUATION_REPORT.md) and [learning notes](docs/LEARNING_NOTES.md)
- [Project status](PROJECT_STATUS.md)

```bash
uv run ruff check backend experiments tests
OMP_NUM_THREADS=2 uv run pytest -q
npm --prefix frontend test
HF_HOME="$PWD/.cache/huggingface" OMP_NUM_THREADS=2 uv run python -m experiments.manual
HF_HOME="$PWD/.cache/huggingface" OMP_NUM_THREADS=2 uv run python -m experiments.evaluate --split test
```

## Limitations

The mock quotes a retrieved excerpt. A citation establishes where evidence came from, and a human must still check whether it supports the claim. OCR, structured table extraction, BM25, hosted providers, streaming, and multi-user authentication are future work. Dense search can miss exact codes, and ambiguous questions can retrieve plausible but irrelevant passages. The exact index is designed for small local collections. Reviewed findings and runtime verification are tracked in the evaluation report and project status.
