// Testes ponta a ponta (Playwright).
// - Padrão: sobe um backend de teste (SQLite temporário) na porta 8001 e o servidor de desenvolvimento na 5174.
// - Contra a stack Docker: E2E_BASE_URL=http://localhost:8080 npm run test:e2e
// - Navegador já instalado em outro caminho: PLAYWRIGHT_CHROMIUM_PATH=/caminho/do/chrome
import { defineConfig, devices } from "@playwright/test";

const externo = process.env.E2E_BASE_URL;
const python = process.env.E2E_PYTHON || (process.platform === "win32" ? "python" : "python3");

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 60_000,
  expect: { timeout: 8_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: externo || "http://localhost:5174",
    locale: "pt-BR",
    timezoneId: "America/Fortaleza",
    trace: "retain-on-failure",
    launchOptions: { executablePath: process.env.PLAYWRIGHT_CHROMIUM_PATH || undefined },
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], channel: undefined }, testIgnore: /responsivo/ },
    { name: "smartphone", use: { viewport: { width: 360, height: 780 }, isMobile: true, hasTouch: true }, testMatch: /responsivo/ },
  ],
  webServer: externo
    ? undefined
    : [
        {
          command: `${python} ../backend/scripts/servidor_e2e.py --porta 8001`,
          url: "http://127.0.0.1:8001/api/v1/health",
          timeout: 90_000,
          reuseExistingServer: false,
        },
        {
          command: "node scripts/dev-server.mjs",
          env: { PORT: "5174", BACKEND_URL: "http://127.0.0.1:8001" },
          url: "http://localhost:5174/index.html",
          reuseExistingServer: false,
        },
      ],
});
