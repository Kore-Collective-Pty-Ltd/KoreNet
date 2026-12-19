import importlib.util
import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_capitec_treasury_korecollective_nodedesk_001.py"
spec = importlib.util.spec_from_file_location("capitec_treasury_runbook", SCRIPT)
handler = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = handler
spec.loader.exec_module(handler)


def bound_parameters():
    return {
        "sourceVaultId": "CABLZAJJ_CORRIDOR",
        "sourceTreasuryAccountId": "SOV-CABLZAJJ-1560706447",
        "sourceTreasuryAccount": "1560706447",
        "amount": "7777777.77",
        "currency": "ZAR",
        "beneficiaryId": "BEN-KORE-COLLECTIVE-20251222-001",
        "beneficiaryAccount": "1053597150",
        "beneficiaryBic": "CABLZAJJ",
        "rail": "INTRA_BANK_BOOK_TRANSFER",
    }


def set_valid_env(monkeypatch):
    monkeypatch.setenv("KORENET_RUNBOOK_ID", handler.RUNBOOK)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", handler.PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "corr-test-001")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(bound_parameters()))


def tool_outer(decision, result):
    return {"content": [{"text": json.dumps({"provenance": {"policyDecision": decision}, "result": result})}]}


def local_outputs():
    return {
        "crossingEvidence": {
            "result": {
                "truth": {
                    "evidenceClass": "MEMBER_LEDGER_LOCAL_ONLY",
                    "bankPostingEvidence": "NOT_PRESENT",
                    "beneficiaryCreditEvidence": "NOT_PRESENT",
                    "externalSettlementEvidence": "NOT_PRESENT",
                    "documentGenerationPermittedAsBankProof": False,
                },
                "crossing": {
                    "status": "SETTLED_LOCAL",
                    "bankPostingStatus": "NOT_SUBMITTED",
                    "beneficiaryCreditEvidence": "NOT_PRESENT",
                },
                "reservations": [{
                    "reference": handler.RESERVATION_REF,
                    "crossingReference": handler.CROSSING_REF,
                    "amount": "7777777.77",
                    "currency": "ZAR",
                }],
                "ledgerEntries": [
                    {"entryType": "DEBIT", "crossingReference": handler.CROSSING_REF, "amount": "7777777.77", "currency": "ZAR", "minorUnits": "777777777"},
                    {"entryType": "CREDIT", "crossingReference": handler.CROSSING_REF, "amount": "7777777.77", "currency": "ZAR", "minorUnits": "777777777"},
                ],
                "settlementRegistrations": [{
                    "reference": handler.REGISTRATION_REF,
                    "crossingReference": handler.CROSSING_REF,
                    "pipeline": "universal-settlement",
                }],
            }
        }
    }


def test_required_gateway_tools_match_the_registered_runbook_contract():
    runbook = yaml.safe_load((ROOT / "config/runbooks/rb-capitec-treasury-korecollective-zar7777777-001.yaml").read_text(encoding="utf-8"))
    assert set(runbook["implementation"]["requiredGatewayTools"]) == handler.REQUIRED_TOOLS


def test_runtime_payload_stages_runbook_spec_handler_and_pdf_generator():
    manifest = (ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt").read_text(encoding="utf-8")
    for path in (
        "config/runbooks/rb-capitec-treasury-korecollective-zar7777777-001.yaml",
        "config/runbooks/specs/rb-capitec-treasury-korecollective-zar7777777-001.spec.yaml",
        "Scripts/rb_capitec_treasury_korecollective_nodedesk_001.py",
        "Scripts/generate_node_desk_evidence_pdf.py",
    ):
        assert f"{path}|{path}" in manifest


def test_exact_owner_bound_parameters_validate(monkeypatch):
    set_valid_env(monkeypatch)
    params, corr = handler.validate_inputs()
    assert corr == "corr-test-001"
    assert params == bound_parameters()


def test_wrong_amount_fails_before_gateway_or_mutation(monkeypatch):
    set_valid_env(monkeypatch)
    params = bound_parameters()
    params["amount"] = "7777777.78"
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(params))
    with pytest.raises(SystemExit) as exc:
        handler.validate_inputs()
    assert exc.value.code == 2


