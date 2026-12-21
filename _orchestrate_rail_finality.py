#!/usr/bin/env python3
"""Orchestrate bank-side rail finality across all USETTL members:
1. railsync.bank_agent_node registrations (BANK_FACING edge+bankface, KORENET)
2. fabric.vault_balances nostro source funding per member currency (10B)
3. fabric.TreasuryRecipients for each member's Bryan treasury account
4. fabric.TreasuryTransfers PENDING — Provider UNIVERSAL_SETTLEMENT / Method
   USETLE — the MovementOrchestratorWorker (latch ARMED) claims, reserves,
   mints payment_instructions, publishes to rail-events; bank agents post
   bank-side and return RTN credit evidence.
Owner-directed: same 5B local-ccy hydration scope as the settled crossings
(crossingId carried in metadata as the bank-side delivery leg)."""
import subprocess, struct, json, datetime, sys
import pyodbc

sys.path.insert(0, r"C:\Code\KoreNetFinal\KoreNet")
from bulk_global_sovereign_provisioning import member_bic, USETTL_JSON  # noqa: E402

TENANT = "C44685BE-FD01-4433-A3B6-C46D3E11B82C"
REGION = {"ZA": "southafricanorth", "GB": "uksouth", "US": "eastus", "DE": "northeurope",
          "NL": "northeurope", "EU": "northeurope", "CH": "switzerlandnorth",
          "LI": "switzerlandnorth", "AE": "uaenorth", "OM": "uaenorth",
          "JP": "japaneast", "HK": "eastasia", "SG": "southeastasia",
          "AU": "australiaeast", "CA": "canadacentral", "IN": "centralindia",
          "ID": "southeastasia", "BD": "centralindia", "PH": "southeastasia",
          "MV": "southindia", "AG": "eastus", "KN": "eastus", "SZ": "southafricanorth",
          "UG": "southafricanorth", "KE": "southafricanorth"}
CCY = {"ZA": "ZAR", "GB": "GBP", "US": "USD", "DE": "EUR", "NL": "EUR", "EU": "EUR",
       "CH": "CHF", "LI": "CHF", "AE": "AED", "OM": "OMR", "JP": "JPY", "HK": "HKD",
       "SG": "SGD", "AU": "AUD", "CA": "CAD", "IN": "INR", "ID": "IDR", "BD": "BDT",
       "PH": "PHP", "MV": "MVR", "AG": "XCD", "KN": "XCD", "SZ": "SZL", "UG": "UGX"}
CAPS = json.dumps(["OBSERVE_TRANSACTION", "RETRIEVE_STATEMENT", "RETRIEVE_BALANCE",
                   "ACKNOWLEDGE_EVENT", "RECONCILE"])
AMT = 5_000_000_000
FUND = 10_000_000_000

tok = subprocess.run('az account get-access-token --resource https://database.windows.net '
                     '--query accessToken -o tsv', capture_output=True, text=True, shell=True).stdout.strip()
tb = tok.encode('utf-16-le')
conn = pyodbc.connect(
    'DRIVER={ODBC Driver 17 for SQL Server};SERVER=tcp:korenet-sql-san-prod.database.windows.net,1433;'
    'DATABASE=KoreNetProd;Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;',
    attrs_before={1256: struct.pack('=i', len(tb)) + tb}, timeout=30, autocommit=False)
cur = conn.cursor()

registry = json.load(open(USETTL_JSON, encoding="utf-8"))
members = [m for m in registry["members"] if m.get("membership") != "REVOKED"]

existing_nodes = {r[0] for r in cur.execute("SELECT node_id FROM railsync.bank_agent_node")}
existing_vb = {r[0] for r in cur.execute("SELECT vault_id FROM fabric.vault_balances")}
existing_rcp = {r[0] for r in cur.execute("SELECT RecipientCode FROM fabric.TreasuryRecipients")}
existing_xfer = {r[0] for r in cur.execute("SELECT TransferId FROM fabric.TreasuryTransfers")}

now = datetime.datetime.now(datetime.timezone.utc)
stats = {"nodes": 0, "vaults": 0, "recipients": 0, "transfers": 0, "skipped": []}

