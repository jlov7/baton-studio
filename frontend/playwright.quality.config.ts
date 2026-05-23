import path from "node:path";
import { defineConfig, devices } from "@playwright/test";

const repoRoot = path.resolve(__dirname, "..");
const backendDir = path.join(repoRoot, "backend");
const frontendDir = path.join(repoRoot, "frontend");
const distDir = path.join(repoRoot, "dist");
const qualityDbPath = path.join(distDir, "playwright-quality.sqlite");
const qualityDbUrl = `sqlite+aiosqlite:///${qualityDbPath}`;

function quote(value: string): string {
  return `"${value.replace(/(["\\$`])/g, "\\$1")}"`;
}

export default defineConfig({
  testDir: "./tests",
  testMatch: /quality\.spec\.ts/,
  timeout: 90_000,
  fullyParallel: false,
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:3101",
    trace: "retain-on-failure",
    reducedMotion: "reduce",
    colorScheme: "dark",
    viewport: { width: 1440, height: 1000 },
  },
  projects: [
    { name: "quality-chromium", use: { ...devices["Desktop Chrome"] } },
    { name: "quality-firefox", use: { ...devices["Desktop Firefox"] } },
    { name: "quality-webkit", use: { ...devices["Desktop Safari"] } },
  ],
  webServer: [
    {
      command: [
        `mkdir -p ${quote(distDir)}`,
        `rm -f ${quote(qualityDbPath)}`,
        `cd ${quote(backendDir)}`,
        "uv sync --extra dev",
        `BATON_DATABASE_URL=${quote(qualityDbUrl)} uv run uvicorn baton_substrate.api.main:app --host 127.0.0.1 --port 8787`,
      ].join(" && "),
      url: "http://127.0.0.1:8787/health",
      reuseExistingServer: false,
      timeout: 180_000,
    },
    {
      command: `cd ${quote(frontendDir)} && pnpm install --frozen-lockfile && NEXT_PUBLIC_API_URL=http://127.0.0.1:8787 NEXT_PUBLIC_WS_URL=ws://127.0.0.1:8787 pnpm exec next dev -p 3101`,
      url: "http://127.0.0.1:3101/mission",
      reuseExistingServer: false,
      timeout: 180_000,
    },
  ],
});
