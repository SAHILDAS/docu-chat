# Architecture and storage

DocuChat is a local modular monolith. FastAPI owns request validation, persistent state, and pipeline orchestration. The React app consumes versioned REST endpoints. A Vite proxy provides same-origin development requests. FastAPI can serve built assets and the API on one port.

## Database

```mermaid
erDiagram
    BASES ||--o{ DOCUMENTS : contains
    DOCUMENTS ||--o{ CHUNKS : has
    BASES ||--o{ CONVERSATIONS : scopes
    CONVERSATIONS ||--o{ MESSAGES : persists
    MESSAGES ||--o| EXECUTIONS : records
    EXECUTIONS ||--o{ CITATIONS : validates
    CHUNKS o|--o{ CITATIONS : supports
```

The schema is defined in `backend/schema.sql` and versioned with SQLite `user_version`. SQL statements are parameterized, and request scope and the composite chunk-to-document foreign key protect the scope boundary. WAL allows readers to continue while a writer commits. The upload hash is unique within a knowledge base. The data file stores uploaded bytes as SQLite BLOBs, reducing coordination between filesystem writes and database commits at the cost of larger database files.

Chunk replacement, metadata updates, and corpus-version increments commit in one transaction. Reprocessing failure preserves the current complete chunk set. A concurrent corpus mutation causes a generation request to return a retriable conflict before it persists a stale answer. Deletion cascades through vectors and sets citation chunk references to null. A historical answer may contain quoted text. Its conversation can be deleted separately. SQLite/WAL and filesystem backups may retain deleted data and require separate retention controls.

The implementation uses direct SQLite transactions and a versioned schema script. It omits an ORM, a separate vector service, and a migration framework for this single-schema application. The evaluator persists results as JSON outside the application database.

## API

The API is browsable at `/docs`. Under `/api/v1`:

| Resource | Operations |
|---|---|
| `/health`, `/providers` | Health and configured provider availability |
| `/knowledge-bases` | List, create, rename, delete and obtain counts |
| `/knowledge-bases/{id}/documents` | List and upload |
| `/documents/{id}` | Read extraction and chunks, delete, reprocess |
| `/conversations` | List by scope, create, rename and delete |
| `/conversations/{id}/messages` | Read history and ask a question |
| `/rag/executions/{id}` | Read execution trace, evidence and citations |

Successful chat answers and their traces are persisted together. Provider failure returns an explicit error. The current API responds after generation and validation. A future SSE implementation can send provisional fragments, then emit a committed answer and citation event after validation.
