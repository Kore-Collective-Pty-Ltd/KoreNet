"""Refusal-path harness for RB-BANK-VAULT-FUND-001 (no database required).

Every gate runs before the script opens a connection, so a case that reaches
"KORENET_PG_CONNECTION_STRING is required" has passed all validation.
"""

import json
import os
import subprocess
import sys

RB = "RB-BANK-VAULT-FUND-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RB}"
DECL = "config/vaults/omega777-barclays-tokenisation-m1-vault.yaml"
REG = "config/blockchain/csrb-allocation-register.v1.29-amendments.json"
INTENT = {"runbookId": RB, "requestedAction": "FUND_DECLARED_BANK_VAULT_TO_DECLARED_AMOUNT"}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "Scripts", "rb_bank_vault_fund_001.py")

VALID = {
    "executionIntentObject": INTENT,
    "bankDeclarationRef": DECL,
    "allocationRegisterRef": REG,
    "vaultId": "OMEGA777-BARCGB22-TOKENISATION-USD",
}

RESULTS = []


def run(params, phrase=PHRASE, runbook_id=RB, pg=""):
    env = dict(os.environ)
    env.update(
        {
            "KORENET_REPO_ROOT": ROOT,
            "KORENET_RUNBOOK_ID": runbook_id,
            "KORENET_CORRELATION_ID": "harness",
            "KORENET_CONFIRMATION_PHRASE": phrase,
            "KORENET_RUNBOOK_PARAMETERS": json.dumps(params),
            "KORENET_PG_CONNECTION_STRING": pg,
        }
    )
    proc = subprocess.run(
        [sys.executable, SCRIPT], env=env, capture_output=True, text=True, timeout=120
    )
    return proc.returncode, proc.stdout + proc.stderr


def check(name, ok):
    RESULTS.append((name, bool(ok)))
    print(("PASS" if ok else "FAIL"), "-", name)


def expect_fail(name, params, needle, **kw):
    code, out = run(params, **kw)
    check(name, code == 1 and needle in out)


# 1. wrong confirmation phrase refuses
expect_fail("wrong phrase refuses", VALID, "confirmation phrase mismatch", phrase="CONFIRM RUNBOOK EXECUTION: NOPE")
# 2. runbook id mismatch refuses
expect_fail("runbook id mismatch refuses", VALID, "runbook id mismatch", runbook_id="RB-OTHER")
# 3. missing intent refuses
p = dict(VALID); p.pop("executionIntentObject")
expect_fail("missing intent refuses", p, "executionIntentObject is required")
# 4. intent mismatch refuses
p = dict(VALID); p["executionIntentObject"] = {"runbookId": RB, "requestedAction": "WRONG"}
expect_fail("intent mismatch refuses", p, "execution intent mismatch")
# 5. missing vaultId refuses
p = dict(VALID); p.pop("vaultId")
expect_fail("missing vaultId refuses", p, "vaultId is required")
# 6. bad declaration ref refuses
p = dict(VALID); p["bankDeclarationRef"] = "etc/passwd.yaml"
expect_fail("declaration outside root refuses", p, "under config/vaults/")
# 7. declaration traversal refuses
p = dict(VALID); p["bankDeclarationRef"] = "config/vaults/../../secrets.yaml"
expect_fail("declaration traversal refuses", p, "under config/vaults/")
# 8. missing declaration file refuses
p = dict(VALID); p["bankDeclarationRef"] = "config/vaults/does-not-exist.yaml"
expect_fail("missing declaration refuses", p, "not found")
# 9. unknown vault in declaration refuses
p = dict(VALID); p["vaultId"] = "NO-SUCH-VAULT"
expect_fail("undeclared vault refuses", p, "vault not present in declaration")
# 10. unsealed register refuses — use v1.28 which is sealed, so instead test missing allocation
p = dict(VALID); p["allocationRegisterRef"] = "config/blockchain/csrb-allocation-register.v1.28-amendments.json"
expect_fail("register without matching allocation refuses", p, "no allocation authorizes funding this vault")
# 11. valid plan reaches the database boundary (no conn string)
code, out = run(VALID)
check("valid plan reaches db boundary", code == 1 and "KORENET_PG_CONNECTION_STRING is required" in out)
# 12. dry-run path reaches the database boundary too (execute absent)
p = dict(VALID)
code, out = run(p)
check("non-execute still validates fully", "KORENET_PG_CONNECTION_STRING is required" in out)

failed = [n for n, ok in RESULTS if not ok]
print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} pass")
if failed:
    print("FAILURES:", failed)
    sys.exit(1)