for m in members:
    slug, bic, jur = m["bankNodeId"], member_bic(m), m["jurisdiction"]
    ccy, region = CCY.get(jur, "USD"), REGION.get(jur, "northeurope")
    bank_id = slug.upper().replace("-", "_")

    # 1) agent node registrations
    for node_id, side in (
        (f"bankface.{slug}.production.{region}", "BANK_FACING"),
        (f"edge.{slug}.production.{region}", "BANK_FACING"),
        (f"korenet.bank-rail.{slug}.production.{region}", "KORENET")):
        if node_id in existing_nodes:
            continue
        cur.execute("""
INSERT INTO railsync.bank_agent_node
(node_id, bank_id, bank_name, bank_swift, node_side, environment, region,
 tenant_id, cluster, namespace, protocol, api_version, capabilities,
 schema_versions, endpoint_host, credential_reference, certificate_reference,
 enabled, production_enabled, registered_at)
VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            node_id, bank_id, m.get("bankName") or slug, bic, side, "production", region,
            TENANT, "akskoreneet", "korenet",
            "korenet.bank-rail" if side == "KORENET" else "https+json", "v1",
            CAPS, '["1.0.0"]' if side == "KORENET" else '[]',
            f"https://gateway.korenet.cloud/bank/{slug}",
            f"secret://korenet/{slug}-pairing-manifest",
            f"secret://korenet/{slug}-pairing-manifest:certificateReference",
            True, False, now)
        stats["nodes"] += 1

    # 2) nostro source vault funding (local ccy)
    src_vault = f"OMEGA777-NOSTRO-{bic}-{ccy}"
    if src_vault not in existing_vb:
        cur.execute("""
INSERT INTO fabric.vault_balances
(id, vault_id, currency, balance, pending_credits, pending_debits,
 last_updated, is_locked, lock_reason, version, available_balance, updated_at, as_of_utc)
VALUES (NEWID(),?,?,?,0,0,?,0,NULL,1,?,?,?)""",
            src_vault, ccy, FUND, now, FUND, now, now)
        stats["vaults"] += 1

    # 3) recipient for the Bryan treasury account at this bank
    rcp = f"KYC-{bic}-TREASURY"
    if rcp not in existing_rcp:
        cur.execute("""
INSERT INTO fabric.TreasuryRecipients
(RecipientId, RecipientCode, RecipientType, Name, ExternalReference, Provider,
 AccountIdentifier, Notes, KycStatus, Status, Metadata, CreatedAt, CreatedBy)
VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            f"{__import__('uuid').uuid4()}", rcp, "INSTITUTIONAL_BANK",
            f"Bryan Wayne Maiden / Kore Collective — {slug} sovereign treasury",
            f"UST-{bic}", "UNIVERSAL_SETTLEMENT", f"SOV-{bic}-M-TREASURY",
            f"USETTL sovereign treasury at {slug} (5B {ccy} hydration bank-side leg)",
            "verified", "active", json.dumps({"bic": bic, "bank": slug}),
            now, "bryan@korenet.cloud")
        stats["recipients"] += 1

    # 4) pending transfer → worker claims → dispatch → instruction → RTN
    tid = f"USETLE-{bic}-{ccy}-HYDRATE5B-FINALITY"
    if tid in existing_xfer:
        stats["skipped"].append(slug)
        continue
    existing_xfer.add(tid)
    cur.execute("""
INSERT INTO fabric.TreasuryTransfers
(TransferId, FromVaultId, ToRecipientCode, Amount, Currency, TransferType,
 Status, Provider, Method, DestinationDetails, Metadata, CreatedAt,
 InitiatedBy, AttemptCount, MovementStatus)
VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        tid, src_vault, rcp, AMT, ccy, "TREASURY_HYDRATION",
        "PENDING", "UNIVERSAL_SETTLEMENT", "USETLE",
        json.dumps({"bic": bic, "bank": slug}),
        json.dumps({"crossingLeg": "bank-side finality for settled 5B hydration crossing",
                    "profiles": "Bryan Wayne Maiden + Kore Collective",
                    "orchestratedAt": now.isoformat()}),
        now, "bryan@korenet.cloud", 0, "PENDING")
    stats["transfers"] += 1

conn.commit()
print(json.dumps(stats, indent=1))
