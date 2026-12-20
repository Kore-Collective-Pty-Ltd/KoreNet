#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""M07 — Live convergence seeding handoff (OMEGA 7.7.7).

Regenerated 2026-12-13: the original was lost with the deleted
korenet-kalef-mission-wt worktree. Reconstructed from the directive:

  - DSM base https://api.korenet.cloud (or --api-base)
  - needs SERVICEBUS_CONNECTION_STRING (cluster secret) for sentinel-events
  - generates USETTL statements for all 97 topology parties
  - injects Dragon mission MR-20261211-DRAGON-CRYPTO-RELEASE-001 into
    sentinel-events
  - runs live orchestration calls with HONEST-STATUS evidence — failures are
    recorded verbatim, never rewritten as success.

Nothing here moves money: it emits statements/events and records receipts.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DRAGON_MISSION = "MR-20261211-DRAGON-CRYPTO-RELEASE-001"
SENTINEL_TOPIC = "sentinel-events"


def _load_parties() -> list[dict]:
    """Load the 97-party topology from committed config, honest fallback."""
    idx = REPO / "config" / "accounts" / "correspondent-index.json"
    if idx.is_file():
        doc = json.loads(idx.read_text(encoding="utf-8"))
        corr = doc.get("correspondents") or {}
        return [
            {"bic": k, "name": v.get("n"), "country": v.get("c"), "ccy": v.get("cc")}
            for k, v in list(corr.items())[:97]
        ]
    return []


def _http(url: str, *, method="GET", body=None, headers=None, timeout=30):
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")[:2000]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:2000]
    except Exception as e:
        return 0, str(e)


def _usetttl_statement(party: dict, corr: str) -> dict:
    return {
        "statementType": "USETTL_CONVERGENCE_STATEMENT",
        "statementId": f"USETTL-{party['bic']}-{corr[:8]}",
        "party": party,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "correlationId": corr,
        "declaration": "convergence-seeding; no bank confirmation implied",
    }


def _send_sentinel_event(conn: str, envelope: dict) -> tuple[bool, str]:
    try:
        from azure.servicebus import ServiceBusClient, ServiceBusMessage
    except ImportError:
        return False, "azure-servicebus package not installed"
    try:
        msg = ServiceBusMessage(
            json.dumps(envelope).encode("utf-8"), subject="convergence.mission"
        )
        with ServiceBusClient.from_connection_string(conn) as c:
            with c.get_topic_sender(SENTINEL_TOPIC) as s:
                s.send_messages(msg)
        return True, "sent"
    except Exception as e:
        return False, str(e)[:300]


def main() -> int:
    p = argparse.ArgumentParser(description="M07 world convergence handoff")
    p.add_argument(
        "--api-base",
        default=os.environ.get("DSM_API_BASE", "https://api.korenet.cloud"),
    )
    p.add_argument("--output-json", default="")
    p.add_argument("--correlation-id", default=str(uuid.uuid4()))
    args = p.parse_args()

    corr = args.correlation_id
    api = args.api_base.rstrip("/")
    evidence: dict = {
        "mission": "M07-LIVE-CONVERGENCE-SEEDING",
        "correlationId": corr,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "apiBase": api,
        "dragonMission": DRAGON_MISSION,
        "status": "STARTED",
        "partyStatements": [],
        "calls": [],
        "sentinelPublish": None,
        "exceptions": [],
    }

    parties = _load_parties()
    evidence["partyCount"] = len(parties)

    # 1. USETTL statements for all topology parties (generated, then POSTed —
    #    endpoint failures recorded verbatim).
    for party in parties:
        stmt = _usetttl_statement(party, corr)
        code, resp = _http(
            f"{api}/api/v1/usetttl/statements",
            method="POST",
            body=json.dumps(stmt).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-Correlation-Id": corr},
        )
        evidence["partyStatements"].append(
            {
                "bic": party["bic"],
                "httpStatus": code,
                "accepted": 200 <= code < 300,
                "detail": resp[:300],
            }
        )

    # 2. Dragon mission envelope into sentinel-events (bus path).
    conn = os.environ.get("SERVICEBUS_CONNECTION_STRING") or os.environ.get(
        "AZURE_SERVICEBUS_BOND_CONNECTION_STRING", ""
    )
    if not conn:
        evidence["sentinelPublish"] = {
            "ok": False,
            "error": "SERVICEBUS_CONNECTION_STRING not set",
        }
    else:
        ok, detail = _send_sentinel_event(
            conn,
            {
                "eventType": "CONVERGENCE_MISSION_INJECTED",
                "missionId": DRAGON_MISSION,
                "correlationId": corr,
                "injectedAt": datetime.now(timezone.utc).isoformat(),
                "partyCount": len(parties),
            },
        )
        evidence["sentinelPublish"] = {
            "ok": ok,
            "detail": detail,
            "topic": SENTINEL_TOPIC,
        }

    # 3. Live orchestration probes (read-only + dry-run only; mutating calls
    #    are expected to fail under documented split-brain until M02 lands).
    for name, method, path, body in [
        ("apiReady", "GET", "/health/ready", None),
        ("fleetHeartbeats", "GET", "/api/v1/fleet/agents/heartbeats", None),
        (
            "governanceDryRun",
            "POST",
            "/api/v1/fleet/governance/status-check/dry-run",
            b"{}",
        ),
    ]:
        code, resp = _http(
            f"{api}{path}", method=method, body=body, headers={"X-Correlation-Id": corr}
        )
        evidence["calls"].append(
            {"name": name, "httpStatus": code, "detail": resp[:300]}
        )

    accepted = sum(1 for s in evidence["partyStatements"] if s["accepted"])
    evidence["summary"] = {
        "parties": len(parties),
        "statementsAccepted": accepted,
        "statementsRejected": len(parties) - accepted,
        "sentinelPublished": bool(
            evidence["sentinelPublish"] and evidence["sentinelPublish"]["ok"]
        ),
    }
    evidence["status"] = (
        "COMPLETED_WITH_EXCEPTIONS"
        if (accepted < len(parties) or not evidence["summary"]["sentinelPublished"])
        else "COMPLETED"
    )

    text = json.dumps(evidence, indent=2)
    print(text)
    out = args.output_json or str(
        REPO
        / "deployments"
        / "sovereign_evidence"
        / f"world-convergence-handoff-{corr[:8]}.json"
    )
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(text, encoding="utf-8")
    print(f"evidence -> {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
