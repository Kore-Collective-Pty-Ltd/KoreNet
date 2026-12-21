from pathlib import Path


ROOT = Path(__file__).parents[1]
CONTROLLER = ROOT / "CardManagementPortal.Module" / "Controllers" / "CardPortalBFFController.cs"
BONDS_PAGE = ROOT / "CardManagementPortal.Module" / "wwwroot" / "bonds.html"


def method_slice(source: str, method_name: str, next_method_name: str) -> str:
    start = source.index(method_name)
    end = source.index(next_method_name, start)
    return source[start:end]


def test_bond_portfolio_and_issuance_use_governance_api_without_fallback_success() -> None:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    settings = method_slice(source, "public async Task<IActionResult> GetBondSettings()", "public async Task<IActionResult> GetBonds()")
    portfolio = method_slice(source, "public async Task<IActionResult> GetBonds()", "public async Task<IActionResult> CreateBond")
    create = method_slice(source, "public async Task<IActionResult> CreateBond", "public IActionResult GetBondsCustody")
    expert = method_slice(source, "public async Task<IActionResult> IssueBondExpert", "public async Task<IActionResult> GetOmniversalUnified")

    assert "/api/bonds/portfolio" in portfolio
    assert "CreateAuthenticatedClient(\"GovernanceAPI\")" in portfolio
    assert "KORE-BOND-001" not in portfolio
    assert "return Ok(new object[]" not in portfolio

    assert "/api/bonds/settings" in settings
    assert "BOND_SETTINGS_UNAVAILABLE" in settings
    assert "LICK-BOND-" not in settings
    assert "UV-QUANTUM-" not in settings
    assert "status = \"active\"" not in settings
    assert "userEmail = \"bryan@korenet.cloud\"" not in settings
    for issuance in (create, expert):
        assert "/api/bonds/issue" in issuance
        assert "CreateAuthenticatedClient(\"GovernanceAPI\")" in issuance
        assert "BOND_ISSUANCE_REJECTED" in issuance
        assert "BOND_ISSUANCE_UNAVAILABLE" in issuance
        assert "certificateHash" not in issuance
        assert "releaseCode" not in issuance
        assert "LICK-BOND-ISSUE" not in issuance
        assert "status = \"ISSUED\"" not in issuance
    assert "BOND_ISSUANCE_RESPONSE_EMPTY" in create
    assert "BOND_ISSUANCE_SCHEMA_INVALID" in create


def test_unsupported_bond_surfaces_fail_explicitly_without_values_or_mutation() -> None:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    section = source[source.index("public IActionResult GetBondsCustody"):source.index("// ==================== Crypto Portal Endpoints")]

    assert "BOND_CUSTODY_SOURCE_NOT_CONFIGURED" in section
    assert "BOND_REDEMPTION_SOURCE_NOT_CONFIGURED" in section
    assert "BOND_STATISTICS_SOURCE_NOT_CONFIGURED" in section
    assert "mutationPerformed = false" in section
    assert "totalBonds = 3" not in section
    assert "totalValue = 16000000" not in section
    assert "Bond redeemed successfully" not in section


def test_bond_page_never_substitutes_sample_or_default_financial_values() -> None:
    page = BONDS_PAGE.read_text(encoding="utf-8-sig")
    forbidden = (
        "KORE-BOND-001",
        "KORE-BOND-002",
        "KORE-BOND-003",
        "using sample data",
        "using default data",
        "totalBonds: 3",
        "totalValue: 16000000",
        "All bonds are held in secure custody",
        "using fallback user",
        "email: 'bryan@korenet.cloud'",
        ">SPENDABLE<",
        "HIGH 6h",
        "VHIGH 2h",
    )
    assert not [value for value in forbidden if value in page]
    assert "Bond portfolio source unavailable. No values are displayed." in page
    assert "Custody source unavailable. No custody values or assurance claims are provided." in page
    assert "Redemption eligibility source unavailable. Eligibility is unknown." in page
    assert "window.location.assign('/login.html')" in page
    assert "Ecosystem health probes started" in page
    assert page.count("'UNAVAILABLE'") >= 4


def test_payment_tracking_proxies_swift_gpi_without_synthetic_completion() -> None:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    tracking = method_slice(source, "public async Task<IActionResult> TrackPayment", "public async Task<IActionResult> IssueBondExpert")

    assert "CreateAuthenticatedClient(\"KoreNetAPI\")" in tracking
    assert "/api/v1/swift/iso20022/track/" in tracking
    assert "PAYMENT_TRACKING_NOT_FOUND" in tracking
    assert "PAYMENT_TRACKING_UNAVAILABLE" in tracking
    assert "Sample Beneficiary" not in tracking
    assert "amount = 1000m" not in tracking
    assert 'status = "completed"' not in tracking
