---
name: openapi-drift-auditor
description: >
  Audit contract alignment across FastAPI's generated OpenAPI schema,
  docs/specs/openapi.yaml, and frontend/src/api/openapi.d.ts. Trigger whenever
  editing FastAPI routers, Pydantic schemas, docs/specs/openapi.yaml, or
  frontend API client types, or before opening a PR.
---

# QazCord OpenAPI Drift Auditor

Verify that FastAPI runtime routes, `docs/specs/openapi.yaml` (OpenAPI 3.1 single source of truth), and `frontend/src/api/openapi.d.ts` are in sync with zero schema drift.

## Step-by-Step Workflow

1. **Run the automated drift audit script** from the repository root:
   ```bash
   node .agents/skills/openapi-drift-auditor/bin/audit-openapi-drift.mjs
   ```
   This runs:
   - `uv run pytest tests/test_openapi_contract.py -v` (compares FastAPI `app.openapi()` against `docs/specs/openapi.yaml` for paths, methods, parameters, schemas, and response codes)
   - `uvx openapi-spec-validator docs/specs/openapi.yaml` (validates OpenAPI 3.1 syntax and `$ref` integrity)
   - `npm run openapi:check` inside `frontend/` (regenerates `frontend/src/api/openapi.d.ts` and checks `git diff --exit-code -- src/api/openapi.d.ts`)
2. **If FastAPI vs `docs/specs/openapi.yaml` drifts**:
   - Update `docs/specs/openapi.yaml` to match the intentional API change (or fix the FastAPI route/Pydantic model if the code diverged from the spec).
3. **If `frontend/src/api/openapi.d.ts` drifts**:
   - Regenerate typed frontend definitions:
     ```bash
     cd frontend && npm run openapi:generate
     ```
   - Review `git diff frontend/src/api/openapi.d.ts` and fix any TypeScript errors (`cd frontend && npm run build`).
4. **Re-run the audit script** and confirm all 3 gates exit `0`.

## Checklist

- [ ] `uv run pytest tests/test_openapi_contract.py -v` passes with zero path, method, parameter, schema, or status-code mismatches.
- [ ] `uvx openapi-spec-validator docs/specs/openapi.yaml` reports `OK`.
- [ ] `cd frontend && npm run openapi:check` exits `0` with no uncommitted `src/api/openapi.d.ts` diff.
- [ ] Any updated API types compile cleanly (`cd frontend && npm run build`).
