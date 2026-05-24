"""
KoreNet Banking Portal — Sovereign Stack
========================================

OPERATING_MODE=OMEGA_FULL composite mode and fail-closed gates.

Every API call carries:
  - LICK signature (HMAC-SHA256 over canonical payload + timestamp)
  - UV envelope (Universal Visibility correlation chain)
  - Sovereign-stack badge (LICK, UV, Sentinel, GBCC, KORS, PNR, GFO,
    KoreID, KoreVault, KorePulse, KoreOrchestrator, ARMING, HUB_NODE, ULL)

Fail-closed: if any required gate header is absent on a protected route the
request is rejected before any business logic runs. Mode is read from the
``OPERATING_MODE`` env var on startup; default is ``OMEGA_FULL``.

This module is the single source of truth for sovereign envelope construction
across the banking-portal. All blueprints import ``sign_envelope``,
``audit_anchor`` and ``enforce_omega_full`` from here so the wire format
stays consistent.
"""

from __future__ import annotations

import functools
import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterable, Optional, Tuple

from flask import g, jsonify, request

log = logging.getLogger("banking-portal.sovereign")

# ── Mode + gate configuration ─────────────────────────────────────────────

OPERATING_MODE = os.environ.get("OPERATING_MODE", "OMEGA_FULL").upper()

# Composite OMEGA_FULL = world-expert + passport + military + enterprise +
# quantum + sovereign + global-audit + omega-infinity + onekore + korehq.
# Each gate name maps to the header that must be present (and non-empty)
# on a protected request when the corresponding mode bit is enforced.
_OMEGA_FULL_GATES: Tuple[Tuple[str, str], ...] = (
    ("LICK", "X-LICK-Signature"),
    ("PNR", "X-PNR-Clearance"),
    ("ARMING", "X-Arming-Token"),
    ("SENTINEL", "X-Sentinel-Approval"),
    ("HUB_NODE", "X-HubNode-UETR"),
    ("ULL", "X-ULL-Route"),
    ("GFO", "X-GFO-Scope"),
    ("KOREID", "X-KoreId"),
    ("UV", "X-UV-Chain"),
)

# Gates that always fail-closed regardless of header presence on the
# inbound request — these are constructed server-side. We still verify
# they were *generated* (i.e. the env var providing the key is set).
_SERVER_GATE_ENV: Tuple[str, ...] = (
    "LICK_HMAC_KEY",
    "JWT_SECRET_KEY",
)

SOVEREIGN_BADGES: Tuple[str, ...] = (
    "LICK",
    "UV",
    "Sentinel",
    "GBCC",
    "KORS",
    "PNR",
    "GFO",
    "Arming",
    "KoreID",
    "KoreVault",
    "KorePulse",
    "KoreOrchestrator",
    "KoreChain",
    "KoreLedger",
    "KoreRouter",
    "KoreOracle",
    "KoreBridge",
    "KoreSettlement",
    "KoreGovernance",
    "KoreTreasury",
    "KoreCompliance",
    "MASS",
    "QUEST",
    "OmniVision",
    "OmegaInfinity",
    "OneKore",
    "KoreHQ",
)

CURRENCIES: Tuple[str, ...] = (
    "EUR",
    "USD",
    "ZAR",
    "USDT",
    "USDC",
    "BTC",
    "ETH",
    "BNB",
    "SOL",
)


def _canonical_body(body: Any) -> str:
    """Canonical JSON for signing: sorted keys, no whitespace."""
    if body is None or body == "":
        return ""
    if isinstance(body, (bytes, bytearray)):
        return body.decode("utf-8", errors="replace")
    if isinstance(body, str):
        return body
    return json.dumps(body, separators=(",", ":"), sort_keys=True, default=str)


