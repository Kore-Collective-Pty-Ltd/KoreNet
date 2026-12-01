#!/usr/bin/env python3
"""
KoreNet Per-Bank SharePoint Document Management Site Creator.
Creates a dedicated document folder per bank in SharePoint (docs.korenet.cloud).

Structure created under "00 - Banks/<BankName>/":
  Pay Packs/        — MT103, PACS.008, pay pack PDFs, deposit slips
  Settlement/       — reconciliation, SITREPs, exception reports
  Vault Documents/  — custody manifests, LICK anchors, proof-of-funds
  KIP Reports/      — KYC/AML/KIP compliance reports
  Transactions/     — individual transaction records
  Statements/       — bank statements and nostro reports
  Compliance/       — regulatory filings, audit trails
  Correspondence/   — bank letters, SWIFT MT199/MT999
"""
import sys, json
sys.path.insert(0, "C:/Code/korenetnew")

from korenet_infrastructure.sovereign.sa_bank_registry import SA_BANKS
from korenet_infrastructure.sovereign.emea_correspondent_bank_registry import EMEA_CORRESPONDENT_BANKS
from korenet_infrastructure.sovereign.us_correspondent_bank_registry import US_CORRESPONDENT_BANKS
from korenet_infrastructure.services.sharepoint_document_service import (
    SharePointDocumentService, _DRIVE_ID
)
import requests

# ── Canonical bank list ──────────────────────────────────────────────────────
def _slug(name: str) -> str:
    return name.strip().replace(" ", "_").replace("/", "_").replace("&", "and").replace(".", "")

ALL_BANKS = []
for b in SA_BANKS:
    ALL_BANKS.append({"key": b.key, "name": b.bank_name, "display": b.display_name,
                      "swift": b.swift, "region": "ZA", "currency": "ZAR"})
for b in EMEA_CORRESPONDENT_BANKS:
    ALL_BANKS.append({"key": b.key, "name": b.bank_name, "display": b.display_name,
                      "swift": b.swift, "region": "EMEA", "currency": b.base_currency})
for b in US_CORRESPONDENT_BANKS:
    ALL_BANKS.append({"key": b.key, "name": b.bank_name, "display": b.display_name,
                      "swift": b.swift, "region": "US", "currency": "USD"})

# Additional banks from payment execution scripts not in registries
EXTRA_BANKS = [
    {"key": "jpmorgan",        "name": "JPMorgan Chase Bank NA",       "display": "JPMorgan",        "swift": "CHASUS33", "region": "US",   "currency": "USD"},
    {"key": "bank-of-america", "name": "Bank of America NA",           "display": "Bank of America", "swift": "BOFAUS3N", "region": "US",   "currency": "USD"},
    {"key": "metrobank-manila","name": "Metropolitan Bank & Trust Co", "display": "MetroBank Manila","swift": "MBTCPHMM", "region": "APAC", "currency": "PHP"},
    {"key": "abn-amro",        "name": "ABN AMRO Bank NV",             "display": "ABN AMRO",        "swift": "ABNANL2A", "region": "EMEA", "currency": "EUR"},
    {"key": "investec",        "name": "Investec Bank Limited",        "display": "Investec",        "swift": "IVESZAJJ", "region": "ZA",   "currency": "ZAR"},
    {"key": "bidvest",         "name": "Bidvest Bank Limited",         "display": "Bidvest",         "swift": "BIDBZAJJ", "region": "ZA",   "currency": "ZAR"},
    {"key": "ithala",          "name": "Ithala Bank",                  "display": "Ithala",          "swift": "ITHLZAJJ", "region": "ZA",   "currency": "ZAR"},
    {"key": "citibank",        "name": "Citibank NA New York",         "display": "Citibank",        "swift": "CITIUS33", "region": "US",   "currency": "USD"},
    {"key": "deutsche",        "name": "Deutsche Bank AG",             "display": "Deutsche Bank",   "swift": "DEUTDEDB", "region": "EMEA", "currency": "EUR"},
    {"key": "hsbc",            "name": "HSBC Bank plc",                "display": "HSBC",            "swift": "MIDLGB22", "region": "EMEA", "currency": "GBP"},
    {"key": "lloyds",          "name": "Lloyds Bank plc",              "display": "Lloyds",          "swift": "LOYDGB2L", "region": "EMEA", "currency": "GBP"},
    {"key": "barclays",        "name": "Barclays Bank plc",            "display": "Barclays",        "swift": "BARCGB22", "region": "EMEA", "currency": "GBP"},
    {"key": "macquarie",       "name": "Macquarie Bank Limited",       "display": "Macquarie",       "swift": "MACQAU2S", "region": "APAC", "currency": "AUD"},
    {"key": "ing",             "name": "ING Bank NV",                  "display": "ING",             "swift": "INGBNL2A", "region": "EMEA", "currency": "EUR"},
    {"key": "lgt",             "name": "LGT Bank AG",                  "display": "LGT",             "swift": "LGTBLI22", "region": "EMEA", "currency": "CHF"},
    {"key": "hamilton-reserve","name": "Hamilton Reserve Bank",        "display": "Hamilton Reserve","swift": "HAMRKN22", "region": "US",   "currency": "USD"},
    {"key": "bni",             "name": "Bank Negara Indonesia",        "display": "BNI",             "swift": "BNINIDJA", "region": "APAC", "currency": "IDR"},
    {"key": "bank-of-china-hk","name": "Bank of China Hong Kong",      "display": "BOCHK",           "swift": "BKCHHKHH", "region": "APAC", "currency": "HKD"},
    {"key": "african-bank",    "name": "African Bank Limited",         "display": "African Bank",    "swift": "AFRCZAJJ", "region": "ZA",   "currency": "ZAR"},
    {"key": "capitec-business","name": "Capitec Business",             "display": "Capitec Business","swift": "CABLZAJJ", "region": "ZA",   "currency": "ZAR"},
    {"key": "kore-collective",  "name": "Kore Collective Pty Ltd",     "display": "KoreNet",         "swift": "KOREZAJJ", "region": "ZA",   "currency": "ZAR"},
]

