"""Tests for RB-VAULT-RECON-BACKFILL-001 (insert-only, zero-balance vault backfill)."""

import copy
import importlib.util
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Scripts"))
_spec = importlib.util.spec_from_file_location(
    "rb_vault_recon_backfill_001", ROOT / "Scripts" / "rb_vault_recon_backfill_001.py"
)
rb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rb)

CORR = "3f6c1d2a-8b4e-4c7a-9d15-2e7f0a6b9c41"
INTENT = {
    "runbookId": rb.RUNBOOK_ID,
    "requestedAction": rb.REQUESTED_ACTION,
    "movesMoney": False,
}


def manifest(*entries):
    vaults = [
        {
            "id": vid,
            "vaultName": f"Vault {vid}",
            "vaultType": vtype,
            "currency": cur,
            "ownerId": "",
            "sourceBalanceClaim": claim,
            "source": "test",
            "sourceKey": vid,
            "originalType": None,
            "isPayLockXVault": False,
            "alsoSeenIn": [],
        }
        for vid, vtype, cur, claim in entries
    ]
    return {
        "runbookId": rb.RUNBOOK_ID,
        "vaults": vaults,
        "vaultsSha256": rb.vaults_sha256(vaults),
    }


class FakeCursor:
    """Minimal in-memory model of fabric.Vaults / fabric.VaultBalances for the runbook's statements."""

    def __init__(self, db):
        self.db = db
        self.result = None
        self.rowcount = -1

    def execute(self, sql, params=()):
        text = " ".join(sql.split())
        vaults, balances = self.db["vaults"], self.db["balances"]
        self.rowcount = -1
        if text.startswith("SET TRANSACTION"):
            self.result = None
        elif "CHECKSUM_AGG" in text and "NOT IN" not in text:
            self.result = (len(vaults), self.db["fingerprint"](vaults))
        elif "CHECKSUM_AGG" in text:
            keep = {k: v for k, v in vaults.items() if k not in params}
            self.result = (self.db["fingerprint"](keep),)
        elif text.startswith("SELECT COUNT(*) FROM fabric.Vaults WITH"):
            self.result = (1 if params[0] in vaults else 0,)
        elif text == "SELECT COUNT(*) FROM fabric.Vaults":
            self.result = (len(vaults),)
        elif text.startswith("INSERT INTO fabric.Vaults"):
            self.db["statements"].append(("vault", params))
            vid = params[0]
            if vid in vaults:
                self.rowcount = 0
            else:
                vaults[vid] = {
                    "Balance": self.db["insert_balance"],
                    "IsLocked": 0,
                    "params": params,
                }
                self.rowcount = 1
        elif text.startswith("INSERT INTO fabric.VaultBalances"):
            vid = params[0]
            self.rowcount = 0 if vid in balances else 1
            balances.setdefault(vid, (0, 0))
        elif text.startswith("SELECT v.Balance"):
            v = vaults.get(params[0])
            self.result = None if v is None else (v["Balance"], v["IsLocked"], 0)
        else:
            raise AssertionError(f"unexpected SQL: {text[:80]}")
        if self.db.get("mutate_existing") and text.startswith(
            "INSERT INTO fabric.Vaults"
        ):
            vaults["EXISTING-1"]["Balance"] = 999
        return self

    def fetchone(self):
        return self.result


class FakeConnection:
    def __init__(
        self, existing=("EXISTING-1",), insert_balance=0, mutate_existing=False
    ):
        self.db = {
            "vaults": {vid: {"Balance": 5, "IsLocked": 0} for vid in existing},
            "balances": {},
            "statements": [],
            "insert_balance": insert_balance,
            "mutate_existing": mutate_existing,
            "fingerprint": lambda rows: hash(
                tuple(sorted((k, v["Balance"]) for k, v in rows.items()))
            ),
        }
        self.committed = self.rolled_back = False

    def cursor(self):
        return FakeCursor(self.db)

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True


