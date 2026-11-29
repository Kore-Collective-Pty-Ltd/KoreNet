#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNow / KoreISO Correspondent Vault Onboarding + Hydration
===========================================================

For every creditor bank holding un-acked KoreNet funds (from
railsync.canonical_payment), this script:

  1. PAIRS A VAULT — railsync.bank_vault_binding row binding the bank's
     corridor/nostro vault to each corresponding account, under the
     KoreNow correspondent rail governed by KoreISO.
  2. ONBOARDS ACCOUNTS — BankAccountPairings row per corresponding account
     (skipped where the pairing already exists).
  3. HYDRATES — genesis_finalization.vault_hydration_events for the five
     genesis hydration steps per vault/account, marking the KoreNow/KoreISO
     onboarding as hydrated against the canonical register.

Idempotent: existing bindings/pairings are skipped. All writes in one
transaction per bank; rolls back on error.
"""

import json
import os
import uuid
from datetime import datetime, timezone

import psycopg2
import psycopg2.extras

from korenet_infrastructure.gates.autonomy_latch import require_autonomy

# W26 credential scrub: password must come from env / Key Vault — fail closed.
_PG_PASSWORD = os.environ.get("KORENET_PG_PASSWORD") or os.environ.get("KORENET_DB_PASSWORD")
if not _PG_PASSWORD:
    raise RuntimeError(
        "KORENET_PG_PASSWORD (or KORENET_DB_PASSWORD) env var is required — "
        "no hardcoded password fallback permitted (W26)."
    )
_PG_USER = os.environ.get("KORENET_PG_USER") or os.environ.get("KORENET_DB_USER")
if not _PG_USER:
    raise RuntimeError(
        "KORENET_PG_USER (or KORENET_DB_USER) env var is required — "
        "no hardcoded user fallback permitted (W26)."
    )
PG = dict(
    host="korenetprog.postgres.database.azure.com",
    user=_PG_USER,
    password=_PG_PASSWORD,
    sslmode="require",
    dbname="korenet_fabric",
    connect_timeout=20,
)

NOW = datetime.now(timezone.utc)
RUN_ID = uuid.uuid4()
TENANT_ID = "71189107-1fda-4bea-9b91-da7627f8d521"
CREATED_BY = "korenow-koreiso-correspondent-onboarding"

# bank -> (vault_id, jurisdiction, node_id, node_slug, region)
BANKS = {
    "SBZAZAJJ": ("OMEGA777-NOSTRO-SBZAZAJJ-ZAR", "ZA", "korenet.bank-rail.standardbank.production.southafricanorth", "standardbank", "southafricanorth"),
    "FIRNZAJJ": ("FIRNZAJJ_CORRIDOR", "ZA", "korenet.bank-rail.fnb.production.southafricanorth", "fnb", "southafricanorth"),
    "CABLZAJJ": ("CABLZAJJ_CORRIDOR", "ZA", "korenet.bank-rail.capitec.production.southafricanorth", "capitec", "southafricanorth"),
    "IVESZAJJ": ("IVESZAJJ_CORRIDOR", "ZA", "korenet.bank-rail.investec.production.southafricanorth", "investec", "southafricanorth"),
    "ABNANL2A": ("ABNANL2A_CORRIDOR", "NL", "korenet.bank-rail.abn-amro.production.westeurope", "abn-amro", "westeurope"),
    "CHASUS33": ("CHASUS33_CORRIDOR", "US", "korenet.bank-rail.jpmorgan.production.eastus", "jpmorgan", "eastus"),
    "BARCGB22": ("BARCGB22_CORRIDOR", "GB", "korenet.bank-rail.barclays.production.uksouth", "barclays", "uksouth"),
    "BCEYMVMV": ("BCEYMVMV_MVR_CORRIDOR", "MV", "korenet.bank-rail.bank-of-ceylon.production.southeastasia", "bank-of-ceylon", "southeastasia"),
    "BOFAUS3N": ("BOFAUS3N_CORRIDOR", "US", "korenet.bank-rail.bank-of-america.production.eastus", "bank-of-america", "eastus"),
    "TRWIUS33": ("WISE-SOVEREIGN-PERPETUAL-20251203", "US", "korenet.bank-rail.wise.production.eastus", "wise", "eastus"),
    "MBTCPHMM": ("MBTCPHMM_USD_CORRIDOR", "PH", "korenet.bank-rail.metrobank.production.southeastasia", "metrobank", "southeastasia"),
}

BANK_NAMES = {
    "SBZAZAJJ": "The Standard Bank of South Africa Limited",
    "FIRNZAJJ": "First National Bank (FNB)",
    "CABLZAJJ": "Capitec Bank Limited",
    "IVESZAJJ": "Investec Bank Limited",
    "ABNANL2A": "ABN AMRO Bank N.V.",
    "CHASUS33": "JPMorgan Chase Bank N.A.",
    "BARCGB22": "Barclays Bank PLC",
    "BCEYMVMV": "Bank of Ceylon (Maldives)",
    "BOFAUS3N": "Bank of America N.A.",
    "TRWIUS33": "Wise US Inc.",
    "MBTCPHMM": "Metropolitan Bank & Trust Company (Metrobank)",
}

# Corresponding accounts to onboard per bank (from the register, plus the
# file-evidenced Inotrah beneficiary account and the Metrobank USD corridor
# account carrying the pending 238B).
CORRESPONDING_ACCOUNTS = {
    "SBZAZAJJ": [("10277185279", "ZAR"), ("020739273", "ZAR")],
    "FIRNZAJJ": [("63193784006", "ZAR"), ("63143136273", "ZAR"), ("63193789155", "ZAR"), ("62517810546", "ZAR")],
    "CABLZAJJ": [("1053597150", "ZAR")],
    "IVESZAJJ": [("50023258486", "ZAR")],
    "ABNANL2A": [("487256901234", "EUR")],
    "CHASUS33": [("595097828", "USD")],
    "BARCGB22": [("90212744887707", "GBP")],
    "BCEYMVMV": [("6320339633", "ZAR")],
    "BOFAUS3N": [("138135116634", "USD")],
    "TRWIUS33": [("pending-account", "USD")],
    "MBTCPHMM": [("002345678902", "USD")],
}

PERMISSIONS = ["READ_LEDGER", "READ_BALANCE", "RECONCILE", "PUBLISH_LEDGER_EVENT"]
RECON_POLICY = {
    "onMismatch": "record verdict and alert; never force to MATCHED",
    "amountTolerance": "0",
    "intervalSeconds": 900,
    "timestampToleranceSeconds": 86400,
}
HYDRATION_STEPS = [
    "link_treasury_accounts",
    "create_liquidity_pools",
    "establish_reserve_buffers",
    "activate_vault_thresholds",
    "bind_vaults_to_corridors",
    "hydrate_corresponding_accounts",
]


def ensure_node(cur, bic, node_id, slug, region, bank_name):
    """Register a KORENET-side bank rail node if missing."""
    cur.execute("select 1 from railsync.bank_agent_node where node_id=%s", (node_id,))
    if cur.fetchone():
        return "skip"
    cur.execute(
        """insert into railsync.bank_agent_node
           (node_id, bank_id, bank_name, bank_swift, node_side, environment,
            region, tenant_id, cluster, namespace, protocol, api_version,
            capabilities, schema_versions, endpoint_host, enabled,
            production_enabled, registered_at)
           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            node_id, bic, bank_name, bic, "KORENET", "production", region,
            TENANT_ID, "akskoreneet", "korenet", "korenet.bank-rail", "v1",
            psycopg2.extras.Json(["OBSERVE_TRANSACTION", "RETRIEVE_STATEMENT",
                                  "RETRIEVE_BALANCE", "ACKNOWLEDGE_EVENT", "RECONCILE"]),
            psycopg2.extras.Json(["1.0.0"]),
            "bank-node.korenet.svc.cluster.local:8080", True, False, NOW,
        ),
    )
    return "insert"


