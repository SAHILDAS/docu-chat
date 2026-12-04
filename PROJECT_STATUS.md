# DocuChat project status

**Status.** Local MVP implemented and verified on December 4, 2026. The user approved proceeding through all phases.

## Phase handoff

| Phase | Delivered and verified | Suggested commit |
|---|---|---|
| 0 · Planning | Inspected the workspace, Python and Node runtimes, local service access, and CPU resources. | `docs: record DocuChat plan and environment` |
| 1 · Manual RAG | `experiments/manual.py` parsed four formats and ran fixed and recursive chunks through NumPy retrieval and mock generation. Verified real MiniLM CPU output with 384 dimensions. | `feat: add manual RAG learning experiments` |
| 2 · Ingestion | `backend/ingestion.py`, `backend/schema.sql`, and `backend/main.py` implement PDF/TXT ingestion, storage, duplicate checks, transactional replacement and deletion, previews, and exact FAISS search. | `feat: persist and index knowledge base documents` |
| 3 · RAG engine | `backend/rag.py` and API services implement scoped queries, bounded context, mock and local Ollama, persisted conversations, source verification, and execution traces. | `feat: add grounded chat and citation validation` |
| 4 · Frontend | `frontend/` implements chat, document management, chunk preview, retrieval controls, evidence and inspector. Playwright exercised upload, question, citation, and source deletion in Chrome. | `feat: build document chat and evidence inspector` |
| 5 · Evaluation | `datasets/` and `experiments/evaluate.py` compare exact retrieval at K=1, 3 and 5 with real MiniLM. A Top-1 held-out Ollama run and one direct/grounded comparison measured real generation. | `feat: add reproducible RAG evaluation` |
| 6 · Verification | `tests/`, Vitest, Playwright, CI definition, Dockerfile and Compose. Seven Pytest cases, four Vitest cases and one browser workflow passed. Ruff, the frontend build, and Compose config passed. The built container served the API health endpoint and app HTML. npm audit reported zero advisories after upgrading Vitest. | `build: verify DocuChat and add local containers` |
| 7 · Portfolio | README, captured screenshot, running instructions, architecture/RAG/chunking/prompt guides, learning notes, evaluation report, and 56 interview Q&As. | `docs: publish local demo instructions and evaluation findings` |

## Decisions and limits

- Persistence uses a versioned SQLite schema and direct transactions. Search uses a rebuildable in-memory FAISS index cached by scope and corpus version. Evaluation results are exported as JSON. This implementation uses plain SQL and lightweight React/CSS, departing from the proposed ORM, Alembic, and frontend utility-library stack.
- The app supports PDF and UTF-8 TXT. Markdown and DOCX are exercised in the manual parser experiment. Remaining extensions include OCR, supported web streaming, hosted model adapters, BM25/hybrid, comparison dashboards and multi-user access.
- The browser E2E and real-model run used synthetic data. Controlled retrieval reached 100% recall at Top-3 and Top-5 for 13 held-out answerable cases. Real Ollama Top-1 produced all expected fact substrings on 10 of those 13 cases, with correctness and abstention exceptions detailed in the report.
- The Docker smoke check covered container boot and serving. Real embedding, chat and citations were exercised in the host-based API/browser flows. The CI workflow is prepared and has not run remotely.
- The visible `.git` directory is read-only in this workspace. The GitHub publishing checkout is managed separately. Review PyMuPDF's dual AGPL/commercial licensing before choosing the distribution license.

## Resume

Read [running instructions](docs/RUNNING_INSTRUCTIONS.md) for exact setup and [evaluation results](docs/EVALUATION_REPORT.md) for measurements. Runtime databases, results in `data/`, downloaded models and dependencies are ignored. Start Docker or the built local app and use the fictional leave policy provided in `datasets/sample_documents/`.
