from pathlib import Path


def test_issue_80_required_templates_exist_and_are_truthful() -> None:
    required = [
        "docs/product/unit-economics.md",
        "docs/product/cusdev-script.md",
        "docs/product/cusdev-log.md",
        "docs/product/cusdev-synthesis.md",
        "docs/infra/RUNBOOKS.md",
        "docs/infra/backup-restore-drill.md",
        "docs/infra/postmortem-01.md",
        "docs/infra/finops.md",
        "presentation/product-info.md",
        "presentation/dev-info.md",
        "presentation/infra-info.md",
    ]
    status_documents = {
        "docs/product/unit-economics.md",
        "docs/infra/RUNBOOKS.md",
        "docs/infra/backup-restore-drill.md",
        "docs/infra/postmortem-01.md",
        "docs/infra/finops.md",
        "presentation/product-info.md",
        "presentation/dev-info.md",
        "presentation/infra-info.md",
    }
    for path in required:
        text = Path(path).read_text(encoding="utf-8")
        assert text.strip()
        if path in status_documents:
            assert "needs human" in text.lower() or "not run" in text.lower()


def test_no_fake_presentation_pdf_claim() -> None:
    assert not Path("presentation/final_presentation.pdf").exists()
