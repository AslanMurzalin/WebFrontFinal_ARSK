import { spawnSync } from "node:child_process";
import path from "node:path";
import process from "node:process";

const repoRoot = process.cwd();
const frontendDir = path.join(repoRoot, "frontend");
const isWin = process.platform === "win32";

const checks = [
  {
    name: "FastAPI vs docs/specs/openapi.yaml contract test",
    cmd: "uv",
    args: ["run", "pytest", "tests/test_openapi_contract.py", "-v"],
    cwd: repoRoot,
    remediation: "Update docs/specs/openapi.yaml (or FastAPI route/schema) so paths, methods, params, schemas, and status codes match.",
  },
  {
    name: "OpenAPI 3.1 spec validator",
    cmd: "uvx",
    args: ["openapi-spec-validator", "docs/specs/openapi.yaml"],
    cwd: repoRoot,
    remediation: "Fix OpenAPI 3.1 syntax or $ref errors in docs/specs/openapi.yaml.",
  },
  {
    name: "Frontend openapi.d.ts freshness check",
    cmd: isWin ? "cmd.exe" : "npm",
    args: isWin ? ["/c", "npm", "run", "openapi:check"] : ["run", "openapi:check"],
    cwd: frontendDir,
    remediation: "Run: cd frontend && npm run openapi:generate",
  },
];

let failed = 0;

for (const check of checks) {
  console.log(`\n=== ${check.name} ===`);
  const res = spawnSync(check.cmd, check.args, {
    cwd: check.cwd,
    stdio: "inherit",
    shell: false,
  });
  if (res.status !== 0) {
    failed += 1;
    console.error(`[DRIFT/FAIL] ${check.name} (exit=${res.status})`);
    console.error(`  Fix command/action: ${check.remediation}`);
  } else {
    console.log(`[PASS] ${check.name}`);
  }
}

console.log(`\nOpenAPI Drift Audit Summary: ${checks.length - failed}/${checks.length} checks passed.`);
if (failed > 0) {
  console.log("Regeneration commands if needed:");
  console.log("  1. uv run pytest tests/test_openapi_contract.py -v");
  console.log("  2. uvx openapi-spec-validator docs/specs/openapi.yaml");
  console.log("  3. cd frontend && npm run openapi:generate && npm run build");
  process.exit(1);
}
