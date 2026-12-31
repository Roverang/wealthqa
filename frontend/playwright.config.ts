import { defineConfig } from "@playwright/test";
import { existsSync } from "node:fs";

const venv = ["../backend/.venv/Scripts/python.exe", "../backend/.venv/bin/python"].find((p) => existsSync(p));
const python = venv ? `"${venv}"` : "python";

export default defineConfig({
  testDir: "e2e",
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:4173",
    channel: process.env.PW_CHANNEL,
    viewport: { width: 1440, height: 900 },
    trace: "retain-on-failure",
  },
  // Its own database, wiped and reseeded on every run.
  webServer: [
    {
      command: `${python} ../scripts/serve_api.py --database wealthqa_e2e --port 8001 --fresh`,
      url: "http://127.0.0.1:8001/api/health",
      timeout: 120_000,
    },
    {
      command: "npm run build && npm run preview -- --host 127.0.0.1 --strictPort",
      url: "http://127.0.0.1:4173",
      env: { API_TARGET: "http://127.0.0.1:8001" },
      timeout: 120_000,
    },
  ],
});
