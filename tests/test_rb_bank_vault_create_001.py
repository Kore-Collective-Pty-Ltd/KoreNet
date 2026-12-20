"""Refusal-path harness for RB-BANK-VAULT-CREATE-001 (no database required).

Every gate runs before the script opens a connection, so a case that reaches
"KORENET_SQL_CONNECTION_STRING is required" has passed all validation.
"""

import json
import os
import subprocess
import sys

RB = "RB-BANK-VAULT-CREATE-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RB}"
DECL = "config/vaults/bank-of-ceylon-maldives-vault-pairing.yaml"
INTENT = {"runbookId": RB, "requestedAction": "CREATE_DECLARED_BANK_VAULT_ZERO_BALANCE"}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "Scripts", "rb_bank_vault_create_001.py")
# Every variable the shared Azure SQL helper resolves; cleared so the harness
# can never reach a real database.
SQL_ENV_VARS = (
    "KORENET_SQL_CONNECTION_STRING",
    "SQL_CONNECTION_STRING",
    "ConnectionStrings__SqlConnection",
    "ConnectionStrings__FabricSqlDb",
    "ConnectionStrings__KoreNetDb",
    "SQL_SERVER",
    "SQL_DATABASE",
)

VALID = {
    "executionIntentObject": INTENT,
    "bankDeclarationRef": DECL,
    "vaultId": "BCEYMVMV_MVR_CORRIDOR",
    "currency": "MVR",
}


def run(params, phrase=PHRASE, runbook_id=RB, sql=""):
    env = {k: v for k, v in os.environ.items() if k not in SQL_ENV_VARS}
    env.update(
        {
            "KORENET_REPO_ROOT": ROOT,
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
    ("funding parameter", {**VALID, "balance": 1000}, {}, "funding or unlock"),
    ("unlock parameter", {**VALID, "isLocked": False}, {}, "funding or unlock"),
    ("limit parameter", {**VALID, "dailyLimit": 500}, {}, "funding or unlock"),
    (
        "undeclared vault id",
        {**VALID, "vaultId": "SOME_OTHER_VAULT"},
        {},
        "not declared in the bank declaration",
    ),
    (
        "currency mismatch",
        {**VALID, "currency": "USD"},
        {},
        "does not match the declared vault currency",
    ),
    (
        "path traversal",
        {**VALID, "bankDeclarationRef": "config/vaults/../../secrets.yaml"},
        {},
        "must be a path under config/vaults/",
    ),
    (
        "declaration outside root",
        {**VALID, "bankDeclarationRef": "config/accounts/x.yaml"},
        {},
        "must be a path under config/vaults/",
    ),
    (
        "missing declaration file",
        {**VALID, "bankDeclarationRef": "config/vaults/no-such-bank.yaml"},
        {},
        "bank declaration not found",
    ),
    (
        "valid params reach the db step",
        dict(VALID),
        {},
        "KORENET_PG_CONNECTION_STRING is required",
    ),
    (
        "operational vault type reaches the db step",
        {
            **VALID,
            "bankDeclarationRef": "config/vaults/omega777-barclays-tokenisation-m1-vault.yaml",
            "vaultId": "OMEGA777-BARCGB22-TOKENISATION-USD",
            "currency": "USD",
        },
        {},
        "KORENET_PG_CONNECTION_STRING is required",
    ),
    (
        "canonical M1 token vault reaches the db step",
        {
            **VALID,
            "bankDeclarationRef": "config/vaults/omega777-barclays-tokenisation-m1-vault.yaml",
            "vaultId": "OMEGA777-BARCGB22-TOKENISATION-M1",
            "currency": "M1",
        },
        {},
        "KORENET_PG_CONNECTION_STRING is required",
    ),
]


def main() -> int:
    failures = 0
    for name, params, overrides, expected in CASES:
        result = run(params, **overrides)
        reason = str(result.get("reason", ""))
        ok = result.get("status") == "FAILED" and expected in reason
        print(f"{'PASS' if ok else 'FAIL'}  {name:34s} -> {reason[:70]}")
        if not ok:
            failures += 1

    # A creation runbook must never report money movement.
    result = run(dict(VALID))
    if (
        result.get("movesMoney") is not False
        or result.get("createsNonZeroBalance") is not False
    ):
        print("FAIL  event asserts money movement")
        failures += 1
    else:
        print("PASS  event asserts movesMoney=false, createsNonZeroBalance=false")

    print(f"\n{len(CASES) + 1 - failures}/{len(CASES) + 1} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
