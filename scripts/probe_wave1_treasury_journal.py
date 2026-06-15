#!/usr/bin/env python3
"""Probe wave-1 BoFA treasury journal routes across public hosts."""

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
    "sourceAccount": "4881349780280985",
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
    payload: Optional[Dict[str, Any]] = None
    expect_status: str = "POSTED"
    alt_status: str = "LOGGED"


LEGS = [
    ProbeLeg(
        name="api-treasury-journal-entry",
        url=os.getenv(
            "WAVE1_PROBE_API_ENTRY",
            "https://api.korenet.cloud/api/treasury/journal/entry",
        ),
    ),
    ProbeLeg(
        name="bankconnector-bofa-journal-entry",
        url=os.getenv(
            "WAVE1_PROBE_BANKCONNECTOR",
            "https://bankconnector.korenet.cloud/api/v1/bofa/journal-entry",
        ),
    ),
    ProbeLeg(
        name="orchestrator-transfers-execute",
        url=os.getenv(
            "WAVE1_PROBE_ORCHESTRATOR",
            "https://orchestrator.korenet.cloud/api/v1/transfers/execute",
        ),
        payload=ORCHESTRATOR_PAYLOAD,
    ),
    ProbeLeg(
        name="api-treasury-journal-log",
        url=os.getenv(
            "WAVE1_PROBE_JOURNAL_LOG",
            "https://api.korenet.cloud/api/treasury/journal/log",
        ),
        payload=dict(PAYLOAD, status="LOGGED", type="INTERNAL_BANK_JOURNAL_ENTRY"),
        expect_status="LOGGED",
    ),
]


def _headers() -> Dict[str, str]:
    token = os.getenv("JWT_BEARER") or os.getenv("KORENET_PROD_TOKEN") or ""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _evaluate(body: Dict[str, Any], leg: ProbeLeg) -> bool:
    if body.get("mode") != "api_2xx":
        return False
    status = body.get("status") or body.get("logStatus")
    if status == leg.expect_status:
        return True
    return status == leg.alt_status


def run_leg(leg: ProbeLeg, timeout: int = 120) -> Dict[str, Any]:
    payload = leg.payload if leg.payload is not None else PAYLOAD
    try:
        resp = requests.post(leg.url, json=payload, headers=_headers(), timeout=timeout)
        try:
            body = resp.json()
        except ValueError:
            body = {"raw": resp.text[:500]}
        ok = resp.status_code == 200 and isinstance(body, dict) and _evaluate(body, leg)
        return {"leg": leg.name, "url": leg.url, "httpStatus": resp.status_code, "ok": ok, "body": body}
    except requests.RequestException as exc:
        return {"leg": leg.name, "url": leg.url, "ok": False, "error": str(exc)}


def main() -> int:
    results = [run_leg(leg) for leg in LEGS]
    print(json.dumps({"probeJournalId": PROBE_JOURNAL_ID, "results": results}, indent=2))
    passed = sum(1 for r in results if r.get("ok"))
    print(f"\nWave-1 probe: {passed}/{len(results)} legs passed", file=sys.stderr)
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