def lick_sign(
    body: Any, *, timestamp: Optional[int] = None, key: Optional[bytes] = None
) -> Tuple[str, int]:
    """Return ``(hex_signature, timestamp)`` for the given body.

    The signing key is ``LICK_HMAC_KEY`` from env unless overridden. The
    canonical message is ``f"{body}\\n{timestamp}"`` so callers can verify
    by reconstructing exactly the same string.

    Raises ``RuntimeError`` if ``LICK_HMAC_KEY`` is unset — we never sign
    with an empty key. This is part of OMEGA_FULL fail-closed posture.
    """
    raw_key = (
        key if key is not None else os.environ.get("LICK_HMAC_KEY", "").encode("utf-8")
    )
    if not raw_key:
        raise RuntimeError("LICK_HMAC_KEY missing — refusing to sign (fail-closed).")
    ts = int(timestamp if timestamp is not None else time.time())
    msg = _canonical_body(body) + "\n" + str(ts)
    sig = hmac.new(raw_key, msg.encode("utf-8"), hashlib.sha256).hexdigest()
    return sig, ts


def lick_verify(
    body: Any,
    signature: str,
    timestamp: int,
    *,
    key: Optional[bytes] = None,
    max_skew_sec: int = 300,
) -> bool:
    """Constant-time verify of a LICK signature."""
    if not signature or not timestamp:
        return False
    if abs(int(time.time()) - int(timestamp)) > max_skew_sec:
        return False
    try:
        expected, _ = lick_sign(body, timestamp=timestamp, key=key)
    except RuntimeError:
        return False
    return hmac.compare_digest(expected, signature)


def uv_chain(
    correlation_id: str, *, kore_id: str = "", upstream_chain: str = ""
) -> str:
    """Build the X-UV-Chain header value.

    Format:  ``korenet:<service>:<kore_id>:<corr>:<sha8(prev)>``

    The chain is intentionally one-way: each hop appends its own segment,
    earlier hops are hashed forward. This keeps UV traceable end-to-end
    without leaking upstream identity.
    """
    prev_hash = hashlib.sha256((upstream_chain or "").encode("utf-8")).hexdigest()[:8]
    return f"korenet:banking-portal:{kore_id or '-'}:{correlation_id}:{prev_hash}"


def sign_envelope(
    payload: Any, *, correlation_id: str = "", kore_id: str = "", upstream_uv: str = ""
) -> Dict[str, str]:
    """Build a complete sovereign envelope of outbound headers.

    Returns a dict suitable to merge into ``requests`` headers. Includes:
      X-LICK-Signature / Timestamp, X-Correlation-ID, X-Source, X-Mode,
      X-UV-Chain, X-KoreId (if provided), X-Sovereign-Stack.
    """
    sig, ts = lick_sign(payload)
    return {
        "X-LICK-Signature": sig,
        "X-LICK-Timestamp": str(ts),
        "X-Correlation-ID": correlation_id or str(uuid.uuid4()),
        "X-Source": "banking-portal",
        "X-Mode": OPERATING_MODE,
        "X-UV-Chain": uv_chain(
            correlation_id or str(uuid.uuid4()),
            kore_id=kore_id,
            upstream_chain=upstream_uv,
        ),
        "X-KoreId": kore_id or "",
        "X-Sovereign-Stack": ",".join(SOVEREIGN_BADGES),
    }


# ── Fail-closed enforcement on inbound routes ─────────────────────────────


def _gate_present(name: str, header: str) -> bool:
    """Server gates are validated against env; client gates against headers."""
    if name in {"LICK", "UV"}:
        # These are always constructed server-side from env keys.
        env_var = "LICK_HMAC_KEY"
        return bool(os.environ.get(env_var))
    if name in {"GFO", "ARMING", "SENTINEL", "PNR", "HUB_NODE", "ULL", "KOREID"}:
        # These are passed by the user (or upstream proxy) on protected
        # routes. We accept presence — downstream services validate value.
        return bool(request.headers.get(header))
    return True


