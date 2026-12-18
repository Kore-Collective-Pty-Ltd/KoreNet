"""Instrument monetisation and treasury placement.

These are the two legs the control panel found missing from the
 trading -> NCD -> crypto/cash -> treasury chain. They are visible for
 capability discovery, but every mutation fails closed until a reviewed executable
 runbook is registered.

Design constraint that shapes both endpoints: an instrument cannot be monetised
into existence. Monetisation is always *against a counterparty* who provides the
funds -- by sale, by pledge/advance, or by repo -- so this records a monetisation
instruction and the terms agreed with that counterparty. It does NOT credit a
balance and does NOT mark anything settled.

Proceeds become real only when a settlement reference issued by that counterparty
is captured (`confirm`). Treasury placement then refuses any monetisation that is
not CONFIRMED, so an unconfirmed instruction can never inflate
crm_treasuries.available_balance.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Callable

from flask import jsonify, request

from korenet_auth import require_role

DDL = """
CREATE TABLE IF NOT EXISTS crm_instrument_monetisations (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    monetisation_ref      TEXT UNIQUE DEFAULT 'MON-' || gen_random_uuid()::text,
    instrument_id         TEXT NOT NULL,
    method                TEXT NOT NULL,          -- SALE | PLEDGE | REPO
    counterparty_name     TEXT NOT NULL,
    counterparty_bic      TEXT,
    proceeds_amount       NUMERIC(24,8) NOT NULL,
    proceeds_currency     TEXT NOT NULL,
    status                TEXT NOT NULL DEFAULT 'PENDING',  -- PENDING | CONFIRMED | REJECTED
    settlement_reference  TEXT,                   -- issued by the counterparty, never by us
    confirmed_at          TIMESTAMPTZ,
    placed_treasury_id    TEXT,
    placed_at             TIMESTAMPTZ,
    metadata              JSONB DEFAULT '{}',
    created_at            TIMESTAMPTZ DEFAULT NOW(),
    created_by            TEXT
);
CREATE INDEX IF NOT EXISTS crm_monetisation_instrument_ix
    ON crm_instrument_monetisations (instrument_id);
CREATE INDEX IF NOT EXISTS crm_monetisation_status_ix
    ON crm_instrument_monetisations (status);
"""

MONETISATION_ROLES = ("admin", "superadmin", "crm_admin", "service")


def _runbook_required(operation: str):
    return (
        jsonify(
            {
                "success": False,
                "error": "RUNBOOK_REQUIRED",
                "operation": operation,
                "detail": "No executable runbook is registered for this financial state change. "
                "Direct execution is refused; confirmation phrase, PNR preflight, "
                "signed approval and rollback verification are required.",
            }
        ),
        403,
    )


def register_monetisation(
    app,
    run_async: Callable,
    acquire: Callable,
) -> None:
    """Register monetisation + placement.

    `acquire` returns an async context manager yielding a connection, matching
    the pool usage already in app.py.
    """

    def _init() -> None:
        async def _q():
            async with acquire() as conn:
                for stmt in filter(None, (s.strip() for s in DDL.split(";"))):
                    await conn.execute(stmt)

        run_async(_q())

    # The pool initialises lazily in a background thread, so the schema is
    # created on first use rather than at registration.
    _schema_ready = {"done": False}

    def _ensure_schema() -> None:
        if _schema_ready["done"]:
            return
        _init()
        _schema_ready["done"] = True

    # ── Monetise ────────────────────────────────────────────────────────────
    @app.route("/api/instruments/<instrument_id>/monetise", methods=["POST"])
    @require_role(*MONETISATION_ROLES)
    def api_instrument_monetise(instrument_id: str):
        return _runbook_required("instrument-monetisation")

    # ── Confirm (counterparty settlement reference) ─────────────────────────
    @app.route("/api/instruments/monetisations/<ref>/confirm", methods=["POST"])
    @require_role(*MONETISATION_ROLES)
    def api_monetisation_confirm(ref: str):
        return _runbook_required("monetisation-confirmation")

    @app.route("/api/instruments/monetisations", methods=["GET"])
    @require_role(*MONETISATION_ROLES)
    def api_monetisations_list():
        _ensure_schema()
        instrument = request.args.get("instrumentId")

        async def _q():
            async with acquire() as conn:
                if instrument:
                    rows = await conn.fetch(
                        "SELECT * FROM crm_instrument_monetisations "
                        "WHERE instrument_id = $1 ORDER BY created_at DESC LIMIT 500",
                        instrument,
                    )
                else:
                    rows = await conn.fetch(
                        "SELECT * FROM crm_instrument_monetisations "
                        "ORDER BY created_at DESC LIMIT 500"
                    )
                return [dict(r) for r in rows]

        rows = run_async(_q())
        for r in rows:
            for k, v in list(r.items()):
                if isinstance(v, Decimal):
                    r[k] = str(v)
        return jsonify({"monetisations": rows, "count": len(rows)})

    # ── Treasury placement ──────────────────────────────────────────────────
    @app.route("/api/treasuries/<treasury_id>/place", methods=["POST"])
    @require_role(*MONETISATION_ROLES)
    def api_treasury_place(treasury_id: str):
        return _runbook_required("treasury-placement")