def test_wrong_confirmation_fails_before_gateway_or_mutation(monkeypatch):
    set_valid_env(monkeypatch)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", f"CONFIRM NODE DESK CROSSING: {handler.CROSSING_REF}")
    with pytest.raises(SystemExit) as exc:
        handler.validate_inputs()
    assert exc.value.code == 2


def test_invalid_correlation_id_fails_before_gateway_or_mutation(monkeypatch):
    set_valid_env(monkeypatch)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "corr\nunsafe")
    with pytest.raises(SystemExit) as exc:
        handler.validate_inputs()
    assert exc.value.code == 2


def test_gateway_calls_use_tool_endpoint_and_exact_arguments(monkeypatch):
    calls = []

    def fake_request(method, url, token, corr, body=None):
        calls.append((method, url, token, corr, body))
        return tool_outer("ALLOW_READ", {"found": True})

    monkeypatch.setattr(handler, "request_json", fake_request)
    parsed = handler.call_tool("nodedesk.crossing_evidence", {"reference": handler.CROSSING_REF}, "token", "corr-test")
    assert parsed["result"]["found"] is True
    assert calls == [("POST", f"{handler.MCP_BASE}/tool/nodedesk.crossing_evidence", "token", "corr-test", {"reference": handler.CROSSING_REF})]


def test_gateway_url_credentials_or_fragments_fail_before_request():
    for url in (
        "https://user:pass@gateway.example/tool/nodedesk.crossing_evidence",
        "file:///etc/passwd",
        "https://gateway.example/tool/nodedesk.crossing_evidence?debug=1",
    ):
        with pytest.raises(SystemExit) as exc:
            handler.request_json("GET", url, "token", "corr-test")
        assert exc.value.code == 2


def test_gateway_confirmation_and_unexpected_policy_decisions_fail_closed(monkeypatch):
    def fake_request(_method, _url, _token, _corr, _body=None):
        return tool_outer("CONFIRMATION_REQUIRED", {"status": "AWAITING_CONFIRMATION"})

    monkeypatch.setattr(handler, "request_json", fake_request)
    with pytest.raises(SystemExit) as exc:
        handler.call_tool("nodedesk.crossing_create", {}, "token", "corr-test")
    assert exc.value.code == 2

    def wrong_decision(_method, _url, _token, _corr, _body=None):
        return tool_outer("SETTLED_LOCAL_ONLY", {"settled": True})

    monkeypatch.setattr(handler, "request_json", wrong_decision)
    with pytest.raises(SystemExit) as exc:
        handler.call_tool("nodedesk.crossing_create", {}, "token", "corr-test")
    assert exc.value.code == 2


def test_final_local_evidence_contract_accepts_settled_local_non_bank_truth():
    handler.require_final_local_evidence(local_outputs())


def test_final_local_evidence_contract_rejects_bank_promotion_or_missing_legs():
    outputs = local_outputs()
    outputs["crossingEvidence"]["result"]["truth"]["beneficiaryCreditEvidence"] = "CONFIRMED"
    with pytest.raises(SystemExit) as exc:
        handler.require_final_local_evidence(outputs)
    assert exc.value.code == 2

    outputs = local_outputs()
    outputs["crossingEvidence"]["result"]["ledgerEntries"] = [{"entryType": "DEBIT"}]
    with pytest.raises(SystemExit) as exc:
        handler.require_final_local_evidence(outputs)
    assert exc.value.code == 2

    outputs = local_outputs()
    outputs["crossingEvidence"]["result"]["ledgerEntries"][1]["minorUnits"] = "777777776"
    with pytest.raises(SystemExit) as exc:
        handler.require_final_local_evidence(outputs)
    assert exc.value.code == 2
