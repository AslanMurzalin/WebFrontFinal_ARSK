"""Parse k6 JSON summary + optional OTel/DB metrics into a ranked bottleneck report."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Finding:
    severity_rank: int
    severity: str
    category: str
    evidence: str
    suggested_fix: str


def _metric_values(metrics: dict, name: str) -> dict:
    entry = metrics.get(name, {})
    return entry.get("values", entry) if isinstance(entry, dict) else {}


def parse_k6_summary(path: Path) -> dict:
    """Load k6 --summary-export JSON (or aggregate NDJSON Point lines)."""
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        raise ValueError(f"Empty k6 file: {path}")
    try:
        data = json.loads(raw)
        if isinstance(data, dict) and "metrics" in data:
            return data
    except json.JSONDecodeError:
        pass

    # Fallback: parse k6 NDJSON stream for http_req_duration / http_req_failed
    durations: list[float] = []
    failed = 0
    total = 0
    for line in raw.splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("type") != "Point":
            continue
        metric = rec.get("metric")
        val = rec.get("data", {}).get("value")
        if metric == "http_req_duration" and isinstance(val, (int, float)):
            durations.append(float(val))
        elif metric == "http_req_failed" and isinstance(val, (int, float)):
            total += 1
            if val >= 1:
                failed += 1
    durations.sort()
    p95 = durations[int(0.95 * (len(durations) - 1))] if durations else 0.0
    p99 = durations[int(0.99 * (len(durations) - 1))] if durations else 0.0
    return {
        "metrics": {
            "http_req_duration": {"values": {"p(95)": p95, "p(99)": p99, "count": len(durations)}},
            "http_req_failed": {"values": {"rate": (failed / total) if total else 0.0}},
        }
    }


def analyze_metrics(k6_data: dict, otel_data: dict | None) -> list[Finding]:
    metrics = k6_data.get("metrics", {})
    dur = _metric_values(metrics, "http_req_duration")
    fail = _metric_values(metrics, "http_req_failed")
    reqs = _metric_values(metrics, "http_reqs")
    vus = _metric_values(metrics, "vus_max")

    p95 = float(dur.get("p(95)", 0.0))
    p99 = float(dur.get("p(99)", 0.0))
    err_rate = float(fail.get("rate", fail.get("value", 0.0)))
    rps = float(reqs.get("rate", 0.0))
    max_vus = int(vus.get("max", vus.get("value", 0)))

    print(
        f"k6 Summary: vus_max={max_vus}, rps={rps:.2f}, "
        f"p95={p95:.1f}ms, p99={p99:.1f}ms, error_rate={err_rate * 100:.2f}%"
    )

    findings: list[Finding] = []
    if err_rate > 0.01 or (otel_data and otel_data.get("db_pool_timeouts", 0) > 0):
        timeouts = otel_data.get("db_pool_timeouts", 0) if otel_data else 0
        findings.append(
            Finding(
                1,
                "CRITICAL",
                "Pool exhaustion",
                f"error_rate={err_rate * 100:.2f}%, db_pool_timeouts={timeouts}",
                "Configure SQLAlchemy pool_size/max_overflow + PgBouncer transaction pooling; move Redis/S3 calls outside DB transactions.",
            )
        )
    if otel_data and otel_data.get("avg_db_queries_per_req", 0) > 5:
        qpr = otel_data["avg_db_queries_per_req"]
        findings.append(
            Finding(
                2,
                "HIGH",
                "N+1 queries",
                f"avg_db_queries_per_req={qpr}",
                "Use SQLAlchemy selectinload()/joinedload() on message attachments and guild channel/member listings.",
            )
        )
    if p95 > 250 or (otel_data and otel_data.get("slow_sql_p95_ms", 0) > 100):
        slow_sql = otel_data.get("slow_sql_p95_ms", 0) if otel_data else 0
        findings.append(
            Finding(
                3,
                "HIGH",
                "Missing indexes",
                f"http_p95={p95:.1f}ms, slow_sql_p95_ms={slow_sql}",
                "Verify composite indexes on messages(channel_id, seq), guild_members(guild_id, user_id), and refresh_tokens(token_hash).",
            )
        )
    if p95 > 100 and (not otel_data or otel_data.get("cache_hit_ratio", 0.0) < 0.7):
        ratio = otel_data.get("cache_hit_ratio", "unknown") if otel_data else "unknown"
        findings.append(
            Finding(
                4,
                "MEDIUM",
                "Uncached reads",
                f"http_p95={p95:.1f}ms, cache_hit_ratio={ratio}",
                "Add short-TTL Redis read-through cache for guild channel lists and membership checks, invalidated on write.",
            )
        )
    findings.sort(key=lambda f: f.severity_rank)
    return findings


def scan_repo_readiness() -> int:
    """Inspect src/webfront/ and alembic/ for static bottleneck readiness without fabricating metrics."""
    print("[INFO] No k6 JSON summary or OTel metrics export provided; running static repo readiness audit.")
    db_text = Path("src/webfront/db.py").read_text(encoding="utf-8")
    models_text = Path("src/webfront/models.py").read_text(encoding="utf-8")
    msgs_text = Path("src/webfront/messages.py").read_text(encoding="utf-8")

    findings: list[Finding] = []
    if "pool_size" not in db_text:
        findings.append(
            Finding(
                1,
                "HIGH",
                "Pool exhaustion risk",
                "src/webfront/db.py uses default SQLAlchemy pool sizing (no explicit pool_size/max_overflow)",
                "Set explicit pool_size, max_overflow, and pool_pre_ping in create_async_engine() and pair with PgBouncer.",
            )
        )
    if "selectinload" not in msgs_text and "joinedload" not in msgs_text:
        findings.append(
            Finding(
                2,
                "MEDIUM",
                "N+1 query risk",
                "src/webfront/messages.py does not use selectinload/joinedload",
                "Eager-load attachments/authors in list_messages() to avoid per-message round trips at scale.",
            )
        )
    if not re.search(r"Index\(|index=True|UniqueConstraint", models_text):
        findings.append(
            Finding(
                3,
                "HIGH",
                "Missing indexes",
                "No Index/UniqueConstraint definitions found in src/webfront/models.py",
                "Add composite indexes for (channel_id, seq) and (guild_id, user_id).",
            )
        )
    else:
        print("[OK] Composite/unique index definitions present in src/webfront/models.py.")

    for idx, f in enumerate(findings, start=1):
        print(f"{idx}. [{f.severity}] {f.category}: {f.evidence}")
        print(f"   Fix: {f.suggested_fix}")
    print(f"\nStatic readiness audit complete: {len(findings)} potential bottleneck(s) flagged.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Rank QazCord load-test bottlenecks from k6 JSON + OTel metrics.")
    parser.add_argument("k6_json", nargs="?", help="Path to k6 --summary-export JSON (or NDJSON) file.")
    parser.add_argument("--otel", help="Optional path to DB/OTel metrics JSON file.")
    parser.add_argument("--scan-repo", action="store_true", help="Run static bottleneck readiness scan on repo.")
    args = parser.parse_args()

    if args.scan_repo or not args.k6_json:
        return scan_repo_readiness()

    k6_path = Path(args.k6_json)
    if not k6_path.exists():
        print(f"Error: k6 file not found: {k6_path}", file=sys.stderr)
        return 2
    otel_data = json.loads(Path(args.otel).read_text(encoding="utf-8")) if args.otel else None
    findings = analyze_metrics(parse_k6_summary(k6_path), otel_data)
    if not findings:
        print("No threshold breaches detected.")
        return 0
    for idx, f in enumerate(findings, start=1):
        print(f"{idx}. [{f.severity}] {f.category}: {f.evidence}")
        print(f"   Fix: {f.suggested_fix}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
