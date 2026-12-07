"""Refusal-path harness for RB-VAULT-ATTRIBUTE-CONFIRMED-CREDIT-001.

This runbook is the only sanctioned way a vault balance becomes non-zero, so the
tests that matter are the ones proving it refuses. Gates run before any database
connection, so a case reaching "KORENET_SQL_CONNECTION_STRING is required" has
passed validation -- it is not a claim that an attribution succeeded.
"""

import json
import os
import subprocess
import sys

RB = "RB-VAULT-ATTRIBUTE-CONFIRMED-CREDIT-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RB}"
ACTION = "ATTRIBUTE_BANK_CONFIRMED_CREDIT_TO_VAULT"
INTENT = {"runbookId": RB, "requestedAction": ACTION}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "Scripts", "rb_vault_attribute_confirmed_credit_001.py")
REACHED_DB = "KORENET_SQL_CONNECTION_STRING is required"

VALID = {
    "executionIntentObject": INTENT,
    "vaultId": "VAULT-PIPELINE-TREASURY-20260805-001",
    "statementEntryId": "8f14e45f-ceea-467a-9575-4c1b6b4a9b41",
}


def run(params, phrase=PHRASE, runbook_id=RB, sql=""):
    env = dict(os.environ)
    env.update(
        {
            "KORENET_RUNBOOK_ID": runbook_id,
            "KORENET_CORRELATION_ID": "harness",
            "KORENET_CONFIRMATION_PHRASE": phrase,
            "KORENET_RUNBOOK_PARAMETERS": json.dumps(params),
            "KORENET_SQL_CONNECTION_STRING": sql,
        }
    )
    proc = subprocess.run(
        [sys.executable, SCRIPT], env=env, capture_output=True, text=True, timeout=120
    )
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"status": "NO_JSON", "reason": proc.stdout + proc.stderr}


CASES = [
    (
        "wrong confirmation phrase",
        dict(VALID),
        {"phrase": "CONFIRM RUNBOOK EXECUTION: RB-OTHER"},
        "confirmation phrase mismatch",
    ),
    (
        "runbook id mismatch",
        dict(VALID),
        {"runbook_id": "RB-SOMETHING-ELSE"},
        "runbook id mismatch",
    ),
    (
        "missing execution intent",
        {k: v for k, v in VALID.items() if k != "executionIntentObject"},
        {},
        "executionIntentObject is required",
    ),
    (
        "intent for another action",
        {
            **VALID,
            "executionIntentObject": {"runbookId": RB, "requestedAction": "FUND_VAULT"},
        },
        {},
        "execution intent mismatch",
    ),
    (
        "caller-supplied amount refused",
        {**VALID, "amount": 500_000_000},
        {},
        "cannot be supplied",
    ),
    (
        "caller-supplied balance refused",
        {**VALID, "balance": 1},
        {},
        "cannot be supplied",
    ),
    (
        "caller-supplied currency refused",
        {**VALID, "currency": "ZAR"},
        {},
        "cannot be supplied",
    ),
    ("hydrate parameter refused", {**VALID, "hydrate": True}, {}, "cannot be supplied"),
    (
        "missing vaultId",
        {k: v for k, v in VALID.items() if k != "vaultId"},
        {},
        "vaultId is required",
    ),
    ("blank vaultId", {**VALID, "vaultId": "   "}, {}, "vaultId is required"),
    (
        "missing statementEntryId",
        {k: v for k, v in VALID.items() if k != "statementEntryId"},
        {},
        "statementEntryId is required",
    ),
    (
        "blank statementEntryId",
        {**VALID, "statementEntryId": ""},
        {},
        "statementEntryId is required",
    ),
    ("valid params reach the db step", dict(VALID), {}, REACHED_DB),
]


def test_refusal_and_acceptance_paths():
    failures = []
    for name, params, kwargs, expected in CASES:
        result = run(params, **kwargs)
        reason = str(result.get("reason", ""))
        if result.get("status") != "FAILED" or expected not in reason:
            failures.append(
                f"{name}: status={result.get('status')} reason={reason[:200]}"
            )
    assert not failures, "\n".join(failures)


