"""Offline test harness for RB-PAYROLL-VAULT-PREFUND-MULTI-001 and the
vault-to-vault credit adapter.

Two layers, mirroring tests/test_rb_vault_attribute_confirmed_credit_001.py:

  1. Subprocess refusal tests: the runbook's gates run before any network,
     database or vault contact, so a dry-run invocation either refuses with the
     expected reason or reaches DRY_RUN having transmitted nothing.
  2. In-process adapter tests with a fake transport: prove the fail-closed
     semantics the platform requires — ambiguous outcomes are never success,
     missing evidence always refuses, and one leg's failure never partially
     applies the rest of the batch.

No test touches the network, SQL, Key Vault, or any credential.
"""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from decimal import Decimal

import pytest

RB = "RB-PAYROLL-VAULT-PREFUND-MULTI-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RB}"
ACTION = "PREFUND_PAYROLL_CORRIDOR_VAULTS"
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "runbooks" / "RB-PAYROLL-VAULT-PREFUND-MULTI-001.py"

# A pairing that genuinely exists in config/vaults/emergency-payroll-sovereign-
# vault-pairing.yaml hubToCorridors.
GOOD_FROM = "FNB_ZAR_NOMFC_PRIMARY"
GOOD_TO = "STANDBANK_ZAR_CORRIDOR"


def valid_leg(**overrides):
    leg = {
        "currency": "ZAR",
        "amount": "2289915508.80",
        "fromVaultId": GOOD_FROM,
        "toVaultId": GOOD_TO,
        "evidence": {
            "approval": {"approvalRef": "ratification/leg-zar-001"},
            "fundingEvidenceClass": "bank-confirmed",
            "bankEvidenceRefs": ["settlement.inward_statement_entries/abc-123"],
        },
    }
    leg.update(overrides)
    return leg


def valid_params(**overrides):
    params = {
        "executionIntentObject": {"runbookId": RB, "requestedAction": ACTION},
        "legs": [valid_leg()],
        "execute": False,
    }
    params.update(overrides)
    return params


def run_script(params, phrase=PHRASE, runbook_id=RB, extra_env=None):
    env = dict(os.environ)
    env.update(
        {
            "KORENET_RUNBOOK_ID": runbook_id,
            "KORENET_CORRELATION_ID": "test-harness-correlation",
            "KORENET_CONFIRMATION_PHRASE": phrase,
            "KORENET_RUNBOOK_PARAMETERS": json.dumps(params),
            "REPO_ROOT": str(ROOT),
            "KORENET_SOVEREIGN_EVIDENCE_DIR": str(ROOT / ".test-evidence-out"),
        }
    )
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(
        [sys.executable, str(SCRIPT)], env=env, capture_output=True, text=True,
        timeout=120, cwd=str(ROOT),
    )
    try:
        return json.loads(proc.stdout), proc
    except json.JSONDecodeError:
        return {"status": "NO_JSON", "reason": proc.stdout + proc.stderr}, proc


# ---------------------------------------------------------------------------
# Layer 1: gate enforcement through the real entrypoint
# ---------------------------------------------------------------------------


def test_no_phrase_refuses():
    out, proc = run_script(valid_params(), phrase="")
    assert proc.returncode != 0
    assert out["status"] == "FAILED"
    assert "confirmation phrase" in out["reason"]


def test_wrong_phrase_refuses():
    out, proc = run_script(valid_params(), phrase="CONFIRM RUNBOOK EXECUTION: RB-OTHER")
    assert proc.returncode != 0
    assert "confirmation phrase" in out["reason"]


def test_wrong_runbook_id_refuses():
    out, proc = run_script(valid_params(), runbook_id="RB-SOMETHING-ELSE")
    assert proc.returncode != 0
    assert "runbook id mismatch" in out["reason"]


def test_missing_intent_refuses():
    params = valid_params()
    del params["executionIntentObject"]
    out, proc = run_script(params)
    assert proc.returncode != 0
    assert "executionIntentObject is required" in out["reason"]


