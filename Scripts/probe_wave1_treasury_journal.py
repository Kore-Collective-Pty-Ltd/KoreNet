#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# W18-KWARG-CLAIMS -- explicit caller kwargs / literal claims asserting
# payment outcomes relabelled to honest floors (UNCONFIRMED_NOT_EVIDENCED /
# NOT_EVIDENCED / NOT_POSTED / UNVERIFIED / LEDGER_ACCEPTED / PDNG).
# truthNote: kwargs are inputs, not defaults; asserted outcomes carried no
# rail/ledger/bank evidence behind them.
# See docs/omega-master-directive/fleet/W18-KWARG-CLAIMS.md
# ---------------------------------------------------------------------------
"""Probe wave-1 BoFA treasury journal routes across public and in-cluster hosts."""
# ---------------------------------------------------------------------------
# W17-RESIDUAL-DEFAULTS -- claim-minting parameter/dataclass/.get() defaults
# relabelled to honest floors (NOT_EVIDENCED / NOT_POSTED /
# UNCONFIRMED_NOT_EVIDENCED / UNCONFIRMED). Where a caller supplies a real
# evidenced value the default never fires; where it does fire it no longer
# fabricates a settlement/spendability outcome.
# See docs/omega-master-directive/fleet/W17-RESIDUAL-DEFAULTS.md
# ---------------------------------------------------------------------------

from __future__ import annotations

import json
import os
import sys
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import requests

PROBE_JOURNAL_ID = os.getenv("WAVE1_PROBE_JOURNAL_ID", f"JNL-PROBE-{uuid.uuid4().hex[:8].upper()}")
PROBE_KORE_ID = os.getenv("WAVE1_PROBE_KORE_ID", f"KORE-PROBE-{uuid.uuid4().hex[:8].upper()}")
PROBE_UETR = str(uuid.uuid4())
PROBE_AMOUNT = float(os.getenv("WAVE1_PROBE_AMOUNT", "1.00"))

PAYLOAD: Dict[str, Any] = {
    "journalId": PROBE_JOURNAL_ID,
    "journalType": "INTERNAL_BANK_JOURNAL_ENTRY",
<<<<<<< origin/main
    "sourceAccount": "488134XXXXXX0985",
=======
    "sourceAccount": "4881349780280985",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    "destinationAccount": "138135116634",
    "amount": PROBE_AMOUNT,
    "currency": "USD",
    "purpose": "Wave-1 probe",
    "reference": "Kore Collective probe",
    "koreId": PROBE_KORE_ID,
    "uetr": PROBE_UETR,
    "settlement": "T+0",
    "ioltaDesignation": True,
    "settlementRail": "LOCAL_BOOK",
}

ORCHESTRATOR_PAYLOAD = dict(PAYLOAD)
ORCHESTRATOR_PAYLOAD["transferType"] = "INTERNAL_BANK_JOURNAL"


@dataclass
class ProbeLeg:
    name: str
    url: str
    method: str = "POST"
    payload: Optional[Dict[str, Any]] = None
    expect_status: str = "NOT_POSTED"
    alt_status: str = "UNCONFIRMED"


LEGS = [
    ProbeLeg(
        name="api-treasury-journal-entry",
        url=os.getenv(
            "WAVE1_PROBE_API_TREASURY",
            "https://api.korenet.cloud/api/v1/treasury/journal-entry",
        ),
        expect_status="NOT_POSTED",
    ),
    ProbeLeg(
        name="bankconnector-bofa-journal-entry",
        url=os.getenv(
            "WAVE1_PROBE_BANKCONNECTOR",
            "https://bankconnector.korenet.cloud/api/v1/bofa/journal-entry",
        ),
        expect_status="NOT_POSTED",
    ),
    ProbeLeg(
        name="orchestrator-transfers-execute",
        url=os.getenv(
            "WAVE1_PROBE_ORCHESTRATOR",
            "https://orchestrator.korenet.cloud/api/v1/transfers/execute",
        ),
        payload=ORCHESTRATOR_PAYLOAD,
        expect_status="NOT_POSTED",
    ),
    ProbeLeg(
        name="api-treasury-journal-log",
        url=os.getenv(
            "WAVE1_PROBE_JOURNAL_LOG",
            "https://api.korenet.cloud/api/treasury/journal/log",
        ),
        payload=dict(PAYLOAD, status="UNCONFIRMED", type="INTERNAL_BANK_JOURNAL_ENTRY"),
        expect_status="UNCONFIRMED",
    ),
]

IN_CLUSTER_FALLBACK = os.getenv(
    "WAVE1_IN_CLUSTER_FASTAPI",
<<<<<<< origin/main
    "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
=======
    "http://korenet-infrastructure-fastapi.korenet.svc.cluster.local:8000",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
)


def _headers() -> Dict[str, str]:
    token = os.getenv("JWT_BEARER") or os.getenv("KORENET_PROD_TOKEN") or ""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _evaluate(body: Dict[str, Any], leg: ProbeLeg) -> bool:
    mode = body.get("mode")
    status = body.get("status") or body.get("logStatus")
    if mode != "api_2xx":
        return False
    if status == leg.expect_status:
        return True
    return status == leg.alt_status


def run_leg(leg: ProbeLeg, timeout: int = 120) -> Dict[str, Any]:
    payload = leg.payload if leg.payload is not None else PAYLOAD
    try:
        resp = requests.request(
            leg.method,
            leg.url,
            json=payload,
            headers=_headers(),
            timeout=timeout,
        )
        try:
            body = resp.json()
        except ValueError:
            body = {"raw": resp.text[:500]}
        ok = resp.status_code == 200 and isinstance(body, dict) and _evaluate(body, leg)
        return {
            "leg": leg.name,
            "url": leg.url,
            "httpStatus": resp.status_code,
            "ok": ok,
            "body": body,
        }
    except requests.RequestException as exc:
        return {"leg": leg.name, "url": leg.url, "ok": False, "error": str(exc)}


def run_in_cluster_health() -> Dict[str, Any]:
    url = f"{IN_CLUSTER_FALLBACK.rstrip('/')}/api/v1/bofa/journal-entry/health"
    try:
        resp = requests.get(url, timeout=30)
        body = resp.json()
        ok = resp.status_code == 200 and body.get("mode") == "api_2xx" and body.get("ready") is True
        return {"leg": "in-cluster-bofa-health", "url": url, "httpStatus": resp.status_code, "ok": ok, "body": body}
    except requests.RequestException as exc:
        return {"leg": "in-cluster-bofa-health", "url": url, "ok": False, "error": str(exc)}


def main() -> int:
    results: List[Dict[str, Any]] = []
    if os.getenv("WAVE1_INCLUDE_IN_CLUSTER_HEALTH", "1") == "1":
        results.append(run_in_cluster_health())
    for leg in LEGS:
        results.append(run_leg(leg))

    print(json.dumps({"probeJournalId": PROBE_JOURNAL_ID, "results": results}, indent=2))
    passed = sum(1 for r in results if r.get("ok"))
    total = len(results)
    print(f"\nWave-1 probe: {passed}/{total} legs passed", file=sys.stderr)
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
