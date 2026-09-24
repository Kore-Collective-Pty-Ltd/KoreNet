"""
KoreNet Banking Portal — Customer 360
=====================================

Unified ``customer_kore_id``-keyed view assembling, in a single response,
every downstream signal the operator needs for customer servicing:

  accounts, balances, transactions, cards, FX, corridors, KYC/AML,
  sovereign vault links, courtesy deposits, NCD positions, ticket
  history, ledger entries, UETR registry, UV pipeline state, MASS
  surveillance overlay, CRM relationship-manager record.

Each section is fetched in parallel against its owning service via
``integration_registry``. Failures are confined to their section so a
slow MASS service can't take down the dashboard.
"""

from __future__ import annotations

import logging
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any, Dict

from flask import Blueprint, jsonify, request
from integration_registry import integration
from sovereign_stack import CURRENCIES, audit_anchor, enforce_omega_full

log = logging.getLogger("banking-portal.360")

bp = Blueprint("customer360", __name__, url_prefix="/api/360")


_executor = ThreadPoolExecutor(max_workers=12, thread_name_prefix="c360")


def _collect(name: str, fut: Future) -> Dict[str, Any]:
    try:
        return fut.result(timeout=10)
    except Exception as exc:  # noqa: BLE001
        log.warning("c360_section_failed name=%s err=%s", name, exc)
        return {"status": "error", "section": name, "error": str(exc)[:200]}


def _section_callables(kore_id: str, args: Dict[str, Any]) -> Dict[str, Any]:
    """Return the static section name → fetch-callable map for ``kore_id``.

    Pulled out so single-section refresh can reuse the same definitions
    without fanning out to every other service.
    """
    return {
        "accounts": lambda: integration.get(
            "korenet-api", f"/banking/accounts/{kore_id}", **args
        ),
        "transactions": lambda: integration.get(
            "korenet-api", f"/banking/transactions/{kore_id}", **args
        ),
        "cards": lambda: integration.get(
            "korenet-api", f"/banking/cards/{kore_id}", **args
        ),
        "fx": lambda: integration.get("korenet-api", "/fx/rates", **args),
        "currencies": lambda: integration.get("korenet-api", "/currencies", **args),
        "rails": lambda: integration.get("korenet-api", "/payment-rails", **args),
        "ncd": lambda: integration.get(
            "ncd-portal", f"/api/instruments?owner={kore_id}", **args
        ),
        "ledger_balkc": lambda: integration.get(
            "korenet-api", f"/ledger/balkc/{kore_id}", **args
        ),
        "ledger_kore": lambda: integration.get(
            "kore-ledger", f"/ledger/{kore_id}", **args
        ),
        "oracle": lambda: integration.get("kore-oracle", f"/jpm/{kore_id}", **args),
        "vault": lambda: integration.get(
            "korenet-api", f"/vault/links/{kore_id}", **args
        ),
        "courtesy_deposits": lambda: integration.get(
            "korenet-api", f"/courtesy-deposits/{kore_id}", **args
        ),
        "kyc": lambda: integration.get("kore-id", f"/kyc/{kore_id}", **args),
        "crm": lambda: integration.get(
            "crm-portal", f"/api/customer/{kore_id}", **args
        ),
        "tickets": lambda: integration.get(
            "crm-portal", f"/api/tickets?kore_id={kore_id}", **args
        ),
        "uetr": lambda: integration.get(
            "kore-mesh", f"/uetr/by-kore-id/{kore_id}", **args
        ),
        "uv": lambda: integration.get("sentinel", f"/uv/state/{kore_id}", **args),
        "mass": lambda: integration.get("mass", f"/overlay/{kore_id}", **args),
        "sentinel_events": lambda: integration.get(
            "sentinel", f"/events?kore_id={kore_id}&limit=25", **args
        ),
        "gbcc": lambda: integration.get("gbcc", f"/risk/{kore_id}", **args),
        "treasury": lambda: integration.get(
            "kore-treasury", f"/position/{kore_id}", **args
        ),
        "compliance": lambda: integration.get(
            "kore-compliance", f"/status/{kore_id}", **args
        ),
        "router": lambda: integration.get(
            "kore-router", f"/corridors/{kore_id}", **args
        ),
        "bridge": lambda: integration.get(
            "kore-bridge", f"/positions/{kore_id}", **args
        ),
        "settlement": lambda: integration.get(
            "kore-settlement", f"/state/{kore_id}", **args
        ),
        "card_token_vault": lambda: integration.get(
            "card-token-vault", f"/tokens/{kore_id}", **args
        ),
        "exchange": lambda: integration.get(
            "exchange", f"/positions/{kore_id}", **args
        ),
        "dex": lambda: integration.get("dex", f"/positions/{kore_id}", **args),
        "cryptohost": lambda: integration.get(
            "cryptohost", f"/wallets/{kore_id}", **args
        ),
        "bonds": lambda: integration.get("bonds", f"/holdings/{kore_id}", **args),
        "stablecoins": lambda: integration.get(
            "stablecoins", f"/holdings/{kore_id}", **args
        ),
        "loans": lambda: integration.get("loans", f"/positions/{kore_id}", **args),
        "smart_contracts": lambda: integration.get(
            "smart-contracts", f"/active/{kore_id}", **args
        ),
    }


