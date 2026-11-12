"""Observer-tier heartbeat emitter.

Posts NodeHeartbeat evidence records to the shared observer registry
(OBS_EVIDENCE_URL) on a fixed cadence. These are AgentSelfReport records:
the node asserts its own liveness — real evidence about what the agent
claims, correctly provenanced so it can never corroborate itself in the
registry. Independent reachability is the observer-probe's job.

Disabled entirely when OBS_EVIDENCE_URL is unset — no emit, no traffic.
A failed POST logs and retries next cycle; it never affects the agent's
settlement path.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import socket
from datetime import datetime, timezone
from typing import Any, Dict

import httpx

logger = logging.getLogger(__name__)

_DEFAULT_INTERVAL_S = 300
_started_at = datetime.now(timezone.utc)


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _payload_hash(facts: Dict[str, str]) -> str:
    return hashlib.sha256(
        json.dumps(facts, sort_keys=True).encode("utf-8")
    ).hexdigest()


def build_evidence(observer_id: str, subject_ref: str, version: str) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    # Facts are normative assertions — the corroboration service treats
    # differing values for the same key as conflicts. Only stable claims
    # belong here: a volatile counter like uptimeSeconds would make every
    # heartbeat pair "conflict". Pod identity rides in observerId/rawRef.
    facts = {
        "alive": "true",
        "version": version,
    }
    return {
        "observationId": f"hb-{observer_id}-{now:%Y%m%d%H%M%S}",
        "observerId": observer_id,
        "subjectRef": subject_ref,
        "kind": "NodeHeartbeat",
        "source": "self-report",
        "provenanceClass": "AgentSelfReport",
        "payloadHash": _payload_hash(facts),
        "capturedAtUtc": now.isoformat(),
        "receivedAtUtc": now.isoformat(),
        "channel": "http",
        "rawRef": f"agent://{socket.gethostname()}",
        "facts": facts,
    }


async def heartbeat_loop(
    obs_url: str,
    observer_id: str,
    subject_ref: str,
    version: str,
    interval_s: int = _DEFAULT_INTERVAL_S,
) -> None:
    """Emit one heartbeat per interval until the task is cancelled."""
    logger.info(
        "observer heartbeat enabled: every %ss to %s as %s (subject %s)",
        interval_s, obs_url, observer_id, subject_ref,
    )
    async with httpx.AsyncClient(timeout=10.0) as client:
        while True:
            evidence = build_evidence(observer_id, subject_ref, version)
            try:
                resp = await client.post(obs_url, json=evidence)
                if resp.status_code >= 400:
                    logger.warning(
                        "observer heartbeat rejected: %s %s",
                        resp.status_code, resp.text[:200],
                    )
            except Exception as exc:
                logger.warning("observer heartbeat failed: %s", exc)
            await asyncio.sleep(interval_s)


def schedule_from_environment(version: str) -> None:
    """Start the heartbeat task when OBS_EVIDENCE_URL is configured."""
    obs_url = _env("OBS_EVIDENCE_URL")
    if not obs_url:
        return
    observer_id = _env("OBS_OBSERVER_ID") or socket.gethostname()
    subject_ref = (
        _env("OBS_SUBJECT_REF")
        or _env("KORENET_EDGE_NODE_ID")
        or _env("KORENET_BANK_KEY")
        or socket.gethostname()
    )
    try:
        interval_s = max(30, int(_env("OBS_HEARTBEAT_INTERVAL", "300")))
    except ValueError:
        interval_s = _DEFAULT_INTERVAL_S
    asyncio.create_task(
        heartbeat_loop(obs_url, observer_id, subject_ref, version, interval_s)
    )
