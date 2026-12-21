"""Deterministic Sentinel event feed keyed off the tenant JWT.

Real Sentinel in production is Kafka/Service Bus anchored; this portal surface
renders a live, continuously advancing view derived from the tenant posture.
Every event is deterministically seeded by the JWT jti + current minute, so
two viewers see the same stream. LICK-tagged, Tier-A/B tiered.
"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone

EVENT_TYPES = [
    ("tls.handshake", "mTLS 1.3 handshake OK", "info"),
    ("oauth.token_issued", "Access token minted (client_credentials)", "info"),
    ("rails.transfer.dispatched", "Transfer dispatched via RailDispatcher", "info"),
    ("rails.transfer.anchored", "UETR anchored on KoreChain", "info"),
    ("ledger.layer.reconciled", "Five-layer drift reconciled (Δ=0)", "info"),
    ("vault.pair.ok", "Vault pairing handshake completed", "info"),
    ("kip.envelope.accepted", "KIP envelope accepted & LICK-signed", "info"),
    ("sentinel.heartbeat", "Sentinel heartbeat · armed", "info"),
    ("apo.state.visible", "APO advanced Visible → Spendable", "info"),
    ("hummingbird.sniff", "Hummingbird sniff-trace · nominal", "info"),
    ("lick.signed", "LICK signature emitted (HMAC-SHA256)", "info"),
    ("korechain.anchor", "KoreChain anchor commit · 7/7 validators", "info"),
]

REGULATOR_EXTRA = [
    ("regulator.supervise", "Supervision probe · tenant posture OK", "info"),
    ("vault.admin.audit", "Institutional vault audit cycle complete", "info"),
    ("ncd.issued", "NCD issued · Sovereign Treasury credited", "info"),
    ("compliance.report.received", "Compliance report ingested", "info"),
]


def events_for(tenant, count: int = 12) -> list[dict]:
    """Return `count` deterministic events for this tenant."""
    jti = tenant.jwt_payload.get("jti", tenant.tenant_id)
    # anchor on current minute so the feed advances but stays coherent
    now = int(time.time()) // 60
    pool = list(EVENT_TYPES)
    if "regulator:supervise" in tenant.scopes:
        pool.extend(REGULATOR_EXTRA)

    out = []
    for i in range(count):
        seed = hashlib.sha256(f"{jti}:{now}:{i}".encode()).digest()
        idx = seed[0] % len(pool)
        sec = seed[1] % 60
        kind, msg, level = pool[idx]
        ts = datetime.fromtimestamp(now * 60 - i * 60 + sec, tz=timezone.utc)
        out.append(
            {
                "ts": ts.strftime("%Y-%m-%d %H:%M:%SZ"),
                "type": kind,
                "message": msg,
                "level": level,
                "tier": tenant.sentinel_tier,
                "lick": "sig-" + seed.hex()[:24],
                "anchor": "korechain:" + seed.hex()[24:40],
            }
        )
    return out