@pytest.fixture
def gate_env(monkeypatch):
    monkeypatch.setenv("KORENET_RUNBOOK_ID", rb.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", rb.EXPECTED_PHRASE)


def test_dry_run_plans_only_missing_vaults_and_writes_nothing():
    m = manifest(("NEW-1", 1, "ZAR", "1000000000.0"), ("EXISTING-1", 0, "USD", None))
    conn = FakeConnection()
    result = rb.run(conn, m, execute=False, correlation_id=CORR)
    assert result["status"] == "DRY_RUN"
    assert result["insertIds"] == ["NEW-1"] and result["alreadyPresentIds"] == [
        "EXISTING-1"
    ]
    assert conn.db["statements"] == [] and conn.rolled_back and not conn.committed


def test_execute_inserts_zero_balance_and_keeps_existing_rows_authoritative():
    m = manifest(
        ("NEW-1", 1, "ZAR", "1000000000.0"),
        ("NEW-2", 3, "XXX", None),
        ("EXISTING-1", 0, "USD", "7"),
    )
    conn = FakeConnection()
    result = rb.run(conn, m, execute=True, correlation_id=CORR)
    assert result["status"] == "COMPLETED_LOCAL" and result["insertedIds"] == [
        "NEW-1",
        "NEW-2",
    ]
    assert conn.committed
    assert conn.db["vaults"]["EXISTING-1"]["Balance"] == 5
    assert all(conn.db["vaults"][v]["Balance"] == 0 for v in ("NEW-1", "NEW-2"))
    audit = json.loads(conn.db["vaults"]["NEW-1"]["params"][3])
    assert audit["sourceBalanceClaim"] == "1000000000.0"
    assert audit["sourceBalanceClaimStatus"] == "UNVERIFIED_NOT_CREDITED"
    tags = json.loads(conn.db["vaults"]["NEW-2"]["params"][7])
    assert "quarantined-currency" in tags and "zero-balance" in tags


def test_rerun_is_idempotent_no_change():
    m = manifest(("EXISTING-1", 0, "USD", None))
    conn = FakeConnection()
    assert rb.run(conn, m, execute=True, correlation_id=CORR)["status"] == "NO_CHANGE"
    assert not conn.committed and conn.db["statements"] == []


def test_non_zero_inserted_balance_fails_closed():
    conn = FakeConnection(insert_balance=10)
    with pytest.raises(rb.RunbookFailure, match="non-zero balance"):
        rb.run(
            conn, manifest(("NEW-1", 1, "ZAR", None)), execute=True, correlation_id=CORR
        )
    assert not conn.committed


def test_change_to_pre_existing_rows_fails_closed():
    conn = FakeConnection(mutate_existing=True)
    with pytest.raises(rb.RunbookFailure, match="pre-existing"):
        rb.run(
            conn, manifest(("NEW-1", 1, "ZAR", None)), execute=True, correlation_id=CORR
        )
    assert not conn.committed


def test_gate_requires_phrase_intent_and_matching_manifest_hash(gate_env, monkeypatch):
    m = manifest(("NEW-1", 1, "ZAR", None))
    good = {
        "executionIntentObject": INTENT,
        "manifestSha256": m["vaultsSha256"],
        "execute": True,
    }
    assert rb.validate_gate(good, m) is True
    assert rb.validate_gate({**good, "execute": False}, m) is False
    for bad in (
        {**good, "manifestSha256": "0" * 64},
        {**good, "executionIntentObject": {**INTENT, "movesMoney": True}},
        {**good, "extra": 1},
        {**good, "execute": "yes"},
    ):
        with pytest.raises(rb.RunbookFailure):
            rb.validate_gate(bad, m)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "CONFIRM")
    with pytest.raises(rb.RunbookFailure, match="phrase"):
        rb.validate_gate(good, m)


def test_tampered_or_invalid_manifest_is_rejected(tmp_path):
    m = manifest(("NEW-1", 1, "ZAR", None))
    tampered = copy.deepcopy(m)
    tampered["vaults"][0]["currency"] = "USD"
    for doc, match in (
        (tampered, "sealed"),
        ({**m, "runbookId": "RB-OTHER"}, "bound"),
        (manifest(("bad id/slash", 1, "ZAR", None)), "not usable"),
        (manifest(("A", 1, "ZAR", None), ("a", 1, "ZAR", None)), "duplicate"),
        (manifest(("A", 99, "ZAR", None)), "enum"),
    ):
        path = tmp_path / "m.json"
        path.write_text(json.dumps(doc), encoding="utf-8")
        with pytest.raises(rb.RunbookFailure, match=match):
            rb.load_manifest(path)


def test_shipped_manifest_is_sealed_and_zero_balance_only():
    shipped = rb.load_manifest()
    assert shipped["count"] == len(shipped["vaults"]) > 0
    assert "Balance=0" in shipped["balancePolicy"]
    assert len({v["id"].lower() for v in shipped["vaults"]}) == len(shipped["vaults"])