def test_intent_mismatch_refuses():
    params = valid_params(
        executionIntentObject={"runbookId": RB, "requestedAction": "FUND_VAULT"})
    out, proc = run_script(params)
    assert proc.returncode != 0
    assert "execution intent mismatch" in out["reason"]


def test_forbidden_parameter_refuses():
    out, proc = run_script(valid_params(skipVerification=True))
    assert proc.returncode != 0
    assert "forbidden parameters" in out["reason"]


def test_assume_success_parameter_refuses():
    out, proc = run_script(valid_params(assumeSuccess=True))
    assert proc.returncode != 0
    assert "forbidden parameters" in out["reason"]


def test_missing_legs_refuses():
    params = valid_params()
    del params["legs"]
    out, proc = run_script(params)
    assert proc.returncode != 0
    assert "legs" in out["reason"]


def test_undeclared_pairing_refuses():
    out, proc = run_script(valid_params(legs=[valid_leg(toVaultId="CITIUS33_USD_CORRIDOR")]))
    assert proc.returncode != 0
    assert "not declared" in out["reason"]
    assert out.get("refusalCode") == "PAIRING_NOT_DECLARED"


def test_valid_dry_run_plans_without_transmitting():
    out, proc = run_script(valid_params())
    assert proc.returncode == 0, out
    assert out["status"] == "DRY_RUN"
    assert out["movesMoney"] is True
    legs = out["legs"]
    assert len(legs) == 1
    assert legs[0]["status"] == "PLANNED"
    assert Path(out["evidencePack"]).exists() or "evidencePack" in out


# ---------------------------------------------------------------------------
# Layer 2: adapter semantics, in-process with a fake transport
# ---------------------------------------------------------------------------

sys.path.insert(0, str(ROOT / "Scripts"))
import vault_transfer_adapter as adapter  # noqa: E402


class FakeClient:
    """Scriptable stand-in for VaultTransferClient. No network ever."""

    def __init__(self, transfer_result=None, transfer_exc=None, balances=None, balance_exc=None):
        self.transfer_result = transfer_result
        self.transfer_exc = transfer_exc
        self.balances = balances or {}
        self.balance_exc = balance_exc
        self.transfer_calls = []
        self.balance_calls = []

    def vault_to_vault_transfer(self, from_vault, to_vault, amount, signers):
        self.transfer_calls.append((from_vault, to_vault, amount, signers))
        if self.transfer_exc:
            raise self.transfer_exc
        return self.transfer_result

    def vault_balance(self, vault_id):
        self.balance_calls.append(vault_id)
        if self.balance_exc:
            raise self.balance_exc
        return self.balances.get(vault_id, (200, json.dumps({"vaultId": vault_id, "availableBalance": 0})))


def ack_body(transfer_id="TX-1"):
    return json.dumps({"success": True, "transferId": transfer_id})


def leg(**kw):
    return valid_leg(**kw)


def test_missing_evidence_refuses_before_any_transmission():
    bad = valid_leg()
    del bad["evidence"]
    client = FakeClient(transfer_result=(200, ack_body()))
    outcome = adapter.execute_prefund_leg(
        bad, 0, client=client, signers=["tester"], dry_run=False, pnr_disabled=True)
    assert outcome.status == "REFUSED"
    assert outcome.refusalCode == "MISSING_LEG_EVIDENCE"
    assert client.transfer_calls == [], "a refused leg must never reach the transport"


def test_internal_ledger_funding_evidence_never_suffices():
    bad = valid_leg()
    bad["evidence"]["fundingEvidenceClass"] = "internal-ledger"
    client = FakeClient(transfer_result=(200, ack_body()))
    outcome = adapter.execute_prefund_leg(
        bad, 0, client=client, signers=["tester"], dry_run=False, pnr_disabled=True)
    assert outcome.status == "REFUSED"
    assert outcome.refusalCode == "FUNDING_EVIDENCE_NOT_BANK_CONFIRMED"
    assert client.transfer_calls == []


