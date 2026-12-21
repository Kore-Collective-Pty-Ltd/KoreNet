"""
_build_full_registry.py
Merges registries/isin_registry.json (source of truth, 308 instruments)
with the current pod registry (53 instruments, has pack data).
Outputs _full_ncd_registry.json ready to upload to the pod.
"""
import json
import uuid
import time
from datetime import datetime, timezone

# ---------- Load sources ----------
with open("registries/isin_registry.json", encoding="utf-8") as f:
    isin_data = json.load(f)

with open("_pod_registry_current.json", encoding="utf-16") as f:
    pod_registry = json.load(f)

isin_instruments = list(isin_data["isins"].values())
print(f"isin_registry.json: {len(isin_instruments)} instruments")
print(f"pod registry: {len(pod_registry)} instruments")

# ---------- Build lookup of existing pod entries ----------
pod_by_isin = {i["isin"]: i for i in pod_registry if i.get("isin")}
pod_by_ncd_id = {i["ncd_id"]: i for i in pod_registry if i.get("ncd_id")}

# ---------- Helper mappings ----------
TYPE_LABEL = {
    "NCD": "Negotiable Certificate of Deposit",
    "VAULT": "Sovereign Vault Certificate",
    "TREASURY_BILL": "Treasury Bill",
    "SOVEREIGN_SURETY_BOND": "Sovereign Surety Bond",
    "SOVEREIGN_SURETY": "Sovereign Surety Bond",
    "BOND": "Bond",
    "PROMISSORY_BOND": "Promissory Bond",
    "SURETY_BOND": "Surety Bond",
}

TYPE_DOCS = {
    "NCD": [
        "NCD Long Form Certificate",
        "Ownership Certificate",
        "PACS008.009 Customer Copy",
        "MT103 Customer Copy",
        "Balance Sheet & Fund Location Guide",
        "Black Screen Transfer Visualization",
        "ISIN & CUSIP Registration Certificate",
        "Clearstream Registration Certificate",
        "Euroclear Registration Certificate",
    ],
    "VAULT": [
        "Vault Certificate",
        "Ownership Certificate",
        "ISIN Registration Certificate",
        "Clearstream Registration Certificate",
    ],
    "TREASURY_BILL": [
        "Treasury Bill Certificate",
        "Ownership Certificate",
        "ISIN Registration Certificate",
    ],
    "SOVEREIGN_SURETY_BOND": [
        "Sovereign Surety Bond Certificate",
        "Ownership Certificate",
        "ISIN Registration Certificate",
    ],
    "BOND": [
        "Bond Certificate",
        "Ownership Certificate",
        "ISIN Registration Certificate",
    ],
    "PROMISSORY_BOND": [
        "Promissory Bond Certificate",
        "Ownership Certificate",
        "ISIN Registration Certificate",
    ],
    "SURETY_BOND": [
        "Surety Bond Certificate",
        "Ownership Certificate",
        "ISIN Registration Certificate",
    ],
}

STATUS_MAP = {
    "REGISTERED": "ACTIVE_ESCROW",
    "ACTIVE": "ACTIVE_ESCROW",
    "PENDING": "PENDING",
    "CANCELLED": "CANCELLED",
    "MATURED": "MATURED",
}

NOW_TS = time.time()


def strip_date(dt_str):
    """Extract YYYY-MM-DD from ISO datetime or return as-is."""
    if not dt_str:
        return ""
    return dt_str[:10]


def normalize_type(t):
    """Keep existing pod type names for backward compat."""
    # SOVEREIGN_SURETY_BOND → SOVEREIGN_SURETY (pod convention)
    if t == "SOVEREIGN_SURETY_BOND":
        return "SOVEREIGN_SURETY"
    return t


def make_ncd_id(src):
    """Generate a synthetic ncd_id if not present."""
    isin = src.get("isin", "")
    issuer = src.get("issuer", "UNK")[:4].upper().replace(" ", "")
    date_str = strip_date(src.get("issue_date", "")).replace("-", "")
    uid = uuid.uuid4().hex[:8].upper()
    return f"{issuer}-INST-{date_str}-{uid}" if date_str else f"{issuer}-INST-{uid}"


def make_escrow_id(src, ncd_id):
    code = src.get("validation", {}).get("country_code", "KN")
    issuer = src.get("issuer", "UNK")[:4].upper().replace(" ", "")
    date_str = strip_date(src.get("issue_date", "")).replace("-", "")
    uid = uuid.uuid4().hex[:8]
    return f"KESF-{issuer}-{date_str}-{uid}" if date_str else f"KESF-{issuer}-{uid}"


