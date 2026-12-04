"""Versioned HTTP API and transactional local persistence."""

import hashlib
import json
import os
import sqlite3
import threading
import uuid
from collections import OrderedDict
from contextlib import closing, contextmanager
from pathlib import Path
from time import perf_counter
from typing import Literal

import httpx
import numpy as np
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse

from backend import ingestion, rag


def uid():
    return uuid.uuid4().hex


def elapsed(start):
    return round((perf_counter() - start) * 1000, 2)


class BaseInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=1000)


class ChunkConfig(BaseModel):
    strategy: Literal["fixed", "recursive"] = "recursive"
    size: int = Field(default=128, ge=8, le=254)
    overlap: int = Field(default=16, ge=0, lt=254)


class ConversationInput(BaseModel):
    base_id: str
    title: str = Field(default="New conversation", min_length=1, max_length=100)


class TitleInput(BaseModel):
    title: str = Field(min_length=1, max_length=100)


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    provider: Literal["mock", "ollama"] = "mock"
    top_k: int = Field(default=5, ge=1, le=20)
    minimum: float = Field(default=0.28, ge=-1, le=1)
    window: int = Field(default=4096, ge=1024, le=32768)
    document_ids: list[str] = Field(default_factory=list, max_length=30)


def create_app(path=None, encoder=None):
    path = Path(path or os.environ.get("DOCUCHAT_DB", "data/docuchat.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    encoder = encoder if encoder is not None else ingestion.MiniLM()
    work = threading.BoundedSemaphore(1)
    inference = threading.BoundedSemaphore(1)
    cache = OrderedDict()
    cache_lock = threading.Lock()

    def invalidate(base_id):
        with cache_lock:
            for key in list(cache):
                if key[0] == base_id:
                    del cache[key]

    @contextmanager
    def db():
        with closing(sqlite3.connect(path, timeout=10)) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys=ON")
            with connection:
                yield connection

    with db() as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            connection.executescript(Path(__file__).with_name("schema.sql").read_text())
        elif version != 1:
            raise RuntimeError("Unsupported DocuChat schema version.")

    api = FastAPI(title="DocuChat")
    prefix = "/api/v1"
    api.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]", "testserver"]
    )

    @api.middleware("http")
    async def guard_mutations(request, call_next):
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            # Cross-origin browser POSTs can submit multipart bodies even without CORS.
            origin = request.headers.get("origin")
            if origin and request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse({"detail": "Cross-site mutations are disabled."}, status_code=403)
            length = request.headers.get("content-length")
            if length and (not length.isdecimal() or int(length) > ingestion.MAX_BYTES + 65536):
                return JSONResponse({"detail": "Request exceeds the upload limit."}, status_code=413)
        return await call_next(request)

    def require(connection, table, identifier):
        row = connection.execute(f"SELECT * FROM {table} WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise HTTPException(404, "Resource does not exist.")
        return row

    @api.get(prefix + "/health")
    def health():
        return {"status": "ok"}

    @api.get(prefix + "/providers")
    def providers():
        return {"mock": True, "ollama": bool(os.environ.get("DOCUCHAT_OLLAMA_MODEL"))}

    @api.get(prefix + "/knowledge-bases")
    def bases():
        with db() as c:
            return [
                dict(row)
                for row in c.execute("""
                SELECT b.*, (SELECT COUNT(*) FROM documents d WHERE d.base_id=b.id) AS documents,
                (SELECT COUNT(*) FROM chunks k WHERE k.base_id=b.id) AS chunks
                FROM bases b ORDER BY b.created,b.id
            """)
            ]

    @api.post(prefix + "/knowledge-bases", status_code=201)
    def add_base(payload: BaseInput):
        if not payload.name.strip():
            raise HTTPException(422, "Enter a knowledge base name.")
        identifier = uid()
        with db() as c:
            c.execute(
                "INSERT INTO bases(id,name,description,fingerprint) VALUES (?,?,?,?)",
                (identifier, payload.name.strip(), payload.description, encoder.fingerprint),
            )
        return {"id": identifier, **payload.model_dump()}

    @api.patch(prefix + "/knowledge-bases/{identifier}")
    def edit_base(identifier: str, payload: BaseInput):
        if not payload.name.strip():
            raise HTTPException(422, "Enter a knowledge base name.")
        with db() as c:
            require(c, "bases", identifier)
            c.execute(
                "UPDATE bases SET name=?,description=? WHERE id=?",
                (payload.name.strip(), payload.description, identifier),
            )
        return {"id": identifier, **payload.model_dump()}

    @api.delete(prefix + "/knowledge-bases/{identifier}", status_code=204)
    def delete_base(identifier: str):
        with db() as c:
            require(c, "bases", identifier)
            c.execute("DELETE FROM bases WHERE id=?", (identifier,))
        invalidate(identifier)

    document_summary = """
        SELECT d.id,d.filename,d.size,d.status,d.error,d.created,d.duration_ms,d.config,
        (SELECT COUNT(*) FROM chunks k WHERE k.document_id=d.id) AS chunk_count
        FROM documents d
    """

    @api.get(prefix + "/knowledge-bases/{identifier}/documents")
    def documents(identifier: str):
        with db() as c:
            require(c, "bases", identifier)
            return [
                dict(row) for row in c.execute(document_summary + " WHERE d.base_id=?", (identifier,))
            ]

    def process(identifier, config):
        clock = perf_counter()
        with db() as c:
            row = require(c, "documents", identifier)
            base = require(c, "bases", row["base_id"])
        if base["fingerprint"] != encoder.fingerprint:
            raise HTTPException(409, "Embedding configuration differs from the knowledge base.")
        try:
            pages = ingestion.parse(row["filename"], row["raw"])
            chunks = ingestion.split(pages, encoder.offsets, **config.model_dump())
            if not chunks or len(chunks) > 10_000:
                raise ValueError("This configuration must produce between 1 and 10,000 chunks.")
            batches = [
                encoder.encode([chunk.text for chunk in chunks[i : i + 32]])
                for i in range(0, len(chunks), 32)
            ]
            vectors = np.concatenate(batches)
            if vectors.shape != (len(chunks), encoder.dimension) or not np.isfinite(vectors).all():
                raise ValueError("The embedding model returned invalid vectors.")
            if not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4):
                raise ValueError("The embedding model returned unnormalized vectors.")
        except Exception as exc:  # noqa: BLE001 - persist the failed ingestion attempt
            detail = (
                str(exc)
                if isinstance(exc, ValueError) and not isinstance(exc, UnicodeError)
                else (
                    "Processing failed. Check that the file is readable and the configured model is available."
                )
            )
            with db() as c:
                c.execute(
                    """
                    UPDATE documents SET status=CASE WHEN pages IS NULL THEN 'failed' ELSE 'indexed' END,
                    error=?,duration_ms=? WHERE id=?
                """,
                    (detail, elapsed(clock), identifier),
                )
            return {"id": identifier, "status": "failed", "error": detail}
        with db() as c:
            c.execute("BEGIN IMMEDIATE")
            require(c, "documents", identifier)
            c.execute("DELETE FROM chunks WHERE document_id=?", (identifier,))
            c.executemany(
                "INSERT INTO chunks VALUES (?,?,?,?,?,?,?,?,?,?)",
                [
                    (
                        uid(),
                        identifier,
                        row["base_id"],
                        seq,
                        chunk.page,
                        chunk.start,
                        chunk.end,
                        chunk.tokens,
                        chunk.text,
                        vector.astype(np.float32).tobytes(),
                    )
                    for seq, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True))
                ],
            )
            c.execute(
                """
                UPDATE documents SET pages=?,config=?,status='indexed',error=NULL,duration_ms=? WHERE id=?
            """,
                (json.dumps(pages), config.model_dump_json(), elapsed(clock), identifier),
            )
            c.execute("UPDATE bases SET version=version+1 WHERE id=?", (row["base_id"],))
        invalidate(row["base_id"])
        return {"id": identifier, "status": "indexed", "chunk_count": len(chunks)}

    @api.post(prefix + "/knowledge-bases/{identifier}/documents", status_code=201)
    def upload(identifier: str, file: UploadFile):
        raw = file.file.read(ingestion.MAX_BYTES + 1)
        filename = (file.filename or "document").replace("\\", "/").rsplit("/", 1)[-1][:255]
        if (
            not raw
            or len(raw) > ingestion.MAX_BYTES
            or Path(filename).suffix.lower() not in {".pdf", ".txt"}
        ):
            raise HTTPException(422, "Choose a nonempty PDF or UTF-8 TXT file up to 15 MiB.")
        if not work.acquire(blocking=False):
            raise HTTPException(429, "Another document is processing. Retry shortly.")
        try:
            document_id = uid()
            config = ChunkConfig()
            with db() as c:
                require(c, "bases", identifier)
                try:
                    c.execute(
                        """
                        INSERT INTO documents(id,base_id,filename,digest,raw,size,status,config)
                        VALUES (?,?,?,?,?,?,'processing',?)
                    """,
                        (
                            document_id,
                            identifier,
                            filename,
                            hashlib.sha256(raw).hexdigest(),
                            raw,
                            len(raw),
                            config.model_dump_json(),
                        ),
                    )
                except sqlite3.IntegrityError as exc:
                    raise HTTPException(409, "This knowledge base already contains the file.") from exc
            return process(document_id, config)
        finally:
            work.release()

    @api.get(prefix + "/documents/{identifier}")
    def document(identifier: str):
        with db() as c:
            row = require(c, "documents", identifier)
            chunks = [
                dict(i)
                for i in c.execute(
                    """
                SELECT id,seq,page,start,end,tokens,text FROM chunks WHERE document_id=? ORDER BY seq
            """,
                    (identifier,),
                )
            ]
            metadata = {k: row[k] for k in ("id", "filename", "status", "size", "digest", "duration_ms")}
            return {**metadata, "pages": json.loads(row["pages"] or "[]"), "chunks": chunks}

    @api.post(prefix + "/documents/{identifier}/chunk-preview")
    def chunk_preview(identifier: str, config: ChunkConfig):
        if config.overlap >= config.size:
            raise HTTPException(422, "Overlap must be smaller than the chunk size.")
        with db() as c:
            row = require(c, "documents", identifier)
            if row["pages"] is None:
                raise HTTPException(409, "Index the document before previewing its chunks.")
            pages = json.loads(row["pages"])
        chunks = ingestion.split(pages, encoder.offsets, **config.model_dump())
        return {
            "count": len(chunks),
            "chunks": [dict(vars(chunk), seq=seq) for seq, chunk in enumerate(chunks[:100])],
        }

    @api.post(prefix + "/documents/{identifier}/reprocess")
    def reprocess(identifier: str, config: ChunkConfig):
        if config.overlap >= config.size:
            raise HTTPException(422, "Overlap must be smaller than the chunk size.")
        if not work.acquire(blocking=False):
            raise HTTPException(429, "Another document is processing. Retry shortly.")
        try:
            return process(identifier, config)
        finally:
            work.release()

    @api.delete(prefix + "/documents/{identifier}", status_code=204)
    def delete_document(identifier: str):
        with db() as c:
            c.execute("BEGIN IMMEDIATE")
            row = require(c, "documents", identifier)
            c.execute("DELETE FROM documents WHERE id=?", (identifier,))
            c.execute("UPDATE bases SET version=version+1 WHERE id=?", (row["base_id"],))
        invalidate(row["base_id"])

    @api.get(prefix + "/conversations")
    def conversations(base_id: str):
        with db() as c:
            require(c, "bases", base_id)
            return [
                dict(row)
                for row in c.execute(
                    "SELECT * FROM conversations WHERE base_id=? ORDER BY rowid DESC", (base_id,)
                )
            ]

    @api.post(prefix + "/conversations", status_code=201)
    def add_conversation(payload: ConversationInput):
        identifier = uid()
        with db() as c:
            require(c, "bases", payload.base_id)
            c.execute(
                "INSERT INTO conversations(id,base_id,title) VALUES (?,?,?)",
                (identifier, payload.base_id, payload.title),
            )
        return {"id": identifier, **payload.model_dump()}

    @api.patch(prefix + "/conversations/{identifier}")
    def edit_conversation(identifier: str, payload: TitleInput):
        with db() as c:
            require(c, "conversations", identifier)
            c.execute("UPDATE conversations SET title=? WHERE id=?", (payload.title, identifier))
        return {"id": identifier, "title": payload.title}

    @api.delete(prefix + "/conversations/{identifier}", status_code=204)
    def delete_conversation(identifier: str):
        with db() as c:
            require(c, "conversations", identifier)
            c.execute("DELETE FROM conversations WHERE id=?", (identifier,))

    @api.get(prefix + "/conversations/{identifier}/messages")
    def messages(identifier: str):
        with db() as c:
            require(c, "conversations", identifier)
            return [
                dict(row)
                for row in c.execute(
                    """
                SELECT m.*,e.id AS execution_id FROM messages m LEFT JOIN executions e ON e.message_id=m.id
                WHERE conversation_id=? ORDER BY m.rowid
            """,
                    (identifier,),
                )
            ]

    def source_rows(c, base_id, documents=None):
        clause = ""
        params = [base_id]
        if documents:
            clause = f" AND d.id IN ({','.join('?' for _ in documents)})"
            params.extend(documents)
        return [
            dict(row)
            for row in c.execute(
                """
            SELECT k.*,d.filename FROM chunks k JOIN documents d ON d.id=k.document_id
            WHERE k.base_id=? AND d.status='indexed'
        """
                + clause,
                params,
            )
        ]

    @api.post(prefix + "/conversations/{identifier}/messages")
    def ask(identifier: str, payload: Question):
        if not payload.question.strip():
            raise HTTPException(422, "Enter a question.")
        if not inference.acquire(blocking=False):
            raise HTTPException(429, "Another answer is generating. Retry shortly.")
        start = perf_counter()
        try:
            with db() as c:
                c.execute("BEGIN")
                conversation = require(c, "conversations", identifier)
                base_id = conversation["base_id"]
                base = require(c, "bases", base_id)
                if base["fingerprint"] != encoder.fingerprint:
                    raise HTTPException(409, "Knowledge base embedding configuration has changed.")
                for document_id in payload.document_ids:
                    if require(c, "documents", document_id)["base_id"] != base_id:
                        raise HTTPException(404, "Document is outside the selected knowledge base.")
                history = [
                    r[0]
                    for r in c.execute(
                        """
                    SELECT text FROM messages WHERE conversation_id=? AND role='user'
                    ORDER BY rowid DESC LIMIT 3
                """,
                        (identifier,),
                    )
                ][::-1]
                key = (base_id, base["version"], tuple(sorted(set(payload.document_ids))))
                with cache_lock:
                    cached = key in cache
                    index = cache.get(key)
                    if cached:
                        cache.move_to_end(key)
                rows = source_rows(c, base_id, payload.document_ids) if not cached else []
            query = rag.contextualize(payload.question, history)
            embedding_start = perf_counter()
            query_vector = None
            if index is not None or rows:
                if len(encoder.offsets(payload.question)) > 254:
                    raise HTTPException(
                        422, "Shorten the question to fit the embedding model's token limit."
                    )
                if query != payload.question and len(encoder.offsets(query)) > 254:
                    query = payload.question
                query_vector = encoder.encode([query])[0]
                if query_vector.shape != (encoder.dimension,) or not np.isfinite(query_vector).all():
                    raise HTTPException(503, "The embedding model returned an invalid query vector.")
            embedding_ms = elapsed(embedding_start) if query_vector is not None else None
            rank_start = perf_counter()
            if not cached:
                index = rag.VectorIndex(rows) if rows else None
                with cache_lock:
                    cache[key] = index
                    if len(cache) > 4:
                        cache.popitem(last=False)
            ranked = index.rank(query_vector, payload.top_k, payload.minimum) if index else []
            retrieval_ms = elapsed(rank_start)
            candidates = [
                dict({k: v for k, v in row.items() if k != "embedding"}, score=score, rank=i)
                for i, (score, row) in enumerate(ranked, 1)
            ]
            context_start = perf_counter()
            sources, excluded, prompt = rag.build_context(
                payload.question, history, candidates, payload.window
            )
            context_ms = elapsed(context_start)
            generation_start = perf_counter()
            output = (
                rag.generate(payload.provider, prompt, sources, payload.window)
                if sources
                else rag.Generation(rag.ABSTAIN)
            )
            generation_ms = elapsed(generation_start) if sources else None
            if not output.text.strip():
                raise HTTPException(502, "The model returned an empty response.")
            message_id, execution_id = uid(), uid()
            with db() as c:
                c.execute("BEGIN IMMEDIATE")
                require(c, "conversations", identifier)
                current = require(c, "bases", base_id)
                if current["version"] != base["version"]:
                    raise HTTPException(409, "The knowledge base changed during generation. Retry.")
                live_ids = {source["id"] for source in sources}
                citations = rag.validate_citations(output.text, sources, live_ids)
                abstained = output.text.strip() == rag.ABSTAIN
                trace = {
                    "question": payload.question,
                    "search_query": query,
                    "base_id": base_id,
                    "embedding_model": encoder.fingerprint,
                    "provider": payload.provider,
                    "model": os.environ.get("DOCUCHAT_OLLAMA_MODEL")
                    if payload.provider == "ollama"
                    else "mock",
                    "retrieval": "semantic cosine",
                    "settings": payload.model_dump(exclude={"question"}),
                    "candidates": [
                        {"id": s["id"], "rank": s["rank"], "score": s["score"]} for s in candidates
                    ],
                    "selected": [{"id": s["id"], "source_id": s["source_id"]} for s in sources],
                    "excluded": excluded,
                    "abstained": abstained,
                    "missing_citation": not abstained and not citations,
                    "embedding_ms": embedding_ms,
                    "retrieval_ms": retrieval_ms,
                    "context_ms": context_ms,
                    "generation_ms": generation_ms,
                    "total_ms": elapsed(start),
                    "input_tokens": output.input_tokens,
                    "output_tokens": output.output_tokens,
                    "estimated_cost": 0,
                    "input_budget": payload.window - 512,
                    "input_estimate": rag.estimate(rag.SYSTEM) + rag.estimate(prompt)
                    if sources
                    else None,
                }
                c.executemany(
                    "INSERT INTO messages(id,conversation_id,role,text) VALUES (?,?,?,?)",
                    [
                        (uid(), identifier, "user", payload.question),
                        (message_id, identifier, "assistant", output.text),
                    ],
                )
                c.execute(
                    "INSERT INTO executions VALUES (?,?,?)",
                    (execution_id, message_id, json.dumps(trace)),
                )
                c.executemany(
                    "INSERT INTO citations VALUES (?,?,?,?)",
                    [(execution_id, i["source_id"], i["chunk_id"], i["status"]) for i in citations],
                )
            return {"id": message_id, "execution_id": execution_id, "text": output.text}
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except (httpx.HTTPError, KeyError, TypeError, OSError) as exc:
            raise HTTPException(
                503, "The configured model or embedding service is unavailable."
            ) from exc
        finally:
            inference.release()

    @api.get(prefix + "/rag/executions/{identifier}")
    def execution(identifier: str):
        with db() as c:
            row = require(c, "executions", identifier)
            trace = json.loads(row["trace"])
            chunk_ids = {candidate["id"] for candidate in trace["candidates"]}
            source_by_id = {}
            if chunk_ids:
                placeholders = ",".join("?" for _ in chunk_ids)
                source_by_id = {
                    s["id"]: dict(s)
                    for s in c.execute(
                        f"""
                    SELECT k.id,k.text,k.page,k.start,k.end,k.document_id,d.filename FROM chunks k
                    JOIN documents d ON d.id=k.document_id
                    WHERE k.base_id=? AND k.id IN ({placeholders})
                """,
                        (trace["base_id"], *chunk_ids),
                    )
                }
            for field in ("candidates", "selected"):
                trace[field] = [dict(s, evidence=source_by_id.get(s["id"])) for s in trace[field]]
            trace["citations"] = [
                dict(
                    s,
                    status="unavailable"
                    if s["status"] == "valid" and not s["chunk_id"]
                    else s["status"],
                )
                for s in c.execute(
                    "SELECT source_id,chunk_id,status FROM citations WHERE execution_id=?", (identifier,)
                )
            ]
        return trace

    web_root = os.environ.get("DOCUCHAT_WEB_ROOT")
    if web_root:
        api.mount("/", StaticFiles(directory=web_root, html=True), name="web")
    return api


def app():
    """Factory entry point for Uvicorn."""
    return create_app()
