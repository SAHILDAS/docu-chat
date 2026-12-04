import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:8731",
    channel: "chrome",
    viewport: { width: 1440, height: 980 },
  },
  webServer: {
    command:
      "cd .. && DOCUCHAT_WEB_ROOT=frontend/dist OMP_NUM_THREADS=2 uv run uvicorn backend.main:app --factory --host 127.0.0.1 --port 8731",
    url: "http://127.0.0.1:8731/api/v1/health",
    timeout: 45_000,
    env: {
      DOCUCHAT_DB:
        process.env.DOCUCHAT_BROWSER_DB ?? "/tmp/docuchat-browser.sqlite3",
    },
  },
});