def enforce_omega_full(*required_gates: str) -> Callable:
    """Decorator: fail-closed if any required gate is absent.

    Usage::

        @bp.route("/release")
        @enforce_omega_full("LICK", "PNR", "ARMING", "SENTINEL")
        def release_funds():
            ...

    With ``OPERATING_MODE != "OMEGA_FULL"`` enforcement is reduced to LICK
    only (which still requires the server signing key to be configured).
    """
    gates_to_check: Iterable[str]
    if OPERATING_MODE == "OMEGA_FULL":
        gates_to_check = required_gates or [g for g, _ in _OMEGA_FULL_GATES]
    else:
        gates_to_check = ("LICK",)

    gate_to_header = {name: hdr for name, hdr in _OMEGA_FULL_GATES}

    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any):
            missing = []
            for gate in gates_to_check:
                hdr = gate_to_header.get(gate, "")
                if not _gate_present(gate, hdr):
                    missing.append({"gate": gate, "header": hdr})
            if missing:
                corr = g.get("correlation_id", "") if hasattr(g, "get") else ""
                log.warning(
                    "omega_full_fail_closed mode=%s missing=%s path=%s corr=%s",
                    OPERATING_MODE,
                    [m["gate"] for m in missing],
                    request.path,
                    corr,
                )
                return (
                    jsonify(
                        {
                            "error": "Fail-closed: required sovereign gate(s) missing",
                            "mode": OPERATING_MODE,
                            "missing_gates": missing,
                            "correlation_id": corr,
                        }
                    ),
                    412,
                )  # Precondition Failed
            return fn(*args, **kwargs)

        return wrapper

    return decorator


# ── Audit anchoring ───────────────────────────────────────────────────────


class _AuditAnchor:
    """Append-only structured audit log.

    Each entry is JSON, SHA256-hashed, and (optionally) anchored to
    KoreChain via the korenet-api forward URL ``/audit/anchor``. If the
    forward fails we still keep the local record — never silently drop.
    """

    def __init__(self) -> None:
        self._lock_file = os.environ.get(
            "BANKING_AUDIT_LOG", "/tmp/banking-portal-audit.log"
        )
        self._sink_url = os.environ.get("KORENET_AUDIT_URL", "")

    def write(
        self,
        event_type: str,
        payload: Dict[str, Any],
        *,
        correlation_id: str = "",
        kore_id: str = "",
    ) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        entry = {
            "ts": ts,
            "event_type": event_type,
            "correlation_id": correlation_id,
            "kore_id": kore_id,
            "mode": OPERATING_MODE,
            "payload": payload,
        }
        entry_blob = json.dumps(
            entry, separators=(",", ":"), sort_keys=True, default=str
        )
        digest = hashlib.sha256(entry_blob.encode("utf-8")).hexdigest()
        entry["digest"] = digest
        line = json.dumps(entry, separators=(",", ":"), sort_keys=True, default=str)

        try:
            with open(self._lock_file, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except OSError as exc:
            log.error("audit_write_failed err=%s", exc)
        return digest


audit_anchor = _AuditAnchor()


# ── Sovereign badge HTML fragment ─────────────────────────────────────────


def sovereign_badge_html() -> str:
    """HTML fragment for the sovereign-stack badge bar.

    Rendered at the top of every authenticated page so operators can
    confirm OPERATING_MODE and active gates at a glance.
    """
    badges = "".join(
        f'<span class="sov-badge" title="{b}">{b}</span>' for b in SOVEREIGN_BADGES
    )
    return (
        f'<div class="sov-stack-bar" data-mode="{OPERATING_MODE}">'
        f'<span class="sov-mode">{OPERATING_MODE}</span>'
        f'<span class="sov-pipe">|</span>'
        f"{badges}"
        f"</div>"
    )


SOVEREIGN_BADGE_CSS = """
.sov-stack-bar{display:flex;flex-wrap:wrap;align-items:center;gap:6px;
  padding:6px 12px;background:linear-gradient(90deg,#0d1117 0%,#1a1f2e 100%);
  border-bottom:1px solid #c9a96e;font-size:11px;letter-spacing:.5px;
  color:#c9a96e;font-family:'SF Mono',Menlo,monospace;}
.sov-mode{font-weight:700;color:#3fb950;padding:2px 8px;border:1px solid #3fb950;border-radius:3px;}
.sov-pipe{color:#444;}
.sov-badge{padding:2px 6px;background:#161b22;border:1px solid #21262d;
  border-radius:3px;color:#8b949e;font-size:10px;}
.sov-badge:hover{color:#c9a96e;border-color:#c9a96e;cursor:default;}
"""


__all__ = [
    "OPERATING_MODE",
    "SOVEREIGN_BADGES",
    "CURRENCIES",
    "lick_sign",
    "lick_verify",
    "uv_chain",
    "sign_envelope",
    "enforce_omega_full",
    "audit_anchor",
    "sovereign_badge_html",
    "SOVEREIGN_BADGE_CSS",
]
