import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import {
  BookOpen,
  FileText,
  Layers,
  MessageSquare,
  Moon,
  PanelRight,
  Plus,
  Send,
  Sun,
  Upload,
  Workflow,
} from "lucide-react";
import ReactMarkdown from "react-markdown";
import { api, citationPattern, type Execution, type Passage } from "./api";
import "./style.css";

type Base = {
  id: string;
  name: string;
  description: string;
  documents: number;
  chunks: number;
};
type Doc = {
  id: string;
  filename: string;
  status: string;
  error: string | null;
  chunk_count: number;
};
type Preview = {
  count: number;
  chunks: {
    seq: number;
    page: number | null;
    tokens: number;
    start: number;
    end: number;
    text: string;
  }[];
};
type Detail = {
  pages: [number | null, string][];
  chunks: { id: string; page: number | null; tokens: number; text: string }[];
};
type Conversation = { id: string; title: string };
type Message = {
  id: string;
  role: string;
  text: string;
  execution_id: string | null;
};
type View = "chat" | "documents" | "learn";
type Editor = { name: string; description: string; edit: boolean };

function App() {
  const [bases, setBases] = useState<Base[]>([]);
  const [base, setBase] = useState("");
  const [docs, setDocs] = useState<Doc[]>([]);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [conversation, setConversation] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [view, setView] = useState<View>("chat");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [editor, setEditor] = useState<Editor>();
  const [question, setQuestion] = useState("");
  const [execution, setExecution] = useState<Execution>();
  const [source, setSource] = useState("");
  const [panel, setPanel] = useState(false);
  const [trace, setTrace] = useState(false);
  const [provider, setProvider] = useState("mock");
  const [ollama, setOllama] = useState(false);
  const [topK, setTopK] = useState(5);
  const [minimum, setMinimum] = useState(0.28);
  const [filter, setFilter] = useState("");
  const [detail, setDetail] = useState<{ doc: Doc; data: Detail }>();
  const [preview, setPreview] = useState<Preview>();
  const [size, setSize] = useState(128);
  const [overlap, setOverlap] = useState(16);
  const [strategy, setStrategy] = useState("recursive");
  const [dark, setDark] = useState(
    () => localStorage.getItem("docuchat-theme") === "dark",
  );
  const selectedBase = bases.find((item) => item.id === base);
  const selectedConversation = conversations.find(
    (item) => item.id === conversation,
  );

  useEffect(() => {
    let active = true;
    api<Base[]>("/knowledge-bases")
      .then((items) => {
        if (active) {
          setBases(items);
          setBase(items[0]?.id ?? "");
        }
      })
      .catch(report);
    api<{ ollama: boolean }>("/providers")
      .then((data) => setOllama(data.ollama))
      .catch(report);
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    setConversation("");
    setMessages([]);
    setExecution(undefined);
    setDetail(undefined);
    setPreview(undefined);
    setFilter("");
    setDocs([]);
    setConversations([]);
    if (!base) return;
    let active = true;
    Promise.all([
      api<Doc[]>(`/knowledge-bases/${base}/documents`),
      api<Conversation[]>(`/conversations?base_id=${base}`),
    ])
      .then(([documents, chats]) => {
        if (active) {
          setDocs(documents);
          setConversations(chats);
        }
      })
      .catch(report);
    return () => {
      active = false;
    };
  }, [base]);

  useEffect(() => {
    if (!conversation) {
      setMessages([]);
      return;
    }
    let active = true;
    api<Message[]>(`/conversations/${conversation}/messages`)
      .then((items) => {
        if (active) setMessages(items);
      })
      .catch(report);
    return () => {
      active = false;
    };
  }, [conversation]);

  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("docuchat-theme", dark ? "dark" : "light");
  }, [dark]);

  function report(reason: unknown) {
    setError(reason instanceof Error ? reason.message : String(reason));
  }

  async function run(label: string, action: () => Promise<void>) {
    setBusy(label);
    setError("");
    try {
      await action();
    } catch (reason) {
      report(reason);
    } finally {
      setBusy("");
    }
  }

  async function refreshDocuments() {
    const [documents, items] = await Promise.all([
      api<Doc[]>(`/knowledge-bases/${base}/documents`),
      api<Base[]>("/knowledge-bases"),
    ]);
    setDocs(documents);
    setBases(items);
  }

  async function upload(files: FileList | null) {
    if (!files?.length || !base || busy) return;
    await run("Processing documents…", async () => {
      const failures: string[] = [];
      for (const file of Array.from(files)) {
        const data = new FormData();
        data.set("file", file);
        try {
          const result = await api<{ status: string; error?: string }>(
            `/knowledge-bases/${base}/documents`,
            "POST",
            data,
          );
          if (result.status === "failed")
            failures.push(`${file.name}: ${result.error}`);
        } catch (reason) {
          failures.push(`${file.name}: ${(reason as Error).message}`);
        }
      }
      await refreshDocuments();
      if (failures.length) setError(failures.join(" · "));
    });
  }

  async function openExecution(id: string, label = "") {
    await run("Loading evidence…", async () => {
      setExecution(await api<Execution>(`/rag/executions/${id}`));
      setSource(label);
      setPanel(true);
      setTrace(false);
    });
  }

  async function ask(event: FormEvent) {
    event.preventDefault();
    if (!question.trim() || !base || busy) return;
    await run("Retrieving evidence and generating…", async () => {
      let id = conversation;
      if (!id) {
        const title = question.trim().slice(0, 75);
        const chat = await api<Conversation>("/conversations", "POST", {
          base_id: base,
          title,
        });
        id = chat.id;
        setConversations((items) => [chat, ...items]);
        setConversation(id);
      }
      const answer = await api<{ execution_id: string }>(
        `/conversations/${id}/messages`,
        "POST",
        {
          question,
          provider,
          top_k: topK,
          minimum,
          document_ids: filter ? [filter] : [],
        },
      );
      setMessages(await api<Message[]>(`/conversations/${id}/messages`));
      setQuestion("");
      setExecution(
        await api<Execution>(`/rag/executions/${answer.execution_id}`),
      );
      setSource("");
      setPanel(true);
    });
  }

  function renderAnswer(message: Message) {
    function annotate(children: ReactNode): ReactNode {
      if (Array.isArray(children)) return children.map(annotate);
      if (typeof children !== "string") return children;
      return children.split(citationPattern).map((part, index) =>
        /^\[S\d+\]$/.test(part) ? (
          <button
            className="citation"
            key={index}
            onClick={() =>
              message.execution_id &&
              void openExecution(message.execution_id, part.slice(1, -1))
            }
          >
            {part}
          </button>
        ) : (
          part
        ),
      );
    }
    return (
      <ReactMarkdown
        skipHtml
        components={{
          p: ({ children }) => <p>{annotate(children)}</p>,
          li: ({ children }) => <li>{annotate(children)}</li>,
          a: ({ children }) => <span>{children}</span>,
          img: () => null,
        }}
      >
        {message.text}
      </ReactMarkdown>
    );
  }

  function renderPassage(item: Passage) {
    const status = execution?.citations.find(
      (citation) => citation.source_id === item.source_id,
    )?.status;
    return (
      <article
        className={
          source && item.source_id === source ? "passage active" : "passage"
        }
        key={item.id}
      >
        <strong>{item.source_id ?? `Rank ${item.rank}`}</strong>{" "}
        <span>{item.evidence?.filename ?? "Source unavailable"}</span>
        {item.evidence?.page && <span> · Page {item.evidence.page}</span>}
        {item.score !== undefined && (
          <small>Cosine similarity {item.score.toFixed(3)}</small>
        )}
        {status && (
          <small className={status === "valid" ? "status-success" : "status-danger"}>
            Citation {status}
          </small>
        )}
        {item.evidence && <p>{item.evidence.text}</p>}
      </article>
    );
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <Layers size={22} /> <strong>DocuChat</strong>
        </div>
        <div className="scope">
          <label htmlFor="base">Knowledge base</label>
          <select
            id="base"
            value={base}
            disabled={!!busy}
            onChange={(e) => setBase(e.target.value)}
          >
            <option value="">Select a knowledge base</option>
            {bases.map((item) => (
              <option value={item.id} key={item.id}>
                {item.name}
              </option>
            ))}
          </select>
          <button
            disabled={!!busy}
            className="secondary"
            onClick={() =>
              setEditor({ name: "", description: "", edit: false })
            }
          >
            <Plus size={15} /> New knowledge base
          </button>
        </div>
        <nav aria-label="Workspace">
          <button
            className={view === "chat" ? "current" : ""}
            onClick={() => setView("chat")}
          >
            <MessageSquare size={17} /> Document chat
          </button>
          <button
            className={view === "documents" ? "current" : ""}
            onClick={() => setView("documents")}
          >
            <FileText size={17} /> Documents{" "}
            {selectedBase && <span>{selectedBase.documents}</span>}
          </button>
          <button
            className={view === "learn" ? "current" : ""}
            onClick={() => setView("learn")}
          >
            <BookOpen size={17} /> Learning guide
          </button>
        </nav>
        <div className="conversation-list">
          <div className="row">
            <strong>Conversations</strong>
            <button
              aria-label="New conversation"
              className="icon"
              disabled={!base || !!busy}
              onClick={() => {
                setConversation("");
                setExecution(undefined);
                setView("chat");
              }}
            >
              <Plus size={17} />
            </button>
          </div>
          {conversations.map((item) => (
            <button
              disabled={!!busy}
              key={item.id}
              className={conversation === item.id ? "current" : ""}
              onClick={() => {
                setConversation(item.id);
                setExecution(undefined);
                setView("chat");
              }}
            >
              {item.title}
            </button>
          ))}
        </div>
        <button className="theme" onClick={() => setDark(!dark)}>
          {dark ? <Sun size={16} /> : <Moon size={16} />}{" "}
          {dark ? "Light theme" : "Dark theme"}
        </button>
      </aside>

      <main>
        <header>
          <div>
            <h1>
              {view === "chat"
                ? "Document chat"
                : view === "documents"
                  ? "Documents"
                  : "Learning guide"}
            </h1>
            <span>{selectedBase?.name ?? "Local workspace"}</span>
          </div>
          {view === "chat" && (
            <button className="secondary" onClick={() => setPanel(!panel)}>
              <PanelRight size={17} /> Evidence
            </button>
          )}
        </header>
        {error && (
          <div className="notice" role="alert">
            {error}
            <button onClick={() => setError("")} aria-label="Dismiss error">
              ×
            </button>
          </div>
        )}
        {busy && (
          <div className="progress" role="status">
            {busy}
          </div>
        )}

        {view === "chat" && (
          <>
            {selectedConversation && (
              <div className="chat-actions">
                <strong>{selectedConversation.title}</strong>
                <button
                  disabled={!!busy}
                  onClick={() => {
                    const title = window
                      .prompt("Conversation title", selectedConversation.title)
                      ?.trim();
                    if (title)
                      void run("Saving…", async () => {
                        await api(`/conversations/${conversation}`, "PATCH", {
                          title,
                        });
                        setConversations(
                          await api<Conversation[]>(
                            `/conversations?base_id=${base}`,
                          ),
                        );
                      });
                  }}
                >
                  Rename
                </button>
                <button
                  className="danger"
                  disabled={!!busy}
                  onClick={() => {
                    if (window.confirm("Delete this conversation?"))
                      void run("Deleting…", async () => {
                        await api(`/conversations/${conversation}`, "DELETE");
                        setConversations((items) =>
                          items.filter((item) => item.id !== conversation),
                        );
                        setConversation("");
                        setExecution(undefined);
                      });
                  }}
                >
                  Delete
                </button>
              </div>
            )}
            <div className="chat-feed">
              {!messages.length && (
                <section className="empty">
                  <div className="empty-icon">
                    <MessageSquare size={26} />
                  </div>
                  <h2>Ask your documents</h2>
                  <p>
                    {base
                      ? "Ask a question about this knowledge base and inspect the passages used to answer it."
                      : "Create a knowledge base to upload your first document."}
                  </p>
                  <button
                    className="secondary"
                    onClick={() =>
                      base
                        ? setView("documents")
                        : setEditor({ name: "", description: "", edit: false })
                    }
                  >
                    {base ? "Manage documents" : "Create knowledge base"}
                  </button>
                </section>
              )}
              {messages.map((message) => (
                <article className={`message ${message.role}`} key={message.id}>
                  <strong>
                    {message.role === "user" ? "You" : "DocuChat"}
                  </strong>
                  {message.role === "user" ? (
                    <p>{message.text}</p>
                  ) : (
                    renderAnswer(message)
                  )}
                  {message.execution_id && (
                    <div className="message-actions">
                      <button
                        onClick={() =>
                          void openExecution(message.execution_id!)
                        }
                      >
                        <Workflow size={15} /> Inspect run
                      </button>
                      <button
                        onClick={() =>
                          void navigator.clipboard
                            .writeText(message.text)
                            .catch(report)
                        }
                      >
                        Copy
                      </button>
                    </div>
                  )}
                </article>
              ))}
            </div>
            <form className="composer" onSubmit={ask}>
              <div className="settings">
                <label>
                  Model{" "}
                  <select
                    value={provider}
                    onChange={(e) => setProvider(e.target.value)}
                  >
                    <option value="mock">Mock · simulated</option>
                    <option value="ollama" disabled={!ollama}>
                      Ollama · local
                    </option>
                  </select>
                </label>
                <details>
                  <summary>Retrieval settings</summary>
                  <div className="retrieval-settings">
                    <label>
                      Top-K{" "}
                      <input
                        type="number"
                        min={1}
                        max={20}
                        required
                        value={topK}
                        onChange={(e) => setTopK(Number(e.target.value))}
                      />
                    </label>
                    <label>
                      Minimum cosine{" "}
                      <input
                        type="number"
                        min={-1}
                        max={1}
                        step=".01"
                        required
                        value={minimum}
                        onChange={(e) => setMinimum(Number(e.target.value))}
                      />
                    </label>
                    <label>
                      Document{" "}
                      <select
                        value={filter}
                        onChange={(e) => setFilter(e.target.value)}
                      >
                        <option value="">All indexed documents</option>
                        {docs
                          .filter((doc) => doc.status === "indexed")
                          .map((doc) => (
                            <option key={doc.id} value={doc.id}>
                              {doc.filename}
                            </option>
                          ))}
                      </select>
                    </label>
                  </div>
                </details>
              </div>
              <div className="question">
                <textarea
                  aria-label="Question"
                  maxLength={2000}
                  rows={2}
                  placeholder="Ask a question about your documents…"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                />
                <button
                  type="submit"
                  className="primary icon"
                  aria-label="Send question"
                  disabled={!base || !question.trim() || !!busy}
                >
                  <Send size={18} />
                </button>
              </div>
            </form>
          </>
        )}

        {view === "documents" && (
          <section className="content">
            {!selectedBase ? (
              <p>Select or create a knowledge base to manage documents.</p>
            ) : (
              <>
                <div className="row">
                  <div>
                    <h2>{selectedBase.name}</h2>
                    <p>
                      {selectedBase.description ||
                        `${selectedBase.chunks} indexed chunks`}
                    </p>
                  </div>
                  <div className="row">
                    <button
                      className="secondary"
                      disabled={!!busy}
                      onClick={() =>
                        setEditor({
                          name: selectedBase.name,
                          description: selectedBase.description,
                          edit: true,
                        })
                      }
                    >
                      Edit
                    </button>
                    <button
                      className="secondary danger"
                      disabled={!!busy}
                      onClick={() => {
                        if (
                          window.confirm(
                            "Delete this knowledge base, its documents, and conversations?",
                          )
                        )
                          void run("Deleting…", async () => {
                            await api(`/knowledge-bases/${base}`, "DELETE");
                            const items = await api<Base[]>("/knowledge-bases");
                            setBases(items);
                            setBase(items[0]?.id ?? "");
                          });
                      }}
                    >
                      Delete
                    </button>
                  </div>
                </div>
                <label
                  className="drop"
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={(e) => {
                    e.preventDefault();
                    void upload(e.dataTransfer.files);
                  }}
                >
                  <Upload size={24} />
                  <strong>Upload or drop documents</strong>
                  <span>PDF and UTF-8 TXT · up to 15 MiB each</span>
                  <input
                    type="file"
                    aria-label="Upload documents"
                    accept=".pdf,.txt"
                    multiple
                    disabled={!!busy}
                    onChange={(e) => {
                      void upload(e.target.files);
                      e.target.value = "";
                    }}
                  />
                </label>
                {docs.map((doc) => (
                  <article className="document" key={doc.id}>
                    <FileText size={20} />
                    <div>
                      <strong>{doc.filename}</strong>
                      <small className={
                        doc.status === "indexed" ? "status-success" :
                        doc.status === "failed" ? "status-danger" : undefined
                      }>
                        {doc.status} · {doc.chunk_count} chunks
                      </small>
                      {doc.error && <small className="warning">{doc.error}</small>}
                    </div>
                    <button
                      className="secondary"
                      disabled={!!busy}
                      onClick={() =>
                        void run("Loading document…", async () => {
                          setPreview(undefined);
                          setDetail({
                            doc,
                            data: await api<Detail>(`/documents/${doc.id}`),
                          });
                        })
                      }
                    >
                      Inspect
                    </button>
                    <button
                      className="secondary danger"
                      disabled={!!busy}
                      onClick={() => {
                        if (window.confirm(`Delete ${doc.filename}?`))
                          void run("Deleting…", async () => {
                            await api(`/documents/${doc.id}`, "DELETE");
                            setDetail(undefined);
                            setExecution(undefined);
                            if (filter === doc.id) setFilter("");
                            await refreshDocuments();
                          });
                      }}
                    >
                      Delete
                    </button>
                  </article>
                ))}
                {detail && (
                  <div className="document-detail">
                    <div className="row">
                      <h3>{detail.doc.filename}</h3>
                      <button onClick={() => setDetail(undefined)}>
                        Close
                      </button>
                    </div>
                    <form
                      className="reprocess"
                      onSubmit={(e) => {
                        e.preventDefault();
                        void run("Reprocessing…", async () => {
                          const id = detail.doc.id;
                          const result = await api<{
                            status: string;
                            error?: string;
                          }>(`/documents/${id}/reprocess`, "POST", {
                            size,
                            overlap,
                            strategy,
                          });
                          await refreshDocuments();
                          if (result.status === "failed")
                            throw new Error(result.error);
                          setDetail({
                            ...detail,
                            data: await api<Detail>(`/documents/${id}`),
                          });
                          setExecution(undefined);
                        });
                      }}
                    >
                      <label>
                        Strategy{" "}
                        <select
                          value={strategy}
                          onChange={(e) => setStrategy(e.target.value)}
                        >
                          <option value="recursive">Recursive</option>
                          <option value="fixed">Fixed</option>
                        </select>
                      </label>
                      <label>
                        Tokens{" "}
                        <input
                          type="number"
                          min={8}
                          max={254}
                          value={size}
                          onChange={(e) => setSize(Number(e.target.value))}
                        />
                      </label>
                      <label>
                        Overlap{" "}
                        <input
                          type="number"
                          min={0}
                          max={size - 1}
                          value={overlap}
                          onChange={(e) => setOverlap(Number(e.target.value))}
                        />
                      </label>
                      <button className="secondary" disabled={!!busy}>
                        Reprocess
                      </button>
                      <button
                        type="button"
                        className="secondary"
                        disabled={!!busy || detail.doc.status !== "indexed"}
                        onClick={() =>
                          void run("Previewing chunks…", async () => {
                            setPreview(
                              await api<Preview>(
                                `/documents/${detail.doc.id}/chunk-preview`,
                                "POST",
                                { size, overlap, strategy },
                              ),
                            );
                          })
                        }
                      >
                        Preview configuration
                      </button>
                    </form>
                    {preview && (
                      <details open>
                        <summary>
                          Preview: {preview.count} chunks ·{" "}
                          {detail.data.chunks.length} currently indexed
                        </summary>
                        {preview.count > preview.chunks.length && (
                          <p>
                            Showing the first {preview.chunks.length} chunks.
                          </p>
                        )}
                        {preview.chunks.map((chunk) => (
                          <article className="passage" key={chunk.seq}>
                            <small>
                              Chunk {chunk.seq + 1} · {chunk.tokens} tokens ·{" "}
                              {chunk.end - chunk.start} characters
                              {chunk.page ? ` · page ${chunk.page}` : ""}
                            </small>
                            <p>{chunk.text}</p>
                          </article>
                        ))}
                      </details>
                    )}
                    <details>
                      <summary>Extracted text</summary>
                      {detail.data.pages.map(([page, text], i) => (
                        <pre key={i}>
                          {page ? `Page ${page}\n` : ""}
                          {text}
                        </pre>
                      ))}
                    </details>
                    <details>
                      <summary>
                        {detail.data.chunks.length} indexed chunks
                      </summary>
                      {detail.data.chunks.map((chunk, i) => (
                        <article className="passage" key={chunk.id}>
                          <small>
                            Chunk {i + 1} · {chunk.tokens} encoder tokens
                            {chunk.page ? ` · page ${chunk.page}` : ""}
                          </small>
                          <p>{chunk.text}</p>
                        </article>
                      ))}
                    </details>
                  </div>
                )}
              </>
            )}
          </section>
        )}

        {view === "learn" && (
          <section className="content guide">
            <h2>How an answer is built</h2>
            <h3>Index the evidence</h3>
            <p>
              DocuChat extracts readable text, splits it into passages, and
              embeds each passage into a searchable vector.
            </p>
            <h3>Retrieve and assemble context</h3>
            <p>
              The query embedding is compared with passage embeddings in the
              selected knowledge base. The highest-ranked passages compete for
              the model’s context budget.
            </p>
            <h3>Validate sources</h3>
            <p>
              A valid source identifier points to evidence sent with the
              question. Read that passage to decide whether it supports the
              answer’s claim.
            </p>
            <h3>Evaluate retrieval and generation</h3>
            <p>
              Check whether the right passages were found before grading the
              resulting answer. The mock provider demonstrates application
              behavior. Use a local real model to evaluate generation quality.
            </p>
          </section>
        )}
      </main>

      {view === "chat" && panel && (
        <aside className="evidence">
          <div className="row">
            <h2>Evidence</h2>
            <button
              className="icon"
              aria-label="Close evidence"
              onClick={() => setPanel(false)}
            >
              ×
            </button>
          </div>
          {!execution ? (
            <p>Ask a question or open an earlier run to inspect its sources.</p>
          ) : (
            <>
              <div className="tabs">
                <button
                  className={!trace ? "current" : ""}
                  onClick={() => setTrace(false)}
                >
                  Sources
                </button>
                <button
                  className={trace ? "current" : ""}
                  onClick={() => setTrace(true)}
                >
                  Execution
                </button>
              </div>
              {trace ? (
                <>
                  <dl>
                    <dt>Original question</dt>
                    <dd>{execution.question}</dd>
                    <dt>Search query</dt>
                    <dd>{execution.search_query}</dd>
                    <dt>Embedding model</dt>
                    <dd>{execution.embedding_model}</dd>
                    <dt>Generator</dt>
                    <dd>{execution.model}</dd>
                    <dt>Retrieval</dt>
                    <dd>{execution.retrieval}</dd>
                    <dt>Timings</dt>
                    <dd>
                      Embedding{" "}
                      {execution.embedding_ms === null
                        ? "Unavailable"
                        : `${execution.embedding_ms} ms`}{" "}
                      · Retrieval {execution.retrieval_ms} ms · Context{" "}
                      {execution.context_ms} ms · Generation{" "}
                      {execution.generation_ms === null
                        ? "Unavailable"
                        : `${execution.generation_ms} ms`}{" "}
                      · Total {execution.total_ms} ms
                    </dd>
                    <dt>Input / output tokens</dt>
                    <dd>
                      {execution.input_tokens ?? "Unavailable"} /{" "}
                      {execution.output_tokens ?? "Unavailable"}
                    </dd>
                    <dt>Context utilization estimate</dt>
                    <dd>
                      {execution.input_estimate === null
                        ? "Unavailable"
                        : `${execution.input_estimate} / ${execution.input_budget}`}
                    </dd>
                    <dt>API cost</dt>
                    <dd>${execution.estimated_cost}</dd>
                    <dt>Excluded passages</dt>
                    <dd>
                      {execution.excluded
                        .map((item) => item.reason)
                        .join(", ") || "None"}
                    </dd>
                  </dl>
                  {execution.candidates.map(renderPassage)}
                </>
              ) : (
                <>
                  {execution.missing_citation && (
                    <p className="warning">
                      The answer contains no source citation.
                    </p>
                  )}
                  {execution.citations
                    .filter((item) => item.status === "invalid")
                    .map((item) => (
                      <p className="warning" key={item.source_id}>
                        Invalid citation [{item.source_id}]
                      </p>
                    ))}
                  {!execution.selected.length && (
                    <p>No passages were included in the prompt.</p>
                  )}
                  {execution.selected.map(renderPassage)}
                </>
              )}
            </>
          )}
        </aside>
      )}

      {editor && (
        <div className="overlay">
          <form
            role="dialog"
            aria-modal="true"
            aria-label="Knowledge base"
            className="dialog"
            onSubmit={(e) => {
              e.preventDefault();
              void run("Saving knowledge base…", async () => {
                const created = await api<Base>(
                  editor.edit ? `/knowledge-bases/${base}` : "/knowledge-bases",
                  editor.edit ? "PATCH" : "POST",
                  { name: editor.name, description: editor.description },
                );
                setBases(await api<Base[]>("/knowledge-bases"));
                setBase(created.id);
                setEditor(undefined);
                setView("documents");
              });
            }}
          >
            <h2>
              {editor.edit ? "Edit knowledge base" : "Create knowledge base"}
            </h2>
            <label>
              Name
              <input
                autoFocus
                required
                maxLength={100}
                value={editor.name}
                onChange={(e) => setEditor({ ...editor, name: e.target.value })}
              />
            </label>
            <label>
              Description
              <textarea
                maxLength={1000}
                value={editor.description}
                onChange={(e) =>
                  setEditor({ ...editor, description: e.target.value })
                }
              />
            </label>
            <div className="row">
              <button
                className="secondary"
                type="button"
                onClick={() => setEditor(undefined)}
              >
                Cancel
              </button>
              <button className="primary" disabled={!!busy}>
                Save knowledge base
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
