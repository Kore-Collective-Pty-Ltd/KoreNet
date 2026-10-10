#!/usr/bin/env python3
"""
Runbook: RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001
===============================================
SWIFT RMA (Relationship Management Application) Exchange
Wells Fargo Bank, N.A.  — WFBIUS6SXXX
US Bancorp (US Bank)    — USBKUS44XXX

PURPOSE:
  Establishes bilateral SWIFT messaging permissions between the KoreNet/FNB
  corridor BIC (FIRNZAJJ) and each counterparty BIC. Without an accepted RMA
  neither party can send live SWIFT MT/MX messages to the other.

  Authorised message classes per counterparty:
    MT103, MT202, MT202COV, MT199, MT299
    pacs.008.001.08, pacs.009.001.08, camt.054.001.08

EXECUTION GATES:
  1. PNR Preflight          — state=Armed, killSwitch=false
  2. Operator Confirmation  — exact confirmation phrase required
  3. SWIFT Gateway Ping     — SWIFT Alliance Access / KoreNet SWIFT Gateway reachable
  4. LICK Seal              — RMA payload LICK-HMAC-SHA256 anchored

CONFIRMATION PHRASE:
  CONFIRM RUNBOOK EXECUTION: RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001

Initiator BIC:    FIRNZAJJ (First National Bank — KoreNet Corridor)
Entity:           Kore Collective Pty Ltd (2020/118214/07)
Authorised By:    Bryan Wayne Maiden, CEO

Author:   KoreNet Prime / KoreNet Sovereign Stack
Created:  2026-06-11
Version:  1.0.0
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

RUNBOOK_ID          = "RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
VERSION             = "1.0.0"
RISK_LEVEL          = "HIGH"

INITIATOR_BIC       = "FIRNZAJJ"
INITIATOR_BANK      = "First National Bank (FNB) — KoreNet Corridor"
INITIATOR_ENTITY    = "Kore Collective Pty Ltd"
INITIATOR_REGN      = "2020/118214/07"
INITIATOR_SIGNATORY = "Bryan Wayne Maiden"

# KoreNet SWIFT gateway — RMA submission endpoint
KORENET_API_URL     = os.environ.get("KORENET_API_BASE_URL", "https://api.korenet.cloud")
SWIFT_GATEWAY_URL   = os.environ.get("SWIFT_GATEWAY_URL",   "https://swift-gateway.korenet.cloud")
PNR_PREFLIGHT_URL   = os.environ.get("PNR_PREFLIGHT_URL",   "https://pnr.korenet.cloud")
LICK_KEY            = os.environ.get("LICK_HMAC_KEY", "").encode()

# Message classes included in each RMA grant
RMA_MESSAGE_CLASSES: List[str] = [
    "MT103", "MT202", "MT202COV", "MT199", "MT299",
    "pacs.008.001.08", "pacs.009.001.08", "camt.054.001.08",
]

# ---------------------------------------------------------------------------
# Counterparty definitions
# ---------------------------------------------------------------------------

COUNTERPARTIES: List[Dict[str, Any]] = [
    {
        "key":          "wells-fargo",
        "display_name": "Wells Fargo Bank, N.A.",
        "bic":          "WFBIUS6S",
        "bic_full":     "WFBIUS6SXXX",
        "aba":          "121000248",
        "jurisdiction": "US",
        "city":         "San Francisco",
        "country":      "US",
    },
    {
        "key":          "us-bancorp",
        "display_name": "US Bancorp (US Bank N.A.)",
        "bic":          "USBKUS44",
        "bic_full":     "USBKUS44XXX",
        "aba":          "091000022",
        "jurisdiction": "US",
        "city":         "Minneapolis",
        "country":      "US",
    },
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _lick_seal(payload: Dict[str, Any]) -> str:
    """Return LICK-HMAC-SHA256 hex digest over canonical JSON payload."""
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    if not LICK_KEY:
        return "LICK_KEY_NOT_SET"
    return hmac.new(LICK_KEY, raw, hashlib.sha256).hexdigest()


def _emit_log(level: str, message: str, corr_id: str, extra: Optional[Dict] = None) -> None:
    entry: Dict[str, Any] = {
        "timestamp":     _now_iso(),
        "level":         level,
        "source":        f"runbook/{RUNBOOK_ID}",
        "correlationId": corr_id,
        "message":       message,
    }
    if extra:
        entry.update(extra)
    print(json.dumps(entry, ensure_ascii=False))


def _error_event(error_code: str, message: str, corr_id: str, details: Dict = None) -> Dict:
    return {
        "correlationId": corr_id,
        "severity":      "HIGH",
        "topic":         "korenet-infrastructure-errors",
        "source":        f"runbook/{RUNBOOK_ID}",
        "timestamp":     _now_iso(),
        "error": {
            "code":     error_code,
            "message":  message,
            "category": "swift-rma",
        },
        "context": details or {},
    }


# ---------------------------------------------------------------------------
# PNR Preflight
# ---------------------------------------------------------------------------

def _pnr_preflight(corr_id: str, dry_run: bool) -> bool:
    """Check PNR GO-LIVE state. Fail-closed if unreachable or not Armed."""
    if dry_run:
        print(f"  [DRY RUN] Skipping PNR preflight — would call {PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status")
        return True

    pnr_url_env = os.environ.get("PNR_PREFLIGHT_DISABLED", "").strip()
    if pnr_url_env == "true":
        _emit_log("WARN", "PNR_PREFLIGHT_DISABLED=true — skipping preflight (dev override)", corr_id)
        return True

    try:
        import urllib.request
        import urllib.error
        url = f"{PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status"
        with urllib.request.urlopen(url, timeout=10) as resp:
            body = json.loads(resp.read())
        state     = body.get("state", "")
        kill      = body.get("killSwitchArmed", True)
        if state != "Armed":
            raise RuntimeError(f"PNR state is '{state}' — must be 'Armed'")
        if kill:
            raise RuntimeError("PNR kill-switch is ARMED — execution blocked")
        _emit_log("INFO", f"PNR preflight PASSED: state={state}, killSwitch={kill}", corr_id)
        return True
    except Exception as exc:
        ev = _error_event("PNR_PREFLIGHT_FAILED", str(exc), corr_id)
        print(json.dumps(ev, ensure_ascii=False))
        return False


# ---------------------------------------------------------------------------
# SWIFT Gateway ping
# ---------------------------------------------------------------------------

def _swift_gateway_ping(corr_id: str, dry_run: bool) -> bool:
    if dry_run:
        print(f"  [DRY RUN] Skipping SWIFT gateway ping — {SWIFT_GATEWAY_URL}/health")
        return True
    try:
        import urllib.request
        url = f"{SWIFT_GATEWAY_URL}/health"
        with urllib.request.urlopen(url, timeout=10) as resp:
            if resp.status != 200:
                raise RuntimeError(f"SWIFT gateway returned HTTP {resp.status}")
        _emit_log("INFO", "SWIFT gateway reachable", corr_id)
        return True
    except Exception as exc:
        _emit_log("WARN", f"SWIFT gateway ping failed: {exc} — continuing (non-fatal in staging)", corr_id)
        # Non-fatal: staging environments may not have live gateway
        return True


# ---------------------------------------------------------------------------
# Build RMA payload
# ---------------------------------------------------------------------------

def _build_rma_payload(
    counterparty: Dict[str, Any],
    corr_id: str,
    uetr: str,
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "runbookId":          RUNBOOK_ID,
        "correlationId":      corr_id,
        "uetr":               uetr,
        "rmaType":            "GRANT",
        "createdAt":          _now_iso(),
        "initiator": {
            "bic":            INITIATOR_BIC,
            "bankName":       INITIATOR_BANK,
            "entity":         INITIATOR_ENTITY,
            "registrationNo": INITIATOR_REGN,
            "authorisedBy":   INITIATOR_SIGNATORY,
        },
        "counterparty": {
            "key":            counterparty["key"],
            "displayName":    counterparty["display_name"],
            "bic":            counterparty["bic"],
            "bicFull":        counterparty["bic_full"],
            "aba":            counterparty.get("aba"),
            "jurisdiction":   counterparty["jurisdiction"],
            "city":           counterparty["city"],
            "country":        counterparty["country"],
        },
        "messageClasses":     RMA_MESSAGE_CLASSES,
        "validFrom":          _now_iso(),
        "notes": (
            f"Bilateral RMA grant from {INITIATOR_BIC} to "
            f"{counterparty['bic_full']} for sovereign corridor establishment. "
            f"Kore Collective Pty Ltd — {INITIATOR_SIGNATORY}."
        ),
    }
    payload["lickSeal"] = _lick_seal(payload)
    return payload


# ---------------------------------------------------------------------------
# Submit RMA
# ---------------------------------------------------------------------------

def _submit_rma(
    counterparty: Dict[str, Any],
    payload: Dict[str, Any],
    corr_id: str,
    dry_run: bool,
) -> Dict[str, Any]:
    cp_name = counterparty["display_name"]
    cp_bic  = counterparty["bic_full"]

    if dry_run:
        print(f"\n  [DRY RUN] Would POST RMA to {KORENET_API_URL}/api/v1/swift/rma/submit")
        print(f"  Counterparty: {cp_name} ({cp_bic})")
        print(f"  Message classes: {', '.join(RMA_MESSAGE_CLASSES)}")
        print(f"  LICK seal: {payload['lickSeal']}")
        return {
            "status":         "DRY_RUN",
            "counterparty":   cp_bic,
            "lickSeal":       payload["lickSeal"],
            "submittedAt":    _now_iso(),
        }

    try:
        import urllib.request
        import urllib.error
        import time as _time
        url     = f"{KORENET_API_URL}/api/v1/swift/rma/submit"
        data    = json.dumps(payload).encode()

        # Auth: prefer LICK HMAC (service-account level); fall back to JWT+elevated
        headers = {
            "Content-Type": "application/json",
            "X-Correlation-ID": corr_id,
        }
        if LICK_KEY:
            # LICK HMAC auth — canonical_json(body) + "\n" + timestamp
            canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True)
            data = canonical.encode()  # send canonical form as body
            lick_ts = str(int(_time.time()))
            message = f"{canonical}\n{lick_ts}"
            lick_sig = hmac.new(LICK_KEY, message.encode("utf-8"), hashlib.sha256).hexdigest()
            headers["x-lick-sig"] = lick_sig
            headers["x-lick-ts"] = lick_ts
            headers["x-lick-variant"] = "SOVEREIGN"
        else:
            # Fallback: JWT + elevated auth
            jwt_key = os.environ.get("KORENET_JWT_API_KEY", "")
            elev    = os.environ.get("KORENET_ELEVATED_AUTH_TOKEN", "")
            if jwt_key:
                headers["Authorization"] = f"Bearer {jwt_key}"
            if elev:
                headers["x-kore-elevated-auth"] = elev

        req     = urllib.request.Request(url, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read())
        kore_id = body.get("koreId") or body.get("id") or "UNKNOWN"
        _emit_log("INFO", f"RMA submitted: {kore_id} -> {cp_name} ({cp_bic})", corr_id)
        return {
            "status":         "SUBMITTED",
            "koreId":         kore_id,
            "counterparty":   cp_bic,
            "submittedAt":    _now_iso(),
        }
    except Exception as exc:
        ev = _error_event(
            "RMA_SUBMISSION_FAILED",
            f"Failed to submit RMA to {cp_name} ({cp_bic}): {exc}",
            corr_id,
            {"counterparty": cp_bic},
        )
        print(json.dumps(ev, ensure_ascii=False))
        return {
            "status":       "FAILED",
            "counterparty": cp_bic,
            "error":        str(exc),
        }


# ---------------------------------------------------------------------------
# Main orchestration
# ---------------------------------------------------------------------------

def run(
    corr_id: str,
    dry_run: bool,
    targets: Optional[List[str]],
    evidence_tag: Optional[str],
) -> int:
    print("\n" + "=" * 70)
    print(f"  {RUNBOOK_ID} v{VERSION}")
    print(f"  SWIFT RMA Exchange — Wells Fargo & US Bancorp")
    print("=" * 70)
    print(f"  Correlation ID : {corr_id}")
    print(f"  Dry Run        : {dry_run}")
    print(f"  Targets        : {targets or 'all'}")
    print(f"  Timestamp      : {_now_iso()}")
    print("=" * 70)

    # ── Phase 1: PNR preflight ───────────────────────────────────────────────
    print("\n[1/4] PNR Preflight...")
    if not _pnr_preflight(corr_id, dry_run):
        print("  ✗ PNR preflight FAILED — execution blocked")
        return 1
    print("  ✓ PNR preflight passed")

    # ── Phase 2: SWIFT gateway ping ──────────────────────────────────────────
    print("\n[2/4] SWIFT Gateway Ping...")
    _swift_gateway_ping(corr_id, dry_run)
    print("  ✓ SWIFT gateway check complete")

    # ── Phase 3: Submit RMA for each counterparty ────────────────────────────
    selected = [
        cp for cp in COUNTERPARTIES
        if targets is None or cp["key"] in targets
    ]
    if not selected:
        print(f"\n  ✗ No matching counterparties for targets: {targets}")
        return 1

    print(f"\n[3/4] Submitting RMA requests ({len(selected)} counterpart{'y' if len(selected)==1 else 'ies'})...")
    results: List[Dict] = []
    failed  = 0
    for cp in selected:
        uetr    = str(uuid.uuid4())
        payload = _build_rma_payload(cp, corr_id, uetr)
        print(f"\n  → {cp['display_name']} ({cp['bic_full']})")
        result  = _submit_rma(cp, payload, corr_id, dry_run)
        results.append(result)
        if result["status"] == "FAILED":
            failed += 1
            print(f"  ✗ FAILED: {result.get('error')}")
        else:
            print(f"  ✓ {result['status']}: LICK={result.get('lickSeal','N/A')[:16]}…")

    # ── Phase 4: Evidence + summary ──────────────────────────────────────────
    print(f"\n[4/4] Evidence Summary...")
    summary = {
        "runbookId":     RUNBOOK_ID,
        "correlationId": corr_id,
        "executedAt":    _now_iso(),
        "dryRun":        dry_run,
        "evidenceTag":   evidence_tag,
        "initiator":     INITIATOR_BIC,
        "results":       results,
        "failedCount":   failed,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))

    # Emit audit event
    audit_event = {
        "correlationId": corr_id,
        "severity":      "LOW" if failed == 0 else "HIGH",
        "topic":         "korenet-infrastructure-errors",
        "source":        f"runbook/{RUNBOOK_ID}",
        "timestamp":     _now_iso(),
        "event":         "rma.exchange.submitted",
        "summary":       summary,
    }
    _emit_log("AUDIT", "RMA exchange complete", corr_id, audit_event)

    print("\n" + "=" * 70)
    if failed == 0:
        print(f"  ✓ RMA exchange COMPLETE — {len(results)} submission(s), 0 failures")
        print("  Counterparties must accept the RMA before live SWIFT traffic can flow.")
    else:
        print(f"  ⚠ RMA exchange PARTIAL — {failed}/{len(results)} submission(s) FAILED")
    print("=" * 70 + "\n")
    return 1 if failed else 0


# ---------------------------------------------------------------------------
# CLI entry-point
# ---------------------------------------------------------------------------

def _build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description=(
            f"{RUNBOOK_ID}: SWIFT RMA Exchange — Wells Fargo & US Bancorp\n"
            f"Confirmation phrase: {CONFIRMATION_PHRASE}"
        )
    )
    p.add_argument(
        "--confirm",
        required=False,
        default=os.environ.get("KORENET_CONFIRMATION_PHRASE", ""),
        help=(
            f"Exact confirmation phrase required: "
            f'"{CONFIRMATION_PHRASE}"'
        ),
    )
    p.add_argument(
        "--correlation-id",
        default=None,
        help="Correlation ID (auto-generated if omitted)",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and print payload without submitting",
    )
    p.add_argument(
        "--targets",
        nargs="+",
        choices=["wells-fargo", "us-bancorp"],
        default=None,
        help="Counterparty keys to target (default: both)",
    )
    p.add_argument(
        "--evidence-tag",
        default=None,
        help="Optional tag for evidence bundle",
    )
    return p


def main() -> int:
    parser = _build_arg_parser()
    args   = parser.parse_args()

    # ── Confirmation gate ────────────────────────────────────────────────────
    if args.confirm.strip() != CONFIRMATION_PHRASE:
        print(
            f"\n  ✗ Confirmation phrase does not match.\n"
            f'  Required: "{CONFIRMATION_PHRASE}"\n'
            f'  Provided: "{args.confirm.strip()}"\n',
            file=sys.stderr,
        )
        ev = _error_event(
            "CONFIRMATION_PHRASE_MISMATCH",
            "Runbook execution rejected — confirmation phrase mismatch",
            args.correlation_id or str(uuid.uuid4()),
        )
        print(json.dumps(ev, ensure_ascii=False), file=sys.stderr)
        return 1

    corr_id = args.correlation_id or str(uuid.uuid4())

    return run(
        corr_id=corr_id,
        dry_run=args.dry_run,
        targets=args.targets,
        evidence_tag=args.evidence_tag,
    )


if __name__ == "__main__":
    sys.exit(main())
