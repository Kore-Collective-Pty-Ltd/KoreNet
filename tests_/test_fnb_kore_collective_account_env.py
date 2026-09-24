from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
DEPLOYMENT = ROOT / "Infrastructure/helm/korenet-umbrella/charts/korenet-api/templates/deployment.yaml"


def test_fnb_account_bindings_are_required_secret_references():
    source = DEPLOYMENT.read_text(encoding="utf-8")

    for name in ("FNB__TreasuryAccountId", "FNB__CorporateAccountId"):
        assert source.count(f"- name: {name}") == 1
        block = source[source.index(f"- name: {name}") :]
        block = block[: block.index("            - name:", 20)]
        assert "name: korenet-secrets" in block
        assert f"key: {name}" in block
        assert "optional:" not in block


def test_fnb_account_binding_patch_is_valid_yaml_after_template_tokens_removed():
    source = DEPLOYMENT.read_text(encoding="utf-8")
    start = source.index("            - name: FNB__TreasuryAccountId")
    end = source.index("            {{- if", start)
    fragment = source[start:end]

    parsed = yaml.safe_load("env:\n" + fragment)
    assert [item["name"] for item in parsed["env"]] == [
        "FNB__TreasuryAccountId",
        "FNB__CorporateAccountId",
    ]