def make_entry(src):
    """Map an isin_registry entry to pod registry format."""
    isin = src.get("isin", "")
    ncd_id = src.get("ncd_id") or make_ncd_id(src)
    raw_type = src.get("instrument_type", "NCD")
    norm_type = normalize_type(raw_type)
    add = src.get("additional_data") or {}
    search = src.get("searchable_identifiers") or {}
    validation = src.get("validation") or {}

    # Check if we have an existing pod entry for this instrument
    existing = pod_by_isin.get(isin) or pod_by_ncd_id.get(ncd_id)

    if existing:
        # Preserve pack + identity fields, update from isin_registry where richer
        entry = dict(existing)
        # Ensure instrument_type stays consistent
        entry["instrument_type"] = norm_type
        entry["instrument_type_label"] = TYPE_LABEL.get(norm_type, norm_type)
        return entry

    # --- New entry ---
    coupon = add.get("interest_rate", "")
    coupon_str = str(coupon) if coupon != "" else ""
    period = add.get("term_years", "")
    try:
        period_int = int(period) if period else 0
    except (ValueError, TypeError):
        period_int = 0

    entry = {
        "ncd_id": ncd_id,
        "isin": isin,
        "instrument_type": norm_type,
        "instrument_type_label": TYPE_LABEL.get(norm_type, norm_type),
        "bank_name": src.get("issuer", ""),
        "bank_jurisdiction": validation.get("country_code", ""),
        "currency": src.get("currency", "USD"),
        "amount": str(src.get("principal", 0)),
        "coupon_rate": coupon_str,
        "period_years": period_int,
        "issue_date": strip_date(src.get("issue_date", "")),
        "maturity_date": strip_date(src.get("maturity_date", "")),
        "cusip": search.get("cusip", ""),
        "cins": "",
        "legacy_isin": "",
        "delivery_method": "SWIFT",
        "beneficiary_name": src.get("holder", ""),
        "callable": True,
        "puttable": True,
        "globally_searchable": True,
        "include_bloomberg": True,
        "include_clearstream": True,
        "include_euroclear": True,
        "include_binance": False,
        "register_okx": False,
        "tokenise_beneficiary": False,
        "binance_account_id": "",
        "binance_email": "",
        "okx_account_id": "",
        "smart_contract_status": STATUS_MAP.get(src.get("status", ""), "ACTIVE_ESCROW"),
        "escrow_id": make_escrow_id(src, ncd_id),
        "instrument_kore_id": f"KORE-INST-{uuid.uuid4().hex[:8].upper()}",
        "uetr": str(uuid.uuid4()),
        "verification_url": f"https://ncd.korenet.cloud/registry/{ncd_id}",
        "zip_filename": "",  # No pack file yet
        "pack_created_at": NOW_TS,
        "documents": TYPE_DOCS.get(norm_type, TYPE_DOCS["NCD"]),
    }
    return entry


# ---------- Build merged registry ----------
merged = []
seen_isins = set()
seen_ncd_ids = set()

# First pass: all isin_registry instruments (source of truth)
for src in isin_instruments:
    entry = make_entry(src)
    isin = entry.get("isin", "")
    ncd_id = entry.get("ncd_id", "")
    if isin in seen_isins or ncd_id in seen_ncd_ids:
        continue
    seen_isins.add(isin)
    seen_ncd_ids.add(ncd_id)
    merged.append(entry)

# Second pass: add any pod entries NOT in isin_registry (defensive, shouldn't happen)
for pod_entry in pod_registry:
    isin = pod_entry.get("isin", "")
    ncd_id = pod_entry.get("ncd_id", "")
    if isin not in seen_isins and ncd_id not in seen_ncd_ids:
        merged.append(pod_entry)
        seen_isins.add(isin)
        seen_ncd_ids.add(ncd_id)
        print(f"  [POD-ONLY] {ncd_id} ({isin}) — kept from pod, not in isin_registry")

print(f"\nMerged registry: {len(merged)} instruments")

from collections import Counter
types = Counter(e["instrument_type"] for e in merged)
for t, c in sorted(types.items(), key=lambda x: -x[1]):
    print(f"  {t}: {c}")

# ---------- Write output ----------
with open("_full_ncd_registry.json", "w", encoding="utf-8") as f:
    json.dump(merged, f, indent=2, ensure_ascii=False)

print(f"\nWritten to _full_ncd_registry.json ({len(json.dumps(merged))} bytes)")
