from pathlib import Path
from typing import Any

import yaml

from webfront.main import app


def _resolve(doc: dict[str, Any], obj: Any) -> dict[str, Any]:
    while isinstance(obj, dict) and "$ref" in obj:
        cur: Any = doc
        for part in obj["$ref"].lstrip("#/").split("/"):
            cur = cur[part]
        obj = cur
    return obj if isinstance(obj, dict) else {}


def _schema_properties(doc: dict[str, Any], schema: Any) -> set[str]:
    resolved = _resolve(doc, schema)
    if "anyOf" in resolved and not resolved.get("properties"):
        for branch in resolved["anyOf"]:
            branch_resolved = _resolve(doc, branch)
            if branch_resolved.get("type") != "null":
                resolved = branch_resolved
                break
    if resolved.get("type") == "array":
        resolved = _resolve(doc, resolved.get("items", {}))
    props = resolved.get("properties", {})
    return set(props.keys()) if isinstance(props, dict) else set()


def test_openapi_paths_methods_params_schemas_and_codes_match_fastapi() -> None:
    spec = yaml.safe_load(Path("docs/specs/openapi.yaml").read_text(encoding="utf-8"))
    runtime = app.openapi()

    http_methods = {"get", "post", "put", "patch", "delete"}
    runtime_paths = {
        path.removeprefix("/api/v1"): {
            method.lower(): op
            for method, op in ops.items()
            if method.lower() in http_methods
        }
        for path, ops in runtime["paths"].items()
        if path.startswith("/api/v1/")
    }
    documented_paths = {
        path: {
            method.lower(): op
            for method, op in ops.items()
            if method.lower() in http_methods
        }
        for path, ops in spec["paths"].items()
    }

    assert set(documented_paths.keys()) == set(runtime_paths.keys())

    for path, doc_ops in documented_paths.items():
        rt_ops = runtime_paths[path]
        assert set(doc_ops.keys()) == set(rt_ops.keys()), f"Method mismatch for {path}"

        for method, doc_op in doc_ops.items():
            rt_op = rt_ops[method]

            doc_params = {
                (_resolve(spec, p)["name"], _resolve(spec, p)["in"], bool(_resolve(spec, p).get("required", False)))
                for p in doc_op.get("parameters", [])
            }
            raw_rt_params = [
                (_resolve(runtime, p)["name"], _resolve(runtime, p)["in"], bool(_resolve(runtime, p).get("required", False)))
                for p in rt_op.get("parameters", [])
            ]
            has_explicit_auth_param = any(name == "authorization" and loc == "header" for name, loc, _ in doc_params)
            if (
                not has_explicit_auth_param
                and any(name == "authorization" and loc == "header" for name, loc, _ in raw_rt_params)
            ):
                sec = doc_op.get("security", [])
                assert any("bearerAuth" in item for item in sec), (
                    f"Missing bearerAuth security on {method.upper()} {path}"
                )
            rt_params = {
                (name, loc, req)
                for name, loc, req in raw_rt_params
                if has_explicit_auth_param or not (name == "authorization" and loc == "header")
            }
            assert doc_params == rt_params, f"Parameter mismatch for {method.upper()} {path}"

            assert ("requestBody" in doc_op) == ("requestBody" in rt_op), (
                f"requestBody presence mismatch for {method.upper()} {path}"
            )
            if "requestBody" in doc_op and "requestBody" in rt_op:
                doc_req_schema = doc_op["requestBody"]["content"]["application/json"]["schema"]
                rt_req_schema = rt_op["requestBody"]["content"]["application/json"]["schema"]
                assert _schema_properties(spec, doc_req_schema) == _schema_properties(runtime, rt_req_schema), (
                    f"requestBody schema mismatch for {method.upper()} {path}"
                )

            doc_2xx = {str(code) for code in doc_op.get("responses", {}) if str(code).startswith("2")}
            rt_2xx = {str(code) for code in rt_op.get("responses", {}) if str(code).startswith("2")}
            assert doc_2xx == rt_2xx, f"2xx response code mismatch for {method.upper()} {path}"

            for code in doc_2xx:
                doc_resp = _resolve(spec, doc_op["responses"][code])
                rt_resp = _resolve(runtime, rt_op["responses"][code])
                doc_json = doc_resp.get("content", {}).get("application/json", {}).get("schema")
                rt_json = rt_resp.get("content", {}).get("application/json", {}).get("schema")
                if doc_json is not None and rt_json is not None:
                    doc_resolved = _resolve(spec, doc_json)
                    rt_resolved = _resolve(runtime, rt_json)
                    if (
                        rt_resolved.get("type") == "object"
                        and "additionalProperties" in rt_resolved
                        and not rt_resolved.get("properties")
                    ):
                        assert doc_resolved.get("type") == "object", (
                            f"Response {code} type mismatch for {method.upper()} {path}"
                        )
                    else:
                        assert _schema_properties(spec, doc_json) == _schema_properties(runtime, rt_json), (
                            f"Response {code} schema mismatch for {method.upper()} {path}"
                        )
