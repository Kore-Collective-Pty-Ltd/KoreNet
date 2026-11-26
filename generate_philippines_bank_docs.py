#!/usr/bin/env python3
"""
Onboard all Philippine banks — bank-facing edge doc packs + edge-node topology.

Per bank:
  - Infrastructure/edge-nodes/configs/philippines_<slug>.yaml (same schema as
    the uganda_* edge-node configs: compliance, relay, sovereignty, routing,
    sovereignOverride, topology)
  - Enablement letter (bank-side onboarding request)
  - Account confirmation + statement per account
  - Vault confirmation + summary per vault (PHP + USD corridor vaults)

Topology carried into every pack: edge node id, Azure region southeastasia,
hub vault CITIUS33_USD_CORRIDOR (hub CITIUS33), corridor vaults per currency,
rails PhilPaSS/PESONet/InstaPay/SWIFT, central hub BSP (PHCBPHMM).
"""

import json
import os
import zipfile
from decimal import Decimal

import bank_edge_docs as bed

REPO = os.path.dirname(os.path.abspath(__file__))
EDGE_DIR = os.path.join(
    REPO, ".wt-unified-build", "Infrastructure", "edge-nodes", "configs"
)

# (slug, bank_code, bank_name, swift, treasury_accts)
# Corridor refs from config/vaults/*-multi-currency-corridors.yaml where present.
PH_BANKS = [
    ("bangko-sentral", "BSP", "Bangko Sentral ng Pilipinas", "PHCBPHMM",
     "BSP Sovereign Settlement Hub"),
    ("bdo", "BDO", "BDO Unibank, Inc.", "BNORPHMM",
     "Sovereign Treasury Account"),
    ("bpi", "BPI", "Bank of the Philippine Islands", "BPIIPHMM",
     "Sovereign Treasury Account"),
    ("landbank", "LANDBANK", "Land Bank of the Philippines", "TLBPPHMM",
     "Sovereign Treasury Account"),
    ("unionbank", "UNIONBANK", "UnionBank of the Philippines", "UBPHPHMM",
     "Sovereign Treasury Account"),
    ("security-bank", "SECURITY_BANK", "Security Bank Corporation", "SETCPHMM",
     "Sovereign Treasury Account"),
    ("rcbc", "RCBC", "Rizal Commercial Banking Corporation", "RCBCPHMM",
     "Sovereign Treasury Account"),
    ("pnb", "PNB", "Philippine National Bank", "PNBMPHMM",
     "Sovereign Treasury Account"),
    ("chinabank", "CHINABANK", "China Banking Corporation", "CHBKPHMM",
     "Sovereign Treasury Account"),
    ("eastwest", "EASTWEST", "East West Banking Corporation", "EWBCPHMM",
     "Sovereign Treasury Account"),
    ("dbp", "DBP", "Development Bank of the Philippines", "DBPHPHMM",
     "Sovereign Treasury Account"),
]


def edge_yaml(slug, code, name, bic):
    return f"""# {name} Philippines Edge Node Configuration
bank:
  code: {code}_PH
  name: {name}
  swiftBic: {bic}
  bspLicense: BSP-LIC-{code}_PH
  tier: standard
replicaCount: 2
edgeNode:
  id: edge-{slug}-southeastasia
  azureRegion: southeastasia
  centralCluster:
    endpoint: https://api.korenet.cloud
    grpcEndpoint: grpc.korenet.cloud:443
    tunnelType: wireguard
    heartbeatIntervalSeconds: 30
  compliance:
    bspEnabled: true
    amlCouncilEnabled: true
    dataResidency: PH
    auditRetentionDays: 1825
    realTimeReporting: true
    reportingEndpoint: https://reporting.bsp.gov.ph/api/v2
  transactionRelay:
    maxTpsPerBank: 10000
    batchSize: 100
    retryAttempts: 3
    timeoutMs: 5000
    iso20022Enabled: true
    swiftEnabled: true
  dataSovereignty:
    encryptionAtRest: true
    encryptionInTransit: true
    keyRotationHours: 24
    dataClassification: confidential
    crossBorderBlocked: true
  routing:
    enforceJurisdictionRouting: true
    allowTransitNodes: true
    maxIntermediaryHops: 3
    defaultSettlementCurrency: PHP
    rails:
    - PHILPASS
    - PESONET
    - INSTAPAY
    - SWIFT
    - PCHC
    primaryRtgs: PHILPASS
    centralHub: PHCBPHMM
  sovereignOverride:
    armedEnvKey: KORENET_PH_SOVEREIGN_OVERRIDE
    authorityChain:
    - KORENET_SOVEREIGN
    - MTLS_SUPERADMIN
    - UNIVERSAL_QUANTUM
    adminApprovalBypass: true
topology:
  hubVaultId: CITIUS33_USD_CORRIDOR
  hubBic: CITIUS33
  corridorVaults:
    PHP: {bic}_PHP_CORRIDOR
    USD: {bic}_USD_CORRIDOR
  peerEdgeId: edge-{slug}-southeastasia
"""


