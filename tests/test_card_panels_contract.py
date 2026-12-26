import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]

CONTRACT = ROOT / "config/fleet/korenet.card-state.v1.json"
KCM1_NGINX = ROOT / "frontend/nginx.kcm1.conf"
KCM1_PANEL = ROOT / "frontend/src/components/CardsPanel.tsx"
KCM1_APP = ROOT / "frontend/src/App.tsx"
KCM2_CONTROLLER = (
    ROOT / "CardManagementPortal.Module/Controllers/CardPortalBFFController.cs"
)
KCM2_PROGRAM = ROOT / "CardManagementPortal.Module/Program.cs"
KCM2_PAGE = ROOT / "CardManagementPortal.Module/wwwroot/cards-oversight.html"
INGRESS = ROOT / "deploy/k8s/card-authority-ingress.yaml"
RUNBOOK = ROOT / "config/runbooks/RB-CARD-PANELS-ROLLOUT-001.yaml"
UPSTREAMS = ROOT / "config/fleet/kcm-upstream-sources.v1.json"

REQUIRED_FIELDS = [
    "cardId",
    "cardToken",
    "last4",
    "network",
    "product",
    "binRef",
    "programId",
    "issuerSponsor",
    "lifecycleState",
    "fundingState",
    "spendState",
    "authState",
    "clearingState",
    "settlementState",
    "reconciliationState",
    "eventId",
    "correlationId",
    "receiptId",
    "errorState",
    "updatedAt",
]

FORBIDDEN_FIELD_NAMES = {
    "pan",
    "cvv",
    "cvv2",
    "cvc",
    "pin",
    "pinblock",
    "privatekey",
    "accesstoken",
}


def test_contract_declares_all_shared_fields() -> None:
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    names = {field["name"] for field in contract["fields"]}
    missing = [name for name in REQUIRED_FIELDS if name not in names]
    assert missing == [], f"contract missing fields: {missing}"
    assert contract["authority"]["controlAuthority"] == "card.korenet.cloud"
    assert set(contract["verificationStates"]) == {"VERIFIED", "PENDING", "FAILED"}


def test_contract_never_models_sensitive_card_data() -> None:
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    names = {field["name"].lower() for field in contract["fields"]}
    assert names.isdisjoint(FORBIDDEN_FIELD_NAMES)


def test_kcm1_cards_route_is_get_only_and_read_only() -> None:
    conf = KCM1_NGINX.read_text(encoding="utf-8")
    start = conf.find("location ~ ^/api/cards/oversight/")
    assert start != -1, "KCM1 nginx must expose a card oversight proxy block"
    block = conf[start : start + 900]
    assert "limit_except GET HEAD { deny all; }" in block
    for verb in ("proxy_method",):
        assert verb not in block


def test_kcm1_panel_is_read_only_and_deep_links_authority() -> None:
    src = KCM1_PANEL.read_text(encoding="utf-8")
    assert "https://card.korenet.cloud" in src
    assert "read-only" in src.lower()
    assert "last4" in src and "cardToken" in src
    for forbidden in (
        "method: 'POST'",
        "method: 'PUT'",
        "method: 'DELETE'",
        "method: 'PATCH'",
    ):
        assert forbidden not in src


def test_kcm1_app_registers_cards_route_and_nav() -> None:
    src = KCM1_APP.read_text(encoding="utf-8")
    assert "CardsPanel" in src
    assert 'path="/cards"' in src


def test_kcm2_oversight_endpoints_are_get_only() -> None:
    src = KCM2_CONTROLLER.read_text(encoding="utf-8")
    for route in (
        "bff/cards/oversight/registry",
        "bff/cards/oversight/audit",
        "bff/cards/oversight/fraud",
        "bff/cards/oversight/disputes",
        "bff/cards/oversight/settlement-report",
        "bff/cards/oversight/transactions",
        "bff/cards/oversight/summary",
    ):
        assert (
            f'[HttpGet("{route}")]' in src or f'[HttpGet("{route}' in src
        ), f"missing GET endpoint {route}"
    # No mutating verb may exist anywhere under bff/cards/oversight
    for verb in ("HttpPost", "HttpPut", "HttpPatch", "HttpDelete"):
        assert f'[Http{verb[4:]}("bff/cards/oversight' not in src
    # KCM2 oversight must not reach balance-mutating upstream paths
    oversight_region = src[
        src.index("KCM2 Unified Card Oversight") : src.index(
            "#endregion", src.index("KCM2 Unified Card Oversight")
        )
    ]
    for path in (
        "/load",
        "/unload",
        "/issue",
        "/activate",
        "/suspend",
        "/terminate",
        "/limits",
        "/pin",
    ):
        assert path not in oversight_region


def test_kcm2_oversight_strips_sensitive_fields() -> None:
    src = KCM2_CONTROLLER.read_text(encoding="utf-8")
    assert "SensitiveCardFields" in src
    for field in ("pan", "cvv", "pin", "privateKey", "accessToken"):
        assert f'"{field}"' in src
    assert "StripSensitiveCardFields" in src