def test_missing_bank_evidence_refs_refuses():
    bad = valid_leg()
    bad["evidence"]["bankEvidenceRefs"] = []
    client = FakeClient()
    outcome = adapter.execute_prefund_leg(
        bad, 0, client=client, signers=["t"], dry_run=False, pnr_disabled=True)
    assert outcome.status == "REFUSED"
    assert outcome.refusalCode == "MISSING_BANK_EVIDENCE_REFS"
    assert client.transfer_calls == []


def test_outcome_writing_keys_in_leg_refuse():
    bad = valid_leg()
    bad["markSettled"] = True
    client = FakeClient()
    outcome = adapter.execute_prefund_leg(
        bad, 0, client=client, signers=["t"], dry_run=False, pnr_disabled=True)
    assert outcome.status == "REFUSED"
    assert outcome.refusalCode == "FORBIDDEN_PARAMETER"
    assert client.transfer_calls == []


def test_vault_loop_refuses():
    bad = valid_leg(toVaultId=GOOD_FROM)
    outcome = adapter.execute_prefund_leg(
        bad, 0, client=FakeClient(), signers=["t"], dry_run=False, pnr_disabled=True)
    assert outcome.status == "REFUSED"


def test_successful_transfer_and_readback_completes():
    client = FakeClient(transfer_result=(200, ack_body()))
    outcome = adapter.execute_prefund_leg(
        leg(), 0, client=client, signers=["t"], dry_run=False, pnr_disabled=True)
    assert outcome.status == "COMPLETED"
    assert outcome.transferId == "TX-1"
    assert outcome.compensationRequired is False
    assert len(client.balance_calls) == 2  # both vaults read back


def test_transport_failure_is_ambiguous_never_success():
    client = FakeClient(transfer_exc=TimeoutError("read timed out"))
    outcome = adapter.execute_prefund_leg(
        leg(), 0, client=client, signers=["t"], dry_run=False, pnr_disabled=True)
    assert outcome.status == "AMBIGUOUS"
    assert outcome.compensationRequired is True


def test_200_success_without_transfer_id_is_not_success():
    client = FakeClient(transfer_result=(200, json.dumps({"success": True})))
    outcome = adapter.execute_prefund_leg(
        leg(), 0, client=client, signers=["t"], dry_run=False, pnr_disabled=True)
    assert outcome.status in ("AMBIGUOUS", "FAILED")
    assert outcome.status != "COMPLETED"


def test_handler_refusal_is_failed_not_ambiguous():
    client = FakeClient(transfer_result=(200, json.dumps({"success": False, "error": "policy violation"})))
    outcome = adapter.execute_prefund_leg(
        leg(), 0, client=client, signers=["t"], dry_run=False, pnr_disabled=True)
    assert outcome.status == "FAILED"
    assert outcome.compensationRequired is False


def test_5xx_after_post_is_ambiguous():
    client = FakeClient(transfer_result=(500, "internal server error"))
    outcome = adapter.execute_prefund_leg(
        leg(), 0, client=client, signers=["t"], dry_run=False, pnr_disabled=True)
    assert outcome.status == "AMBIGUOUS"
    assert outcome.compensationRequired is True


def test_acknowledged_but_unreadable_balance_is_ambiguous():
    client = FakeClient(
        transfer_result=(200, ack_body()),
        balance_exc=TimeoutError("balance read timed out"),
    )
    outcome = adapter.execute_prefund_leg(
        leg(), 0, client=client, signers=["t"], dry_run=False, pnr_disabled=True)
    assert outcome.status == "AMBIGUOUS"
    assert outcome.compensationRequired is True
    assert outcome.transferId == "TX-1"


def test_malformed_ack_body_is_not_success():
    client = FakeClient(transfer_result=(200, "<html>proxy error</html>"))
    outcome = adapter.execute_prefund_leg(
        leg(), 0, client=client, signers=["t"], dry_run=False, pnr_disabled=True)
    assert outcome.status in ("AMBIGUOUS", "FAILED")
    assert outcome.status != "COMPLETED"


