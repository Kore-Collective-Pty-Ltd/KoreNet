#!/usr/bin/env python3
"""Sovereign-stack activation pass across every issued KoreNet card.

Calls the CRM portal endpoint ``POST /api/cards/activate-all`` with an
authenticated session so that:

* every ``crm_cards`` (CRM beneficiary view) row and every ``crm_card_loads``
  (KoreOne PHYSICAL + VIRTUAL pair) row is moved to ``status='ACTIVE'``
  under a freshly generated sovereign stack envelope
  (LICK + UV + Sentinel + GBCC + KORS + PNR + GFO + OmniVision);
* each card's billing/delivery address is mirrored from the cardholder's
  CRM record — ``crm_payroll_employees.physical_address`` for payroll
  cards, ``crm_beneficiaries.registered_address`` for beneficiary cards;
* the response is written to a dated JSON artifact for the audit trail.

Examples
--------
Dry-run (no DB writes, just report what would change):

<<<<<<< Updated upstream
    python Scripts/activate_all_sovereign_cards.py \
=======
    python scripts/activate_all_sovereign_cards.py \
>>>>>>> Stashed changes
        --crm-url https://crm.korenet.cloud --dry-run

Live activation with an explicit operator name:

<<<<<<< Updated upstream
    python Scripts/activate_all_sovereign_cards.py \
=======
    python scripts/activate_all_sovereign_cards.py \
>>>>>>> Stashed changes
        --crm-url https://crm.korenet.cloud \
        --actor "Bryan Maiden"

Auth: the CRM portal endpoint is gated by the existing ``require_role``
decorator (admin / superadmin / crm_admin). Pass credentials either as an
``Authorization: Bearer <jwt>`` token via ``--token`` (or
``CRM_PORTAL_TOKEN`` env) or as an admin API key via ``--api-key`` /
``CRM_PORTAL_API_KEY`` — the same auth flow the existing CRM admin
endpoints use.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests


def _build_session(token: str | None, api_key: str | None) -> requests.Session:
    sess = requests.Session()
    sess.headers["Content-Type"] = "application/json"
    sess.headers["Accept"] = "application/json"
    if token:
        sess.headers["Authorization"] = f"Bearer {token}"
    if api_key:
        sess.headers["X-API-Key"] = api_key
    return sess


def activate_all(
    crm_url: str,
    token: str | None,
    api_key: str | None,
    actor: str,
    include_terminal: bool,
    dry_run: bool,
    timeout: float,
) -> dict:
    sess = _build_session(token, api_key)
    body = {
        "actor": actor,
        "include_terminal": include_terminal,
        "dry_run": dry_run,
    }
    url = crm_url.rstrip("/") + "/api/cards/activate-all"
    resp = sess.post(url, json=body, timeout=timeout)
    if resp.status_code >= 400:
        raise SystemExit(
            f"CRM portal returned HTTP {resp.status_code}: {resp.text[:500]}"
        )
    return resp.json()


def _summarise(report: dict) -> None:
    counts = report.get("counts", {})
    stack = report.get("sovereign_stack", {})
    print("─" * 72)
    print("KORE-NET SOVEREIGN CARD ACTIVATION")
    print("─" * 72)
    print(f"  Correlation ID   : {report.get('correlation_id')}")
    print(f"  Sovereign Stack  : {stack.get('stack_ref')}")
    print(f"  LICK Signature   : {stack.get('lick_signature', '')[:24]}…")
    print(f"  Actor            : {report.get('actor')}")
    print(f"  Activated At     : {report.get('activated_at')}")
    print(f"  Dry Run          : {report.get('dry_run')}")
    print(f"  Include Terminal : {report.get('include_terminal')}")
    print("  Counts")
    print(f"    • crm_cards activated   : {counts.get('crm_cards_activated', 0)}")
    print(f"    • card_loads activated  : {counts.get('card_loads_activated', 0)}")
    print(f"    • skipped               : {counts.get('skipped', 0)}")
    print(f"    • total processed       : {counts.get('total_processed', 0)}")
    print("─" * 72)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Sovereign-stack activation pass for every issued KoreNet card; "
            "sets card billing/delivery address from the cardholder's CRM record."
        )
    )
    parser.add_argument(
        "--crm-url",
        default=os.environ.get("CRM_PORTAL_URL", "https://crm.korenet.cloud"),
        help="Base URL of the CRM portal (default: env CRM_PORTAL_URL or https://crm.korenet.cloud).",
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("CRM_PORTAL_TOKEN"),
        help="Bearer JWT for the CRM portal (default: env CRM_PORTAL_TOKEN).",
    )
    parser.add_argument(
        "--api-key",
        default=os.environ.get("CRM_PORTAL_API_KEY"),
        help="X-API-Key for the CRM portal (default: env CRM_PORTAL_API_KEY).",
    )
    parser.add_argument(
        "--actor",
        default=os.environ.get("USER", "sovereign-operator"),
        help="Operator name written to the audit trail (default: $USER).",
    )
    parser.add_argument(
        "--include-terminal",
        action="store_true",
        help="Also reactivate cards currently FROZEN/BLOCKED/SUSPENDED/CLOSED/CANCELLED.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report what would change without writing to the database.",
    )
    parser.add_argument(
        "--out",
        default=None,
        help=(
            "Path to write the activation report JSON. Defaults to "
            "card_activation_report_<UTC-timestamp>.json in the current directory."
        ),
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=180.0,
        help="HTTP timeout in seconds (default: 180).",
    )
    args = parser.parse_args()

    if not args.token and not args.api_key:
        print(
            "warning: neither --token nor --api-key provided; the CRM portal will "
            "reject unauthenticated requests on the admin-gated endpoint.",
            file=sys.stderr,
        )

    report = activate_all(
        crm_url=args.crm_url,
        token=args.token,
        api_key=args.api_key,
        actor=args.actor,
        include_terminal=args.include_terminal,
        dry_run=args.dry_run,
        timeout=args.timeout,
    )

    out_path = args.out
    if out_path is None:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out_path = f"card_activation_report_{ts}.json"
    Path(out_path).write_text(json.dumps(report, indent=2, sort_keys=True))

    _summarise(report)
    print(f"Report written: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
