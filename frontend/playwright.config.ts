import { defineConfig } from "@playwright/test";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
const data = mkdtempSync(join(tmpdir(), "opticsflow-e2e-"));
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  use: { baseURL: "http://127.0.0.1:15173" },
  webServer: [
    {
      command:
        "cd .. && .venv/bin/python -B -m uvicorn src.opticsflow.presentation.api.main:app --port 18004 --log-level warning",
      env: {
        OPTICSFLOW_DB_BACKEND: "sqlite",
        OPTICSFLOW_DATA: data,
        OPTICSFLOW_TOKEN: "",
      },
      url: "http://127.0.0.1:18004/health/ready",
    },
    {
      command: "npm run dev -- --port 15173 --host 127.0.0.1",
      env: { API_TARGET: "http://127.0.0.1:18004" },
      url: "http://127.0.0.1:15173",
    },
  ],
});
