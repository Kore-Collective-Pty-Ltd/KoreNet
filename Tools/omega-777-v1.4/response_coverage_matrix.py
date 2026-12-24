"""Response coverage matrix generator — OMEGA-777-V1.4 (CS-05).

Emits response_coverage_matrix.csv mapping each contract surface to its
error/response classes and the test that proves it. The matrix is a coverage
declaration — rows marked TESTED are backed by pytest receipts; rows marked
POLICY are configuration behavior verified by direct invocation.
"""
import csv
import hashlib
import xml.etree.ElementTree as ET
import json
import os
import sys
from datetime import datetime, timezone

ROWS = [
    # surface, scenario, expected, status, proof
    ("GET /api/v1/payments/{uetr}", "non-UUID uetr", "400 invalid_uetr (problem+json)", "TESTED", "test_rejects_non_uuid"),
    ("GET /api/v1/payments/{uetr}", "non-v4 UUID", "400 invalid_uetr", "TESTED", "test_rejects_uuid_v1_shape"),
    ("GET /api/v1/payments/{uetr}", "no principal", "401 unauthenticated", "TESTED", "test_unauthenticated_no_principal"),
    ("GET /api/v1/payments/{uetr}", "missing payments:read:uetr scope", "403 forbidden", "TESTED", "test_forbidden_without_scope"),
    ("GET /api/v1/payments/{uetr}", "arbitrary service key", "401 unauthenticated", "TESTED", "test_arbitrary_service_key_is_rejected"),
    ("GET /api/v1/payments/{uetr}", "unknown uetr", "404 not_found", "TESTED", "test_not_found"),
    ("GET /api/v1/payments/{uetr}", "known uetr, matching tenant", "200 masked view", "TESTED", "test_masked_success"),
    ("GET /api/v1/payments/{uetr}", "unscoped record", "404 not_found", "TESTED", "test_unscoped_record_is_hidden_from_authenticated_tenant"),
    ("GET /api/v1/payments/{uetr}", "cross-tenant access", "404 not_found", "TESTED", "test_tenant_isolation_wrong_tenant"),
    ("GET /api/v1/payments/{uetr}", "missing signed tenant claim", "403 forbidden", "TESTED", "test_missing_signed_tenant_claim_is_forbidden"),
    ("GET /api/v1/payments/{uetr}", "duplicate uetr records", "409 ambiguous_match", "TESTED", "test_ambiguous_match"),
    ("GET /api/v1/payments/{uetr}", "over budget", "429 rate_limited", "TESTED", "test_rate_limited"),
    ("GET /api/v1/payments/{uetr}", "store failure", "503 upstream_unavailable", "TESTED", "test_store_unavailable"),
    ("POST /api/v1/settlements", "malformed uetr", "400 invalid_uetr", "TESTED", "test_initiate_rejects_malformed_uetr"),
    ("POST /api/v1/settlements", "valid UUIDv4 uetr", "201 created", "TESTED", "test_initiate_accepts_uuidv4_uetr"),
    ("POST /api/v1/settlements", "no uetr", "201 created", "TESTED", "test_initiate_allows_absent_uetr"),
    ("POST /api/v1/settlements/gated", "malformed uetr", "400 invalid_uetr", "TESTED", "test_gated_initiate_rejects_malformed_uetr"),
    ("bank-native acceptance", "SUBMITTED", "distinct state recorded DESK_ACCEPTED", "POLICY", "crossing_create acceptanceStates"),
    ("bank-native acceptance", "BANK_ACCEPTED", "requires authenticated bank acceptance evidence", "NOT_CHECKED", "MATCHED must not imply BANK_ACCEPTED"),
    ("bank-native acceptance", "SETTLED", "distinct state recorded DESK_ACCEPTED", "POLICY", "transitionCrossing SETTLED mapping"),
    ("bank-native acceptance", "BENEFICIARY_CREDITED", "requires bank-posted evidence", "NOT_CHECKED", "no bank-post receipts executed"),
    ("bank-native acceptance", "LEDGER_POSTED", "requires ledger receipt", "NOT_CHECKED", "autonomousPost output not verified"),
    ("bank-native acceptance", "RECONCILED", "requires reconciliation", "NOT_CHECKED", "no reconciliation run"),
    ("bank-native acceptance", "FINAL", "requires finality evidence", "NOT_CHECKED", "ledger.finality UNAVAILABLE"),
    ("bank-native acceptance", "AVAILABLE_CONFIRMED", "requires destination evidence", "NOT_CHECKED", "no spendability evidence"),
    ("pacs009-cover", "uncertified route", "REFUSED (fail-closed)", "HISTORICAL_OBSERVATION", "nodedesk.pacs009_cover_check abn-amro->barclays REFUSED 2026-12-24T00:17Z"),
    ("pacs009-cover", "capability read", "config present, 0 certified routes", "HISTORICAL_OBSERVATION", "nodedesk.pacs009_capability present=true"),
    ("pacs009-cover", "cover obligation", "exactly-once semantics declared", "POLICY", "pacs009-cover-capability.json + settlement-rail-policy.v1.json"),
    ("desk-acceptance registry", "read", "states enum + per-crossing sources", "HISTORICAL_OBSERVATION", "nodedesk.desk_acceptance_registry 2026-12-24T00:17Z"),
    ("sent-transfer register", "generate", "counts and hashes in register_manifest.json", "ARTIFACT_PRESENT", "register_manifest.json"),
]


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    generated = datetime.now(timezone.utc).isoformat()
    receipt = os.path.join(out, "security-review-tests.xml")
    passed = set()
    if os.path.isfile(receipt):
        passed = {t.get("name") for t in ET.parse(receipt).iter("testcase")
                  if not any(t.find(k) is not None for k in ("failure", "error", "skipped"))}
    rows = [(a, b, c, "NOT_CHECKED" if d == "TESTED" and e not in passed else d, e)
            for a, b, c, d, e in ROWS]
    p = os.path.join(out, "response_coverage_matrix.csv")
    with open(p, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["surface", "scenario", "expected", "status", "proof"])
        w.writerows(rows)
    meta = {"generatedAtUtc": generated, "rows": len(rows),
            "testReceipt": os.path.basename(receipt),
            "testReceiptSha256": hashlib.sha256(open(receipt, "rb").read()).hexdigest() if os.path.isfile(receipt) else None,
            "tested": sum(1 for r in rows if r[3] == "TESTED"),
            "verified": sum(1 for r in rows if r[3] == "VERIFIED"),
            "policy": sum(1 for r in rows if r[3] == "POLICY"),
            "not_checked": sum(1 for r in rows if r[3] == "NOT_CHECKED"),
            "pending": sum(1 for r in rows if r[3] == "PENDING")}
    json.dump(meta, open(os.path.join(out, "response_coverage_matrix.meta.json"), "w"), indent=2)
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
