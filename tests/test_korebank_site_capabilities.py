from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "services" / "banking-portal" / "app.py"


def test_site_capability_contract_is_public_and_non_financial():
    source = SOURCE.read_text(encoding="utf-8")

    assert '@app.route("/health/site-capabilities")' in source
    assert '"canonicalHost": "korebank.korenet.cloud"' in source
    assert '"pipelineProject": {"domain": "CRM", "capability": "Banking"}' in source
    assert '"Cards & Vault"' in source
    assert '"Vaults & Wallets"' in source
    assert '"Payment Rails"' in source
    assert '"financialExecution": False' in source
