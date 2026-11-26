from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "services" / "banking-portal" / "app.py"
MANIFEST = ROOT / "services" / "banking-portal" / "k8s.yaml"


def test_site_capability_contract_is_public_and_non_financial():
    source = SOURCE.read_text(encoding="utf-8")

    assert '@app.route("/health/site-capabilities")' in source
    assert '"service": "korebank-portal"' in source
    assert '"Cards & Vault"' in source
    assert '"Vaults & Wallets"' in source
    assert '"Payment Rails"' in source
    assert '"financialExecution": False' in source

    assert '"capability": "Banking"' in source
    assert '"owner": "CRM"' in source


def test_canonical_host_is_env_driven_and_pinned_to_korebank():
    """app.py reads the host from the environment; the manifest pins the real value."""
    source = SOURCE.read_text(encoding="utf-8")

    assert '"canonicalHost": CANONICAL_HOST' in source
    assert 'os.environ["KOREBANK_CANONICAL_HOST"]' in source

    assert '"korebank.korenet.cloud"' in MANIFEST.read_text(encoding="utf-8")