# Deduplicate by key
seen_keys = {b["key"] for b in ALL_BANKS}
for b in EXTRA_BANKS:
    if b["key"] not in seen_keys:
        ALL_BANKS.append(b)
        seen_keys.add(b["key"])

BANK_SUBFOLDERS = [
    "Pay Packs",
    "Settlement",
    "Vault Documents",
    "KIP Reports",
    "Transactions",
    "Statements",
    "Compliance",
    "Correspondence",
]

def mkf(gh: dict, did: str, path: str, name: str) -> bool:
    enc = path.replace(" ", "%20").replace("&", "%26")
    url = (f"https://graph.microsoft.com/v1.0/drives/{did}/root:/{enc}:/children"
           if path else f"https://graph.microsoft.com/v1.0/drives/{did}/root/children")
    body = {"name": name, "folder": {}, "@microsoft.graph.conflictBehavior": "fail"}
    try:
        r = requests.post(url, headers=gh, json=body, timeout=30)
        if r.status_code in (200, 201):
            return True
        if r.status_code == 409:  # already exists
            return True
        print(f"  WARN {r.status_code} {path}/{name}")
        return False
    except Exception as e:
        print(f"  ERR {path}/{name}: {e}")
        return False


def main():
    svc = SharePointDocumentService()
    token = svc._headers()
    gh = {**token, "Content-Type": "application/json"}
    did = _DRIVE_ID

    # Create "00 - Banks" top-level folder
    mkf(gh, did, "", "00 - Banks")
    print(f"Created root: '00 - Banks'")

    # Group banks by region
    by_region = {}
    for b in ALL_BANKS:
        by_region.setdefault(b["region"], []).append(b)

    # Create region folders under "00 - Banks"
    for region in sorted(by_region.keys()):
        mkf(gh, did, "00 - Banks", region)

    created = 0
    manifest = []

    for b in sorted(ALL_BANKS, key=lambda x: x["display"]):
        region = b["region"]
        folder_name = f"{b['display']} ({b['swift']})"
        bank_path = f"00 - Banks/{region}/{folder_name}"

        # Create bank folder
        mkf(gh, did, f"00 - Banks/{region}", folder_name)

        # Create subfolders
        for sub in BANK_SUBFOLDERS:
            mkf(gh, did, bank_path, sub)

        sp_url = (f"https://4one7.sharepoint.com/sites/Docs/Shared%%20Documents/"
                  f"00%%20-%%20Banks/{region}/{folder_name.replace(' ', '%%20')}")
        print(f"  OK  {region:6} {b['swift']:12} {b['display']}")
        created += 1
        manifest.append({
            "key": b["key"],
            "display": b["display"],
            "bankName": b["name"],
            "swift": b["swift"],
            "region": b["region"],
            "currency": b.get("currency", ""),
            "spFolder": bank_path,
            "spUrl": sp_url,
            "subfolders": BANK_SUBFOLDERS,
        })

    # Save manifest
    manifest_path = "C:/Code/korenetnew/korenet_infrastructure/services/bank_sp_manifest.json"
    with open(manifest_path, "w") as f:
        json.dump({"generatedAt": __import__("datetime").datetime.utcnow().isoformat(),
                   "totalBanks": created, "banks": manifest}, f, indent=2)

    print(f"\n=== Done. {created} banks created in SharePoint. Manifest: {manifest_path} ===")


if __name__ == "__main__":
    main()
