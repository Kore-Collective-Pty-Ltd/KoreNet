import importlib.util
import json
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "rb_emergency_disburse_50m_001",
    Path(__file__).resolve().parents[1]
    / "Scripts"
    / "rb_emergency_disburse_50m_001.py",
)
rb = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rb)

INTENT = {
    "executionIntentObject": {
        "runbookId": rb.RUNBOOK_ID,
        "requestedAction": rb.REQUESTED_ACTION,
        "movesMoney": True,
    }
}


def test_leg_totals_match_amended_spec():
    usdt = [l for l in rb.LEGS if l["currency"] == "USDT"]
    assert sum(l["amount"] for l in usdt) == 40_000_000
    assert all(l["destination"]["wallet"] == rb.KORESAFE_WALLET_ID for l in usdt)
    fiat = [l for l in rb.LEGS if l["currency"] != "USDT"]
    assert len(rb.LEGS) == 7 and len(fiat) == 4


def test_usdt_legs_are_crypto_mode_and_fiat_instruct_or_samos():
    for leg in rb.LEGS:
        if leg["currency"] == "USDT":
            assert leg["mode"] == "crypto" and leg["rail"] == "ERC20_USDT"
        elif leg["currency"] == "ZAR":
            assert leg["mode"] == "samos"
        else:
            assert leg["mode"] == "instruct" and leg["rail"] == "USD_WIRE"


def test_forbidden_parameters_refused():
    bad = {"internalMint": True, "txHash": "0xdead"}
    assert set(rb.check_no_forbidden(bad)) == {"internalMint", "txHash"}
    assert rb.check_no_forbidden({"execute": True}) == []


def test_execution_intent_required_and_bound():
    assert rb.validate_execution_intent({}) is not None
    assert (
        rb.validate_execution_intent(
            {"executionIntentObject": {"runbookId": "OTHER", "requestedAction": "X"}}
        )
        is not None
    )
    assert rb.validate_execution_intent(INTENT) is None


@pytest.mark.parametrize(
    "phrase",
    [
        None,
        "",
        "CONFIRM RUNBOOK EXECUTION: RB-KORESAFE-MULTICHAIN-KEYGEN-001",
        "confirm runbook execution: RB-EMERGENCY-DISBURSE-50M-001",
    ],
)
def test_execute_gate_requires_exact_phrase(monkeypatch, capsys, phrase):
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(INTENT))
    if phrase is not None:
        monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", phrase)
    else:
        monkeypatch.delenv("KORENET_CONFIRMATION_PHRASE", raising=False)
    with pytest.raises(SystemExit) as exc:
        rb.execute("", params_override=INTENT)
    assert exc.value.code == 2
    out = json.loads(capsys.readouterr().out)
    assert out["reason"] == "confirmation phrase mismatch"


def test_dry_run_is_default(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("KORENET_SOVEREIGN_EVIDENCE_DIR", str(tmp_path))
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(INTENT))
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", rb.CONFIRMATION_PHRASE)
    with pytest.raises(SystemExit) as exc:
        rb.execute(
            rb.CONFIRMATION_PHRASE, params_override=INTENT, transport=_FakeTransport()
        )
    # Gates will not be green (no sealed wallet, no JWT) -> exit 4
    assert exc.value.code in (0, 4)
    out = json.loads(capsys.readouterr().out)
    assert out["dryRun"] is True
    assert out["submissions"] == []


class _FakeTransport:
    def request(self, method, url, payload=None, headers=None, timeout=60):
        return 0, {"error": "no network in tests"}, "transport"


def test_koresafe_address_resolves_only_from_sealed_wallet():
    """The gate fails closed while the wallet is PENDING_KEYGEN (no address).
    The owner-sealed wallet (RB-KORESAFE-MULTICHAIN-KEYGEN-001 EXECUTE) exposes
    its real EVM address, but the gate still FAILs in CI because no
    koresafe-multichain-keygen-exec evidence artifact is committed."""
    gate = rb.check_koresafe_wallet_seal()
    addr = gate["evmAddress"]
    if addr is None:
        assert gate["status"] == "FAIL"
    else:
        assert addr.startswith("0x") and len(addr) == 42
        assert gate["status"] == "FAIL"
        assert "keygen" in gate["problem"]


def test_funding_attestations_fail_closed_without_evidence():
    gate = rb.check_funding_attestations({})
    assert gate["status"] == "UNVERIFIABLE"
    gate = rb.check_funding_attestations(
        {
            "fundingEvidence": {
                "dbDeskConfirmationRef": "DB-2026-001",
                "ioltaAttorneySignoffRef": "ATTY-2026-002",
                "standardBankScreeningRef": "SCR-2026-003",
            }
        }
    )
    assert gate["status"] == "PASS"


def test_instruction_record_never_claims_sent():
    leg = next(l for l in rb.LEGS if l["legId"] == "A1-IOLTA-DREAMING")
    rec = rb.record_instruct_leg(leg)
    assert rec["outcome"] == "INSTRUCTION_RECORDED"
    assert rec["instruction"]["instructionStatus"] == "INSTRUCTION_RECORDED"
    assert "NOT evidence of payment" in rec["instruction"]["requiredExternalAction"]


def test_crypto_leg_payload_binds_koresafe_destination():
    leg = next(l for l in rb.LEGS if l["legId"] == "B4-KORESAFE-NEW")
    captured = {}

    class _Cap(_FakeTransport):
        def request(self, method, url, payload=None, headers=None, timeout=60):
            captured["url"] = url
            captured["payload"] = payload
            return 200, {"success": True, "txHash": "0xabc"}, "ok"

    out = rb.dispatch_crypto_leg(_Cap(), "cid", "kore", "jwt", leg, "0x" + "1" * 40)
    assert out["outcome"] == "SUCCESS"
    assert captured["payload"]["toAddress"] == "0x" + "1" * 40
    assert captured["payload"]["toVaultId"] == rb.KORESAFE_WALLET_ID
    assert captured["payload"]["fromVaultId"] == rb.USDT_SOURCE_VAULT_ID
    assert captured["payload"]["amount"] == 10000000
