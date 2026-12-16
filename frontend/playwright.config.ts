import { defineConfig } from "@playwright/test";

const backendPort = process.env.E2E_BACKEND_PORT ?? "8000";
const frontendPort = process.env.E2E_FRONTEND_PORT ?? "3000";
const apiUrl = `http://127.0.0.1:${backendPort}`;

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  fullyParallel: false,
  retries: 0,
  use: {
    baseURL: `http://127.0.0.1:${frontendPort}`,
    headless: true,
  },
  webServer: [
    {
      command: "node e2e/start-backend.mjs",
      url: `${apiUrl}/api/v1/healthz`,
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: `npm run dev -- --hostname 127.0.0.1 --port ${frontendPort}`,
      url: `http://127.0.0.1:${frontendPort}`,
      reuseExistingServer: false,
      timeout: 60_000,
      env: {
        NEXT_PUBLIC_API_URL: apiUrl,
        NEXT_PUBLIC_WS_URL: `ws://127.0.0.1:${backendPort}/ws`,
        E2E_BACKEND_PORT: backendPort,
        E2E_FRONTEND_PORT: frontendPort,
      },
    },
  ],
});