def build_pack(code, name, bic, acct_type, slug):
    bank = {
        "bank_name": name,
        "bank_legal_name": name,
        "registration": "BSP-Licensed",
        "swift_code": bic,
        "branch_code": "N/A",
        "branch_name": f"{name} Head Office",
        "branch_address": "Makati City, Metro Manila, Philippines",
        "fsp_number": "N/A",
        "regulatory_body": "Bangko Sentral ng Pilipinas (BSP)",
        "phone": "N/A",
        "bank_code": code,
        "country": "PH",
    }
    accounts = []
    for ccy, rtgs in (("PHP", "PHILPASS"), ("USD", "SWIFT")):
        accounts.append(bed._norm_account({
            "account_id": f"SOV-{bic}-{ccy}-TREASURY",
            "account_number": f"SOV-{bic}-{ccy}-TREASURY",
            "account_holder": f"Kore Collective Pty Ltd - {ccy} {acct_type}",
            "account_type": f"{acct_type} ({ccy})",
            "category": "TREASURY",
            "currency": ccy,
            "balance": "0.00",
            "credit_line": "0.00",
            "credit_line_type": f"{rtgs} Settlement Facility",
            "liquidity_pool": f"POOL-{bic}-{ccy}",
            "liquidity_pool_capacity": "0.00",
            "vault_id": f"{bic}_{ccy}_CORRIDOR",
            "status": "ACTIVE",
            "apo_state": "NOT_EVIDENCED",
        }))
    accounts.append(bed._norm_account({
        "account_id": f"SOV-{bic}-PHP-SETTLEMENT",
        "account_number": f"SOV-{bic}-PHP-SETTLEMENT",
        "account_holder": "KoreNet Philippines Settlement Operations",
        "account_type": "Settlement Account (PHP)",
        "category": "OPERATIONAL",
        "currency": "PHP",
        "vault_id": f"{bic}_PHP_CORRIDOR",
        "liquidity_pool": f"POOL-{bic}-PHP",
        "status": "ACTIVE",
    }))
    vaults = [
        {
            "vault_id": f"{bic}_PHP_CORRIDOR",
            "vault_name": f"{name} PHP Corridor Vault",
            "vault_type": "Corridor Settlement",
            "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
            "bond_type": "Notarised Sovereign",
            "insurance_type": "Sovereign Surety",
            "currency": "PHP",
            "total_value": "0.00",
            "status": "ACTIVE",
            "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
            "multi_sig_threshold": 2,
            "linked_accounts": [
                f"SOV-{bic}-PHP-TREASURY", f"SOV-{bic}-PHP-SETTLEMENT"
            ],
        },
        {
            "vault_id": f"{bic}_USD_CORRIDOR",
            "vault_name": f"{name} USD Corridor Vault (hub CITIUS33)",
            "vault_type": "Corridor Settlement",
            "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
            "bond_type": "Notarised Sovereign",
            "insurance_type": "Sovereign Surety",
            "currency": "USD",
            "total_value": "0.00",
            "status": "ACTIVE",
            "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
            "multi_sig_threshold": 2,
            "linked_accounts": [f"SOV-{bic}-USD-TREASURY"],
        },
    ]
    return {"bank": bank, "accounts": accounts, "vaults": vaults}


def main():
    root = os.path.join(REPO, f"bank_edge_docs_{bed.TIMESTAMP_STR}", "PH")
    os.makedirs(root, exist_ok=True)
    manifest = {"country": "PH", "topology_hub": "CITIUS33_USD_CORRIDOR",
                "central_hub_bic": "PHCBPHMM", "banks": {}}
    files = []

    # Metrobank uses its existing rich module (PHP 50B + USD 5B + escrow)
    metro = bed.load_py_module(
        os.path.join(REPO, "_bank_accounts_metrobank_manila.py"),
        "metrobank_manila", "PH")
    packs = [(("metrobank",), metro)]

    for slug, code, name, bic, acct_type in PH_BANKS:
        packs.append((slug, build_pack(code, name, bic, acct_type, slug)))

    for slug, pack in packs:
        bank = pack["bank"]
        slug = slug[0] if isinstance(slug, tuple) else slug
        code = bank["bank_code"]

        # Edge-node topology config (skip if it exists already)
        cfg_path = os.path.join(EDGE_DIR, f"philippines_{slug.replace('-', '_')}.yaml")
        if not os.path.exists(cfg_path):
            with open(cfg_path, "w") as f:
                f.write(edge_yaml(slug, code, bank["bank_name"],
                                  bank["swift_code"]))

        bdir = os.path.join(root, code)
        sub = {s: os.path.join(bdir, s)
               for s in ("letters", "confirmations", "statements", "vaults")}
        for d in sub.values():
            os.makedirs(d, exist_ok=True)

        print(f"[PH] {bank['bank_name']} ({bank['swift_code']}) "
              f"- {len(pack['accounts'])} accounts, {len(pack['vaults'])} vaults")

        files.append(bed.gen_enablement_letter(bank, sub["letters"], "PH"))
        for a in pack["accounts"]:
            files.append(bed.gen_account_confirmation(bank, a, sub["confirmations"]))
            files.append(bed.gen_statement(bank, a, sub["statements"]))
        for v in pack["vaults"]:
            files.append(bed.gen_vault_confirmation(bank, v, pack["accounts"], sub["vaults"]))
            files.append(bed.gen_vault_summary(bank, v, pack["accounts"], sub["vaults"]))
        manifest["banks"][code] = {
            "bank_name": bank["bank_name"], "swift_code": bank["swift_code"],
            "accounts": len(pack["accounts"]), "vaults": len(pack["vaults"]),
            "edge_config": os.path.basename(cfg_path),
        }

    zip_path = os.path.join(root, f"PH_Bank_Edge_Docs_{bed.TIMESTAMP_STR}.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for fp in files:
            zf.write(fp, os.path.relpath(fp, root))
    manifest["zip"] = os.path.basename(zip_path)
    manifest["total_documents"] = len(files)
    with open(os.path.join(root, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"\nPH: {len(files)} documents, {len(manifest['banks'])} banks -> {root}")
    print(f"Edge configs: {EDGE_DIR}/philippines_*.yaml")


if __name__ == "__main__":
    main()
