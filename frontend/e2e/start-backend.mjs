import { execFileSync, spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, "../..");
const dbFile = path.join(__dirname, ".e2e-temp.db");
const backendPort = process.env.E2E_BACKEND_PORT ?? "8000";
const venvPython = path.join(
  repoRoot,
  ".venv",
  process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
);
const python = fs.existsSync(venvPython) ? venvPython : "uv";
const pythonArgs = (args) => (python === "uv" ? ["run", ...args] : ["-m", ...args]);

for (const file of [dbFile, `${dbFile}-shm`, `${dbFile}-wal`]) {
  if (fs.existsSync(file)) fs.rmSync(file, { force: true });
}

const env = {
  ...process.env,
  DATABASE_URL: `sqlite+aiosqlite:///${dbFile.replace(/\\/g, "/")}`,
  REDIS_URL: "redis://127.0.0.1:6399/0",
  AUTH_REGISTER_RATE_LIMIT: "10",
  JWT_SECRET: "e2e-test-secret-key-at-least-32-bytes",
  VOICE_PROVIDER: "mock",
  STORAGE_PROVIDER: "mock",
  TELEGRAM_PROVIDER: "mock",
};

execFileSync(python, pythonArgs(["alembic", "upgrade", "head"]), {
  cwd: repoRoot,
  env,
  stdio: "inherit",
});

const server = spawn(
  python,
  pythonArgs(["uvicorn", "webfront.main:app", "--app-dir", "src", "--host", "127.0.0.1", "--port", backendPort]),
  { cwd: repoRoot, env, stdio: "inherit" },
);

const shutdown = () => {
  server.kill("SIGTERM");
  process.exit(0);
};
process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
server.on("exit", (code) => process.exit(code ?? 0));
