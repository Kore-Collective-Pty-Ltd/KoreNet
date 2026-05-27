"""Read-only enumeration of South African vaults across all naming conventions / types.

Definition: a vault is "South African" iff Currency == 'ZAR'. ZAR is only
issued by SARB and is unambiguously domiciled in South Africa, so this
correctly excludes foreign subsidiaries of SA banks (e.g. FNB Botswana,
ABSA Kenya, Stanbic Uganda) which are denominated in BWP / KES / UGX /
NAD / SZL / LSL / ZMW / ZWL / MZN / EGP / PKR.

Each ZAR vault is then bucketed into a per-bank folder by matching the
vault's Id / VaultName / Custodian / OwnerId against the SA banks we care
about. Vaults that don't match a recognized bank go into the KORENET
bucket (KoreNet's own ZAR treasury / master / mirror / fiat / sovereign
vaults) or OTHER_SA (anything else still ZAR-denominated).
"""

import json
import os
import re

import psycopg2

PG_PASSWORD = os.environ.get("KORENET_DB_PASSWORD") or os.environ.get(
    "KORENETPROG_PASSWORD"
)
if not PG_PASSWORD:
    raise SystemExit(
        "KORENET_DB_PASSWORD (or KORENETPROG_PASSWORD) env var must be set "
        "before running _query_sa_vaults.py"
    )

CONN = dict(
    host=os.environ.get("KORENET_DB_HOST", "korenetprog.postgres.database.azure.com"),
    port=int(os.environ.get("KORENET_DB_PORT", "5432")),
    dbname=os.environ.get("KORENET_DB_NAME", "korenet_fabric"),
    user=os.environ.get("KORENET_DB_USER", "bryanadmin"),
    password=PG_PASSWORD,
    sslmode="require",
)

# Canonical SA bank tokens. Matching is case-insensitive on Id / VaultName /
# Custodian / OwnerId. We deliberately err toward including a vault when in
# doubt -- the user said "no matter what name they are under".
SA_BANK_TOKENS = {
    "ABSA": [r"\babsa\b"],
    "CAPITEC": [r"\bcapitec\b", r"\bkcsa\b"],
    "FNB": [r"\bfnb\b", r"first[\s-]?national", r"firstrand"],
    "STANDARD_BANK": [r"standard[\s-]?bank", r"\bstanbic\b", r"\bsbsa\b"],
    "NEDBANK": [r"\bnedbank\b", r"\bned[\s-]?bank\b"],
    "INVESTEC": [r"\binvestec\b"],
    "BIDVEST": [r"\bbidvest\b", r"\bbca\b"],
    "DISCOVERY": [r"\bdiscovery\b"],
    "TYMEBANK": [r"\btyme[\s-]?bank\b", r"\btyme\b"],
    "AFRICAN_BANK": [r"african[\s-]?bank"],
    "MERCANTILE": [r"\bmercantile\b"],
    "SASFIN": [r"\bsasfin\b"],
    "SARB": [r"\bsarb\b", r"south\s+african\s+reserve"],
    "ALBARAKA": [r"\balbaraka\b", r"al[\s-]?baraka"],
    "HBZ": [r"\bhbz\b"],
    "BANK_ZERO": [r"bank[\s-]?zero"],
    "POSTBANK": [r"\bpostbank\b"],
    "GRINDROD": [r"\bgrindrod\b"],
    "UBANK": [r"\bubank\b"],
    "HBSC_PB": [r"habib"],
}

ALL_PATTERNS = [
    (bank, re.compile(p, re.IGNORECASE))
    for bank, plist in SA_BANK_TOKENS.items()
    for p in plist
]

VAULT_TYPE_LABEL = {
    0: "STANDARD",
    1: "INSTITUTIONAL",
    2: "SOVEREIGN",
    3: "PERPETUAL",
    4: "NOSTRO",
    5: "CRYPTO",
    6: "OPERATIONAL",
    7: "ESCROW",
}


def detect_bank(*fields: str) -> str | None:
    joined = " | ".join(f or "" for f in fields)
    for bank, regex in ALL_PATTERNS:
        if regex.search(joined):
            return bank
    return None


def main() -> None:
    conn = psycopg2.connect(**CONN)
    cur = conn.cursor()
    cur.execute(
        '''SELECT "Id", "Balance", "VaultType", "Currency", "VaultName",
                  "OwnerId", "Custodian", "Jurisdiction",
                  "RegulatoryComplianceLevel", "MultiSigThreshold",
                  "DailyLimit", "WeeklyLimit", "PerTxLimit",
                  "CreatedAt", "LastModified", "IsLocked",
                  "EnableInfinityFeatures", "EnableDrawdownManagement",
                  "EnableImmediateSettlement", "IntegrationTags"
           FROM "Vaults"'''
    )
    rows = cur.fetchall()
    cols = [d[0] for d in cur.description]
    cur.close()
    conn.close()

    print(f"Total vaults in fabric: {len(rows)}")

    sa: list[dict] = []
    for r in rows:
        d = dict(zip(cols, r))
        is_zar = (d.get("Currency") or "").upper() == "ZAR"
        if not is_zar:
            # Only ZAR-denominated vaults are South African. Foreign branches
            # of SA banks (e.g. FNB Botswana / ABSA Kenya) are denominated in
            # the host country's currency and are not SA vaults.
            continue
        bank = detect_bank(
            d.get("Id"),
            d.get("VaultName"),
            d.get("Custodian"),
            d.get("OwnerId"),
        )
        if not bank:
            # ZAR vault under KoreNet Custody or a non-bank token -> bucket
            # as KORENET (KoreNet's own treasury) so it still gets a pack.
            cust = (d.get("Custodian") or "").lower()
            owner = (d.get("OwnerId") or "").lower()
            if (
                "korenet" in cust
                or "korenet" in owner
                or "treasury" in owner
                or "master" in owner
                or "sovereign" in owner
                or "mirror" in owner
                or "fiat" in owner
                or "institutional" in owner
                or "standard" in owner
                or "exchange" in owner
                or "infrastructure" in owner
            ):
                bank = "KORENET"
            else:
                bank = "OTHER_SA"
        d["_bank"] = bank
        d["_vault_type_label"] = VAULT_TYPE_LABEL.get(
            d.get("VaultType") or 0, f'TYPE_{d.get("VaultType")}'
        )
        # Normalize datetimes -> ISO
        for k in ("CreatedAt", "LastModified"):
            v = d.get(k)
            if v is not None and hasattr(v, "isoformat"):
                d[k] = v.isoformat()
        # Arrays -> lists
        for k in ("IntegrationTags",):
            v = d.get(k)
            if v is None:
                d[k] = []
        sa.append(d)

    # Distribution
    by_bank: dict[str, int] = {}
    for d in sa:
        by_bank[d["_bank"]] = by_bank.get(d["_bank"], 0) + 1
    print("SA vaults by bank:")
    for bank, n in sorted(by_bank.items(), key=lambda kv: -kv[1]):
        print(f"  {bank:20s} {n}")
    print(f"Total SA vaults: {len(sa)}")

    out = "/home/ubuntu/sa_vaults.json"
    with open(out, "w") as fh:
        json.dump(sa, fh, indent=2, default=str)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
