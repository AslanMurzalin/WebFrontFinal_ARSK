from pathlib import Path
import re


def test_load_suite_contains_all_tiers_and_product_flows() -> None:
    script = Path("load-tests/qazcord.js").read_text(encoding="utf-8")
    expected_tiers = (1000, 5000, 10000, 25000, 50000, 75000, 100000)
    for tier in expected_tiers:
        assert str(tier) in script
    tier_table = script.split("const tiers = {", 1)[1].split("};", 1)[0]
    assert {int(left): int(right) for left, right in re.findall(r"(\d+)\s*:\s*(\d+)", tier_table)} == {
        tier: tier for tier in expected_tiers
    }
    assert "const protocolVUs = tiers[tier];" in script
    assert script.count("target: protocolVUs") == 2
    assert "Math.min(tier" not in script
    for flow in ("guild-list", "channel-list", "message-write", "websocket"):
        assert flow in script
    assert "healthz" not in script.lower()


def test_report_does_not_fabricate_results() -> None:
    report = Path("docs/load-testing/REPORT.md").read_text(encoding="utf-8")
    assert report.count("not run") >= 7
    assert "SSL Labs" not in report
