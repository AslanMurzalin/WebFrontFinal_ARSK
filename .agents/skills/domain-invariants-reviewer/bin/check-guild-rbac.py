"""Check guild-scoped and channel-scoped FastAPI routes for RBAC enforcement."""

from __future__ import annotations

import argparse
import ast
import subprocess
import sys
from pathlib import Path

GUILD_SCOPED_MARKERS = ("{guild_id}", "{channel_id}")
RBAC_CALL_NAMES = {"require_guild_member"}


def get_changed_py_files(base_ref: str) -> list[Path]:
    """Return Python files under src/webfront/ changed relative to base_ref."""
    proc = subprocess.run(
        ["git", "diff", "--name-only", base_ref, "--", "src/webfront"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return []
    return [Path(line.strip()) for line in proc.stdout.splitlines() if line.strip().endswith(".py")]


def _decorator_route_path(decorator: ast.expr) -> str | None:
    if not isinstance(decorator, ast.Call):
        return None
    func = decorator.func
    if not (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id == "router"):
        return None
    if func.attr not in {"get", "post", "put", "patch", "delete"}:
        return None
    if decorator.args and isinstance(decorator.args[0], ast.Constant) and isinstance(decorator.args[0].value, str):
        return decorator.args[0].value
    return None


def _calls_any(node: ast.AST, names: set[str]) -> bool:
    for child in ast.walk(node):
        if isinstance(child, ast.Call):
            if isinstance(child.func, ast.Name) and child.func.id in names:
                return True
            if isinstance(child.func, ast.Attribute) and child.func.attr in names:
                return True
    return False


def audit_file(path: Path) -> tuple[list[tuple[int, str, str]], list[tuple[int, str, str]]]:
    """Return (covered_routes, missing_rbac_routes) for a single Python file."""
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))

    # Recognize local helper functions (e.g., _get_member_channel) that delegate to require_guild_member.
    rbac_helpers = set(RBAC_CALL_NAMES)
    for node in ast.walk(tree):
        if isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef)) and _calls_any(node, RBAC_CALL_NAMES):
            rbac_helpers.add(node.name)

    covered: list[tuple[int, str, str]] = []
    missing: list[tuple[int, str, str]] = []

    for node in ast.walk(tree):
        if not isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef)):
            continue
        for dec in node.decorator_list:
            route_path = _decorator_route_path(dec)
            if route_path and any(marker in route_path for marker in GUILD_SCOPED_MARKERS):
                entry = (node.lineno, node.name, route_path)
                if _calls_any(node, rbac_helpers):
                    covered.append(entry)
                else:
                    missing.append(entry)
    return covered, missing


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit QazCord guild/channel routes for require_guild_member.")
    parser.add_argument("paths", nargs="*", help="Explicit Python files to check.")
    parser.add_argument("--diff", metavar="REF", help="Check only changed src/webfront/*.py files against git REF.")
    parser.add_argument("--all", action="store_true", help="Check all Python files in src/webfront/.")
    args = parser.parse_args()

    if args.paths:
        files = [Path(p) for p in args.paths if Path(p).exists()]
    elif args.diff:
        files = get_changed_py_files(args.diff)
    else:
        files = sorted(Path("src/webfront").glob("*.py"))

    if not files:
        print("No matching Python files to audit.")
        return 0

    total_covered = 0
    total_missing = 0
    for path in files:
        covered, missing = audit_file(path)
        total_covered += len(covered)
        total_missing += len(missing)
        for lineno, fn_name, route_path in covered:
            print(f"[OK]      {path}:{lineno} {fn_name} ({route_path})")
        for lineno, fn_name, route_path in missing:
            print(f"[MISSING] {path}:{lineno} {fn_name} ({route_path}) -> missing require_guild_member")

    print(f"\nSummary: {total_covered} covered, {total_missing} missing RBAC check(s).")
    return 1 if total_missing > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