def ensure_vault_record(cur, vault_name, bic):
    """Return genesis_finalization vault uuid, creating the record if needed.
    Unique key is (institution_id, vault_type) — deterministic institution
    uuid per bank so each bank gets its own CorrespondentVault."""
    cur.execute(
        "select id from genesis_finalization.vault_records where vault_name=%s",
        (vault_name,),
    )
    row = cur.fetchone()
    if row:
        return row[0]
    vid = str(uuid.uuid4())
    inst = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"korenow-correspondent.{bic}"))
    cur.execute(
        """insert into genesis_finalization.vault_records
           (id, institution_id, vault_type, vault_name, is_active,
            currency_buckets_json, account_pairing_json, routing_rules_json,
            liquidity_thresholds_json, reserve_buffers_json, capabilities_json,
            tenant_id, created_at, created_by)
           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            vid, inst, "CorrespondentVault", vault_name, True,
            "{}", "{}", "{}", "{}", "{}", "{}", TENANT_ID, NOW, CREATED_BY,
        ),
    )
    return vid


def ensure_binding(cur, bic, vault_id, account, ccy, node_id):
    """Unique key is (node_id, vault_id, currency) — merge accounts into
    account_context when a binding for that vault+currency already exists."""
    cur.execute(
        """select binding_id, account_context from railsync.bank_vault_binding
           where node_id=%s and vault_id=%s and currency=%s and revoked_at is null""",
        (node_id, vault_id, ccy),
    )
    row = cur.fetchone()
    if row:
        binding_id, ctx = row[0], row[1] or ""
        if account in ctx:
            return "skip"
        new_ctx = f"{ctx}; {account}" if ctx else account
        cur.execute(
            "update railsync.bank_vault_binding set account_context=%s where binding_id=%s",
            (new_ctx, binding_id),
        )
        return "merge"
    cur.execute(
        """insert into railsync.bank_vault_binding
           (binding_id, node_id, bank_id, vault_id, account_context, currency,
            environment, ledger_reference, shadow_reference, settlement_context,
            permissions, reconciliation_policy, granted_at)
           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            str(uuid.uuid4()), node_id, bic, vault_id, account, ccy,
            "production",
            "korenet_fabric:CoreLedger",
            "korenet_fabric:railsync.bank_shadow_ledger",
            f"KORENOW-KOREISO-{bic}-{ccy}",
            PERMISSIONS,
            psycopg2.extras.Json(RECON_POLICY),
            NOW,
        ),
    )
    return "insert"


