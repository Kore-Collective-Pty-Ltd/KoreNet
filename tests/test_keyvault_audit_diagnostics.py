"""Contract checks for the Key Vault audit-logging templates.

Measured 2026-08-02: all 21 vaults had zero diagnostic settings, so there was no record
of which principal read or wrote any secret. These assertions keep the remediation honest
- the compliance signal is AuditEvent, and the bank vaults must not be quietly dropped.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MAIN = REPO_ROOT / "Infrastructure" / "bicep" / "keyvault-audit-diagnostics.bicep"
MODULE = (
    REPO_ROOT
    / "Infrastructure"
    / "bicep"
    / "modules"
    / "keyvault-audit-diagnostic-setting.bicep"
)

BANK_VAULTS = {
    "koreconfigsa",
    "kv-edge-standard-bank",
    "kv-edge-nedbank",
    "kv-edge-absa",
    "kv-edge-fnb",
    "kv-edge-capitec",
    "kv-edge-investec",
}


def test_templates_exist():
    assert MAIN.is_file()
    assert MODULE.is_file()


def test_module_enables_the_audit_event_category():
    text = MODULE.read_text(encoding="utf-8")
    assert (
        "'AuditEvent'" in text
    ), "AuditEvent is the compliance signal and must be enabled"
    assert "Microsoft.Insights/diagnosticSettings" in text


def _without_comments(path: Path) -> str:
    return "\n".join(
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if not line.strip().startswith("//")
    )


def test_module_does_not_use_retired_retention_policy():
    # retentionPolicy is retired and rejected on newer API versions; the destination
    # workspace governs retention.
    assert "retentionPolicy" not in _without_comments(MODULE)


def test_workspace_is_required_not_defaulted():
    text = MAIN.read_text(encoding="utf-8")
    match = re.search(r"param\s+workspaceResourceId\s+string(\s*=\s*.+)?", text)
    assert match, "workspaceResourceId parameter is missing"
    assert match.group(1) is None, (
        "workspaceResourceId must stay required - bank-vault audit logs should be routed "
        "to a deliberately chosen workspace, never defaulted"
    )


def test_no_hardcoded_subscription_or_workspace_id():
    text = MAIN.read_text(encoding="utf-8") + MODULE.read_text(encoding="utf-8")
    assert not re.search(
        r"/subscriptions/[0-9a-fA-F-]{36}", text
    ), "no hardcoded subscription-scoped resource ids"
    assert not re.search(
        r"\bworkspaces/[A-Za-z0-9-]+", text
    ), "no hardcoded workspace reference"


def test_every_bank_vault_is_covered_by_default():
    text = MAIN.read_text(encoding="utf-8")
    listed = set(re.findall(r"name:\s*'([^']+)'", text))
    missing = sorted(BANK_VAULTS - listed)
    assert (
        not missing
    ), f"bank-credential vaults missing from the default list: {missing}"


def test_each_vault_entry_declares_its_resource_group():
    text = MAIN.read_text(encoding="utf-8")
    entries = re.findall(
        r"\{\s*resourceGroup:\s*'([^']+)',\s*name:\s*'([^']+)'\s*\}", text
    )
    assert len(entries) >= len(BANK_VAULTS), "vault list did not parse as rg/name pairs"
    assert all(rg and name for rg, name in entries)
