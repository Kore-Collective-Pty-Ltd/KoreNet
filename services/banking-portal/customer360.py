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


def _section(name: str, fn) -> Future:
    """Wrap a single section call in a Future for parallel fan-out."""
    return _executor.submit(fn)


_executor = ThreadPoolExecutor(max_workers=12, thread_name_prefix="c360")


def _collect(name: str, fut: Future) -> Dict[str, Any]:
    try:
        return fut.result(timeout=10)
    except Exception as exc:  # noqa: BLE001
        log.warning("c360_section_failed name=%s err=%s", name, exc)
        return {"status": "error", "section": name, "error": str(exc)[:200]}


def aggregate(kore_id: str, *, correlation_id: str = "") -> Dict[str, Any]:
    """Build the full 360 payload for ``kore_id``.

    Sections marked ``absent`` simply mean that downstream service has
    not yet been brought up in the target cluster. The 360 view degrades
    gracefully but is never lying about availability.
    """
    corr = correlation_id or str(uuid.uuid4())
    args = {"correlation_id": corr, "kore_id": kore_id}

    futures = {
        "accounts": _section(
            "accounts",
            lambda: integration.get(
                "korenet-api", f"/banking/accounts/{kore_id}", **args
            ),
        ),
        "transactions": _section(
            "transactions",
            lambda: integration.get(
                "korenet-api", f"/banking/transactions/{kore_id}", **args
            ),
        ),
        "cards": _section(
            "cards",
            lambda: integration.get("korenet-api", f"/banking/cards/{kore_id}", **args),
        ),
        "fx": _section(
            "fx", lambda: integration.get("korenet-api", "/fx/rates", **args)
        ),
        "currencies": _section(
            "currencies", lambda: integration.get("korenet-api", "/currencies", **args)
        ),
        "rails": _section(
            "rails", lambda: integration.get("korenet-api", "/payment-rails", **args)
        ),
        "ncd": _section(
            "ncd",
            lambda: integration.get(
                "ncd-portal", f"/api/instruments?owner={kore_id}", **args
            ),
        ),
        "ledger_balkc": _section(
            "ledger_balkc",
            lambda: integration.get("korenet-api", f"/ledger/balkc/{kore_id}", **args),
        ),
        "ledger_kore": _section(
            "ledger_kore",
            lambda: integration.get("kore-ledger", f"/ledger/{kore_id}", **args),
        ),
        "oracle": _section(
            "oracle", lambda: integration.get("kore-oracle", f"/jpm/{kore_id}", **args)
        ),
        "vault": _section(
            "vault",
            lambda: integration.get("korenet-api", f"/vault/links/{kore_id}", **args),
        ),
        "courtesy_deposits": _section(
            "courtesy_deposits",
            lambda: integration.get(
                "korenet-api", f"/courtesy-deposits/{kore_id}", **args
            ),
        ),
        "kyc": _section(
            "kyc", lambda: integration.get("kore-id", f"/kyc/{kore_id}", **args)
        ),
        "crm": _section(
            "crm",
            lambda: integration.get("crm-portal", f"/api/customer/{kore_id}", **args),
        ),
        "tickets": _section(
            "tickets",
            lambda: integration.get(
                "crm-portal", f"/api/tickets?kore_id={kore_id}", **args
            ),
        ),
        "uetr": _section(
            "uetr",
            lambda: integration.get("kore-mesh", f"/uetr/by-kore-id/{kore_id}", **args),
        ),
        "uv": _section(
            "uv", lambda: integration.get("sentinel", f"/uv/state/{kore_id}", **args)
        ),
        "mass": _section(
            "mass", lambda: integration.get("mass", f"/overlay/{kore_id}", **args)
        ),
        "sentinel_events": _section(
            "sentinel_events",
            lambda: integration.get(
                "sentinel", f"/events?kore_id={kore_id}&limit=25", **args
            ),
        ),
        "gbcc": _section(
            "gbcc", lambda: integration.get("gbcc", f"/risk/{kore_id}", **args)
        ),
        "treasury": _section(
            "treasury",
            lambda: integration.get("kore-treasury", f"/position/{kore_id}", **args),
        ),
        "compliance": _section(
            "compliance",
            lambda: integration.get("kore-compliance", f"/status/{kore_id}", **args),
        ),
        "router": _section(
            "router",
            lambda: integration.get("kore-router", f"/corridors/{kore_id}", **args),
        ),
        "bridge": _section(
            "bridge",
            lambda: integration.get("kore-bridge", f"/positions/{kore_id}", **args),
        ),
        "settlement": _section(
            "settlement",
            lambda: integration.get("kore-settlement", f"/state/{kore_id}", **args),
        ),
        "card_token_vault": _section(
            "card_token_vault",
            lambda: integration.get("card-token-vault", f"/tokens/{kore_id}", **args),
        ),
        "exchange": _section(
            "exchange",
            lambda: integration.get("exchange", f"/positions/{kore_id}", **args),
        ),
        "dex": _section(
            "dex", lambda: integration.get("dex", f"/positions/{kore_id}", **args)
        ),
        "cryptohost": _section(
            "cryptohost",
            lambda: integration.get("cryptohost", f"/wallets/{kore_id}", **args),
        ),
        "bonds": _section(
            "bonds", lambda: integration.get("bonds", f"/holdings/{kore_id}", **args)
        ),
        "stablecoins": _section(
            "stablecoins",
            lambda: integration.get("stablecoins", f"/holdings/{kore_id}", **args),
        ),
        "loans": _section(
            "loans", lambda: integration.get("loans", f"/positions/{kore_id}", **args)
        ),
        "smart_contracts": _section(
            "smart_contracts",
            lambda: integration.get("smart-contracts", f"/active/{kore_id}", **args),
        ),
    }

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


@bp.route("/<kore_id>", methods=["GET"])
def get_360(kore_id: str):
    """Return the full 360 payload as JSON."""
    corr = request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())
    return jsonify(aggregate(kore_id, correlation_id=corr))


@bp.route("/<kore_id>/section/<name>", methods=["GET"])
def get_360_section(kore_id: str, name: str):
    """Re-fetch a single section — used for live tile refresh."""
    corr = request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())
    full = aggregate(kore_id, correlation_id=corr)
    section = full["sections"].get(name)
    if section is None:
        return (
            jsonify(
                {"error": "unknown section", "available": list(full["sections"].keys())}
            ),
            404,
        )
    return jsonify(
        {"kore_id": kore_id, "section": name, "data": section, "correlation_id": corr}
    )


__all__ = ["bp", "aggregate"]
