"""Remediate ledger-events subscription filters.

Strict sync workers must only see canonical schema event types. Bank-scope
rules alone let any malformed broadcast reach the worker and dead-letter.
Adds an eventType whitelist clause so non-canonical traffic stays off the
bank subscriptions entirely (internal monitor subs still see everything).

Idempotent: creates the scoped rule if absent, updates in place otherwise,
removes the catch-all $Default.
"""

import json
import os
import subprocess
import sys

NS, RG, TOPIC = "korenet-servicebus-premium", "korenetprod", "ledger-events"

CANONICAL = ",".join(
    f"'{t}'"
    for t in (
        "AgentHeartbeat",
        "AgentReadiness",
        "LedgerTransactionObserved",
        "LedgerTransactionCanonicalized",
        "LedgerTransactionSynced",
        "LedgerTransactionReconciled",
        "LedgerSyncFailed",
        "LedgerReconciliationMismatch",
        "VaultBindingChanged",
        "CertificateStatusChanged",
    )
)

# omegafinal-vocab worker bankIds (existing subs)
WORKER_KEYS = {
    "absa": "ABSA",
    "bidvest": "BIDVEST",
    "capitec": "CAPITEC",
    "cbza": "CBZA",
    "discovery": "DISCOVERY",
    "fnb": "FNB",
    "investec": "INVESTEC",
    "jpm": "JPM",
    "nedbank": "NEDBANK",
    "rmb": "RMB",
    "sbsa": "SBSA",
    "usintl": "USINTL",
    "wise": "WISE",
    "zerobank": "ZEROBANK",
    "postbank": "POSTBANK",
    "standardchartered": "STANDARD_CHARTERED",
}

INTERNAL = {"mcp-eventbus", "mcp-korenet", "teams-dispatcher", "two-way-hub"}


def az(*args, check=True):
    r = subprocess.run(["az.cmd", "servicebus", *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(r.stderr[:300])
    return r


def main() -> None:
    meta = json.load(open(os.environ["BANK_META"]))
    subs = [
        l.strip()
        for l in az(
            "topic",
            "subscription",
            "list",
            "--namespace-name",
            NS,
            "-g",
            RG,
            "--topic-name",
            TOPIC,
            "--query",
            "[].name",
            "-o",
            "tsv",
        ).stdout.splitlines()
        if l.strip()
    ]
    bank_subs = [s for s in subs if s.endswith("-ledger-sync") and s not in INTERNAL]
    fixed = skipped = 0
    for sub in sorted(bank_subs):
        slug = sub[: -len("-ledger-sync")]
        key = (
            WORKER_KEYS.get(slug)
            or (meta.get(slug) or {}).get("key")
            or slug.upper().replace("-", "_")
        )
        expr = (
            f"(bankId = '{key}' OR bankId IS NULL) " f"AND eventType IN ({CANONICAL})"
        )
        rules = json.loads(
            az(
                "topic",
                "subscription",
                "rule",
                "list",
                "--namespace-name",
                NS,
                "-g",
                RG,
                "--topic-name",
                TOPIC,
                "--subscription-name",
                sub,
                "-o",
                "json",
            ).stdout
        )
        names = {r["name"] for r in rules}
        rule = f"{slug}-scope"
        if rule in names:
            az(
                "topic",
                "subscription",
                "rule",
                "update",
                "--namespace-name",
                NS,
                "-g",
                RG,
                "--topic-name",
                TOPIC,
                "--subscription-name",
                sub,
                "--name",
                rule,
                "--filter-sql-expression",
                expr,
            )
        else:
            az(
                "topic",
                "subscription",
                "rule",
                "create",
                "--namespace-name",
                NS,
                "-g",
                RG,
                "--topic-name",
                TOPIC,
                "--subscription-name",
                sub,
                "--name",
                rule,
                "--filter-sql-expression",
                expr,
            )
        if "$Default" in names:
            az(
                "topic",
                "subscription",
                "rule",
                "delete",
                "--namespace-name",
                NS,
                "-g",
                RG,
                "--topic-name",
                TOPIC,
                "--subscription-name",
                sub,
                "--name",
                "$Default",
            )
        fixed += 1
        print(sub, "->", key)
    print("FIXED", fixed, "subs")


if __name__ == "__main__":
    sys.exit(main())
