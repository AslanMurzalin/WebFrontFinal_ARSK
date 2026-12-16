from pathlib import Path


def test_load_suite_contains_all_tiers_and_product_flows() -> None:
    script = Path("load-tests/qazcord.js").read_text(encoding="utf-8")
    for tier in (1000, 5000, 10000, 25000, 50000, 75000, 100000):
        assert str(tier) in script
    for flow in ("guild-list", "channel-list", "message-write", "websocket"):
        assert flow in script
    assert "healthz" not in script.lower()


def test_report_does_not_fabricate_results() -> None:
    report = Path("docs/load-testing/REPORT.md").read_text(encoding="utf-8")
    assert report.count("not run") >= 7
    assert "SSL Labs" not in report
