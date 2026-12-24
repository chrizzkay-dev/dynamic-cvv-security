import { defineConfig } from "@playwright/test";

const python = process.platform === "win32" ? ".venv\\Scripts\\python" : ".venv/bin/python";

export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  workers: 3,
  reporter: "list",
  use: {
    baseURL: "http://localhost:3100",
    // Edge viene con Windows 11: no hace falta descargar navegadores.
    channel: process.env.PW_CHANNEL ?? "msedge",
    locale: "es-ES",
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: `${python} tests/e2e_server.py`,
      cwd: "../backend",
      url: "http://127.0.0.1:8100/api/health",
      stderr: "ignore", // Los registros JSON del backend taparían los resultados.
      reuseExistingServer: false,
    },
    {
      command: "npx next build && npx next start -H localhost -p 3100",
      env: { BACKEND_URL: "http://127.0.0.1:8100", NEXT_DIST_DIR: ".next-e2e" },
      url: "http://localhost:3100/login",
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
