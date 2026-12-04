# Running DocuChat

Use Python 3.12, uv and Node 24. If Node is installed with NVM, run `source ~/.nvm/nvm.sh` and `nvm use 24`. Start in the repository root.

```bash
uv sync --locked --python 3.12
npm --prefix frontend ci
export HF_HOME="$PWD/.cache/huggingface"
export OMP_NUM_THREADS=2
DOCUCHAT_ALLOW_MODEL_DOWNLOAD=1 uv run python -c 'from backend.ingestion import MiniLM; print(MiniLM().encode(["warmup"]).shape)'
```

The MiniLM weights and tokenizer are cached by the setup command. Subsequent app runs use cached assets by default. SQLite schema v1 is created at startup when the database is empty. Set `DOCUCHAT_DB` to a different project-local path to create an isolated instance. The app rejects unsupported schema versions.

## Development

Start the backend in one terminal and the frontend in another.

```bash
HF_HOME="$PWD/.cache/huggingface" OMP_NUM_THREADS=2 uv run uvicorn backend.main:app --factory
```

```bash
npm --prefix frontend run dev
```

Open `http://127.0.0.1:5173`. Vite forwards API traffic to port 8000. To serve a production build through FastAPI, run `npm --prefix frontend run build` and set `DOCUCHAT_WEB_ROOT=frontend/dist` when starting the API. Open port 8000 for that mode.

Create a knowledge base, upload `datasets/sample_documents/leave.txt`, then ask about annual leave. On the Documents screen, inspect the source and reprocess it with a different token size or overlap.

## Local Ollama

Confirm a generation model you already approved is installed with `ollama list`. With the loopback service running, export `DOCUCHAT_OLLAMA_MODEL` with the installed local model name, restart FastAPI, and select **Ollama · local**. The adapter uses `http://127.0.0.1:11434`. For the current Compose network the host-based run is the supported Ollama path. Use the default mock without a generation model or credentials.

## Tests and evaluation

```bash
uv run ruff check backend experiments tests
OMP_NUM_THREADS=2 uv run pytest -q
npm --prefix frontend test
npm --prefix frontend run build
uv run python -m experiments.manual
uv run python -m experiments.evaluate --split test --out data/evaluation.json
# Optional real-model comparison after verifying Ollama is configured
uv run python -m experiments.evaluate --provider ollama --split test --out data/ollama.json
```

The evaluator uses a temporary database and the local MiniLM model. It writes per-case JSON. Use `--split dev` when tuning, then evaluate the fixed configuration on `--split test`.

For the browser integration test, install or supply a local Google Chrome and use the cached MiniLM model.

```bash
npm --prefix frontend run build
DOCUCHAT_BROWSER_DB="$(mktemp /tmp/docuchat-browser-XXXXXX.sqlite3)" npm --prefix frontend run test:e2e
```

The test starts and stops a temporary app on port 8731. To compare one direct answer with a grounded request, set `DOCUCHAT_OLLAMA_MODEL` and run `uv run python -m experiments.compare_generation`.

## Docker

```bash
docker compose config --quiet
DOCUCHAT_ALLOW_MODEL_DOWNLOAD=1 docker compose up --build
```

Open `http://127.0.0.1:8000`. The first successful upload populates a named model-cache volume. Subsequent launches can use `docker compose up -d` with downloads disabled. Docker daemon access is required for the build and runtime. The named data volume holds uploads and conversations.

## Troubleshooting

- Model unavailable. Repeat the MiniLM setup command with the same `HF_HOME`. In Compose, enable the download flag for one run.
- Upload fails on a scanned PDF. Use a text-based PDF or a UTF-8 export.
- Ollama unavailable. Confirm the server and model locally. Retrying with Mock checks the rest of the workflow.
- Browser cannot connect. Verify startup logs and use the URL printed by the frontend or API.
- Backend tests are slow. Set `OMP_NUM_THREADS=2` and check whether the execution environment permits local socket pairs used by the in-process HTTP client.