# ---------------------------------------------------------------------------
# Layer 3: batch isolation — STOP_ON_FIRST_FAILURE, in-process runbook drive
# ---------------------------------------------------------------------------


def _load_runbook_module():
    spec = importlib.util.spec_from_file_location("rb_payroll_prefund", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_failed_leg_prevents_partial_application(tmp_path, monkeypatch):
    rb = _load_runbook_module()
    monkeypatch.setattr(rb, "EVIDENCE_DIR", tmp_path)
    monkeypatch.setattr(adapter, "gate_pnr_preflight", lambda *, disabled=False: {"status": "ARMED"})

    calls = []

    class HaltingClient:
        def __init__(self, *a, **k):
            pass

        def vault_to_vault_transfer(self, f, t, amount, signers):
            calls.append((f, t))
            # leg 0 fails cleanly at the handler; if reached, leg 1 would succeed
            if len(calls) == 1:
                return (200, json.dumps({"success": False, "error": "held for compliance"}))
            return (200, ack_body())

        def vault_balance(self, vault_id):
            return (200, json.dumps({"vaultId": vault_id}))

    monkeypatch.setattr(adapter, "VaultTransferClient", HaltingClient)

    legs = [valid_leg(), valid_leg(amount="100.00")]
    params = valid_params(legs=legs, execute=True)
    env = {
        "KORENET_RUNBOOK_ID": RB,
        "KORENET_CORRELATION_ID": "isolation-test",
        "KORENET_CONFIRMATION_PHRASE": PHRASE,
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(params),
    }
    for k, v in env.items():
        monkeypatch.setenv(k, v)

    with pytest.raises(SystemExit) as excinfo:
        rb.run()
    assert excinfo.value.code == 1

    # exactly one transfer attempted; leg 1 was never transmitted
    assert len(calls) == 1

    # compensating evidence: one record per leg, including the NOT_ATTEMPTED one
    run_dir = tmp_path / "isolation-test"
    records = sorted(run_dir.glob("leg-*.json"))
    assert len(records) == 2
    statuses = sorted(json.loads(r.read_text())["status"] for r in records)
    assert statuses == ["FAILED", "NOT_ATTEMPTED"]
    manifest = json.loads(next(run_dir.glob("run-manifest_*.json")).read_text())
    assert manifest["notAttempted"] == [1]
    assert manifest["completed"] == []


def test_ambiguous_leg_also_halts_batch(tmp_path, monkeypatch):
    rb = _load_runbook_module()
    monkeypatch.setattr(rb, "EVIDENCE_DIR", tmp_path)
    monkeypatch.setattr(adapter, "gate_pnr_preflight", lambda *, disabled=False: {"status": "ARMED"})

    class AmbiguousClient:
        def vault_to_vault_transfer(self, f, t, amount, signers):
            raise TimeoutError("simulated mid-post stall")

        def vault_balance(self, vault_id):
            return (200, json.dumps({"vaultId": vault_id}))

    monkeypatch.setattr(adapter, "VaultTransferClient", lambda *a, **k: AmbiguousClient())
    params = valid_params(legs=[valid_leg(), valid_leg()], execute=True)
    for k, v in {
        "KORENET_RUNBOOK_ID": RB,
        "KORENET_CORRELATION_ID": "ambiguous-halt-test",
        "KORENET_CONFIRMATION_PHRASE": PHRASE,
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(params),
    }.items():
        monkeypatch.setenv(k, v)

    with pytest.raises(SystemExit):
        rb.run()
    run_dir = tmp_path / "ambiguous-halt-test"
    records = sorted(run_dir.glob("leg-*.json"))
    statuses = sorted(json.loads(r.read_text())["status"] for r in records)
    assert statuses == ["AMBIGUOUS", "NOT_ATTEMPTED"]
    ambiguous_record = [r for r in records if "ambiguous" in r.name][0]
    assert json.loads(ambiguous_record.read_text())["compensationRequired"] is True
