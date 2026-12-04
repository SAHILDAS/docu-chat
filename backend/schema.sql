CREATE TABLE IF NOT EXISTS bases (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL, fingerprint TEXT NOT NULL,
 version INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS documents (
 id TEXT PRIMARY KEY, base_id TEXT NOT NULL REFERENCES bases(id) ON DELETE CASCADE,
 filename TEXT NOT NULL, digest TEXT NOT NULL, raw BLOB NOT NULL, size INTEGER NOT NULL,
 status TEXT NOT NULL, error TEXT, pages TEXT, config TEXT NOT NULL, duration_ms REAL,
 created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(base_id,digest), UNIQUE(id,base_id)
);
CREATE TABLE IF NOT EXISTS chunks (
 id TEXT PRIMARY KEY, document_id TEXT NOT NULL, base_id TEXT NOT NULL, seq INTEGER NOT NULL,
 page INTEGER, start INTEGER NOT NULL, end INTEGER NOT NULL, tokens INTEGER NOT NULL,
 text TEXT NOT NULL, embedding BLOB NOT NULL,
 FOREIGN KEY(document_id,base_id) REFERENCES documents(id,base_id) ON DELETE CASCADE,
 UNIQUE(document_id,seq)
);
CREATE INDEX IF NOT EXISTS chunks_scope ON chunks(base_id,document_id);
CREATE TABLE IF NOT EXISTS conversations (
 id TEXT PRIMARY KEY, base_id TEXT NOT NULL REFERENCES bases(id) ON DELETE CASCADE,
 title TEXT NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS conversations_scope ON conversations(base_id);
CREATE TABLE IF NOT EXISTS messages (
 id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
 role TEXT NOT NULL, text TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'complete',
 created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS messages_scope ON messages(conversation_id);
CREATE TABLE IF NOT EXISTS executions (
 id TEXT PRIMARY KEY, message_id TEXT NOT NULL UNIQUE REFERENCES messages(id) ON DELETE CASCADE,
 trace TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS citations (
 execution_id TEXT NOT NULL REFERENCES executions(id) ON DELETE CASCADE,
 source_id TEXT NOT NULL, chunk_id TEXT REFERENCES chunks(id) ON DELETE SET NULL,
 status TEXT NOT NULL, PRIMARY KEY(execution_id,source_id)
);
CREATE INDEX IF NOT EXISTS citations_chunk ON citations(chunk_id);
PRAGMA user_version = 1;
