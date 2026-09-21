from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WWWROOT = ROOT / "CardManagementPortal.Module" / "wwwroot"
INDEX = WWWROOT / "index.html"
CONTROL = WWWROOT / "control-center.html"
STYLES = WWWROOT / "css" / "kcm-suite.css"


def test_kcm2_root_and_control_center_share_kcm1_visual_system() -> None:
    index = INDEX.read_text(encoding="utf-8")
    control = CONTROL.read_text(encoding="utf-8")
    styles = STYLES.read_text(encoding="utf-8")

    for page in (index, control):
        assert '<link rel="stylesheet" href="/css/kcm-suite.css">' in page
        assert 'class="kcm-header"' in page
        assert 'class="kcm-header-content"' in page
        assert 'class="kcm-nav"' in page
        assert 'class="kcm-main"' in page
        assert 'Internal operational platform' in page

    for marker in (
        "--kcm-forest: #123d32",
        "--kcm-gold: #c99d43",
        "--kcm-paper: #f3f0e8",
        'font: 2rem Georgia, "Times New Roman", serif',
        "width: min(1180px, calc(100% - 2rem))",
    ):
        assert marker in styles


def test_kcm2_removes_legacy_omniversal_dark_shell() -> None:
    pages = INDEX.read_text(encoding="utf-8") + CONTROL.read_text(encoding="utf-8")

    for legacy_marker in (
        "World Expert Omniversal",
        "omega-celestial-sovereign",
        "sidebar-brand",
        "tier-banner",
        "linear-gradient",
        "border-radius:14px",
    ):
        assert legacy_marker not in pages


def test_kcm2_root_retains_card_workflows_and_source_evidence() -> None:
    index = INDEX.read_text(encoding="utf-8")

    assert "KCM2 | Card Operations Platform" in index
    assert "Card operations, controls and settlement evidence" in index
    for route in (
        "/mycards",
        "/payments",
        "/vaults",
        "/control-center",
        "/orchestration",
        "/settlement",
        "/security",
        "/verifications",
    ):
        assert f'href="{route}"' in index
    assert "fetch('/health'" in index
    assert "fetch('/api/bff/orchestration/data-sources'" in index
    assert "Missing records are never represented as zero" in index


def test_kcm2_control_center_retains_probe_and_proposal_contracts() -> None:
    control = CONTROL.read_text(encoding="utf-8")

    assert "KCM2 | Control Center" in control
    assert "Fleet, topology and recovery evidence" in control
    assert "overview?probe=true" in control
    assert "integration-topology?probe=true" in control
    assert "gaps?probe=true" in control
    assert "autoheal/proposals" in control
    assert "X-Correlation-Id" in control
    assert "escapeHtml" in control