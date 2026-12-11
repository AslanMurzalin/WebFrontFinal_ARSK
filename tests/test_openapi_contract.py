from pathlib import Path

import yaml

from webfront.main import app


def test_openapi_paths_and_methods_match_fastapi_routes() -> None:
    contract = yaml.safe_load(Path("docs/specs/openapi.yaml").read_text(encoding="utf-8"))["paths"]
    runtime = {
        path.removeprefix("/api/v1"): {
            method.lower()
            for method in operation
            if method.lower() in {"get", "post", "put", "patch", "delete"}
        }
        for path, operation in app.openapi()["paths"].items()
        if path.startswith("/api/v1/")
    }
    documented = {path: {method.lower() for method in operations} for path, operations in contract.items()}
    assert documented == runtime
