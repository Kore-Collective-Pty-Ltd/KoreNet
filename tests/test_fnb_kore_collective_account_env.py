import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
DEPLOYMENT = (
    ROOT
    / "Infrastructure/helm/korenet-umbrella/charts/korenet-api/templates/deployment.yaml"
)


def _account_bindings(source):
    start = source.index("            - name: FNB__TreasuryAccountId")
    end = source.index("            {{- if", start)
    return yaml.safe_load("env:\n" + source[start:end])["env"]


def test_fnb_account_bindings_are_optional_startup_secret_references():
    source = DEPLOYMENT.read_text(encoding="utf-8")

    for name in ("FNB__TreasuryAccountId", "FNB__CorporateAccountId"):
        assert source.count(f"- name: {name}") == 1
    assert _account_bindings(source) == [
        {
            "name": name,
            "valueFrom": {
                "secretKeyRef": {
                    "name": "korenet-secrets",
                    "key": name,
                    "optional": True,
                }
            },
        }
        for name in ("FNB__TreasuryAccountId", "FNB__CorporateAccountId")
    ]


def test_fnb_account_binding_patch_is_valid_yaml_after_template_tokens_removed():
    source = DEPLOYMENT.read_text(encoding="utf-8")
    assert [item["name"] for item in _account_bindings(source)] == [
        "FNB__TreasuryAccountId",
        "FNB__CorporateAccountId",
    ]


@pytest.mark.parametrize(
    "method,exception,boundary",
    [
        (
            "ExecuteVaultToTreasuryToCorporateAsync",
            "FnbAccountBindingException",
            "_transferService.CreateTransferAsync",
        ),
        (
            "ExecuteBoundVaultToTreasuryToCorporateAsync",
            "InvalidOperationException",
            "return ExecuteVaultToTreasuryToCorporateAsync(",
        ),
    ],
)
def test_fnb_operations_reject_missing_account_bindings(method, exception, boundary):
    source = (ROOT / "KoreNet.API/Services/FNBTreasuryFlowOrchestrator.cs").read_text(
        encoding="utf-8-sig"
    )
    match = re.search(
        rf"public (?:async )?Task<FnbTreasuryFlowResult> {method}\([\s\S]+?^        \}}",
        source,
        re.MULTILINE,
    )
    assert match, f"Missing operation: {method}"
    body = " ".join(match.group().split())
    for key in ("TreasuryAccountId", "CorporateAccountId"):
        guard = (
            f'_configuration["FNB:{key}"] ?? throw new {exception}'
            f'("FNB:{key} is not configured.");'
        )
        assert guard in body
        assert body.index(guard) < body.index(boundary)