def test_amount_is_refused_before_the_intent_is_checked():
    """A supplied amount must be refused even with no intent object at all.

    Checking intent first would let a caller with a malformed intent conclude the
    amount was the acceptable part of the request.
    """
    result = run({"amount": 500_000_000})
    assert result.get("status") == "FAILED"
    assert "cannot be supplied" in str(result.get("reason"))


def _source():
    return open(SCRIPT, encoding="utf-8").read()


def test_balance_is_recomputed_from_evidence_not_incremented():
    """An increment would drift on retry and could not be reconstructed.

    The balance must be set to the sum of the attribution rows, so the figure is
    always derivable from the evidence that produced it.
    """
    source = _source()
    assert "SELECT sum(a.amount) FROM settlement.vault_attributions" in source
    assert '"AvailableBalance" = COALESCE((' in source
    assert '"AvailableBalance" + ' not in source
    assert '"AvailableBalance" = "AvailableBalance"' not in source


def test_the_amount_is_bound_from_the_statement_entry():
    """The inserted amount must come from the entry row, never from parameters."""
    source = _source()
    assert 'e["amount"]' in source
    assert 'parameters.get("amount")' not in source
    assert 'parameters["amount"]' not in source


def test_post_commit_invariant_compares_balance_against_evidence():
    """Committing a balance that does not equal its evidence must roll back."""
    source = _source()
    assert "balance does not equal the sum of its evidence" in source
    assert "if balance != evidenced:" in source


def test_debits_and_reversals_are_refused():
    """Assert on the guards, not the messages.

    An earlier version of this test matched only the refusal strings, which stay in
    the file when the surrounding `if` is disabled -- mutating the guard to `if False`
    left the suite green. Pinning the conditions is what makes the mutation fail.
    """
    source = _source()
    assert (
        'if (e["credit_debit"] or "").upper() not in {"CRDT", "CREDIT", "C"}:' in source
    )
    assert 'if e["is_reversal"]:' in source
    assert 'if e["amount"] is None or e["amount"] <= 0:' in source
    assert "if entry_currency != vault_currency:" in source
    assert "statement entry is not a credit" in source
    assert "statement entry is a reversal" in source


def test_already_attributed_entry_is_refused():
    """Recognise-once must also be checked in code, so the refusal is explainable.

    The unique index alone would surface as an integrity error rather than a reason.
    Pin the guard, not just the query and the message -- both survive `if False:`.
    """
    source = _source()
    assert (
        "SELECT vault_id FROM settlement.vault_attributions WHERE statement_entry_id = ?"
        in source
    )
    assert "if already is not None:" in source
    assert "statement entry has already been attributed" in source


def test_recognise_once_is_enforced_in_the_schema_not_only_in_code():
    """A code-only check could be bypassed by any other writer.

    The unique index is what makes double attribution impossible rather than
    merely discouraged.
    """
    migration = os.path.join(
        ROOT,
        "retired",
        "pg-deploy-db-migrations",
        "migrations",
        "20260908_vault_attributions.sql",
    )
    sql = open(migration, encoding="utf-8").read()
    assert "uq_vault_attribution_entry" in sql
    assert "ON settlement.vault_attributions (statement_entry_id)" in sql
    assert "CHECK (amount > 0)" in sql
    assert "ON DELETE RESTRICT" in sql


if __name__ == "__main__":
    for fn in [
        test_refusal_and_acceptance_paths,
        test_amount_is_refused_before_the_intent_is_checked,
        test_balance_is_recomputed_from_evidence_not_incremented,
        test_the_amount_is_bound_from_the_statement_entry,
        test_post_commit_invariant_compares_balance_against_evidence,
        test_debits_and_reversals_are_refused,
        test_already_attributed_entry_is_refused,
        test_recognise_once_is_enforced_in_the_schema_not_only_in_code,
    ]:
        fn()
    print(f"all {len(CASES) + 7} checks passed")