SECTION_NAMES = (
    "accounts",
    "transactions",
    "cards",
    "fx",
    "currencies",
    "rails",
    "ncd",
    "ledger_balkc",
    "ledger_kore",
    "oracle",
    "vault",
    "courtesy_deposits",
    "kyc",
    "crm",
    "tickets",
    "uetr",
    "uv",
    "mass",
    "sentinel_events",
    "gbcc",
    "treasury",
    "compliance",
    "router",
    "bridge",
    "settlement",
    "card_token_vault",
    "exchange",
    "dex",
    "cryptohost",
    "bonds",
    "stablecoins",
    "loans",
    "smart_contracts",
)


def aggregate(kore_id: str, *, correlation_id: str = "") -> Dict[str, Any]:
    """Build the full 360 payload for ``kore_id``.

    Sections marked ``absent`` simply mean that downstream service has
    not yet been brought up in the target cluster. The 360 view degrades
    gracefully but is never lying about availability.
    """
    corr = correlation_id or str(uuid.uuid4())
    args = {"correlation_id": corr, "kore_id": kore_id}
    callables = _section_callables(kore_id, args)
    futures = {name: _executor.submit(fn) for name, fn in callables.items()}
    sections = {name: _collect(name, fut) for name, fut in futures.items()}
    payload = {
        "kore_id": kore_id,
        "correlation_id": corr,
        "currencies": list(CURRENCIES),
        "sections": sections,
    }
    audit_anchor.write(
        "customer360_view",
        {"kore_id": kore_id, "sections": list(sections.keys())},
        correlation_id=corr,
        kore_id=kore_id,
    )
    return payload


def fetch_section(
    kore_id: str, name: str, *, correlation_id: str = ""
) -> Dict[str, Any]:
    """Fetch a single section without fanning out to every other service."""
    corr = correlation_id or str(uuid.uuid4())
    args = {"correlation_id": corr, "kore_id": kore_id}
    callables = _section_callables(kore_id, args)
    if name not in callables:
        return {
            "status": "error",
            "section": name,
            "error": "unknown section",
            "available": list(callables.keys()),
        }
    fut = _executor.submit(callables[name])
    return _collect(name, fut)


@bp.route("/<kore_id>", methods=["GET"])
@enforce_omega_full("LICK")
def get_360(kore_id: str):
    """Return the full 360 payload as JSON."""
    corr = request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())
    return jsonify(aggregate(kore_id, correlation_id=corr))


@bp.route("/<kore_id>/section/<name>", methods=["GET"])
@enforce_omega_full("LICK")
def get_360_section(kore_id: str, name: str):
    """Re-fetch a single section — used for live tile refresh."""
    corr = request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())
    if name not in SECTION_NAMES:
        return (
            jsonify({"error": "unknown section", "available": list(SECTION_NAMES)}),
            404,
        )
    data = fetch_section(kore_id, name, correlation_id=corr)
    return jsonify(
        {"kore_id": kore_id, "section": name, "data": data, "correlation_id": corr}
    )


__all__ = ["bp", "aggregate"]
