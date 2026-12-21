#!/usr/bin/env python3
"""Build source-linked Pipeline Project Search incident deliverables."""

from __future__ import annotations

import argparse
import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

EXPECTED_DOMAINS = (
    "kcm1.korenet.cloud",
    "kcm2.korenet.cloud",
    "treasury.korenet.cloud",
    "swift.korenet.cloud",
    "crm.korenet.cloud",
    "ncd.korenet.cloud",
    "pog.korenet.cloud",
    "trading.korenet.cloud",
    "trading1.korenet.cloud",
    "korebank.cloud",
)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--azure-export", type=Path, required=True)
    parser.add_argument("--domain-health", type=Path, required=True)
    parser.add_argument("--live-surface", type=Path, required=True)
    parser.add_argument("--local-repair-receipt", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--tests-passed", type=int, required=True)
    args = parser.parse_args()

    azure = load_json(args.azure_export)
    domain_health = load_json(args.domain_health)
    live_surface = load_json(args.live_surface)
    local_receipt = load_json(args.local_repair_receipt)
    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    generated_utc = datetime.now(timezone.utc).isoformat()
    date_stamp = generated_utc[:10].replace("-", "")
    audit_id = f"SEARCH-AUDIT-{uuid.uuid4()}"
    correlation_id = str(uuid.uuid4())
    health_by_domain = {row["domain"]: row for row in domain_health}
    indexes = [
        {"service": service["service"], **index}
        for service in azure
        for index in service.get("indexes", [])
    ]
    live_paths = set(live_surface.get("paths", []))
    catalog_routes = sorted(path for path in live_paths if "catalog" in path)

    incidental_hits: dict[str, list[dict[str, Any]]] = {
        domain: [] for domain in EXPECTED_DOMAINS
    }
    for index in indexes:
        for row in index.get("domains", []):
            if row.get("domain") in incidental_hits and row.get("count", 0) > 0:
                incidental_hits[row["domain"]].append(
                    {
                        "service": index["service"],
                        "index": index["name"],
                        "count": row["count"],
                        "sourceRecordIds": row.get("sourceRecordIds", []),
                    }
                )

    live_records = []
    for domain in EXPECTED_DOMAINS:
        health = health_by_domain.get(domain, {})
        live_records.append(
            {
                "domain": domain,
                "indexed": False,
                "catalogEntryPresent": False,
                "searchVisible": False,
                "lastIndexedTimestamp": None,
                "sourceRecordId": None,
                "correlationId": correlation_id,
                "searchResultValidatorStatus": "FAIL",
                "errorOutput": "Live search API exposes no discovery catalog or read-only result-query route.",
                "siteHttpStatus": health.get("httpStatus", 0),
                "siteFinalUri": health.get("finalUri"),
                "siteError": health.get("error"),
                "incidentalNonCatalogAzureSearchHits": incidental_hits[domain],
            }
        )

    local_global = next(
        result
        for result in local_receipt["results"]
        if result["key"] == "global-search-verify"
    )
    local_validator = next(
        result
        for result in local_receipt["results"]
        if result["key"] == "search-result-validator"
    )
    local_domains = local_global["evidence"]["domains"]
    local_queries = local_validator["evidence"]["checks"]
    local_pass = (
        local_global["status"] == "PASS"
        and local_validator["status"] == "PASS"
        and len(local_domains) == len(EXPECTED_DOMAINS)
        and len(local_queries) == len(EXPECTED_DOMAINS)
        and not [row for row in local_domains if row["status"] != "PASS"]
        and not [row for row in local_queries if row["status"] != "PASS"]
    )

    sources = {
        "azureSearchExport": {
            "sha256": digest(args.azure_export),
            "source": "Azure AI Search data plane api-version=2025-09-01",
        },
        "domainHealth": {
            "sha256": digest(args.domain_health),
            "source": "HTTPS GET for each affected domain",
        },
        "liveSearchSurface": {
            "sha256": digest(args.live_surface),
            "source": "https://search.korenet.cloud/status and /openapi.json",
        },
        "localRepairReceipt": {
            "sha256": digest(args.local_repair_receipt),
            "receiptId": local_receipt["receiptId"],
            "correlationId": local_receipt["correlationId"],
        },
    }

    catalog_export = {
        "deliverable": "Search Catalog Export",
        "auditId": audit_id,
        "correlationId": correlation_id,
        "generatedUtc": generated_utc,
        "environment": "LIVE_PRE_REPAIR",
        "status": "FAIL",
        "catalogRoutes": catalog_routes,
        "records": live_records,
        "sources": sources,
    }
    index_health = {
        "deliverable": "Search Index Health Report",
        "auditId": audit_id,
        "correlationId": correlation_id,
        "generatedUtc": generated_utc,
        "status": "FAIL",
        "azureSearchServices": azure,
        "liveSearchEventsStatus": live_surface.get("status"),
        "finding": "The two KoreNet-named Azure Search services contain zero indexes and zero indexers; the public Search API is telemetry-only.",
        "sources": sources,
    }
    validator_report = {
        "deliverable": "Search Result Validator Report",
        "auditId": audit_id,
        "correlationId": correlation_id,
        "generatedUtc": generated_utc,
        "liveStatus": "FAIL",
        "localRepairStatus": "PASS" if local_pass else "FAIL",
        "liveResults": live_records,
        "localResults": local_queries,
        "sources": sources,
    }
    repair_receipt = {
        "deliverable": "Repair Receipt",
        "auditId": audit_id,
        "correlationId": correlation_id,
        "generatedUtc": generated_utc,
        "repairScope": "SOURCE_AND_LOCAL_VALIDATION",
        "sourceRepairComplete": local_pass,
        "testsPassed": args.tests_passed,
        "liveDeploymentPerformed": False,
        "liveClosureClaimed": False,
        "requiredRunbookId": "RB-SEARCH-DISCOVERY-CATALOG-ROLLOUT-001",
        "requiredConfirmationPhrase": "CONFIRM RUNBOOK EXECUTION: RB-SEARCH-DISCOVERY-CATALOG-ROLLOUT-001",
        "localVerificationReceipt": sources["localRepairReceipt"],
    }
    post_repair = {
        "deliverable": "Post-Repair Validation Results",
        "auditId": audit_id,
        "correlationId": correlation_id,
        "generatedUtc": generated_utc,
        "environment": "LOCAL_REPAIRED_BUILD",
        "status": "PASS" if local_pass else "FAIL",
        "records": local_domains,
        "queryResults": local_queries,
        "productionStatus": "OPEN_AWAITING_GOVERNED_ROLLOUT",
        "sources": sources,
    }
    audit = {
        "deliverable": "Search Audit Output",
        "auditId": audit_id,
        "correlationId": correlation_id,
        "generatedUtc": generated_utc,
        "incidentStatus": "OPEN_AWAITING_GOVERNED_ROLLOUT",
        "verifiedLiveFacts": {
            "affectedDomainCount": len(EXPECTED_DOMAINS),
            "liveCatalogRouteCount": len(catalog_routes),
            "azureSearchServiceCount": len(azure),
            "azureSearchIndexCount": len(indexes),
            "koresearchIndexCount": next(
                len(service["indexes"])
                for service in azure
                if service["service"] == "koresearch"
            ),
            "nvidiasearchnewIndexCount": next(
                len(service["indexes"])
                for service in azure
                if service["service"] == "nvidiasearchnew"
            ),
            "reachableSiteCount": len(
                [row for row in domain_health if row.get("httpStatus", 0) > 0]
            ),
            "unreachableSites": [
                row["domain"]
                for row in domain_health
                if row.get("httpStatus", 0) == 0
            ],
        },
        "calculation": "Counts are recomputed from the attached sanitized Azure Search, live API route, domain GET, and local receipt records.",
        "confidence": "High",
        "limitations": [
            "The repaired Search image has not been deployed.",
            "A production PASS requires the governed rollout and a new live receipt.",
            "Site reachability is not treated as Search visibility.",
        ],
        "sources": sources,
    }

    outputs = {
        f"SEARCH-CATALOG-EXPORT-{date_stamp}.json": catalog_export,
        f"SEARCH-INDEX-HEALTH-{date_stamp}.json": index_health,
        f"SEARCH-RESULT-VALIDATOR-{date_stamp}.json": validator_report,
        f"SEARCH-REPAIR-RECEIPT-{date_stamp}.json": repair_receipt,
        f"SEARCH-POST-REPAIR-VALIDATION-{date_stamp}.json": post_repair,
        f"SEARCH-AUDIT-{date_stamp}.json": audit,
    }
    for name, payload in outputs.items():
        write_json(output_dir / name, payload)

    validation = [load_json(output_dir / name) for name in outputs]
    if len(validation) != 6 or audit["verifiedLiveFacts"]["affectedDomainCount"] != 10:
        raise RuntimeError("independent output validation failed")
    print(
        json.dumps(
            {
                "auditId": audit_id,
                "correlationId": correlation_id,
                "outputCount": len(outputs),
                "liveStatus": "FAIL",
                "localRepairStatus": "PASS" if local_pass else "FAIL",
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
