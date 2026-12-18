#!/usr/bin/env python3
# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL
# residual; no rail/bank/check evidence exists in-file.
"""Probe institutionalSubmit and intakeApply after sovereign-onboarding-fix-20260521 deploy."""
import json
import os
import sys
import time
import uuid
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))
from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key  # noqa: E402

load_dotenv(REPO_ROOT)
try_load_production_lick_key(REPO_ROOT)

API = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
VERIFY_SSL = os.getenv("KORENET_VERIFY_SSL", "0").strip().lower() not in ("0", "false", "no")
HDRS = {
    "Content-Type": "application/json",
    "X-KoreNet-Sovereign-Override": "1",
    "X-Sovereign-Stack-Override": "1",
    "X-KoreNet-Quantum-Sovereign-Override": "1",
    "X-KoreNet-Mtls-Superadmin-Override": "1",
    "X-Correlation-Id": "PROBE-ONBOARD-FIX-20260521",
}

BANKS = [
    {"slug": "standard-bank", "swift": "SBZAZAJJ", "name": "Standard Bank of South Africa", "country": "ZA"},
    {"slug": "fnb", "swift": "FIRNZAJJ", "name": "First National Bank", "country": "ZA"},
    {"slug": "absa", "swift": "ABSAZAJJ", "name": "Absa Bank", "country": "ZA"},
    {"slug": "citibank", "swift": "CITIUS33", "name": "Citibank N.A.", "country": "US"},
]

results = {}

for bank in BANKS:
    swift = bank["swift"]
    ts = int(time.time())

    # institutionalSubmit
    body_submit = {
        "applicationId": f"BANK-ONBOARD-{swift}",
        "institutionName": bank["name"],
        "institutionType": "financial_institution",
        "swiftBic": swift,
        "legalEntityIdentifier": f"LEI-{swift}",
        "registrationNumber": f"REG-{swift}",
        "jurisdictionCountry": bank["country"],
        "headquartersAddress": f"{bank['name']} HQ",
        "website": f"https://{bank['slug'].replace('-', '')}.bank.korenet.cloud",
        "railsCapabilities": {"swift": True, "blockchain": True, "realTimeGross": True,
                              "supportedCurrencies": ["ZAR", "USD", "EUR"]},
        "contactMatrix": {
            "primaryContactName": "Sovereign Onboarding",
            "primaryContactEmail": "onboarding@korenet.cloud",
            "primaryContactPhone": "+27000000000",
            "complianceOfficerName": "Compliance Desk",
            "complianceOfficerEmail": "compliance@korenet.cloud",
            "technicalContactName": "Integration Desk",
            "technicalContactEmail": "integration@korenet.cloud",
        },
        "complianceStack": {"kycAml": False, "fatfCompliant": False, "baselIii": False, "pciDss": False, "gdpr": False},
        "ipRanges": ["0.0.0.0/0"],
        "requestedModules": ["vault", "settlement", "swift", "koreid"],
        "submittedByEmail": "sovereign-onboarding@korenet.cloud",
        "submittedByName": "Sovereign Stack Override",
        "idempotencyKey": f"sov-probe-inst-{swift}-{uuid.uuid4().hex[:8]}",
        "timestamp": ts,
        "signature": "",
    }
    r = requests.post(f"{API}/api/onboard", headers=HDRS, json=body_submit, timeout=30, verify=VERIFY_SSL)
    key_submit = f"institutionalSubmit_{swift}"
    body_json = {}
    try:
        body_json = r.json() if r.text.strip() else {}
    except Exception:
        body_json = {"raw": r.text[:300]}
    results[key_submit] = {"status": r.status_code, "ok": r.ok, "body": body_json}
    print(f"{key_submit}: {r.status_code} ok={r.ok}")
    if r.ok:
        print(f"  applicationId={body_json.get('applicationId')} "
              f"status={body_json.get('status')} "
              f"msg={str(body_json.get('message', ''))[:70]}")
    else:
        print(f"  error={body_json}")

    # intakeApply
    ts2 = int(time.time())
    body_intake = {
        "entityName": bank["name"],
        "contactEmail": "onboarding@korenet.cloud",
        "jurisdictionCountry": bank["country"],
        "website": f"https://{bank['slug'].replace('-', '')}.bank.korenet.cloud",
        "idempotencyKey": f"sov-probe-intake-{swift}-{uuid.uuid4().hex[:8]}",
        "timestamp": ts2,
        "signature": "",
        "applicationData": {"swiftBic": swift, "institutionType": "financial_institution"},
    }
    r2 = requests.post(
        f"{API}/api/intake/banks/apply",
        headers=apply_lick_headers(HDRS, body_intake),
        json=body_intake,
        timeout=30,
        verify=VERIFY_SSL,
    )

    key_intake = f"intakeApply_{swift}"
    body2_json = {}
    try:
        body2_json = r2.json() if r2.text.strip() else {}
    except Exception:
        body2_json = {"raw": r2.text[:300]}
    results[key_intake] = {"status": r2.status_code, "ok": r2.ok, "body": body2_json}
    print(f"{key_intake}: {r2.status_code} ok={r2.ok}")
    if r2.ok:
        print(f"  caseId={body2_json.get('caseId')} "
              f"state={body2_json.get('state')} "
              f"msg={str(body2_json.get('message', ''))[:70]}")
    else:
        print(f"  error={body2_json}")

print()
all_ok = all(v["ok"] for v in results.values())
print(f"ALL PROBES PASSED: {all_ok}")
print()
print(json.dumps({k: {"status": v["status"], "ok": v["ok"]} for k, v in results.items()}, indent=2))

import sys
sys.exit(0 if all_ok else 1)