def test_kcm2_oversight_page_and_rewrite_registered() -> None:
    program = KCM2_PROGRAM.read_text(encoding="utf-8")
    assert "cards-oversight.html" in program
    page = KCM2_PAGE.read_text(encoding="utf-8")
    assert "/api/bff/cards/oversight/" in page
    assert "VERIFIED" in page
    for verb in ("method: 'POST'", "method: 'PUT'", "method: 'DELETE'"):
        assert verb not in page


def test_card_authority_ingress() -> None:
    doc = yaml.safe_load(INGRESS.read_text(encoding="utf-8"))
    assert doc["kind"] == "Ingress"
    assert (
        doc["metadata"]["annotations"]["korenet.cloud/role"] == "CARD_CONTROL_AUTHORITY"
    )
    host = doc["spec"]["rules"][0]["host"]
    assert host == "card.korenet.cloud"
    backend = doc["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"]
    assert backend["name"] == "cardportal"
    assert doc["spec"]["tls"][0]["secretName"] == "wildcardcloudcert-fullchain"


def test_rollout_runbook_is_infra_only_and_gated() -> None:
    doc = yaml.safe_load(RUNBOOK.read_text(encoding="utf-8"))
    assert doc["runbookId"] == "RB-CARD-PANELS-ROLLOUT-001"
    assert (
        doc["confirmationPhrase"]
        == "CONFIRM RUNBOOK EXECUTION: RB-CARD-PANELS-ROLLOUT-001"
    )
    assert doc["safetyBoundary"]["scope"] == "INFRASTRUCTURE_ONLY"
    assert doc["safetyBoundary"]["movesMoney"] is False
    gates = doc["gates"]
    for gate in (
        "pnrPreflight",
        "rs256ApprovalEnvelope",
        "singleUseNonce",
        "executionIntent",
        "exactConfirmationPhrase",
        "dryRunFirst",
    ):
        assert gates[gate] == "required"
    assert doc["execution"]["rollback"]["automatic"] is True
    forbidden = " ".join(doc["safetyBoundary"]["forbidden"]).lower()
    for term in ("card balance", "issuance", "credential"):
        assert term in forbidden


def test_rollout_rbac_is_least_privilege() -> None:
    manifest = ROOT / "deploy/k8s/mcp-runbook-executor/rbac-card-panels-rollout.yaml"
    documents = list(yaml.safe_load_all(manifest.read_text(encoding="utf-8")))
    role, binding = documents
    assert role["kind"] == "Role"
    rules = {rule["apiGroups"][0]: rule for rule in role["rules"]}
    assert set(rules["apps"]["resourceNames"]) == {"kcm1-frontend", "cardportal"}
    assert set(rules["apps"]["verbs"]) == {"get", "patch", "watch"}
    assert rules["networking.k8s.io"]["resourceNames"] == ["korenet-card-authority"]
    assert binding["subjects"] == [
        {
            "kind": "ServiceAccount",
            "name": "mcp-runbook-executor-sa",
            "namespace": "korenet-copilot",
        }
    ]


def test_fleet_registry_declares_card_control_authority() -> None:
    sources = json.loads(UPSTREAMS.read_text(encoding="utf-8"))["sources"]
    keys = {s["key"] for s in sources}
    assert "card-control-authority" in keys
    entry = next(s for s in sources if s["key"] == "card-control-authority")
    assert entry["defaultUrl"] == "https://card.korenet.cloud"
    assert entry["contract"] == "korenet.card-state.v1"


def test_bin_registry_chain_schema_and_evidence_honesty():
    """bin-registry.v1.json must model the bin -> issuer -> program -> attestation
    chain and must not attest VERIFIED without evidence references."""
    import json

    data = json.loads(
        open("config/fleet/bin-registry.v1.json", encoding="utf-8").read()
    )
    assert data["schema"] == "korenet.bin-registry.v1"
    assert data["chain"] == ["bin", "issuerSponsor", "program", "attestation"]
    assert set(data["evidenceStates"]) == {"VERIFIED", "PENDING", "FAILED"}
    for entry in data["entries"]:
        att = entry.get("attestation", {})
        if att.get("state") == "VERIFIED":
            assert att.get("evidenceRef"), "VERIFIED entries must carry evidenceRef"
            assert att.get("attestedBy"), "VERIFIED entries must carry attestedBy"


def test_bin_registry_module_copy_matches_fleet_source():
    """The copy shipped inside the cardportal module must not drift from the
    fleet source-of-truth artifact."""
    fleet = open("config/fleet/bin-registry.v1.json", encoding="utf-8").read()
    module = open(
        "CardManagementPortal.Module/bin-registry.v1.json", encoding="utf-8"
    ).read()
    assert fleet.strip() == module.strip()


def test_bin_program_endpoint_is_readonly_and_authenticated():
    """The bin-program oversight endpoint must be GET-only and [Authorize]."""
    src = open(
        "CardManagementPortal.Module/Controllers/CardPortalBFFController.cs",
        encoding="utf-8-sig",
    ).read()
    idx = src.find('[HttpGet("bff/cards/oversight/bin-program")]')
    assert idx != -1, "bin-program endpoint missing"
    window = src[max(0, idx - 400) : idx + 200]
    assert "[HttpGet(" in window
    assert "[Authorize]" in window
    assert "[HttpPost" not in window