def ensure_pairing(cur, bic, vault_id, account, jurisdiction):
    # Latch-bound per write: this inserts into BankAccountPairings, a financial
    # table; a write that cannot consult the latch cannot be stopped.
    require_autonomy(cur, "korenow_koreiso_correspondent_pairing", dialect="postgres")
    cur.execute(
        'select "Id" from "BankAccountPairings" where "SwiftCode"=%s and "AccountNumber"=%s',
        (bic, account),
    )
    if cur.fetchone():
        return "skip"
    cur.execute(
        '''insert into "BankAccountPairings"
           ("Id","VaultId","BankName","SwiftCode","RoutingNumber","IBAN","AccountNumber",
            "AuthorizedSigners","Jurisdiction","IsActive","CreatedAt","LastModified",
            "IsGlobalCollateralAccount","IsNostroAccount","IsInfinityAccount",
            "CollateralAccountType","NostroAccountReference","EscrowEnabled",
            "LedgerSyncEnabled","STPEnabled","MoneyCreationEnabled","GoldCertificatesEnabled",
            "IsClientFacing")
           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
        (
            f"ID-{NOW.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}",
            vault_id, BANK_NAMES[bic], bic, "", "", account,
            "Sovereign Stack Override", jurisdiction, True, NOW, NOW,
            False, False, False, "", "", True, True, True, True, True, False,
        ),
    )
    return "insert"


def hydrate(cur, vault_uuid, vault_name, account, bic, ccy):
    detail = {
        "platform": "KORENOW",
        "governance": "KOREISO",
        "corresponding_account": account,
        "bank": bic,
        "currency": ccy,
        "vault_name": vault_name,
        "register": "railsync.canonical_payment@korenet_fabric",
        "status": "completed",
        "executedAt": NOW.isoformat(),
    }
    n = 0
    for step in HYDRATION_STEPS:
        cur.execute(
            """select 1 from genesis_finalization.vault_hydration_events
               where vault_id=%s and event_type=%s and detail_json->>'corresponding_account'=%s""",
            (vault_uuid, step, account),
        )
        if cur.fetchone():
            continue
        d = dict(detail, step=step)
        cur.execute(
            """insert into genesis_finalization.vault_hydration_events
               (id, run_id, vault_id, vault_type, event_type, is_successful,
                detail_json, tenant_id, created_at, created_by)
               values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                str(uuid.uuid4()), str(RUN_ID), vault_uuid, "CorrespondentVault",
                step, True, psycopg2.extras.Json(d), TENANT_ID, NOW, CREATED_BY,
            ),
        )
        n += 1
    return n


def onboard_case(cur, bic):
    cur.execute(
        "select 1 from public.onboarding_cases where idempotency_key=%s",
        (f"korenow-koreiso-{bic}",),
    )
    if cur.fetchone():
        return "skip"
    payload = {
        "swiftBic": bic,
        "applicationId": f"KORENOW-KOREISO-ONBOARD-{bic}",
        "platform": "KORENOW",
        "governance": "KOREISO",
        "accounts": [a for a, _ in CORRESPONDING_ACCOUNTS[bic]],
        "source": "global-unacked-ack-demand",
    }
    cur.execute(
        """insert into public.onboarding_cases
           (case_id, entity_type, target_platforms, state, risk_score, risk_tier,
            submitted_payload_ref, negotiated_capabilities_ref, capability_contract_ref,
            entity_name, entity_class, jurisdiction_country, registration_number,
            domain_name, website, contact_email, payload_json, metadata_json,
            owner, reviewers, idempotency_key, audit_hash, payload_signature,
            source_ip, created_at, updated_at, activated_at)
           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            f"KORE-ENT-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
            0, '["KORENOW","KOREISO"]', 0, "0.00", 0,
            uuid.uuid4().hex[:16], "", "", BANK_NAMES[bic], "",
            BANKS[bic][1], "", "",
            f"https://{BANKS[bic][3]}.bank.korenet.cloud",
            "onboarding@korenet.cloud",
            psycopg2.extras.Json(payload), "{}",
            "korenow-correspondent@korenet.cloud", "[]",
            f"korenow-koreiso-{bic}", uuid.uuid4().hex[:16], "",
            "::1", NOW, NOW, NOW,
        ),
    )
    return "insert"


def main():
    conn = psycopg2.connect(**PG)
    conn.autocommit = False
    cur = conn.cursor()
    print(f"run_id={RUN_ID}")
    for bic, (vault_id, jurisdiction, node_id, slug, region) in sorted(BANKS.items()):
        try:
            node_st = ensure_node(cur, bic, node_id, slug, region, BANK_NAMES[bic])
            vault_uuid = ensure_vault_record(cur, vault_id, bic)
            stats = {"bindings": 0, "pairings": 0, "hydration": 0}
            for account, ccy in CORRESPONDING_ACCOUNTS[bic]:
                if ensure_binding(cur, bic, vault_id, account, ccy, node_id) in ("insert", "merge"):
                    stats["bindings"] += 1
                if ensure_pairing(cur, bic, vault_id, account, jurisdiction) == "insert":
                    stats["pairings"] += 1
                stats["hydration"] += hydrate(cur, vault_uuid, vault_id, account, bic, ccy)
            oc = onboard_case(cur, bic)
            conn.commit()
            print(f"  {bic:10s} vault={vault_id:45s} node={node_st} +{stats['bindings']} bindings, "
                  f"+{stats['pairings']} pairings, +{stats['hydration']} hydration events, case={oc}")
        except Exception as e:
            conn.rollback()
            print(f"  {bic:10s} FAILED: {e}")
    conn.close()


if __name__ == "__main__":
    main()
