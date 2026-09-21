from __future__ import annotations

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_crm_mail_sender_is_required_and_secret_backed() -> None:
    source = (REPO_ROOT / "services/crm-portal/app.py").read_text(encoding="utf-8")
    assert 'os.environ.get("MAIL_SENDER_UPN", "noreply@korenet.cloud")' not in source
    assert "def _required_mail_sender_upn()" in source
    assert '"error": "sender_not_configured"' in source

    documents = list(
        yaml.safe_load_all(
            (REPO_ROOT / "services/crm-portal/k8s.yaml").read_text(encoding="utf-8")
        )
    )
    deployment = next(
        document
        for document in documents
        if document.get("kind") == "Deployment"
        and document.get("metadata", {}).get("name") == "crm-portal"
    )
    container = next(
        item
        for item in deployment["spec"]["template"]["spec"]["containers"]
        if item["name"] == "crm-portal"
    )
    sender = next(
        item for item in container["env"] if item["name"] == "MAIL_SENDER_UPN"
    )
    assert sender == {
        "name": "MAIL_SENDER_UPN",
        "valueFrom": {
            "secretKeyRef": {
                "name": "korenet-secrets",
                "key": "CRM_MAIL_SENDER_UPN",
                "optional": False,
            }
        },
    }
