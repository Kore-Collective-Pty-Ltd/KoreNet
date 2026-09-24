from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "deploy/k8s/mcp-runbook-executor/rbac-search-events.yaml"


def test_search_rollout_service_account_access_is_named_read_only() -> None:
    role = next(yaml.safe_load_all(MANIFEST.read_text(encoding="utf-8")))
    service_account_rules = [
        rule
        for rule in role["rules"]
        if "serviceaccounts" in rule.get("resources", [])
    ]

    assert service_account_rules == [
        {
            "apiGroups": [""],
            "resources": ["serviceaccounts"],
            "resourceNames": ["search-events"],
            "verbs": ["get"],
        }
    ]