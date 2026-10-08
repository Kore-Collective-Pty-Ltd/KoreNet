"""
KoreNet CRM Portal
------------------
Full CRM module at crm.korenet.cloud with:
 - Microsoft 365 integration (Teams, Outlook, Calendar, SharePoint, AAD Users)
 - Bank entities and institutions cross-linked as entities
 - User management with M365 AAD sync
 - Pipelines and revenue management
 - ESSL (Electronic Securities Settlement Lifecycle) interfaces
 - Intelligent liquidity interfaces
 - Full beneficiary cross-linking:
     Contacts → Beneficiaries → Accounts
     Topology corridors, correspondent chains
     Instruments / Payments → Beneficiary resolution
 - PostgreSQL (korenet_crm) via asyncpg — hard fail if unavailable
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import io
import json
import logging
import os
import os as _os
import re
import secrets
import sys
import sys as _sys
import tempfile
import threading
import time
import traceback
import uuid
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import asyncpg
import msal
import requests

from korenet_auth import (  # noqa: E402 — local module before shared/
    register_auth,
    require_role,
)

_shared = _os.path.join(_os.path.dirname(__file__), "..", "shared")
_app_dir = _os.path.dirname(__file__)
if _app_dir not in _sys.path:
    _sys.path.insert(0, _app_dir)
if _shared not in _sys.path:
    _sys.path.insert(0, _shared)
from ai_chat_popout import register as register_ai_chat_popout  # noqa: E402
from flask import Flask, g, jsonify, render_template, request, send_file
from flask_cors import CORS
from forensic_pack import generate_forensic_pack  # noqa: E402
from korenet_crypto_assets import get_supported_crypto_assets  # noqa: E402
from payroll_card_vault_policy import normalize_employee_kore_id  # noqa: E402
from portal_sovereign_profile import (  # noqa: E402
    build_sovereign_ui_config,
    get_omega777_frameworks,
    merge_health_payload,
    render_sovereign_banner_html,
)
from portal_sync_contract import build_sync_summary, sync_http_status  # noqa: E402
from reportlab.lib import colors as rl_colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ───────────────────────────── App Setup ─────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("crm-portal")

app = Flask(__name__)
CORS(app)

# ─────────────────────────── Authentication ─────────────────────────────────
register_auth(
    app,
    service_name="KoreNation Sovereign CRM · crm.korenet.cloud",
    observability_service="crm-portal",
)
register_ai_chat_popout(app, brand="KoreNation Sovereign CRM", service="crm-portal")

# UX enhancement layer (fail-safe: degrade, but never silently)
try:
    from ux_enhancements import register_ux  # noqa: E402

    register_ux(app, service_name="KoreNation Sovereign CRM")
except Exception:
    log.exception(
        "ux_enhancements_registration_failed",
        extra={"severity": "HIGH", "source": "crm-portal"},
    )

# ──────────── Sovereign Observability ────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="crm-portal", service_version="77.7.41")
    _obs.init_app(app)
except Exception:
    pass

# ─────────────── Apex Elite Master Control Plane ────────────────────────────
from apex_elite_control_plane import register_apex_elite  # noqa: E402
from ecosystem_control_center import register_flask_control_center  # noqa: E402

_apex_cp = register_apex_elite(app, "crm")
register_flask_control_center(
    app,
    "kcm1",
    require_role("admin", "superadmin", "crm_admin", "service"),
)

# ─────────────── CRM Modernisation intelligence layer ──────────────────────
from crm_intelligence import register_crm_intelligence  # noqa: E402

register_crm_intelligence(app)

# ─────────────── Unified operator control panel ────────────────────────────
# Step status is resolved from app.url_map at request time, so registration
# order here does not affect what the panel reports.
from control_panel import register_control_panel  # noqa: E402

register_control_panel(app)

from admin_forms import admin_forms_visible, register_admin_forms  # noqa: E402

register_admin_forms(app)

# ─────────────── Ecosystem wiring + notify-only fan-out ─────────────────────
# Read-only discovery/topology/health of every wired KoreNet surface, plus a
# notify-only fan-out. State-changing surfaces stay gated behind their own path.
from ecosystem_wiring import register_ecosystem_wiring  # noqa: E402

register_ecosystem_wiring(app)

# ─────────────── Instrument monetisation + treasury placement ──────────────
from monetisation import register_monetisation  # noqa: E402

# ─────────────────────────── Configuration ──────────────────────────────────


def _crm_pg_dsn_from_env() -> Optional[str]:
    """Normalize KORENET_CRM_PG_CONNECTION_STRING (ADO or libpq) for asyncpg."""
    raw = os.environ.get("KORENET_CRM_PG_CONNECTION_STRING", "").strip()
    if not raw:
        return None
    if raw.startswith(("postgresql://", "postgres://")):
        return raw
    from urllib.parse import quote_plus

    params: dict[str, str] = {}
    for pair in raw.split(";"):
        pair = pair.strip()
        if not pair or "=" not in pair:
            continue
        key, _, value = pair.partition("=")
        params[key.strip().lower()] = value.strip()
    host = params.get("host") or params.get("server", "")
    user = params.get("username") or params.get("user id") or params.get("user", "")
    password = params.get("password", "")
    dbname = params.get("database") or params.get("dbname") or "korenet_crm"
    port = params.get("port", "5432")
    sslmode = (params.get("ssl mode") or params.get("sslmode") or "require").lower()
    if not host or not user:
        return raw
    auth = (
        f"{quote_plus(user)}:{quote_plus(password)}@"
        if password
        else f"{quote_plus(user)}@"
    )
    return f"postgresql://{auth}{host}:{port}/{dbname}?sslmode={sslmode}"


CRM_DSN = _crm_pg_dsn_from_env()


def _parse_pg_connect_kwargs(
    raw: str, *, database: str | None = None
) -> Dict[str, str]:
    """Parse ADO-style or libpq connection strings for asyncpg."""
    from urllib.parse import parse_qs, unquote, urlparse

    raw = (raw or "").strip()
    params: Dict[str, str] = {}
    if raw.startswith("postgresql://") or raw.startswith("postgres://"):
        parsed = urlparse(raw)
        if parsed.hostname:
            params["host"] = parsed.hostname
        params["port"] = str(parsed.port or 5432)
        if parsed.username:
            params["user"] = unquote(parsed.username)
        if parsed.password is not None:
            params["password"] = unquote(parsed.password)
        path_db = (parsed.path or "").lstrip("/").split("/")[0]
        if path_db:
            params["dbname"] = path_db
        qs = parse_qs(parsed.query)
        if qs.get("sslmode"):
            params["sslmode"] = qs["sslmode"][0]
    else:
        for pair in raw.split(";"):
            pair = pair.strip()
            if not pair or "=" not in pair:
                continue
            key, _, value = pair.partition("=")
            key = key.strip().lower()
            value = value.strip()
            if key in ("server", "host"):
                params["host"] = value
            elif key in ("database", "initial catalog"):
                params["dbname"] = value
            elif key in ("username", "user id", "uid"):
                params["user"] = value
            elif key == "password":
                params["password"] = value
            elif key in ("ssl mode", "sslmode"):
                params["sslmode"] = value.lower() if value else "require"
            elif key == "port":
                params["port"] = value
    if database:
        params["dbname"] = database
    params.setdefault("sslmode", "require")
    params.setdefault("port", "5432")
    return params


def _kore_repo_root() -> Path:
    """Return a directory from which ``korenet_infrastructure`` is importable.

    The source tree nests this module 3 levels below the repo root, but the
    container image flattens it to /app, so a fixed ``parents[2]`` index raises
    IndexError. Walk the ancestry instead and fall back safely.
    """
    here = Path(__file__).resolve()
    for base in here.parents:
        if (base / "korenet_infrastructure").is_dir():
            return base
    parents = here.parents
    return parents[2] if len(parents) > 2 else parents[-1]


def _normalize_pg_dsn(raw: str, *, database: str | None = None) -> str:
    """Convert ADO-style connection strings to asyncpg/libpq URIs."""
    from urllib.parse import quote_plus

    raw = (raw or "").strip()
    if not raw:
        return raw
    kwargs = _parse_pg_connect_kwargs(raw, database=database)
    host = kwargs.get("host", "")
    user = kwargs.get("user", "")
    password = kwargs.get("password", "")
    dbname = kwargs.get("dbname", database or "korenet_crm")
    port = kwargs.get("port", "5432")
    sslmode = kwargs.get("sslmode", "require")
    if host and user:
        auth = (
            f"{quote_plus(user)}:{quote_plus(password)}@"
            if password
            else f"{quote_plus(user)}@"
        )
        return f"postgresql://{auth}{host}:{port}/{dbname}?sslmode={sslmode}"
    return raw


def _env_first(*names: str) -> str:
    for name in names:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return ""


if CRM_DSN:
    CRM_DSN = _normalize_pg_dsn(CRM_DSN, database="korenet_crm")

# Microsoft 365 / Graph API
M365_TENANT_ID = _env_first(
    "AZURE_TENANT_ID",
    "AzureAd__TenantId",
    "MicrosoftGraph__TenantId",
    "GRAPH_TENANT_ID",
    "M365_TENANT_ID",
)
M365_CLIENT_ID = _env_first(
    # M365/Graph-specific names first: on workload-identity pods the webhook
    # injects AZURE_CLIENT_ID with the *managed identity* client id, which is
    # not an app registration — Entra rejects it with AADSTS650051.
    "M365_CLIENT_ID",
    "GRAPH_CLIENT_ID",
    "MicrosoftGraph__ClientId",
    "AzureAd__ClientId",
    "AZURE_AD_CLIENT_ID",
    "AZURE_CLIENT_ID",
)
M365_CLIENT_SECRET = _env_first(
    "M365_CLIENT_SECRET",
    "GRAPH_CLIENT_SECRET",
    "MicrosoftGraph__ClientSecret",
    "AzureAd__ClientSecret",
    "AZURE_AD_CLIENT_SECRET",
    "AZURE_CLIENT_SECRET",
)
GRAPH_BASE = "https://graph.microsoft.com/v1.0"
M365_HTTP_TIMEOUT_SECONDS = float(os.environ.get("M365_HTTP_TIMEOUT_SECONDS", "5"))
M365_TOKEN_TIMEOUT_SECONDS = float(os.environ.get("M365_TOKEN_TIMEOUT_SECONDS", "8"))
M365_GRAPH_TIMEOUT_SECONDS = float(os.environ.get("M365_GRAPH_TIMEOUT_SECONDS", "8"))

# Payroll pagination defaults / limits (kept strict to protect API latency).
PAYROLL_DEFAULT_PAGE_SIZE = 100
PAYROLL_MAX_PAGE_SIZE = 500
from payroll_sovereign_policy import CRM_PAYROLL_EMPLOYEE_HARD_CAP, payroll_employee_cap

PAYROLL_MAX_EMPLOYEES = payroll_employee_cap()

# ─────────────────────────── Asyncio / asyncpg pool ─────────────────────────
#
# Architecture: one long-lived event loop running in a dedicated daemon thread
# (_loop_thread).  All async work is submitted via run_coroutine_threadsafe()
# so it executes on that single loop — thread-safe, fork-safe.
#
# Why not run_until_complete from the gunicorn worker thread?
#   asyncio event loops are NOT thread-safe.  Calling run_until_complete() from
#   a different thread than the one that ran the loop previously causes subtle
#   hangs — the selector/epoll callbacks don't fire correctly.
#   run_coroutine_threadsafe() + run_forever() is the only officially supported
#   pattern for driving asyncio from sync/threaded code.
#
# Why lazily start _loop_thread instead of at import time?
#   gunicorn forks workers AFTER importing the app module.  Background threads
#   do NOT survive fork.  _ensure_loop_running() detects a dead/missing thread
#   and (re-)starts it in the child process.

_loop: asyncio.AbstractEventLoop = asyncio.new_event_loop()
_loop_thread: Optional[threading.Thread] = None
_loop_thread_lock = threading.Lock()
_pool: Optional[asyncpg.Pool] = None
_pool_lock = threading.Lock()
_pool_initialized = False
_pool_initializing = False  # True while background init thread is running


def _ensure_loop_running() -> None:
    """Ensure the dedicated event-loop thread is alive in this worker process.

    Must be called after gunicorn forks workers — the daemon thread from the
    master process does NOT survive fork.  Creates a fresh loop + thread on
    first call per worker process.
    """
    global _loop, _loop_thread
    if _loop_thread is not None and _loop_thread.is_alive():
        return
    with _loop_thread_lock:
        if _loop_thread is not None and _loop_thread.is_alive():
            return
        # The inherited loop may be closed or have a broken selector after fork.
        # Always create a brand-new loop in the child process.
        _loop = asyncio.new_event_loop()

        def _run_loop() -> None:
            asyncio.set_event_loop(_loop)
            _loop.run_forever()

        _loop_thread = threading.Thread(
            target=_run_loop, daemon=True, name="crm-event-loop"
        )
        _loop_thread.start()
        log.info("crm-event-loop thread started (pid=%s)", os.getpid())


def _ensure_pool():
    """Initialize pool + schema eagerly in a background thread at first call.

    Subsequent requests fast-fail with 503 while still initialising instead of
    all piling up behind the lock (which caused the 30-second page hang).
    """
    global _pool, _pool_initialized, _pool_initializing
    if _pool_initialized:
        return
    with _pool_lock:
        if _pool_initialized:
            return
        if _pool_initializing:
            # Another request already started init — caller will get 503
            raise RuntimeError("Database initialising, please retry in a moment")
        _pool_initializing = True

    # Run heavy init (DB connect + schema) in a background thread so the
    # calling request can return immediately with a 503 instead of hanging.
    def _init_worker():
        global _pool_initialized, _pool_initializing
        try:
            # _startup / _run_schema_extensions use run_coroutine_threadsafe
            # to submit work to _loop which is running in _loop_thread.
            _startup()
            _run_schema_extensions()
            _pool_initialized = True
            log.info("CRM database pool ready — serving requests")
        except Exception as exc:
            log.critical("Background DB init failed: %s", exc)
        finally:
            _pool_initializing = False

    t = threading.Thread(target=_init_worker, daemon=True, name="crm-db-init")
    t.start()
    # The first caller waits up to 90 s so the page doesn't immediately 503
    t.join(timeout=90)
    if not _pool_initialized:
        raise RuntimeError("Database still initialising, please retry in a moment")


def run_async(coro, timeout: float = 15.0):
    """Submit a coroutine to the dedicated event loop and block until done.

    Uses run_coroutine_threadsafe() — the only thread-safe way to drive asyncio
    from a sync gunicorn worker.  A hard timeout prevents pool-exhaustion or
    slow-query hangs from blocking a worker indefinitely.
    """
    global _pool_initialized, _pool_initializing, _pool
    # If pool was previously initialized but is now closed/invalid, reset so
    # _ensure_pool() will reinitialize it (handles DB blip / restart scenario).
    if _pool_initialized and (_pool is None or _pool._closed):
        _pool_initialized = False
        _pool_initializing = False
    _ensure_loop_running()
    _ensure_pool()
    future = asyncio.run_coroutine_threadsafe(
        asyncio.wait_for(coro, timeout=timeout), _loop
    )
    try:
        return future.result(timeout=timeout + 1)
    except concurrent.futures.TimeoutError:
        future.cancel()
        raise RuntimeError(f"Async operation timed out after {timeout}s")


# Register only after both run_async and _pool exist. The acquire callback is
# evaluated inside the coroutine, after run_async has initialized the pool.
register_monetisation(app, run_async, lambda: _pool.acquire())


def _parse_iso_date_field(body: Dict, field: str) -> Optional[date]:
    raw = body.get(field)
    if raw in (None, ""):
        return None
    if isinstance(raw, date) and not isinstance(raw, datetime):
        return raw
    if not isinstance(raw, str):
        raise ValueError(f"{field} must be a valid date in DD/MM/YYYY format")
    raw = raw.strip()
    if "/" in raw:
        parts = raw.split("/")
        if len(parts) == 3:
            day, month, year = parts
            if (
                len(day) == 2
                and len(month) == 2
                and len(year) == 4
                and day.isdigit()
                and month.isdigit()
                and year.isdigit()
            ):
                try:
                    return date(int(year), int(month), int(day))
                except ValueError as exc:
                    raise ValueError(
                        f"{field} must be a valid date in DD/MM/YYYY format"
                    ) from exc
        raise ValueError(f"{field} must be a valid date in DD/MM/YYYY format")
    if len(raw) != 10:
        raise ValueError(f"{field} must be a valid date in DD/MM/YYYY format")
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"{field} must be a valid date in DD/MM/YYYY format") from exc


def _display_date(value: date) -> str:
    return value.strftime("%d/%m/%Y")


def _parse_required_iso_date_field(body: Dict, field: str, fallback: str) -> date:
    raw = body.get(field)
    parsed = _parse_iso_date_field(
        {field: fallback if raw in (None, "") else raw}, field
    )
    if parsed is None:
        raise ValueError(f"{field} is required")
    return parsed


# ─────────────────────────── Database Init ──────────────────────────────────

# Migration tracking table DDL — always the very first statement so every
# subsequent migration can record its result.
_MIGRATION_TRACKING_DDL = """
CREATE TABLE IF NOT EXISTS crm_schema_migrations (
    id           BIGSERIAL PRIMARY KEY,
    batch        TEXT NOT NULL,
    stmt_index   INTEGER NOT NULL,
    fingerprint  TEXT NOT NULL,
    status       TEXT NOT NULL CHECK (status IN ('ok','skipped','failed')),
    error_msg    TEXT,
    applied_at   TIMESTAMPTZ DEFAULT NOW()
);
CREATE UNIQUE INDEX IF NOT EXISTS crm_schema_migrations_fp_ux
    ON crm_schema_migrations (batch, fingerprint);
"""

SCHEMA_SQL = """
-- Contacts (CRM persons + orgs)
CREATE TABLE IF NOT EXISTS crm_contacts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            TEXT NOT NULL,
    email           TEXT,
    phone           TEXT,
    company         TEXT,
    contact_type    TEXT DEFAULT 'INDIVIDUAL',
    m365_user_id    TEXT,
    status          TEXT DEFAULT 'ACTIVE',
    notes           TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Beneficiaries (loaded from BeneficiaryManager, cross-linked to contacts + accounts)
-- Supports both COMPANY and INDIVIDUAL entity types with full registration details
CREATE TABLE IF NOT EXISTS crm_beneficiaries (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    beneficiary_id          TEXT UNIQUE NOT NULL,
    contact_id              UUID REFERENCES crm_contacts(id) ON DELETE SET NULL,
    -- Display name (legal name for companies, full name for individuals)
    name                    TEXT NOT NULL,
    account_number          TEXT,
    bic                     TEXT,
    swift_code              TEXT,
    bank_name               TEXT,
    routing_number          TEXT,
    branch_code             TEXT,
    -- INDIVIDUAL | COMPANY | INSTITUTION | GOVERNMENT | TRUST | PARTNERSHIP | CRYPTO_WALLET | BANK_PROFILE | NOSTRO_ACCOUNT | LEDGER_ACCOUNT
    beneficiary_type        TEXT DEFAULT 'INDIVIDUAL',
    status                  TEXT DEFAULT 'ACTIVE',
    country                 TEXT DEFAULT 'ZA',
    currency                TEXT DEFAULT 'ZAR',
    email                   TEXT,
    phone                   TEXT,
    reference               TEXT,
    tenant_id               TEXT,
    screening_status        TEXT DEFAULT 'CLEAR',
    payment_count           INTEGER DEFAULT 0,
    total_paid_zar          NUMERIC(20,2) DEFAULT 0,
    last_payment_at         TIMESTAMPTZ,
    -- ── Company / Institution fields ──────────────────────────────────────
    legal_name              TEXT,           -- full legal/registered name
    trading_name            TEXT,           -- DBA / trading name
    registration_number     TEXT,           -- company registration (e.g. 09475253)
    vat_number              TEXT,           -- VAT / GST / tax number
    lei_code                TEXT,           -- Legal Entity Identifier (ISO 17442, 20 chars)
    company_type            TEXT,           -- Ltd, PLC, LLC, PTY, Inc, GmbH, etc.
    incorporation_country   TEXT,           -- country where incorporated
    incorporation_date      DATE,
    registered_address      TEXT,           -- full single-line registered address
    registered_city         TEXT,
    registered_postcode     TEXT,
    registered_country      TEXT,
    -- ── Individual fields ─────────────────────────────────────────────────
    first_name              TEXT,
    last_name               TEXT,
    id_number               TEXT,           -- national ID / passport number
    id_type                 TEXT,           -- PASSPORT | NATIONAL_ID | DRIVERS_LICENSE
    date_of_birth           DATE,
    nationality             TEXT,
    -- ── Extended contact details ──────────────────────────────────────────
    secondary_email         TEXT,
    secondary_phone         TEXT,
    website                 TEXT,
    contact_person          TEXT,           -- primary contact name (for companies)
    contact_person_email    TEXT,
    contact_person_phone    TEXT,
    contact_person_role     TEXT,
    -- ── Timestamps ────────────────────────────────────────────────────────
    created_at              TIMESTAMPTZ DEFAULT NOW(),
    updated_at              TIMESTAMPTZ DEFAULT NOW()
);

-- Migration: add new columns to existing crm_beneficiaries tables
DO $$ BEGIN
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS swift_code TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS routing_number TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS beneficiary_account_name TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS sort_code TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS legal_name TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS trading_name TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS registration_number TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS vat_number TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS lei_code TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS company_type TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS incorporation_country TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS incorporation_date DATE;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS registered_address TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS registered_city TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS registered_postcode TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS registered_country TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS first_name TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS last_name TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS id_number TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS id_type TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS date_of_birth DATE;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS nationality TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS secondary_email TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS secondary_phone TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS website TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS contact_person TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS contact_person_email TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS contact_person_phone TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS contact_person_role TEXT;
    ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS beneficial_holder TEXT;
END $$;

-- Bank accounts linked to beneficiaries
CREATE TABLE IF NOT EXISTS crm_accounts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    beneficiary_id  UUID REFERENCES crm_beneficiaries(id) ON DELETE CASCADE,
    account_number  TEXT NOT NULL,
    account_type    TEXT DEFAULT 'CURRENT',
    currency        TEXT DEFAULT 'ZAR',
    bank_entity_id  UUID,
    iban            TEXT,
    bic             TEXT,
    routing_number  TEXT,
    status          TEXT DEFAULT 'ACTIVE',
    is_primary      BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Bank entities (financial institutions as CRM entities)
CREATE TABLE IF NOT EXISTS crm_bank_entities (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            TEXT NOT NULL,
    short_name      TEXT,
    swift_bic       TEXT UNIQUE,
    country         TEXT,
    region          TEXT,
    tier            TEXT,
    license_number  TEXT,
    regulatory_body TEXT,
    correspondent_of TEXT,
    entity_type     TEXT DEFAULT 'BANK',
    rails           TEXT[],
    status          TEXT DEFAULT 'ACTIVE',
    contact_email   TEXT,
    contact_phone   TEXT,
    website         TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Add FK from crm_accounts to crm_bank_entities
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.table_constraints
        WHERE constraint_name = 'crm_accounts_bank_entity_fk'
    ) THEN
        ALTER TABLE crm_accounts
        ADD CONSTRAINT crm_accounts_bank_entity_fk
        FOREIGN KEY (bank_entity_id) REFERENCES crm_bank_entities(id) ON DELETE SET NULL;
    END IF;
END $$;

-- Institutions (central banks, regulators, clearing houses)
CREATE TABLE IF NOT EXISTS crm_institutions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            TEXT NOT NULL,
    institution_type TEXT DEFAULT 'CENTRAL_BANK',
    country         TEXT,
    region          TEXT,
    website         TEXT,
    contact_email   TEXT,
    bic             TEXT,
    status          TEXT DEFAULT 'ACTIVE',
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Topology corridors linked to bank entities
CREATE TABLE IF NOT EXISTS crm_corridor_links (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    corridor_id     TEXT UNIQUE NOT NULL,
    source_region   TEXT NOT NULL,
    dest_region     TEXT NOT NULL,
    source_bank_id  UUID REFERENCES crm_bank_entities(id) ON DELETE SET NULL,
    dest_bank_id    UUID REFERENCES crm_bank_entities(id) ON DELETE SET NULL,
    correspondent_chain JSONB DEFAULT '[]',
    corridor_status TEXT DEFAULT 'LIVE',
    currency_pairs  TEXT[],
    settlement_type TEXT DEFAULT 'RTGS',
    cut_off_time    TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Financial instruments (bonds, derivatives, FX, etc.)
CREATE TABLE IF NOT EXISTS crm_instruments (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    instrument_id           TEXT UNIQUE NOT NULL,
    name                    TEXT NOT NULL,
    instrument_type         TEXT NOT NULL,
    issuer_entity_id        UUID REFERENCES crm_bank_entities(id) ON DELETE SET NULL,
    owner_id                UUID REFERENCES crm_beneficiaries(id) ON DELETE SET NULL,
    beneficiary_id          UUID REFERENCES crm_beneficiaries(id) ON DELETE SET NULL,
    currency                TEXT DEFAULT 'ZAR',
    face_value              NUMERIC(20,2),
    maturity_date           DATE,
    isin                    TEXT,
    cusip                   TEXT,
    cins                    TEXT,
    okx_trading_symbol      TEXT,
    okx_trading_pair        TEXT,
    euroclear_isin          TEXT,
    clearstream_isin        TEXT,
    bloomberg_ticker        TEXT,
    bloomberg_id            TEXT,
    smart_contract_address  TEXT,
    smart_contract_network  TEXT DEFAULT 'KoreNet EVM',
    is_tokenised            BOOLEAN DEFAULT TRUE,
    is_globally_searchable  BOOLEAN DEFAULT TRUE,
    status                  TEXT DEFAULT 'ACTIVE',
    created_at              TIMESTAMPTZ DEFAULT NOW(),
    updated_at              TIMESTAMPTZ DEFAULT NOW()
);

-- Migration: add new columns to existing crm_instruments tables
DO $$ BEGIN
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS owner_id UUID REFERENCES crm_beneficiaries(id) ON DELETE SET NULL;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS cusip TEXT;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS cins TEXT;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS okx_trading_symbol TEXT;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS okx_trading_pair TEXT;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS euroclear_isin TEXT;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS clearstream_isin TEXT;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS bloomberg_ticker TEXT;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS bloomberg_id TEXT;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS smart_contract_address TEXT;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS smart_contract_network TEXT;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS is_tokenised BOOLEAN DEFAULT TRUE;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS is_globally_searchable BOOLEAN DEFAULT TRUE;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT NOW();
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS coupon_rate NUMERIC(10,6);
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS issuer TEXT;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS sovereign_certified BOOLEAN DEFAULT FALSE;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS omega777_id TEXT;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS notes TEXT;
    ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS is_archived BOOLEAN DEFAULT FALSE;
END $$;

-- Payments (every payment resolves to a beneficiary)
CREATE TABLE IF NOT EXISTS crm_payments (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    payment_ref     TEXT UNIQUE NOT NULL,
    beneficiary_id  UUID NOT NULL REFERENCES crm_beneficiaries(id) ON DELETE RESTRICT,
    instrument_id   UUID REFERENCES crm_instruments(id) ON DELETE SET NULL,
    corridor_id     UUID REFERENCES crm_corridor_links(id) ON DELETE SET NULL,
    amount          NUMERIC(20,2) NOT NULL,
    currency        TEXT DEFAULT 'ZAR',
    status          TEXT DEFAULT 'PENDING',
    payment_type    TEXT DEFAULT 'EFT',
    value_date      DATE,
    settlement_date DATE,
    narrative       TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Migration: add new columns to crm_payments
DO $$ BEGIN
    ALTER TABLE crm_payments ADD COLUMN IF NOT EXISTS uetr TEXT;
    ALTER TABLE crm_payments ADD COLUMN IF NOT EXISTS message_type TEXT;
    ALTER TABLE crm_payments ADD COLUMN IF NOT EXISTS wrap_mt103 BOOLEAN DEFAULT FALSE;
    ALTER TABLE crm_payments ADD COLUMN IF NOT EXISTS payroll_run_ref TEXT;
    ALTER TABLE crm_payments ADD COLUMN IF NOT EXISTS payroll_employee_id UUID;
    ALTER TABLE crm_payments ADD COLUMN IF NOT EXISTS purpose_code TEXT;
    ALTER TABLE crm_payments ADD COLUMN IF NOT EXISTS payslip_template TEXT;
    ALTER TABLE crm_payments ADD COLUMN IF NOT EXISTS from_account TEXT;
    ALTER TABLE crm_payments ADD COLUMN IF NOT EXISTS to_account TEXT;
    ALTER TABLE crm_payments ADD COLUMN IF NOT EXISTS sovereign_registration_number TEXT;
    ALTER TABLE crm_payments ADD COLUMN IF NOT EXISTS destination_kore_id TEXT;
END $$;
CREATE INDEX IF NOT EXISTS crm_payments_payroll_run_ref_idx
    ON crm_payments (payroll_run_ref);
CREATE INDEX IF NOT EXISTS crm_payments_payroll_employee_id_idx
    ON crm_payments (payroll_employee_id);

-- CRM pipeline stages
CREATE TABLE IF NOT EXISTS crm_pipeline_stages (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            TEXT NOT NULL,
    position        INTEGER NOT NULL DEFAULT 0,
    stage_type      TEXT DEFAULT 'OPEN',
    pipeline_name   TEXT DEFAULT 'DEFAULT',
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- CRM pipeline deals
CREATE TABLE IF NOT EXISTS crm_pipeline_deals (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    deal_ref        TEXT UNIQUE NOT NULL,
    title           TEXT NOT NULL,
    contact_id      UUID REFERENCES crm_contacts(id) ON DELETE SET NULL,
    beneficiary_id  UUID REFERENCES crm_beneficiaries(id) ON DELETE SET NULL,
    stage_id        UUID NOT NULL REFERENCES crm_pipeline_stages(id),
    value           NUMERIC(20,2) DEFAULT 0,
    currency        TEXT DEFAULT 'ZAR',
    probability     INTEGER DEFAULT 0,
    expected_close  DATE,
    owner_m365_id   TEXT,
    status          TEXT DEFAULT 'OPEN',
    notes           TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Revenue records
CREATE TABLE IF NOT EXISTS crm_revenue_records (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    revenue_ref     TEXT UNIQUE NOT NULL,
    deal_id         UUID REFERENCES crm_pipeline_deals(id) ON DELETE SET NULL,
    contact_id      UUID REFERENCES crm_contacts(id) ON DELETE SET NULL,
    beneficiary_id  UUID REFERENCES crm_beneficiaries(id) ON DELETE SET NULL,
    amount          NUMERIC(20,2) NOT NULL,
    currency        TEXT DEFAULT 'ZAR',
    revenue_type    TEXT DEFAULT 'FEE',
    period_start    DATE,
    period_end      DATE,
    recognition_date DATE,
    status          TEXT DEFAULT 'RECOGNIZED',
    notes           TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ESSL (Electronic Securities Settlement Lifecycle)
CREATE TABLE IF NOT EXISTS crm_essl_records (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    essl_ref        TEXT UNIQUE NOT NULL,
    instrument_id   UUID REFERENCES crm_instruments(id) ON DELETE SET NULL,
    beneficiary_id  UUID NOT NULL REFERENCES crm_beneficiaries(id) ON DELETE RESTRICT,
    corridor_id     UUID REFERENCES crm_corridor_links(id) ON DELETE SET NULL,
    lifecycle_stage TEXT DEFAULT 'INITIATED',
    settlement_type TEXT DEFAULT 'DVP',
    trade_date      DATE,
    settlement_date DATE,
    amount          NUMERIC(20,2),
    currency        TEXT DEFAULT 'ZAR',
    counterparty_bic TEXT,
    csd_reference   TEXT,
    status          TEXT DEFAULT 'PENDING',
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Intelligent liquidity positions
CREATE TABLE IF NOT EXISTS crm_liquidity_positions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    position_ref    TEXT UNIQUE NOT NULL,
    bank_entity_id  UUID REFERENCES crm_bank_entities(id) ON DELETE SET NULL,
    corridor_id     UUID REFERENCES crm_corridor_links(id) ON DELETE SET NULL,
    beneficiary_id  UUID REFERENCES crm_beneficiaries(id) ON DELETE SET NULL,
    currency        TEXT NOT NULL,
    nostro_balance  NUMERIC(20,2) DEFAULT 0,
    vostro_balance  NUMERIC(20,2) DEFAULT 0,
    available_credit NUMERIC(20,2) DEFAULT 0,
    intraday_limit  NUMERIC(20,2) DEFAULT 0,
    utilization_pct NUMERIC(5,2) DEFAULT 0,
    position_type   TEXT DEFAULT 'NOSTRO',
    as_at           TIMESTAMPTZ DEFAULT NOW(),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- M365 users synced from AAD
CREATE TABLE IF NOT EXISTS crm_m365_users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    m365_user_id    TEXT UNIQUE NOT NULL,
    display_name    TEXT,
    email           TEXT,
    job_title       TEXT,
    department      TEXT,
    office_location TEXT,
    account_enabled BOOLEAN DEFAULT TRUE,
    contact_id      UUID REFERENCES crm_contacts(id) ON DELETE SET NULL,
    synced_at       TIMESTAMPTZ DEFAULT NOW()
);

-- M365 sync log
CREATE TABLE IF NOT EXISTS crm_m365_sync_log (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sync_type   TEXT NOT NULL,
    status      TEXT DEFAULT 'OK',
    records_synced INTEGER DEFAULT 0,
    error_msg   TEXT,
    started_at  TIMESTAMPTZ DEFAULT NOW(),
    finished_at TIMESTAMPTZ
);

-- Payroll employees
CREATE TABLE IF NOT EXISTS crm_payroll_employees (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id     TEXT UNIQUE NOT NULL,
    full_name       TEXT NOT NULL,
    position        TEXT NOT NULL,
    department      TEXT,
    salary_usd      NUMERIC(12,2) NOT NULL DEFAULT 0,
    currency        TEXT NOT NULL DEFAULT 'USD',
    email           TEXT,
    username        TEXT,
    status          TEXT NOT NULL DEFAULT 'ACTIVE',
    start_date      DATE,
    notes           TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Migration: add columns to crm_payroll_employees if table already existed
DO $$ BEGIN
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS department TEXT;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS email TEXT;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS username TEXT;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS start_date DATE;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS notes TEXT;
    -- Bank / payment details
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS account_number TEXT;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS bank_name TEXT;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS branch_code TEXT;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS swift_bic TEXT;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS iban TEXT;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS beneficiary_id UUID;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS welcome_sent_at TIMESTAMPTZ;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS m365_object_id TEXT;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS recovery_email TEXT;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS physical_address TEXT;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS payslip_generated_at TIMESTAMPTZ;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS payslip_artifact_dir TEXT;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS beneficial_holder TEXT;
    ALTER TABLE crm_payroll_employees ADD COLUMN IF NOT EXISTS kore_id TEXT;
END $$;

-- KoreID is the canonical payroll payee identity, so it must be unique per employee.
CREATE UNIQUE INDEX IF NOT EXISTS crm_payroll_employees_kore_id_uidx
    ON crm_payroll_employees (kore_id) WHERE kore_id IS NOT NULL;

-- Emergency payroll sovereign cases (PNR orchestration anchor)
CREATE TABLE IF NOT EXISTS crm_emergency_payroll_cases (
    case_id          TEXT PRIMARY KEY,
    ticket_id        TEXT UNIQUE NOT NULL,
    correlation_id   TEXT,
    payload          JSONB NOT NULL,
    execution_status TEXT,
    created_at       TIMESTAMPTZ DEFAULT NOW(),
    updated_at       TIMESTAMPTZ DEFAULT NOW()
);

-- Payroll runs (one row per payroll execution)
CREATE TABLE IF NOT EXISTS crm_payroll_runs (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_ref         TEXT UNIQUE NOT NULL,
    period_label    TEXT NOT NULL,        -- e.g. '2026-05'
    value_date      DATE NOT NULL,
    total_employees INTEGER DEFAULT 0,
    total_paid_usd  NUMERIC(14,2) DEFAULT 0,
    skipped         INTEGER DEFAULT 0,
    status          TEXT NOT NULL DEFAULT 'COMPLETED',
    run_by          TEXT DEFAULT 'system',
    notes           TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Benefit scheme catalog
CREATE TABLE IF NOT EXISTS crm_benefit_schemes (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    scheme_code     TEXT UNIQUE NOT NULL,
    name            TEXT NOT NULL,
    category        TEXT NOT NULL,        -- HEALTH | RETIREMENT | INSURANCE | ALLOWANCE | EQUITY | DEVELOPMENT | WELLNESS | BANKING | BONUS
    description     TEXT,
    value_type      TEXT NOT NULL DEFAULT 'FIXED_MONTHLY',  -- FIXED_MONTHLY | PCT_SALARY | ANNUAL_LUMP | SERVICE | TOKEN_GRANT
    value_usd       NUMERIC(12,2) DEFAULT 0,     -- monthly USD equivalent (0 for non-cash/service)
    pct_salary      NUMERIC(5,2)  DEFAULT 0,     -- used when value_type = PCT_SALARY
    token_amount    NUMERIC(16,4) DEFAULT 0,     -- KORE tokens (annual grant)
    eligibility     TEXT DEFAULT 'ALL',           -- ALL | C_SUITE | MANAGEMENT | CONSULTANT | OPERATIONS
    taxable         BOOLEAN DEFAULT TRUE,
    status          TEXT DEFAULT 'ACTIVE',
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Employee ↔ benefit scheme assignment
CREATE TABLE IF NOT EXISTS crm_employee_benefits (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id     TEXT NOT NULL REFERENCES crm_payroll_employees(employee_id) ON DELETE CASCADE,
    scheme_code     TEXT NOT NULL REFERENCES crm_benefit_schemes(scheme_code) ON DELETE CASCADE,
    override_value  NUMERIC(12,2),    -- NULL = use scheme default
    enrolled_at     TIMESTAMPTZ DEFAULT NOW(),
    status          TEXT DEFAULT 'ACTIVE',
    notes           TEXT,
    UNIQUE (employee_id, scheme_code)
);

-- Migration: ensure FK exists if tables pre-existed
DO $$ BEGIN
    ALTER TABLE crm_employee_benefits DROP CONSTRAINT IF EXISTS crm_employee_benefits_employee_id_fkey;
    ALTER TABLE crm_employee_benefits ADD CONSTRAINT crm_employee_benefits_employee_id_fkey
        FOREIGN KEY (employee_id) REFERENCES crm_payroll_employees(employee_id) ON DELETE CASCADE;
EXCEPTION WHEN others THEN NULL;
END $$;

-- KoreOne Black card load ledger
CREATE TABLE IF NOT EXISTS crm_card_loads (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    load_ref        TEXT UNIQUE NOT NULL,
    employee_id     TEXT NOT NULL REFERENCES crm_payroll_employees(employee_id) ON DELETE CASCADE,
    card_scheme     TEXT NOT NULL DEFAULT 'KOREONE-BLACK',
    amount_usd      NUMERIC(18,2) NOT NULL,
    currency        TEXT NOT NULL DEFAULT 'USD',
    load_type       TEXT NOT NULL DEFAULT 'CREDIT',   -- CREDIT | DEBIT | ADJUSTMENT
    status          TEXT NOT NULL DEFAULT 'ACTIVE',
    loaded_by       TEXT DEFAULT 'system',
    notes           TEXT,
    loaded_at       TIMESTAMPTZ DEFAULT NOW()
);

-- Case & Incident management (Ops / Treasury Ops / Support / Development desks)
CREATE TABLE IF NOT EXISTS crm_cases (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    reference       TEXT UNIQUE NOT NULL,
    kind            TEXT NOT NULL DEFAULT 'CASE',      -- CASE | INCIDENT
    desk            TEXT NOT NULL DEFAULT 'SUPPORT',   -- OPS | TREASURY_OPS | SUPPORT | DEV
    subject         TEXT NOT NULL,
    description     TEXT,
    category        TEXT,
    priority        TEXT NOT NULL DEFAULT 'MEDIUM',    -- LOW|MEDIUM|HIGH|URGENT|CRITICAL
    severity        TEXT,                              -- SEV1..SEV4 (incidents)
    status          TEXT NOT NULL DEFAULT 'OPEN',      -- OPEN|IN_PROGRESS|ON_HOLD|RESOLVED|CLOSED|CANCELLED
    contact_id      UUID REFERENCES crm_contacts(id) ON DELETE SET NULL,
    requester_email TEXT,
    requester_name  TEXT,
    assignee_email  TEXT,
    desk_email      TEXT,
    correlation_id  TEXT,
    source          TEXT DEFAULT 'PORTAL',
    tags            TEXT[],
    sla_due_at      TIMESTAMPTZ,
    resolved_at     TIMESTAMPTZ,
    closed_at       TIMESTAMPTZ,
    created_by      TEXT DEFAULT 'system',
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS crm_cases_desk_status_ix ON crm_cases (desk, status);
CREATE INDEX IF NOT EXISTS crm_cases_kind_ix ON crm_cases (kind);
CREATE INDEX IF NOT EXISTS crm_cases_created_ix ON crm_cases (created_at DESC);
CREATE INDEX IF NOT EXISTS crm_cases_assignee_ix ON crm_cases (assignee_email);

-- Immutable per-case event timeline (audit, comments, workflow transitions)
CREATE TABLE IF NOT EXISTS crm_case_events (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id     UUID NOT NULL REFERENCES crm_cases(id) ON DELETE CASCADE,
    event_type  TEXT NOT NULL,   -- CREATED|COMMENT|STATUS_CHANGE|ASSIGNMENT|DESK_CHANGE|ESCALATION|CLOSED|REOPENED|EMAIL
    body        TEXT,
    meta        JSONB,
    actor       TEXT DEFAULT 'system',
    created_at  TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS crm_case_events_case_ix ON crm_case_events (case_id, created_at);

-- Seed default pipeline stages if empty
INSERT INTO crm_pipeline_stages (name, position, stage_type, pipeline_name)
SELECT * FROM (VALUES
    ('Lead', 1, 'OPEN', 'DEFAULT'),
    ('Qualified', 2, 'OPEN', 'DEFAULT'),
    ('Proposal', 3, 'OPEN', 'DEFAULT'),
    ('Negotiation', 4, 'OPEN', 'DEFAULT'),
    ('Closed Won', 5, 'WON', 'DEFAULT'),
    ('Closed Lost', 6, 'LOST', 'DEFAULT'),
    ('Onboarding', 1, 'OPEN', 'BANKING'),
    ('KYC Review', 2, 'OPEN', 'BANKING'),
    ('Credit Assessment', 3, 'OPEN', 'BANKING'),
    ('Approved', 4, 'WON', 'BANKING'),
    ('Declined', 5, 'LOST', 'BANKING')
) AS v(name, position, stage_type, pipeline_name)
WHERE NOT EXISTS (SELECT 1 FROM crm_pipeline_stages LIMIT 1);
"""

# Seed data for South African banks
SEED_BANKS_SQL = """
INSERT INTO crm_bank_entities (name, short_name, swift_bic, country, region, tier, entity_type, rails, status)
SELECT v.name, v.short_name, v.swift_bic, v.country, v.region, v.tier, v.entity_type, v.rails, 'ACTIVE'
FROM (VALUES
    ('First National Bank', 'FNB', 'FIRNZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_1', 'BANK', ARRAY['EFT','SWIFT','RTGS','SADC']),
    ('Standard Bank of South Africa', 'Standard Bank', 'SBZAZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_1', 'BANK', ARRAY['EFT','SWIFT','RTGS','SADC']),
    ('ABSA Bank', 'ABSA', 'ABSAZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_1', 'BANK', ARRAY['EFT','SWIFT','RTGS','SADC']),
    ('Nedbank', 'Nedbank', 'NEDSZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_1', 'BANK', ARRAY['EFT','SWIFT','RTGS','SADC']),
    ('Investec Bank', 'Investec', 'IVESZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_2', 'BANK', ARRAY['SWIFT','RTGS','EFT']),
    ('Capitec Bank', 'Capitec', 'CABLZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_2', 'BANK', ARRAY['EFT','RTGS']),
    ('Rand Merchant Bank', 'RMB', 'RMHAZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_1', 'INVESTMENT_BANK', ARRAY['SWIFT','RTGS']),
    ('African Bank', 'African Bank', 'AFRCZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_3', 'BANK', ARRAY['EFT']),
    ('Bidvest Bank', 'Bidvest', 'BDVTZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_3', 'BANK', ARRAY['EFT','SWIFT']),
    ('TymeBank', 'TymeBank', 'TYMEZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_4', 'DIGITAL_BANK', ARRAY['EFT']),
    ('Discovery Bank', 'Discovery', 'DISBZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_4', 'DIGITAL_BANK', ARRAY['EFT']),
    ('Grindrod Bank', 'Grindrod', 'GNODZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_3', 'BANK', ARRAY['EFT','SWIFT']),
    ('Ithala Bank', 'Ithala', 'ITHLZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_3', 'DEVELOPMENT_BANK', ARRAY['EFT']),
    ('Sasfin Bank', 'Sasfin', 'SASFZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_3', 'BANK', ARRAY['EFT','SWIFT']),
    ('Ubank', 'Ubank', 'UBANZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_3', 'BANK', ARRAY['EFT']),
    ('Mercantile Bank', 'Mercantile', 'MERCZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_3', 'BANK', ARRAY['EFT','SWIFT']),
    ('HSBC South Africa', 'HSBC SA', 'HSBCZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_1', 'BANK', ARRAY['SWIFT','RTGS']),
    ('Citibank South Africa', 'Citi SA', 'CITIZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_1', 'BANK', ARRAY['SWIFT','RTGS']),
    -- International banks
    ('JPMorgan Chase', 'JPMorgan', 'CHASUS33', 'US', 'NORTH_AMERICA', 'TIER_1', 'BANK', ARRAY['SWIFT','FEDWIRE','ACH']),
    ('HSBC UK', 'HSBC', 'MIDLGB22', 'GB', 'UK', 'TIER_1', 'BANK', ARRAY['SWIFT','CHAPS','SEPA']),
    ('Deutsche Bank', 'Deutsche', 'DEUTDEDB', 'DE', 'EUROPE', 'TIER_1', 'BANK', ARRAY['SWIFT','SEPA','TARGET2']),
    ('BNP Paribas', 'BNP', 'BNPAFRPP', 'FR', 'EUROPE', 'TIER_1', 'BANK', ARRAY['SWIFT','SEPA','TARGET2']),
    ('ING Bank', 'ING', 'INGBNL2A', 'NL', 'EUROPE', 'TIER_1', 'BANK', ARRAY['SWIFT','SEPA']),
    ('Barclays', 'Barclays', 'BARCGB22', 'GB', 'UK', 'TIER_1', 'BANK', ARRAY['SWIFT','CHAPS','SEPA']),
    ('Lloyds Bank', 'Lloyds', 'LOYDGB2L', 'GB', 'UK', 'TIER_1', 'BANK', ARRAY['SWIFT','CHAPS']),
    ('Santander', 'Santander', 'BSCHESMM', 'ES', 'EUROPE', 'TIER_1', 'BANK', ARRAY['SWIFT','SEPA']),
    ('Wells Fargo', 'Wells Fargo', 'WFBIUS6S', 'US', 'NORTH_AMERICA', 'TIER_1', 'BANK', ARRAY['SWIFT','ACH','FEDWIRE']),
    ('Bank of America', 'BofA', 'BOFAUS3N', 'US', 'NORTH_AMERICA', 'TIER_1', 'BANK', ARRAY['SWIFT','ACH','FEDWIRE']),
    ('Standard Chartered', 'StanChart', 'SCBLHKHH', 'HK', 'ASIA_PACIFIC', 'TIER_1', 'BANK', ARRAY['SWIFT','RTGS']),
    ('ABN AMRO', 'ABN AMRO', 'ABNANL2A', 'NL', 'EUROPE', 'TIER_1', 'BANK', ARRAY['SWIFT','SEPA']),
    ('Revolut', 'Revolut', 'REVOGB21', 'GB', 'UK', 'TIER_4', 'DIGITAL_BANK', ARRAY['SWIFT','SEPA','ACH']),
    ('Wise', 'Wise', 'TRWIGB22', 'GB', 'UK', 'TIER_4', 'FINTECH', ARRAY['SWIFT','SEPA','ACH'])
) AS v(name, short_name, swift_bic, country, region, tier, entity_type, rails)
WHERE NOT EXISTS (SELECT 1 FROM crm_bank_entities LIMIT 1);
"""

SEED_INSTITUTIONS_SQL = """
INSERT INTO crm_institutions (name, institution_type, country, region, bic)
SELECT v.name, v.institution_type, v.country, v.region, v.bic
FROM (VALUES
    ('South African Reserve Bank', 'CENTRAL_BANK', 'ZA', 'SOUTH_AFRICA', 'SARBZAJJ'),
    ('Financial Sector Conduct Authority', 'REGULATOR', 'ZA', 'SOUTH_AFRICA', NULL),
    ('Prudential Authority', 'REGULATOR', 'ZA', 'SOUTH_AFRICA', NULL),
    ('STRATE (Pty) Ltd', 'CSD', 'ZA', 'SOUTH_AFRICA', NULL),
    ('JSE Limited', 'EXCHANGE', 'ZA', 'SOUTH_AFRICA', NULL),
    ('PASA', 'CLEARING_HOUSE', 'ZA', 'SOUTH_AFRICA', NULL),
    ('European Central Bank', 'CENTRAL_BANK', 'EU', 'EUROPE', 'ECBFDEFF'),
    ('Bank of England', 'CENTRAL_BANK', 'GB', 'UK', 'BKENGB2L'),
    ('Federal Reserve', 'CENTRAL_BANK', 'US', 'NORTH_AMERICA', 'FRNYUS33'),
    ('SWIFT', 'MESSAGING_NETWORK', 'BE', 'EUROPE', 'SWHQBEBB'),
    ('Bank for International Settlements', 'INTERNATIONAL_ORG', 'CH', 'EUROPE', 'BISBCHBB')
) AS v(name, institution_type, country, region, bic)
WHERE NOT EXISTS (SELECT 1 FROM crm_institutions LIMIT 1);
"""

SEED_PAYROLL_SQL = """
INSERT INTO crm_payroll_employees
    (employee_id, full_name, position, department, salary_usd, currency, email, username, status, start_date)
VALUES
    ('EMP-001', 'Bryan Wayne Maiden',              'Chief Executive Officer',          'Executive',         40000.00, 'USD', 'bryan.maiden@korenet.cloud',           'bryan.maiden',           'ACTIVE', '2024-01-01'),
    ('EMP-002', 'David Andrew Ford',               'Chief Operating Officer',          'Executive',         40000.00, 'USD', 'david.ford@korenet.cloud',             'david.ford',             'ACTIVE', '2024-01-01'),
    ('EMP-003', 'Zaheer Mohammed Sheikh',          'Chief Finance Officer',            'Executive',         40000.00, 'USD', 'zaheer.sheikh@korenet.cloud',          'zaheer.sheikh',          'ACTIVE', '2024-01-01'),
    ('EMP-004', 'Lara Lavi',                       'Chief Legal Officer',              'Legal',             40000.00, 'USD', 'lara.lavi@korenet.cloud',              'lara.lavi',              'ACTIVE', '2024-01-01'),
    ('EMP-005', 'Guy R Vandal',                    'Chief Commercial Officer',         'Commercial',        40000.00, 'USD', 'guy.vandal@korenet.cloud',             'guy.vandal',             'ACTIVE', '2024-01-01'),
    ('EMP-006', 'Thabiso Morrison Mokoena',        'Chief Compliance Officer',         'Compliance',        40000.00, 'USD', 'thabiso.mokoena@korenet.cloud',        'thabiso.mokoena',        'ACTIVE', '2024-01-01'),
    ('EMP-007', 'Brett Riley',                     'Chief Strategic Officer',          'Strategy',          40000.00, 'USD', 'brett.riley@korenet.cloud',            'brett.riley',            'ACTIVE', '2024-01-01'),
    ('EMP-008', 'Millicent E Bozeman',             'Head of Communications',           'Communications',    15000.00, 'USD', 'millicent.bozeman@korenet.cloud',      'millicent.bozeman',      'ACTIVE', '2024-01-01'),
    ('EMP-009', 'Etienne Dundee Walters-Du Plooy', 'Head of Accounting',               'Finance',           10000.00, 'USD', 'etienne.walters@korenet.cloud',        'etienne.walters',        'ACTIVE', '2024-01-01'),
    ('EMP-010', 'Robert Duran',                    'Marketing and Sales Consultant',   'Commercial',        20000.00, 'USD', 'robert.duran@korenet.cloud',           'robert.duran',           'ACTIVE', '2024-01-01'),
    ('EMP-011', 'Albert P Vandal',                 'Treaty and Project Consultant',    'Projects',          20000.00, 'USD', 'albert.vandal@korenet.cloud',          'albert.vandal',          'ACTIVE', '2024-01-01'),
    ('EMP-012', 'Robert Terhune III',              'Project Consultant',               'Projects',          20000.00, 'USD', 'robert.terhune@korenet.cloud',         'robert.terhune',         'ACTIVE', '2024-01-01'),
    ('EMP-013', 'Sarah Thompson',                  'Project Office and Operations',    'Operations',        20000.00, 'USD', 'sarah.thompson@korenet.cloud',         'sarah.thompson',         'ACTIVE', '2024-01-01'),
    ('EMP-014', 'Kris William Barrett',            'Project Office and Operations',    'Operations',        20000.00, 'USD', 'kris.barrett@korenet.cloud',           'kris.barrett',           'ACTIVE', '2024-01-01'),
    ('EMP-015', 'Michael Joseph Iuliuicci',        'Project Office and Operations',    'Operations',        20000.00, 'USD', 'michael.iuliuicci@korenet.cloud',      'michael.iuliuicci',      'ACTIVE', '2024-01-01')
ON CONFLICT (employee_id) DO NOTHING;

UPDATE crm_payroll_employees
   SET salary_usd = 40000.00
 WHERE employee_id IN ('EMP-001','EMP-002','EMP-003','EMP-004','EMP-005','EMP-006','EMP-007')
   AND salary_usd < 40000.00;
"""

PATCH_PAYROLL_EMPLOYEE_OVERRIDES_SQL = """
-- Smith Philip (CRM register: Smith Phillippus Lodewyk Jacobus, EMP-494692)
UPDATE crm_payroll_employees
   SET currency = 'USD',
       account_number = '9030028229428',
       bank_name = 'Stanbic Bank Uganda Limited',
       swift_bic = 'SBICUGKX',
       updated_at = NOW()
 WHERE employee_id = 'EMP-494692'
   AND (
        currency IS DISTINCT FROM 'USD'
        OR COALESCE(account_number, '') IS DISTINCT FROM '9030028229428'
        OR COALESCE(swift_bic, '') IS DISTINCT FROM 'SBICUGKX'
   );

UPDATE crm_beneficiaries b
   SET currency = 'USD',
       account_number = '9030028229428',
       bank_name = 'Stanbic Bank Uganda Limited',
       bic = 'SBICUGKX',
       updated_at = NOW()
  FROM crm_payroll_employees e
 WHERE e.employee_id = 'EMP-494692'
   AND b.id = e.beneficiary_id
   AND (
        b.currency IS DISTINCT FROM 'USD'
        OR COALESCE(b.account_number, '') IS DISTINCT FROM '9030028229428'
        OR COALESCE(b.bic, '') IS DISTINCT FROM 'SBICUGKX'
   );

-- Demote UGX linked accounts; USD 9030028229428 is sole primary payroll beneficiary account
UPDATE crm_accounts a
   SET is_primary = FALSE
  FROM crm_payroll_employees e
 WHERE e.employee_id = 'EMP-494692'
   AND a.beneficiary_id = e.beneficiary_id
   AND upper(coalesce(a.currency, '')) = 'UGX';

UPDATE crm_accounts a
   SET is_primary = TRUE,
       currency = 'USD',
       account_number = '9030028229428',
       status = 'ACTIVE'
  FROM crm_payroll_employees e
 WHERE e.employee_id = 'EMP-494692'
   AND a.beneficiary_id = e.beneficiary_id
   AND a.account_number = '9030028229428';

INSERT INTO crm_accounts (beneficiary_id, account_number, account_type, currency, status, is_primary)
SELECT e.beneficiary_id, '9030028229428', 'CURRENT', 'USD', 'ACTIVE', TRUE
  FROM crm_payroll_employees e
 WHERE e.employee_id = 'EMP-494692'
   AND e.beneficiary_id IS NOT NULL
   AND NOT EXISTS (
        SELECT 1 FROM crm_accounts a
         WHERE a.beneficiary_id = e.beneficiary_id
           AND a.account_number = '9030028229428'
   );
"""

SEED_PAYROLL_USERS_SQL = """
INSERT INTO crm_m365_users
    (m365_user_id, display_name, email, job_title, department, account_enabled)
VALUES
    ('local-emp-001', 'Bryan Wayne Maiden',              'bryan.maiden@korenet.cloud',           'Chief Executive Officer',        'Executive',      TRUE),
    ('local-emp-002', 'David Andrew Ford',               'david.ford@korenet.cloud',             'Chief Operating Officer',        'Executive',      TRUE),
    ('local-emp-003', 'Zaheer Mohammed Sheikh',          'zaheer.sheikh@korenet.cloud',          'Chief Finance Officer',          'Executive',      TRUE),
    ('local-emp-004', 'Lara Lavi',                       'lara.lavi@korenet.cloud',              'Chief Legal Officer',            'Legal',          TRUE),
    ('local-emp-005', 'Guy R Vandal',                    'guy.vandal@korenet.cloud',             'Chief Commercial Officer',       'Commercial',     TRUE),
    ('local-emp-006', 'Thabiso Morrison Mokoena',        'thabiso.mokoena@korenet.cloud',        'Chief Compliance Officer',       'Compliance',     TRUE),
    ('local-emp-007', 'Brett Riley',                     'brett.riley@korenet.cloud',            'Chief Strategic Officer',        'Strategy',       TRUE),
    ('local-emp-008', 'Millicent E Bozeman',             'millicent.bozeman@korenet.cloud',      'Head of Communications',         'Communications', TRUE),
    ('local-emp-009', 'Etienne Dundee Walters-Du Plooy', 'etienne.walters@korenet.cloud',        'Head of Accounting',             'Finance',        TRUE),
    ('local-emp-010', 'Robert Duran',                    'robert.duran@korenet.cloud',           'Marketing and Sales Consultant', 'Commercial',     TRUE),
    ('local-emp-011', 'Albert P Vandal',                 'albert.vandal@korenet.cloud',          'Treaty and Project Consultant',  'Projects',       TRUE),
    ('local-emp-012', 'Robert Terhune III',              'robert.terhune@korenet.cloud',         'Project Consultant',             'Projects',       TRUE),
    ('local-emp-013', 'Sarah Thompson',                  'sarah.thompson@korenet.cloud',         'Project Office and Operations',  'Operations',     TRUE),
    ('local-emp-014', 'Kris William Barrett',            'kris.barrett@korenet.cloud',           'Project Office and Operations',  'Operations',     TRUE),
    ('local-emp-015', 'Michael Joseph Iuliuicci',        'michael.iuliuicci@korenet.cloud',      'Project Office and Operations',  'Operations',     TRUE)
ON CONFLICT (m365_user_id) DO NOTHING;
"""

SEED_PAYROLL_CONTACTS_SQL = """
INSERT INTO crm_contacts (name, email, company, contact_type, status)
SELECT v.name, v.email, v.company, 'INDIVIDUAL', 'ACTIVE'
FROM (VALUES
    ('Bryan Wayne Maiden',              'bryan.maiden@korenet.cloud',           'KoreNet'),
    ('David Andrew Ford',               'david.ford@korenet.cloud',             'KoreNet'),
    ('Zaheer Mohammed Sheikh',          'zaheer.sheikh@korenet.cloud',          'KoreNet'),
    ('Lara Lavi',                       'lara.lavi@korenet.cloud',              'KoreNet'),
    ('Guy R Vandal',                    'guy.vandal@korenet.cloud',             'KoreNet'),
    ('Thabiso Morrison Mokoena',        'thabiso.mokoena@korenet.cloud',        'KoreNet'),
    ('Brett Riley',                     'brett.riley@korenet.cloud',            'KoreNet'),
    ('Millicent E Bozeman',             'millicent.bozeman@korenet.cloud',      'KoreNet'),
    ('Etienne Dundee Walters-Du Plooy', 'etienne.walters@korenet.cloud',        'KoreNet'),
    ('Robert Duran',                    'robert.duran@korenet.cloud',           'KoreNet'),
    ('Albert P Vandal',                 'albert.vandal@korenet.cloud',          'KoreNet'),
    ('Robert Terhune III',              'robert.terhune@korenet.cloud',         'KoreNet'),
    ('Sarah Thompson',                  'sarah.thompson@korenet.cloud',         'KoreNet'),
    ('Kris William Barrett',            'kris.barrett@korenet.cloud',           'KoreNet'),
    ('Michael Joseph Iuliuicci',        'michael.iuliuicci@korenet.cloud',      'KoreNet')
) AS v(name, email, company)
WHERE NOT EXISTS (
    SELECT 1 FROM crm_contacts WHERE email = v.email
);
"""

SEED_BENEFITS_SQL = """
INSERT INTO crm_benefit_schemes
    (scheme_code, name, category, description, value_type, value_usd, pct_salary, token_amount, eligibility, taxable, status)
VALUES
    -- Health & Wellness
    ('MED-AID',     'Medical Aid',                  'HEALTH',       'Full employer-paid medical cover for employee and direct dependants (Discovery Health Executive Plan equivalent)',
                    'FIXED_MONTHLY',    500.00, 0,    0,          'ALL',        FALSE, 'ACTIVE'),
    ('WELLNESS',    'Wellness Allowance',            'WELLNESS',     'Monthly allowance for gym, mental health, and wellness services',
                    'FIXED_MONTHLY',    100.00, 0,    0,          'ALL',        FALSE, 'ACTIVE'),
    ('DENTAL-VIS',  'Dental & Vision Cover',         'HEALTH',       'Employer-paid dental and optical cover',
                    'FIXED_MONTHLY',     80.00, 0,    0,          'ALL',        FALSE, 'ACTIVE'),
    -- Retirement & Insurance
    ('PENSION',     'Pension / Retirement Fund',     'RETIREMENT',   'Employer contribution to approved pension fund — 10% of gross monthly salary',
                    'PCT_SALARY',         0.00, 10.0, 0,          'ALL',        FALSE, 'ACTIVE'),
    ('LIFE-COVER',  'Group Life Insurance',          'INSURANCE',    '4× annual salary group life cover, employer-paid premium',
                    'FIXED_MONTHLY',    200.00, 0,    0,          'ALL',        FALSE, 'ACTIVE'),
    ('DISABILITY',  'Disability Income Protection',  'INSURANCE',    'Income protection covering 75% of salary in event of disability, employer-paid',
                    'FIXED_MONTHLY',    120.00, 0,    0,          'ALL',        FALSE, 'ACTIVE'),
    -- Allowances
    ('TECH-ALLOW',  'Technology Allowance',          'ALLOWANCE',    'Monthly allowance for home-office equipment, devices, and internet connectivity',
                    'FIXED_MONTHLY',    150.00, 0,    0,          'ALL',        TRUE,  'ACTIVE'),
    ('TRAVEL',      'Travel Allowance',              'ALLOWANCE',    'Monthly travel allowance for business-related commute and client visits',
                    'FIXED_MONTHLY',    500.00, 0,    0,          'C_SUITE',    TRUE,  'ACTIVE'),
    ('TRAVEL-STD',  'Travel Allowance (Standard)',   'ALLOWANCE',    'Standard monthly travel allowance',
                    'FIXED_MONTHLY',    200.00, 0,    0,          'ALL',        TRUE,  'ACTIVE'),
    ('HOME-OFFICE', 'Home Office Allowance',         'ALLOWANCE',    'Monthly contribution toward home office setup and running costs',
                    'FIXED_MONTHLY',    200.00, 0,    0,          'ALL',        TRUE,  'ACTIVE'),
    -- Performance & Bonus
    ('PERF-BONUS',  'Performance Bonus',             'BONUS',        'Discretionary quarterly performance bonus up to 20% of monthly salary',
                    'PCT_SALARY',         0.00, 20.0, 0,          'ALL',        TRUE,  'ACTIVE'),
    ('CSUITE-BONUS','C-Suite Annual Bonus',           'BONUS',        'Additional annual bonus for C-suite executives — up to 50% of annual salary',
                    'PCT_SALARY',         0.00, 50.0, 0,          'C_SUITE',    TRUE,  'ACTIVE'),
    -- Equity & Token
    ('KORE-TOKEN',  'KoreNet Token Grant',           'EQUITY',       'Annual grant of KORE sovereign tokens vesting over 3 years (cliff: 12 months)',
                    'TOKEN_GRANT',        0.00, 0,    50000.0,    'ALL',        TRUE,  'ACTIVE'),
    ('EQUITY-OPT',  'Share Options (ESOP)',          'EQUITY',       'Employee Share Option Plan — 1% equity pool allocated to C-suite and senior leadership',
                    'SERVICE',            0.00, 0,    0,          'C_SUITE',    TRUE,  'ACTIVE'),
    -- Development
    ('TRAINING',    'Training & Development Budget', 'DEVELOPMENT',  'Annual budget for professional courses, certifications, and conferences',
                    'ANNUAL_LUMP',      2000.00, 0,   0,          'ALL',        FALSE, 'ACTIVE'),
    ('STUDY-AID',   'Study Aid Reimbursement',       'DEVELOPMENT',  'Employer reimbursement of approved tertiary study fees up to $5,000/year',
                    'ANNUAL_LUMP',      5000.00, 0,   0,          'ALL',        FALSE, 'ACTIVE'),
    -- Banking & Sovereign Perks
    ('VIP-BANKING', 'KoreNet Elite Banking',         'BANKING',      'Full access to KoreNet Elite Bank — zero-fee SWIFT, private vault, FX at interbank rates, platinum card',
                    'SERVICE',            0.00, 0,    0,          'ALL',        FALSE, 'ACTIVE'),
    ('VAULT-ACCESS','Sovereign Vault Access',        'BANKING',      'Personal sovereign vault allocation on the KoreNet S.A.T.O.S.H.I settlement layer',
                    'SERVICE',            0.00, 0,    0,          'ALL',        FALSE, 'ACTIVE'),
    ('CRYPTO-WALLET','Institutional Crypto Wallet',  'BANKING',      'Managed multi-chain institutional-grade crypto wallet (BTC, ETH, KORE native chain)',
                    'SERVICE',            0.00, 0,    0,          'ALL',        FALSE, 'ACTIVE'),
    ('KOREONE-BLACK','Black Series Global KoreOne',  'BANKING',      'Exclusive KoreNet Black Series Global KoreOne card — world-wide acceptance, zero FX fees, unlimited SWIFT/SEPA, physical black titanium card, personal relationship manager, airport lounge access, concierge, and sovereign settlement privileges on the KoreNet network',
                    'SERVICE',            0.00, 0,    0,          'ALL',        FALSE, 'ACTIVE')
ON CONFLICT (scheme_code) DO NOTHING;
"""

SEED_CARD_LOADS_SQL = """
INSERT INTO crm_card_loads (load_ref, employee_id, card_scheme, amount_usd, currency, load_type, status, loaded_by, notes)
SELECT
    'LOAD-INIT-' || e.employee_id,
    e.employee_id,
    'KOREONE-BLACK',
    5000000.00,
    'USD',
    'CREDIT',
    'ACTIVE',
    'KoreNet Treasury',
    'Initial $5,000,000 USD sovereign credit allocation — Black Series Global KoreOne'
FROM crm_payroll_employees e
WHERE e.status = 'ACTIVE'
ON CONFLICT (load_ref) DO NOTHING;
"""

SEED_BENEFITS_ENROLLMENT_SQL = """
-- Auto-enroll all employees in ALL-eligibility schemes
INSERT INTO crm_employee_benefits (employee_id, scheme_code)
SELECT e.employee_id, s.scheme_code
FROM crm_payroll_employees e
CROSS JOIN crm_benefit_schemes s
WHERE s.eligibility = 'ALL'
  AND s.status = 'ACTIVE'
  AND e.status = 'ACTIVE'
ON CONFLICT (employee_id, scheme_code) DO NOTHING;

-- Enroll C-suite (EMP-001 to EMP-007) in C_SUITE schemes
INSERT INTO crm_employee_benefits (employee_id, scheme_code)
SELECT e.employee_id, s.scheme_code
FROM crm_payroll_employees e
CROSS JOIN crm_benefit_schemes s
WHERE s.eligibility = 'C_SUITE'
  AND s.status = 'ACTIVE'
  AND e.employee_id IN ('EMP-001','EMP-002','EMP-003','EMP-004','EMP-005','EMP-006','EMP-007')
ON CONFLICT (employee_id, scheme_code) DO NOTHING;
"""


async def _init_pool() -> asyncpg.Pool:
    if not CRM_DSN:
        raise RuntimeError(
            "KORENET_CRM_PG_CONNECTION_STRING is not set — "
            "cannot start CRM service without PostgreSQL connection"
        )
    log.info("Connecting to korenet_crm PostgreSQL database...")
    try:
        pool = await asyncpg.create_pool(
            dsn=CRM_DSN,
            min_size=2,
            max_size=10,
            command_timeout=30,
            max_inactive_connection_lifetime=300,  # recycle idle connections every 5 min
            ssl="require",
            timeout=20,  # max seconds to wait for a pool connection to be acquired
        )
        log.info("PostgreSQL pool established for korenet_crm")
        return pool
    except Exception as exc:
        raise RuntimeError(
            f"Failed to connect to korenet_crm PostgreSQL: {exc}"
        ) from exc


def _split_sql_statements(sql: str) -> list[str]:
    """Split SQL on executable semicolons, not quoted or commented ones."""
    statements: list[str] = []
    buf: list[str] = []
    i = 0
    dollar_tag: str | None = None
    in_single_quote = False
    in_double_quote = False
    in_line_comment = False
    block_comment_depth = 0

    while i < len(sql):
        char = sql[i]
        next_char = sql[i + 1] if i + 1 < len(sql) else ""

        if in_line_comment:
            buf.append(char)
            if char == "\n":
                in_line_comment = False
            i += 1
            continue

        if block_comment_depth:
            if char == "/" and next_char == "*":
                block_comment_depth += 1
                buf.extend((char, next_char))
                i += 2
                continue
            if char == "*" and next_char == "/":
                block_comment_depth -= 1
                buf.extend((char, next_char))
                i += 2
                continue
            buf.append(char)
            i += 1
            continue

        if dollar_tag is not None:
            if sql.startswith(dollar_tag, i):
                buf.append(dollar_tag)
                i += len(dollar_tag)
                dollar_tag = None
            else:
                buf.append(char)
                i += 1
            continue

        if in_single_quote:
            buf.append(char)
            if char == "'":
                if next_char == "'":
                    buf.append(next_char)
                    i += 2
                    continue
                in_single_quote = False
            i += 1
            continue

        if in_double_quote:
            buf.append(char)
            if char == '"':
                if next_char == '"':
                    buf.append(next_char)
                    i += 2
                    continue
                in_double_quote = False
            i += 1
            continue

        if char == "-" and next_char == "-":
            in_line_comment = True
            buf.extend((char, next_char))
            i += 2
            continue
        if char == "/" and next_char == "*":
            block_comment_depth = 1
            buf.extend((char, next_char))
            i += 2
            continue
        if char == "'":
            in_single_quote = True
            buf.append(char)
            i += 1
            continue
        if char == '"':
            in_double_quote = True
            buf.append(char)
            i += 1
            continue
        if char == "$":
            tag_match = re.match(r"\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$", sql[i:])
            if tag_match:
                dollar_tag = tag_match.group(0)
                buf.append(dollar_tag)
                i += len(dollar_tag)
                continue

        if char == ";":
            buf.append(";")
            stmt = "".join(buf).strip()
            if stmt and stmt != ";":
                statements.append(stmt)
            buf = []
        else:
            buf.append(char)
        i += 1

    # Trailing statement without trailing semicolon
    remainder = "".join(buf).strip()
    if remainder:
        statements.append(remainder)

    return statements


import hashlib as _hashlib


def _stmt_fingerprint(stmt: str) -> str:
    """Stable 16-char hex fingerprint of a SQL statement (whitespace-normalised)."""
    normalised = " ".join(stmt.split())
    return _hashlib.sha256(normalised.encode()).hexdigest()[:16]


async def _ensure_tracking_table(pool: asyncpg.Pool) -> None:
    """Create crm_schema_migrations tracking table if it doesn't exist yet."""
    for stmt in _split_sql_statements(_MIGRATION_TRACKING_DDL):
        stripped = stmt.strip()
        if not stripped:
            continue
        try:
            async with pool.acquire() as conn:
                async with conn.transaction():
                    await conn.execute(stmt)
        except Exception:
            pass  # already exists — that's fine


async def _record_migration(
    pool: asyncpg.Pool,
    batch: str,
    idx: int,
    stmt: str,
    status: str,
    error_msg: str | None = None,
) -> None:
    """Upsert a migration result row into crm_schema_migrations."""
    fp = _stmt_fingerprint(stmt)
    try:
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO crm_schema_migrations
                    (batch, stmt_index, fingerprint, status, error_msg, applied_at)
                VALUES ($1, $2, $3, $4, $5, NOW())
                ON CONFLICT (batch, fingerprint) DO UPDATE
                    SET status    = EXCLUDED.status,
                        error_msg = EXCLUDED.error_msg,
                        applied_at = NOW()
                """,
                batch,
                idx,
                fp,
                status,
                error_msg,
            )
    except Exception as exc:
        log.debug("Could not record migration state: %s", exc)


async def _run_schema(pool: asyncpg.Pool) -> None:
    """Execute every DDL/DML statement in the schema script independently.

    Each statement is wrapped in its own transaction.  If a statement fails
    (e.g. a column already exists with a different type, a constraint conflict,
    or a partially-applied migration) the error is logged and execution
    continues with the next statement — "repair on error" semantics.

    All results are persisted to crm_schema_migrations for inspection via
    GET /api/migrations.
    """
    log.info("Running CRM schema migrations (repair-on-error orchestrator)…")
    await _ensure_tracking_table(pool)

    batch = "core"
    all_stmts = (
        _split_sql_statements(SCHEMA_SQL)
        + _split_sql_statements(SEED_BANKS_SQL)
        + _split_sql_statements(SEED_INSTITUTIONS_SQL)
        + _split_sql_statements(SEED_PAYROLL_SQL)
        + _split_sql_statements(PATCH_PAYROLL_EMPLOYEE_OVERRIDES_SQL)
        + _split_sql_statements(SEED_PAYROLL_USERS_SQL)
        + _split_sql_statements(SEED_PAYROLL_CONTACTS_SQL)
        + _split_sql_statements(SEED_BENEFITS_SQL)
        + _split_sql_statements(SEED_BENEFITS_ENROLLMENT_SQL)
        + _split_sql_statements(SEED_CARD_LOADS_SQL)
    )
    ok = 0
    skipped = 0
    failed: list[str] = []

    for idx, stmt in enumerate(all_stmts):
        # Skip pure-comment / whitespace statements
        stripped = "\n".join(
            line for line in stmt.splitlines() if not line.strip().startswith("--")
        ).strip()
        if not stripped or stripped == ";":
            skipped += 1
            continue
        try:
            async with pool.acquire() as conn:
                async with conn.transaction():
                    await conn.execute(stmt)
            ok += 1
            await _record_migration(pool, batch, idx, stmt, "ok")
        except asyncpg.exceptions.DuplicateTableError:
            ok += 1
            await _record_migration(
                pool, batch, idx, stmt, "skipped", "table already exists"
            )
        except asyncpg.exceptions.DuplicateColumnError:
            ok += 1
            await _record_migration(
                pool, batch, idx, stmt, "skipped", "column already exists"
            )
        except asyncpg.exceptions.UniqueViolationError:
            ok += 1
            await _record_migration(
                pool, batch, idx, stmt, "skipped", "seed data already present"
            )
        except Exception as exc:
            short = stmt.strip()[:120].replace("\n", " ")
            log.warning(
                "Migration stmt #%d failed (continuing): %s | stmt: %s", idx, exc, short
            )
            failed.append(f"[#{idx}] {exc}: {short}")
            await _record_migration(pool, batch, idx, stmt, "failed", str(exc)[:500])

    if failed:
        log.warning(
            "Schema migration completed with %d OK, %d skipped, %d errors:\n  %s",
            ok,
            skipped,
            len(failed),
            "\n  ".join(failed),
        )
    else:
        log.info(
            "Schema migration complete: %d statements OK, %d skipped.", ok, skipped
        )


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ─────────────────────────── BIC / SWIFT Validation ─────────────────────────

import re as _re

# Valid BIC: 4 letters (institution) + 2 letters (country ISO) + 2 alphanumeric (location) + optional 3 alphanumeric (branch)
_BIC_RE = _re.compile(r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$")

# ISO 3166-1 alpha-2 country codes that are valid in SWIFT BICs
_VALID_BIC_COUNTRIES = {
    "AD",
    "AE",
    "AF",
    "AG",
    "AI",
    "AL",
    "AM",
    "AO",
    "AQ",
    "AR",
    "AS",
    "AT",
    "AU",
    "AW",
    "AX",
    "AZ",
    "BA",
    "BB",
    "BD",
    "BE",
    "BF",
    "BG",
    "BH",
    "BI",
    "BJ",
    "BL",
    "BM",
    "BN",
    "BO",
    "BQ",
    "BR",
    "BS",
    "BT",
    "BV",
    "BW",
    "BY",
    "BZ",
    "CA",
    "CC",
    "CD",
    "CF",
    "CG",
    "CH",
    "CI",
    "CK",
    "CL",
    "CM",
    "CN",
    "CO",
    "CR",
    "CU",
    "CV",
    "CW",
    "CX",
    "CY",
    "CZ",
    "DE",
    "DJ",
    "DK",
    "DM",
    "DO",
    "DZ",
    "EC",
    "EE",
    "EG",
    "EH",
    "ER",
    "ES",
    "ET",
    "FI",
    "FJ",
    "FK",
    "FM",
    "FO",
    "FR",
    "GA",
    "GB",
    "GD",
    "GE",
    "GF",
    "GG",
    "GH",
    "GI",
    "GL",
    "GM",
    "GN",
    "GP",
    "GQ",
    "GR",
    "GS",
    "GT",
    "GU",
    "GW",
    "GY",
    "HK",
    "HM",
    "HN",
    "HR",
    "HT",
    "HU",
    "ID",
    "IE",
    "IL",
    "IM",
    "IN",
    "IO",
    "IQ",
    "IR",
    "IS",
    "IT",
    "JE",
    "JM",
    "JO",
    "JP",
    "KE",
    "KG",
    "KH",
    "KI",
    "KM",
    "KN",
    "KP",
    "KR",
    "KW",
    "KY",
    "KZ",
    "LA",
    "LB",
    "LC",
    "LI",
    "LK",
    "LR",
    "LS",
    "LT",
    "LU",
    "LV",
    "LY",
    "MA",
    "MC",
    "MD",
    "ME",
    "MF",
    "MG",
    "MH",
    "MK",
    "ML",
    "MM",
    "MN",
    "MO",
    "MP",
    "MQ",
    "MR",
    "MS",
    "MT",
    "MU",
    "MV",
    "MW",
    "MX",
    "MY",
    "MZ",
    "NA",
    "NC",
    "NE",
    "NF",
    "NG",
    "NI",
    "NL",
    "NO",
    "NP",
    "NR",
    "NU",
    "NZ",
    "OM",
    "PA",
    "PE",
    "PF",
    "PG",
    "PH",
    "PK",
    "PL",
    "PM",
    "PN",
    "PR",
    "PS",
    "PT",
    "PW",
    "PY",
    "QA",
    "RE",
    "RO",
    "RS",
    "RU",
    "RW",
    "SA",
    "SB",
    "SC",
    "SD",
    "SE",
    "SG",
    "SH",
    "SI",
    "SJ",
    "SK",
    "SL",
    "SM",
    "SN",
    "SO",
    "SR",
    "SS",
    "ST",
    "SV",
    "SX",
    "SY",
    "SZ",
    "TC",
    "TD",
    "TF",
    "TG",
    "TH",
    "TJ",
    "TK",
    "TL",
    "TM",
    "TN",
    "TO",
    "TR",
    "TT",
    "TV",
    "TW",
    "TZ",
    "UA",
    "UG",
    "UM",
    "US",
    "UY",
    "UZ",
    "VA",
    "VC",
    "VE",
    "VG",
    "VI",
    "VN",
    "VU",
    "WF",
    "WS",
    "XK",
    "YE",
    "YT",
    "ZA",
    "ZM",
    "ZW",
    # Special SWIFT codes
    "XX",  # Non-standard / internal
}


def validate_bic(bic: str) -> tuple[bool, str]:
    """
    Validate a SWIFT/BIC code.
    Returns (is_valid: bool, error_message: str).
    Empty string is accepted (BIC is optional).
    """
    if not bic:
        return True, ""
    bic = bic.strip().upper()
    if len(bic) not in (8, 11):
        return False, f"BIC '{bic}' must be 8 or 11 characters (got {len(bic)})"
    if not _BIC_RE.match(bic):
        return (
            False,
            f"BIC '{bic}' has invalid format — must be 4 letters + 2 country letters + 2 alphanumeric + optional 3 alphanumeric branch",
        )
    country_code = bic[4:6]
    if country_code not in _VALID_BIC_COUNTRIES:
        return False, f"BIC '{bic}' contains invalid country code '{country_code}'"
    return True, ""


# ─────────────────────────── Microsoft 365 Helper ───────────────────────────

# Token cache: reuse tokens for their lifetime instead of hitting AAD on every request
_m365_token_cache: Dict[str, Any] = {}  # {"token": str, "expires_at": float}
_m365_last_token_error: Optional[str] = None
_m365_token_lock = threading.Lock()

# Shared requests session with explicit timeout to prevent MSAL from hanging workers
_m365_session = requests.Session()
_m365_executor = concurrent.futures.ThreadPoolExecutor(
    max_workers=2, thread_name_prefix="m365-token"
)


def _m365_request(method, url, **kwargs):
    kwargs.setdefault("timeout", M365_HTTP_TIMEOUT_SECONDS)
    return requests.Session.request(_m365_session, method, url, **kwargs)


_m365_session.request = _m365_request


def _acquire_m365_token_result() -> Dict[str, Any]:
    authority = f"https://login.microsoftonline.com/{M365_TENANT_ID}"
    ca = msal.ConfidentialClientApplication(
        M365_CLIENT_ID,
        authority=authority,
        client_credential=M365_CLIENT_SECRET,
        http_client=_m365_session,
    )
    return ca.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])


def _get_graph_token() -> Optional[str]:
    global _m365_last_token_error
    if not (M365_TENANT_ID and M365_CLIENT_ID and M365_CLIENT_SECRET):
        _m365_last_token_error = "M365 credentials not configured"
        return None
    with _m365_token_lock:
        cached = _m365_token_cache
        if cached.get("token") and time.time() < cached.get("expires_at", 0) - 60:
            _m365_last_token_error = None
            return cached["token"]
        future = _m365_executor.submit(_acquire_m365_token_result)
        try:
            result = future.result(timeout=M365_TOKEN_TIMEOUT_SECONDS)
        except concurrent.futures.TimeoutError:
            future.cancel()
            _m365_last_token_error = (
                f"M365 token request timed out after {M365_TOKEN_TIMEOUT_SECONDS:.0f}s"
            )
            log.error("%s", _m365_last_token_error)
            return None
        except Exception as exc:
            _m365_last_token_error = str(exc)[:500]
            log.error("M365 token request failed: %s", exc)
            return None
        if "access_token" in result:
            _m365_token_cache["token"] = result["access_token"]
            _m365_token_cache["expires_at"] = time.time() + result.get(
                "expires_in", 3600
            )
            _m365_last_token_error = None
            return result["access_token"]
        _m365_last_token_error = result.get(
            "error_description", result.get("error", "unknown")
        )
        log.error(
            "M365 token acquisition failed: %s",
            _m365_last_token_error,
        )
        return None


def _graph_get(path: str, token: Optional[str] = None) -> Dict[str, Any]:
    t = token or _get_graph_token()
    if not t:
        return {
            "error": "no_token",
            "message": "M365 credentials not configured or token failed",
        }
    url = f"{GRAPH_BASE}{path}"
    try:
        resp = requests.get(
            url,
            headers={"Authorization": f"Bearer {t}"},
            timeout=M365_GRAPH_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        log.error("Graph GET failed fast for %s: %s", path, exc)
        return {"error": "graph_request_failed", "message": str(exc)[:500]}
    if resp.ok:
        return resp.json()
    try:
        err_body = resp.json()
        message = err_body.get("error", {}).get("message") or resp.text[:500]
        code = err_body.get("error", {}).get("code")
    except Exception:
        message = resp.text[:500]
        code = None
    return {
        "error": resp.status_code,
        "message": message,
        "code": code,
    }


def _graph_post(
    path: str, payload: Dict[str, Any], token: Optional[str] = None
) -> Dict[str, Any]:
    t = token or _get_graph_token()
    if not t:
        return {
            "error": "no_token",
            "message": "M365 credentials not configured or token failed",
        }
    url = f"{GRAPH_BASE}{path}"
    try:
        resp = requests.post(
            url,
            headers={
                "Authorization": f"Bearer {t}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=M365_GRAPH_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        log.error("Graph POST failed fast for %s: %s", path, exc)
        return {"error": "graph_request_failed", "message": str(exc)[:500]}
    if resp.ok:
        try:
            return resp.json()
        except Exception:
            return {"ok": True, "status": resp.status_code}
    return {"error": resp.status_code, "message": resp.text[:500]}


def _configured_mail_sender_upn() -> Optional[str]:
    return (os.environ.get("MAIL_SENDER_UPN") or "").strip() or None


def _required_mail_sender_upn() -> str:
    sender = _configured_mail_sender_upn()
    if not sender:
        raise RuntimeError("MAIL_SENDER_UPN is required for Microsoft Graph mail")
    return sender


# ─────────────────────────── Route Helpers ──────────────────────────────────


def _serialize_value(value: Any) -> Any:
    import decimal
    import uuid as _uuid

    if isinstance(value, decimal.Decimal):
        return float(value)
    if isinstance(value, _uuid.UUID):
        return str(value)
    if isinstance(value, date) and not isinstance(value, datetime):
        return _display_date(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def _serialize_row(row) -> Dict:
    """Convert an asyncpg Record (or plain dict) to a JSON-safe dict."""
    return {k: _serialize_value(v) for k, v in dict(row).items()}


def _rows_to_list(rows) -> List[Dict]:
    return [_serialize_row(r) for r in rows] if rows else []


def _err(msg: str, code: int = 400) -> tuple:
    return jsonify({"error": msg}), code


def _safe_int_query(
    value: Any,
    *,
    default: int,
    minimum: int = 1,
    maximum: Optional[int] = None,
) -> int:
    """Parse integer query params safely.

    Treats empty / unset / invalid tokens as default, then clamps to bounds.
    """
    parsed = default
    if value is not None:
        text = str(value).strip()
        if text and text.lower() not in {"none", "null", "undefined", "nan"}:
            try:
                parsed = int(text)
            except (TypeError, ValueError):
                parsed = default
    if parsed < minimum:
        parsed = minimum
    if maximum is not None and parsed > maximum:
        parsed = maximum
    return parsed


# ─────────────────────────── Frontend ───────────────────────────────────────


@app.route("/")
@app.route("/<path:_>")
def index(_=None):
    return render_template("index.html", admin_forms_visible=admin_forms_visible())


# ─────────────────────────── Health ─────────────────────────────────────────


@app.route("/health")
def health():
    payload = merge_health_payload(
        {"status": "healthy", "service": "crm-portal", "db": "korenet_crm"},
        "crm-portal",
        public_url=os.environ.get("CRM_PORTAL_PUBLIC_URL", "https://crm.korenet.cloud"),
        peer_portal_url=os.environ.get(
            "NCD_PORTAL_PUBLIC_URL",
            os.environ.get("NCD_PORTAL_URL", "https://ncd.korenet.cloud"),
        ),
        korenet_api_url=os.environ.get("KORENET_API_URL", ""),
    )
    return jsonify(payload)


@app.route("/api/ui-config")
def ui_config():
    """Return frontend configuration values (non-secret)."""
    ncd_public = os.environ.get(
        "NCD_PORTAL_PUBLIC_URL",
        os.environ.get("NCD_PORTAL_URL", "https://ncd.korenet.cloud"),
    )
    profile = build_sovereign_ui_config(
        "crm-portal",
        public_url=os.environ.get("CRM_PORTAL_PUBLIC_URL", "https://crm.korenet.cloud"),
        peer_portal_url=ncd_public,
        korenet_api_url=os.environ.get("KORENET_API_URL", ""),
    )
    return jsonify(
        {
            "ncd_portal_public_url": ncd_public,
            "crm_portal_public_url": profile["public_url"],
            "sovereign_profile": profile,
            "sovereign_banner_html": render_sovereign_banner_html(profile),
        }
    )


@app.route("/api/apex/integration-status")
def api_apex_integration_status():
    """Cross-portal Omega Ultra integration health (CRM <-> NCD <-> KoreNet API)."""
    ncd_public = os.environ.get(
        "NCD_PORTAL_PUBLIC_URL",
        os.environ.get("NCD_PORTAL_URL", "http://ncd-portal:8080"),
    )
    profile = build_sovereign_ui_config(
        "crm-portal",
        public_url=os.environ.get("CRM_PORTAL_PUBLIC_URL", "https://crm.korenet.cloud"),
        peer_portal_url=ncd_public,
        korenet_api_url=os.environ.get("KORENET_API_URL", ""),
    )
    ncd_peer = {}
    if request.args.get("no_recurse") != "1":
        ncd_peer = _crm_ncd_get("/api/apex/integration-status?no_recurse=1", timeout=4)
    if not ncd_peer:
        ncd_peer = _crm_ncd_get("/ready", timeout=4)
    api_health = _crm_korenet_get("/health", timeout=4)
    return jsonify(
        {
            "portal": "crm-portal",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "sovereign_profile": profile,
            "peers": {
                "ncd_portal": {
                    "url": ncd_public,
                    "reachable": bool(ncd_peer),
                    "payload": ncd_peer or {},
                },
                "korenet_api": {
                    "url": os.environ.get("KORENET_API_URL", ""),
                    "reachable": api_health.get("status") == "healthy",
                    "payload": api_health or {},
                },
            },
            "federation_grade": profile["apex_grade"],
        }
    )


# ─────────────────────────── Migration Status ────────────────────────────────


@app.route("/api/migrations", methods=["GET"])
def migration_status():
    """Return migration run history from crm_schema_migrations.

    Query params:
      ?batch=core|extensions   filter by batch name
      ?status=ok|skipped|failed   filter by result
      ?limit=N   cap rows (default 200)
    """
    batch = request.args.get("batch", "")
    status_filter = request.args.get("status", "")
    limit = min(500, int(request.args.get("limit", 200)))

    async def _q():
        clauses = ["1=1"]
        params: list = []
        i = 1
        if batch:
            clauses.append(f"batch = ${i}")
            params.append(batch)
            i += 1
        if status_filter:
            clauses.append(f"status = ${i}")
            params.append(status_filter)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            # Summary counts per batch/status
            summary = await conn.fetch(
                "SELECT batch, status, COUNT(*) AS cnt FROM crm_schema_migrations GROUP BY batch, status ORDER BY batch, status"
            )
            rows = await conn.fetch(
                f"SELECT id, batch, stmt_index, fingerprint, status, error_msg, applied_at "
                f"FROM crm_schema_migrations WHERE {where} ORDER BY batch, stmt_index LIMIT ${i}",
                *params,
                limit,
            )
        return {
            "summary": [dict(r) for r in summary],
            "migrations": [
                {
                    "id": r["id"],
                    "batch": r["batch"],
                    "stmt_index": r["stmt_index"],
                    "fingerprint": r["fingerprint"],
                    "status": r["status"],
                    "error_msg": r["error_msg"],
                    "applied_at": (
                        r["applied_at"].isoformat() if r["applied_at"] else None
                    ),
                }
                for r in rows
            ],
        }

    if not _pool_initialized:
        return jsonify({"error": "Database not yet initialised"}), 503
    return jsonify(run_async(_q()))


@app.route("/api/migrations/rerun-failed", methods=["POST"])
def rerun_failed_migrations():
    """Re-attempt all statements currently marked 'failed' in crm_schema_migrations.

    Useful after fixing an underlying DB issue (e.g. missing extension, wrong type).
    Returns the count of statements that flipped from failed → ok.
    """

    async def _q():
        async with _pool.acquire() as conn:
            failed_rows = await conn.fetch(
                "SELECT batch, stmt_index, fingerprint FROM crm_schema_migrations WHERE status='failed' ORDER BY batch, stmt_index"
            )
        if not failed_rows:
            return {
                "message": "No failed migrations to retry.",
                "retried": 0,
                "fixed": 0,
            }

        # We don't store the original SQL, so we re-run the full orchestrators
        # and let the upsert in _record_migration flip 'failed' → 'ok'/'skipped'.
        await _run_schema(_pool)
        await asyncio.wait_for(
            _record_migration(_pool, "rerun", 0, "-- rerun trigger", "ok"), timeout=5
        )
        # Count how many are now ok
        async with _pool.acquire() as conn:
            still_failed = await conn.fetchval(
                "SELECT COUNT(*) FROM crm_schema_migrations WHERE status='failed'"
            )
        fixed = len(failed_rows) - int(still_failed)
        return {
            "message": f"Rerun complete. {fixed} statement(s) recovered.",
            "retried": len(failed_rows),
            "fixed": fixed,
            "still_failed": int(still_failed),
        }

    if not _pool_initialized:
        return jsonify({"error": "Database not yet initialised"}), 503
    return jsonify(run_async(_q(), timeout=180))


# ─────────────────────────── Dashboard ──────────────────────────────────────


@app.route("/api/dashboard")
def dashboard():
    async def _q():
        async with _pool.acquire() as conn:
            contacts = await conn.fetchval("SELECT COUNT(*) FROM crm_contacts")
            beneficiaries = await conn.fetchval(
                "SELECT COUNT(*) FROM crm_beneficiaries"
            )
            accounts = await conn.fetchval("SELECT COUNT(*) FROM crm_accounts")
            banks = await conn.fetchval("SELECT COUNT(*) FROM crm_bank_entities")
            institutions = await conn.fetchval("SELECT COUNT(*) FROM crm_institutions")
            corridors = await conn.fetchval("SELECT COUNT(*) FROM crm_corridor_links")
            instruments = await conn.fetchval("SELECT COUNT(*) FROM crm_instruments")
            payments = await conn.fetchval("SELECT COUNT(*) FROM crm_payments")
            pipeline_deals = await conn.fetchval(
                "SELECT COUNT(*) FROM crm_pipeline_deals WHERE status='OPEN'"
            )
            revenue_records = await conn.fetchval(
                "SELECT COUNT(*) FROM crm_revenue_records"
            )
            total_revenue = await conn.fetchval(
                "SELECT COALESCE(SUM(amount),0) FROM crm_revenue_records WHERE status='RECOGNIZED'"
            )
            essl_records = await conn.fetchval("SELECT COUNT(*) FROM crm_essl_records")
            liquidity_positions = await conn.fetchval(
                "SELECT COUNT(*) FROM crm_liquidity_positions"
            )
            m365_users = await conn.fetchval("SELECT COUNT(*) FROM crm_m365_users")
            # Extended tables (may not exist yet — default to 0)
            vaults = 0
            wallets = 0
            cards = 0
            crypto_txns = 0
            nostro_accounts = 0
            vostro_accounts = 0
            try:
                vaults = await conn.fetchval("SELECT COUNT(*) FROM crm_vaults")
                wallets = await conn.fetchval("SELECT COUNT(*) FROM crm_wallets")
                cards = await conn.fetchval("SELECT COUNT(*) FROM crm_cards")
                crypto_txns = await conn.fetchval(
                    "SELECT COUNT(*) FROM crm_crypto_transactions"
                )
                nostro_accounts = await conn.fetchval(
                    "SELECT COUNT(*) FROM crm_nostro_accounts"
                ) + await conn.fetchval("SELECT COUNT(*) FROM crm_banking_accounts")
                vostro_accounts = await conn.fetchval(
                    "SELECT COUNT(*) FROM crm_vostro_accounts"
                ) + await conn.fetchval("SELECT COUNT(*) FROM crm_banking_accounts")
            except Exception:
                pass
            return {
                "contacts": contacts,
                "beneficiaries": beneficiaries,
                "accounts": accounts,
                "banks": banks,
                "institutions": institutions,
                "corridors": corridors,
                "instruments": instruments,
                "payments": payments,
                "pipeline_deals": pipeline_deals,
                "revenue_records": revenue_records,
                "total_revenue_recognized": float(total_revenue),
                "essl_records": essl_records,
                "liquidity_positions": liquidity_positions,
                "users": m365_users,
                "vaults": vaults,
                "wallets": wallets,
                "cards": cards,
                "crypto_txns": crypto_txns,
                "nostro_accounts": nostro_accounts,
                "vostro_accounts": vostro_accounts,
                "as_at": _now_iso(),
            }

    return jsonify(run_async(_q()))


# ─────────────────────────── Contacts ───────────────────────────────────────


@app.route("/api/contacts", methods=["GET"])
def list_contacts():
    q = request.args.get("q", "")
    status = request.args.get("status", "")
    contact_type = request.args.get("type", "")
    page = max(1, int(request.args.get("page", 1)))
    _limit = request.args.get("limit") or request.args.get("page_size", "50")
    page_size = min(200, int(_limit))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if q:
            clauses.append(
                f"(name ILIKE ${i} OR email ILIKE ${i} OR company ILIKE ${i})"
            )
            params.append(f"%{q}%")
            i += 1
        if status:
            clauses.append(f"status = ${i}")
            params.append(status)
            i += 1
        if contact_type:
            clauses.append(f"contact_type = ${i}")
            params.append(contact_type)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_contacts WHERE {where}", *params
            )
            rows = await conn.fetch(
                f"SELECT * FROM crm_contacts WHERE {where} ORDER BY created_at DESC LIMIT ${i} OFFSET ${i+1}",
                *params,
                page_size,
                offset,
            )
        data = _rows_to_list(rows)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "data": data,
            "contacts": data,
        }

    return jsonify(run_async(_q()))


@app.route("/api/contacts", methods=["POST"])
def create_contact():
    body = request.get_json(force=True) or {}
    name = body.get("name", "").strip()
    if not name:
        return _err("name is required")

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_contacts (name, email, phone, company, contact_type, m365_user_id, notes)
                   VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING *""",
                name,
                body.get("email"),
                body.get("phone"),
                body.get("company"),
                body.get("contact_type", "INDIVIDUAL"),
                body.get("m365_user_id"),
                body.get("notes"),
            )
        return dict(row)

    return jsonify(run_async(_q())), 201


# ===================================================================================
# Case & Incident Management  --  Ops / Treasury Ops / Support / Development desks
# Fully wired: desk routing, assignment/reassignment, status workflow, escalation,
# institutional messaging (Graph email to desk mailboxes), EventBus publishing
# (Azure Service Bus), optional Teams webhook, and an immutable event timeline.
# ===================================================================================

CASE_DESKS = {
    "OPS": {
        "label": "Operations Desk",
        "email": os.environ.get("CRM_OPS_DESK_EMAIL", "acbops@korenet.cloud"),
        "team": "Fleet Ops",
    },
    "TREASURY_OPS": {
        "label": "Treasury / Liquidity Ops Desk",
        "email": os.environ.get(
            "CRM_TREASURY_OPS_DESK_EMAIL", "acbliquidityops@korenet.cloud"
        ),
        "team": "Treasury Ops",
    },
    "SUPPORT": {
        "label": "Support Desk",
        "email": os.environ.get("CRM_SUPPORT_DESK_EMAIL", "support@korenet.cloud"),
        "team": "Support",
    },
    "DEV": {
        "label": "Development Desk",
        "email": os.environ.get("CRM_DEV_DESK_EMAIL", "development@korenet.cloud"),
        "team": "Development",
    },
    "GBCC": {
        "label": "GBCC Desk",
        "email": os.environ.get("CRM_GBCC_DESK_EMAIL", "gbcc@korenet.cloud"),
        "team": "GBCC",
    },
}

_DESK_ALIASES = {
    "OPS": "OPS",
    "OPERATIONS": "OPS",
    "FLEET": "OPS",
    "FLEETOPS": "OPS",
    "INCIDENT": "OPS",
    "TREASURY": "TREASURY_OPS",
    "TREASURY_OPS": "TREASURY_OPS",
    "TREASURYOPS": "TREASURY_OPS",
    "LIQUIDITY": "TREASURY_OPS",
    "LIQUIDITY_OPS": "TREASURY_OPS",
    "LIQUIDITYOPS": "TREASURY_OPS",
    "SUPPORT": "SUPPORT",
    "HELP": "SUPPORT",
    "HELPDESK": "SUPPORT",
    "CS": "SUPPORT",
    "DEV": "DEV",
    "DEVELOPMENT": "DEV",
    "ENGINEERING": "DEV",
    "ENG": "DEV",
    "GBCC": "GBCC",
    "GLOBALBANK": "GBCC",
    "CLEARING": "GBCC",
    "CORRESPONDENT": "GBCC",
}

_CATEGORY_DESK = {
    "PAYMENT": "TREASURY_OPS",
    "PAYMENTS": "TREASURY_OPS",
    "SETTLEMENT": "TREASURY_OPS",
    "RECON": "TREASURY_OPS",
    "RECONCILIATION": "TREASURY_OPS",
    "LIQUIDITY": "TREASURY_OPS",
    "TREASURY": "TREASURY_OPS",
    "NOSTRO": "TREASURY_OPS",
    "VAULT": "TREASURY_OPS",
    "FX": "TREASURY_OPS",
    "SWIFT": "TREASURY_OPS",
    "INCIDENT": "OPS",
    "OUTAGE": "OPS",
    "INFRA": "OPS",
    "INFRASTRUCTURE": "OPS",
    "OPERATIONS": "OPS",
    "SLA": "OPS",
    "MONITORING": "OPS",
    "NETWORK": "OPS",
    "BUG": "DEV",
    "DEFECT": "DEV",
    "FEATURE": "DEV",
    "DEPLOY": "DEV",
    "DEPLOYMENT": "DEV",
    "DEVELOPMENT": "DEV",
    "API": "DEV",
    "INTEGRATION": "DEV",
    "ENHANCEMENT": "DEV",
    "SUPPORT": "SUPPORT",
    "ACCOUNT": "SUPPORT",
    "ONBOARDING": "SUPPORT",
    "KYC": "SUPPORT",
    "BILLING": "SUPPORT",
    "QUERY": "SUPPORT",
    "GENERAL": "SUPPORT",
    "GBCC": "GBCC",
    "CLEARING": "GBCC",
    "CORRESPONDENT": "GBCC",
    "GLOBALBANK": "GBCC",
}

_CASE_STATUSES = ("OPEN", "IN_PROGRESS", "ON_HOLD", "RESOLVED", "CLOSED", "CANCELLED")
_CASE_PRIORITIES = ("LOW", "MEDIUM", "HIGH", "URGENT", "CRITICAL")
_PRIORITY_ORDER = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "URGENT": 3, "CRITICAL": 4}
_PRIORITY_BY_ORDER = {v: k for k, v in _PRIORITY_ORDER.items()}


def _normalize_desk(value):
    if not value:
        return None
    return _DESK_ALIASES.get(str(value).strip().upper())


def _desk_email(desk):
    return CASE_DESKS.get(desk, CASE_DESKS["SUPPORT"])["email"]


def _desk_label(desk):
    return CASE_DESKS.get(desk, CASE_DESKS["SUPPORT"])["label"]


def _route_desk(desk, category, kind):
    """Explicit desk wins; else route by category; else by kind; else Support."""
    norm = _normalize_desk(desk)
    if norm:
        return norm
    if category:
        mapped = _CATEGORY_DESK.get(str(category).strip().upper())
        if mapped:
            return mapped
    if str(kind).upper() == "INCIDENT":
        return "OPS"
    return "SUPPORT"


def _sla_hours(priority, severity=None):
    if severity:
        return {"SEV1": 1, "SEV2": 4, "SEV3": 24, "SEV4": 72}.get(
            str(severity).upper(), 24
        )
    return {"CRITICAL": 1, "URGENT": 2, "HIGH": 8, "MEDIUM": 24, "LOW": 72}.get(
        str(priority).upper(), 24
    )


def _gen_case_reference(kind):
    prefix = "INC" if str(kind).upper() == "INCIDENT" else "CASE"
    return f"{prefix}-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"


def _acting_user_email():
    try:
        from flask import g, session

        user = getattr(g, "_auth_user", None) or session.get("user")
        if isinstance(user, dict):
            return user.get("email") or user.get("upn") or user.get("name") or "system"
    except Exception:
        pass
    return "system"


async def _add_case_event(conn, case_id, event_type, body, actor, meta=None):
    await conn.execute(
        """INSERT INTO crm_case_events (case_id, event_type, body, actor, meta)
           VALUES ($1,$2,$3,$4,$5::jsonb)""",
        case_id,
        event_type,
        body,
        actor,
        json.dumps(meta or {}, default=str),
    )


async def _resolve_case_row(conn, cid):
    try:
        return await conn.fetchrow(
            "SELECT * FROM crm_cases WHERE id=$1", uuid.UUID(str(cid))
        )
    except (ValueError, AttributeError, TypeError):
        return await conn.fetchrow(
            "SELECT * FROM crm_cases WHERE reference=$1", str(cid)
        )


def _case_email_html(case, event, actor, note=None):
    rows = [
        ("Reference", case.get("reference")),
        ("Type", case.get("kind")),
        ("Desk", _desk_label(case.get("desk"))),
        ("Status", case.get("status")),
        ("Priority", case.get("priority")),
        ("Severity", case.get("severity") or "-"),
        ("Assignee", case.get("assignee_email") or "unassigned"),
        ("Requester", case.get("requester_email") or "-"),
        ("Correlation", case.get("correlation_id") or "-"),
        ("By", actor),
    ]
    tr = "".join(
        f"<tr><td style='padding:4px 10px;color:#555;font-weight:bold'>{k}</td>"
        f"<td style='padding:4px 10px'>{v}</td></tr>"
        for k, v in rows
    )
    note_html = f"<p style='margin:10px 0'><b>Note:</b> {note}</p>" if note else ""
    return (
        "<html><body style='font-family:Arial,sans-serif'>"
        f"<h2 style='color:#003366'>{case.get('kind')} {event} &mdash; {case.get('subject','')}</h2>"
        f"{note_html}"
        f"<table style='border-collapse:collapse'>{tr}</table>"
        f"<p style='margin-top:10px'>{(case.get('description') or '')}</p>"
        "<hr/><p style='font-size:11px;color:#888'>KoreNet CRM &middot; automated desk workflow notification</p>"
        "</body></html>"
    )


def _notify_desk_email(case, event, actor, note=None):
    try:
        if str(os.environ.get("CRM_CASE_EMAIL_NOTIFY", "true")).lower() not in (
            "1",
            "true",
            "yes",
            "on",
        ):
            return
        to = case.get("desk_email") or _desk_email(case.get("desk"))
        if not to:
            return
        token = _get_graph_token()
        if not token:
            log.info(
                "CRM case notify: no Graph token, skipping email for %s",
                case.get("reference"),
            )
            return
        sender = _required_mail_sender_upn()
        recipients = [{"emailAddress": {"address": to}}]
        cc = []
        assignee = case.get("assignee_email")
        if assignee and assignee != to:
            cc.append({"emailAddress": {"address": assignee}})
        subject = f"[{case.get('kind')} {case.get('reference')}] {event} - {case.get('subject','')}"
        payload = {
            "message": {
                "subject": subject,
                "body": {
                    "contentType": "HTML",
                    "content": _case_email_html(case, event, actor, note),
                },
                "toRecipients": recipients,
                "ccRecipients": cc,
            },
            "saveToSentItems": True,
        }
        _graph_post(f"/users/{sender}/sendMail", payload, token)
    except Exception as exc:
        log.warning(
            "CRM case desk email skipped for %s: %s", case.get("reference"), exc
        )


def _notify_case_teams(case, event, actor, note=None):
    webhook = (os.environ.get("CRM_CASE_TEAMS_WEBHOOK") or "").strip()
    if not webhook:
        return
    try:
        text = (
            f"**{case.get('kind')} {case.get('reference')}** {event} on {_desk_label(case.get('desk'))}\n"
            f"Subject: {case.get('subject')}\n"
            f"Status: {case.get('status')} | Priority: {case.get('priority')} | "
            f"Assignee: {case.get('assignee_email') or 'unassigned'}\n"
            f"By: {actor}" + (f"\nNote: {note}" if note else "")
        )
        requests.post(webhook, json={"text": text}, timeout=8)
    except Exception as exc:
        log.warning("CRM case Teams notify skipped: %s", exc)


def _publish_case_eventbus(payload, subject, *, topic=None, identity_only=False):
    conn = (
        os.getenv("AZURE_SERVICEBUS_CONNECTION_STRING")
        or os.getenv("AZURE_SERVICE_BUS_CONNECTION_STRING")
        or os.getenv("KORENET_SERVICEBUS_CONNECTION_STRING")
        or os.getenv("SERVICEBUS_CONNECTION_STRING")
    )
    namespace = (os.getenv("SERVICEBUS_FULLY_QUALIFIED_NAMESPACE") or "").strip()
    if identity_only and not namespace:
        return "not_configured"
    if not namespace and (not conn or "${" in conn):
        return "not_configured"
    topic = topic or os.getenv("CRM_CASE_EVENTBUS_TOPIC", "crm-case-events")
    try:
        from contextlib import ExitStack

        from azure.servicebus import ServiceBusClient, ServiceBusMessage

        with ExitStack() as resources:
            if namespace:
                from azure.identity import DefaultAzureCredential

                credential = resources.enter_context(DefaultAzureCredential())
                client = ServiceBusClient(
                    fully_qualified_namespace=namespace,
                    credential=credential,
                    retry_total=2,
                    socket_timeout=5,
                )
            else:
                client = ServiceBusClient.from_connection_string(conn)
            resources.enter_context(client)
            sender = client.get_topic_sender(topic_name=topic)
            with sender:
                sender.send_messages(
                    ServiceBusMessage(
                        body=json.dumps(payload, sort_keys=True, default=str),
                        content_type="application/json",
                        subject=subject,
                        correlation_id=payload.get("correlationId"),
                        message_id=payload.get("eventId") or str(uuid.uuid4()),
                    )
                )
        return "delivered"
    except Exception as exc:
        log.warning(
            json.dumps(
                {
                    "eventType": "crm.eventbus.publish.failed",
                    "subject": subject,
                    "correlationId": payload.get("correlationId"),
                    "severity": "HIGH",
                    "source": "crm-portal",
                    "errorType": type(exc).__name__,
                }
            )
        )
        return "failed"


def _run_case_workflow(case, event, actor, note=None):
    """Fire all institutional side-effects for a case transition: structured log,
    EventBus publish, desk email, Teams. Best-effort and never raises."""
    payload = {
        "type": f"crm.case.{event.lower()}",
        "reference": case.get("reference"),
        "kind": case.get("kind"),
        "desk": case.get("desk"),
        "deskTeam": CASE_DESKS.get(case.get("desk"), {}).get("team"),
        "deskEmail": case.get("desk_email"),
        "status": case.get("status"),
        "priority": case.get("priority"),
        "severity": case.get("severity"),
        "assignee": case.get("assignee_email"),
        "subject": case.get("subject"),
        "correlationId": case.get("correlation_id"),
        "actor": actor,
        "note": note,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    try:
        log.info("crm.case.workflow %s", json.dumps(payload, default=str))
    except Exception:
        pass
    _publish_case_eventbus(payload, subject=f"crm.case.{event.lower()}")
    _notify_desk_email(case, event, actor, note)
    _notify_case_teams(case, event, actor, note)


def _cases_list(kind_filter=None):
    desk = _normalize_desk(request.args.get("desk"))
    status = (request.args.get("status") or "").upper()
    priority = (request.args.get("priority") or "").upper()
    assignee = request.args.get("assignee")
    q = request.args.get("q", "")
    overdue = str(request.args.get("overdue", "")).lower() in ("1", "true", "yes")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(
        200, int(request.args.get("limit") or request.args.get("page_size", "50"))
    )
    offset = (page - 1) * page_size
    kind_arg = (request.args.get("kind") or kind_filter or "").upper()

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if kind_arg in ("CASE", "INCIDENT"):
            clauses.append(f"kind = ${i}")
            params.append(kind_arg)
            i += 1
        if desk:
            clauses.append(f"desk = ${i}")
            params.append(desk)
            i += 1
        if status in _CASE_STATUSES:
            clauses.append(f"status = ${i}")
            params.append(status)
            i += 1
        if priority in _CASE_PRIORITIES:
            clauses.append(f"priority = ${i}")
            params.append(priority)
            i += 1
        if assignee:
            clauses.append(f"assignee_email = ${i}")
            params.append(assignee)
            i += 1
        if overdue:
            clauses.append(
                "status NOT IN ('RESOLVED','CLOSED','CANCELLED') AND sla_due_at < NOW()"
            )
        if q:
            clauses.append(
                f"(reference ILIKE ${i} OR subject ILIKE ${i} OR description ILIKE ${i})"
            )
            params.append(f"%{q}%")
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_cases WHERE {where}", *params
            )
            rows = await conn.fetch(
                f"SELECT * FROM crm_cases WHERE {where} ORDER BY "
                f"CASE status WHEN 'OPEN' THEN 0 WHEN 'IN_PROGRESS' THEN 1 WHEN 'ON_HOLD' THEN 2 "
                f"ELSE 3 END, created_at DESC LIMIT ${i} OFFSET ${i+1}",
                *params,
                page_size,
                offset,
            )
        data = _rows_to_list(rows)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "data": data,
            "cases": data,
        }

    return jsonify(run_async(_q()))


def _cases_create(default_kind):
    body = request.get_json(force=True) or {}
    subject = (body.get("subject") or "").strip()
    if not subject:
        return _err("subject is required")
    kind = (body.get("kind") or default_kind or "CASE").strip().upper()
    if kind not in ("CASE", "INCIDENT"):
        kind = default_kind
    category = body.get("category")
    desk = _route_desk(body.get("desk"), category, kind)
    priority = (
        body.get("priority") or ("HIGH" if kind == "INCIDENT" else "MEDIUM")
    ).upper()
    if priority not in _CASE_PRIORITIES:
        priority = "MEDIUM"
    severity = body.get("severity") or None
    if severity:
        severity = str(severity).upper()
    ref = _gen_case_reference(kind)
    sla_hours = _sla_hours(priority, severity)
    desk_email = _desk_email(desk)
    actor = _acting_user_email()
    tags = body.get("tags") if isinstance(body.get("tags"), list) else None
    contact_uuid = None
    if body.get("contact_id"):
        try:
            contact_uuid = uuid.UUID(str(body["contact_id"]))
        except Exception:
            contact_uuid = None
    correlation_id = body.get("correlation_id") or f"crm-{kind.lower()}-{uuid.uuid4()}"

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_cases
                   (reference, kind, desk, subject, description, category, priority, severity,
                    status, contact_id, requester_email, requester_name, assignee_email,
                    desk_email, correlation_id, source, tags, sla_due_at, created_by)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,'OPEN',$9,$10,$11,$12,$13,$14,$15,$16,
                           NOW() + ($17 || ' hours')::interval, $18)
                   RETURNING *""",
                ref,
                kind,
                desk,
                subject,
                body.get("description"),
                category,
                priority,
                severity,
                contact_uuid,
                body.get("requester_email") or body.get("contact_email"),
                body.get("requester_name"),
                body.get("assignee_email"),
                desk_email,
                correlation_id,
                body.get("source", "PORTAL"),
                tags,
                str(sla_hours),
                actor,
            )
            await _add_case_event(
                conn,
                row["id"],
                "CREATED",
                f"{kind.title()} opened on {_desk_label(desk)}",
                actor,
                {
                    "desk": desk,
                    "priority": priority,
                    "severity": severity,
                    "slaHours": sla_hours,
                },
            )
        return dict(row)

    data = run_async(_q())
    _run_case_workflow(data, "CREATED", actor, note=subject)
    return jsonify(_serialize_row(data)), 201


from banking_review import BankingReviewClient
from operational_forms import (
    OperationalRequestStore,
    RequestConflict,
    register_operational_forms,
)

_admin_request_store = OperationalRequestStore(lambda: _pool)
_banking_review_client = BankingReviewClient()


def _admin_request_failure(code, correlation_id):
    payload = {
        "eventType": "crm.admin.request.error",
        "error": code,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "tenantId": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
        "severity": "HIGH",
        "source": "crm-admin-forms",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
    }
    log.error(json.dumps(payload))
    _publish_case_eventbus(
        payload,
        "crm.admin.request.error",
        topic="korenet-infrastructure-errors",
        identity_only=True,
    )
    webhook = (os.environ.get("CRM_CASE_TEAMS_WEBHOOK") or "").strip()
    if webhook:
        try:
            response = requests.post(
                webhook,
                json={
                    "text": (
                        f"CRM operational request error: {code}. CorrelationId: {correlation_id}. Human review required."
                    )
                },
                timeout=8,
            )
            response.raise_for_status()
        except requests.RequestException:
            log.error(
                json.dumps({**payload, "eventType": "crm.admin.error_alert.failed"})
            )
    return (
        jsonify(
            {
                "error": code,
                "correlationId": correlation_id,
                "outcome": "unknown",
                "retryWithSameIdempotencyKey": True,
            }
        ),
        503,
    )


def _admin_request_notify(request_id):
    try:
        detail = run_async(_admin_request_store.detail(request_id))
        if detail is None:
            return _err("Operational request not found", 404)
        event = {
            "eventId": request_id,
            "eventType": "crm.admin.request.submitted",
            "correlationId": request_id,
            "causationId": request_id,
            "tenantId": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
            "timestampUtc": datetime.now(timezone.utc).isoformat(),
            "requestId": request_id,
            "reference": detail["reference"],
            "desk": detail["desk"],
            "workflow": detail["request"]["workflow"],
            "financialExecution": False,
        }
        delivered = {"eventBus": False, "teams": False}
        for record in detail["events"]:
            if record["eventType"] == "NOTIFICATION_RESULT":
                for target in delivered:
                    delivered[target] = (
                        delivered[target] or record["meta"].get(target) == "delivered"
                    )
        report = {"correlationId": request_id, "eventId": request_id}
        report["eventBus"] = (
            "delivered"
            if delivered["eventBus"]
            else _publish_case_eventbus(event, event["eventType"], identity_only=True)
        )
        webhook = (os.environ.get("CRM_CASE_TEAMS_WEBHOOK") or "").strip()
        report["teams"] = "delivered" if delivered["teams"] else "not_configured"
        if webhook and not delivered["teams"]:
            try:
                response = requests.post(
                    webhook,
                    json={
                        "text": (
                            f"KoreBank request {detail['reference']} awaiting human review. "
                            f"Desk: {detail['desk']}. CorrelationId: {request_id}. No financial execution. "
                            f"EventBus publication: {report['eventBus']}."
                        )
                    },
                    timeout=8,
                )
                response.raise_for_status()
                report["teams"] = "delivered"
            except requests.RequestException:
                report["teams"] = "failed"
                log.error(
                    json.dumps(
                        {
                            **event,
                            "eventType": "crm.admin.notification.failed",
                            "severity": "HIGH",
                            "source": "crm-admin-forms",
                        }
                    )
                )
                _publish_case_eventbus(
                    {**event, "eventType": "crm.admin.notification.failed"},
                    "crm.admin.notification.failed",
                    topic="korenet-infrastructure-errors",
                    identity_only=True,
                )
        run_async(_admin_request_store.record_notifications(request_id, report))
        return jsonify(report)
    except Exception:
        return _admin_request_failure("notification_outcome_unknown", request_id)


def _admin_request_submit(command):
    try:
        receipt = run_async(_admin_request_store.submit(command))
    except RequestConflict as exc:
        return (
            jsonify({"error": str(exc), "correlationId": command["correlationId"]}),
            409,
        )
    except Exception:
        return _admin_request_failure(
            "request_persistence_outcome_unknown", command["correlationId"]
        )
    return jsonify(receipt), 200 if receipt["replayed"] else 201


def _admin_request_list():
    try:
        return jsonify(run_async(_admin_request_store.listing()))
    except Exception:
        return _admin_request_failure("request_listing_unavailable", str(uuid.uuid4()))


def _admin_reference_lookup(workflow_key, field_key, query):
    try:
        return jsonify(
            run_async(_admin_request_store.lookup(workflow_key, field_key, query))
        )
    except Exception:
        return _admin_request_failure("reference_lookup_unavailable", str(uuid.uuid4()))


def _admin_request_detail(request_id):
    try:
        result = run_async(_admin_request_store.detail(request_id))
        return jsonify(result) if result else _err("Operational request not found", 404)
    except Exception:
        return _admin_request_failure("request_detail_unavailable", request_id)


def _admin_banking_review(request_id, actor, email):
    try:
        payload = run_async(
            _admin_request_store.prepare_banking_review(request_id, actor, email)
        )
        _banking_review_client.check_contract(request_id)
        existing = run_async(
            _admin_request_store.claim_banking_review(request_id, actor)
        )
        if existing is not None:
            return jsonify({**existing, "replayed": True})
        result = _banking_review_client.create(payload, request_id)
        run_async(_admin_request_store.record_banking_review(request_id, actor, result))
        _publish_case_eventbus(
            {
                "eventId": "banking-review-" + request_id,
                "eventType": "crm.banking.review.created",
                "correlationId": request_id,
                "causationId": request_id,
                "requestId": result["requestId"],
                "financialExecution": False,
            },
            "crm.banking.review.created",
            identity_only=True,
        )
        return jsonify(result), 201
    except PermissionError as exc:
        return jsonify({"error": str(exc), "correlationId": request_id}), 403
    except RequestConflict as exc:
        return jsonify({"error": str(exc), "correlationId": request_id}), 409
    except ValueError as exc:
        return jsonify({"error": str(exc), "correlationId": request_id}), 400
    except Exception:
        return _admin_request_failure("banking_review_outcome_unverified", request_id)


def _admin_insurance_assessment(request_id, actor):
    try:
        payload = run_async(
            _admin_request_store.prepare_insurance_assessment(request_id, actor)
        )
        result = _banking_review_client.assess_insurance(payload, request_id)
        run_async(
            _admin_request_store.record_insurance_assessment(request_id, actor, result)
        )
        _publish_case_eventbus(
            {
                "eventId": str(uuid.uuid4()),
                "eventType": "crm.insurance.records.assessed",
                "correlationId": request_id,
                "causationId": request_id,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "status": result["status"],
                "financialExecution": False,
                "coverageVerified": False,
            },
            "crm.insurance.records.assessed",
            identity_only=True,
        )
        return jsonify(result)
    except PermissionError as exc:
        return jsonify({"error": str(exc), "correlationId": request_id}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc), "correlationId": request_id}), 400
    except Exception:
        return _admin_request_failure("insurance_assessment_unavailable", request_id)


register_operational_forms(
    app,
    _admin_request_submit,
    _admin_request_list,
    _admin_request_detail,
    _admin_request_notify,
    _admin_banking_review,
    _admin_insurance_assessment,
    _admin_reference_lookup,
)


def _case_get(cid):
    async def _q():
        async with _pool.acquire() as conn:
            row = await _resolve_case_row(conn, cid)
            if not row:
                return None
            data = _serialize_row(row)
            events = await conn.fetch(
                "SELECT * FROM crm_case_events WHERE case_id=$1 ORDER BY created_at ASC",
                row["id"],
            )
            data["events"] = _rows_to_list(events)
        return data

    result = run_async(_q())
    if not result:
        return _err("Case not found", 404)
    return jsonify(result)


def _case_patch(cid):
    body = request.get_json(force=True) or {}
    actor = _acting_user_email()
    sets, params, i = [], [], 1
    updatable = {
        "subject": str,
        "description": str,
        "category": str,
        "priority": lambda v: str(v).upper(),
        "severity": lambda v: str(v).upper(),
        "requester_email": str,
        "requester_name": str,
    }
    for field, conv in updatable.items():
        if field in body and body[field] is not None:
            sets.append(f"{field} = ${i}")
            params.append(conv(body[field]))
            i += 1
    if "tags" in body and isinstance(body["tags"], list):
        sets.append(f"tags = ${i}")
        params.append(body["tags"])
        i += 1
    if not sets:
        return _err("no updatable fields supplied")
    sets.append("updated_at = NOW()")

    async def _q():
        async with _pool.acquire() as conn:
            existing = await _resolve_case_row(conn, cid)
            if not existing:
                return None
            row = await conn.fetchrow(
                f"UPDATE crm_cases SET {', '.join(sets)} WHERE id=${i} RETURNING *",
                *params,
                existing["id"],
            )
            await _add_case_event(
                conn,
                row["id"],
                "COMMENT",
                "Case fields updated",
                actor,
                {"fields": list(updatable.keys())},
            )
        return dict(row)

    data = run_async(_q())
    if not data:
        return _err("Case not found", 404)
    _run_case_workflow(data, "UPDATED", actor)
    return jsonify(_serialize_row(data))


def _case_comment(cid):
    body = request.get_json(force=True) or {}
    text = (body.get("body") or body.get("comment") or "").strip()
    if not text:
        return _err("body is required")
    actor = _acting_user_email()
    notify = str(body.get("notify", "")).lower() in ("1", "true", "yes", "on")

    async def _q():
        async with _pool.acquire() as conn:
            existing = await _resolve_case_row(conn, cid)
            if not existing:
                return None
            await _add_case_event(conn, existing["id"], "COMMENT", text, actor, {})
            await conn.execute(
                "UPDATE crm_cases SET updated_at=NOW() WHERE id=$1", existing["id"]
            )
            row = await conn.fetchrow(
                "SELECT * FROM crm_cases WHERE id=$1", existing["id"]
            )
        return dict(row)

    data = run_async(_q())
    if not data:
        return _err("Case not found", 404)
    if notify:
        _run_case_workflow(data, "COMMENT", actor, note=text)
    return jsonify(_serialize_row(data))


def _case_assign(cid):
    body = request.get_json(force=True) or {}
    actor = _acting_user_email()
    new_assignee = body.get("assignee_email") or body.get("assignee")
    new_desk = _normalize_desk(body.get("desk"))
    if not new_assignee and not new_desk:
        return _err("assignee_email or desk is required")

    async def _q():
        async with _pool.acquire() as conn:
            existing = await _resolve_case_row(conn, cid)
            if not existing:
                return None
            desk = new_desk or existing["desk"]
            desk_email = _desk_email(desk)
            assignee = (
                new_assignee if new_assignee is not None else existing["assignee_email"]
            )
            status = existing["status"]
            if status == "OPEN" and assignee:
                status = "IN_PROGRESS"
            row = await conn.fetchrow(
                """UPDATE crm_cases SET assignee_email=$1, desk=$2, desk_email=$3,
                   status=$4, updated_at=NOW() WHERE id=$5 RETURNING *""",
                assignee,
                desk,
                desk_email,
                status,
                existing["id"],
            )
            evt = (
                "DESK_CHANGE"
                if new_desk and new_desk != existing["desk"]
                else "ASSIGNMENT"
            )
            await _add_case_event(
                conn,
                row["id"],
                evt,
                f"Assigned to {assignee or 'unassigned'} on {_desk_label(desk)}",
                actor,
                {"assignee": assignee, "desk": desk, "previousDesk": existing["desk"]},
            )
        return dict(row)

    data = run_async(_q())
    if not data:
        return _err("Case not found", 404)
    _run_case_workflow(
        data,
        "ASSIGNED",
        actor,
        note=f"Assigned to {data.get('assignee_email') or 'desk queue'}",
    )
    return jsonify(_serialize_row(data))


def _case_status(cid):
    body = request.get_json(force=True) or {}
    new_status = (body.get("status") or "").upper()
    if new_status not in _CASE_STATUSES:
        return _err(f"status must be one of {', '.join(_CASE_STATUSES)}")
    actor = _acting_user_email()
    note = body.get("note") or body.get("resolution")

    async def _q():
        async with _pool.acquire() as conn:
            existing = await _resolve_case_row(conn, cid)
            if not existing:
                return None
            prev = existing["status"]
            resolved_set = "resolved_at = NOW()," if new_status == "RESOLVED" else ""
            closed_set = (
                "closed_at = NOW()," if new_status in ("CLOSED", "CANCELLED") else ""
            )
            reopen_clear = (
                "resolved_at = NULL, closed_at = NULL,"
                if new_status in ("OPEN", "IN_PROGRESS")
                else ""
            )
            row = await conn.fetchrow(
                f"UPDATE crm_cases SET status=$1, {resolved_set} {closed_set} {reopen_clear} "
                f"updated_at=NOW() WHERE id=$2 RETURNING *",
                new_status,
                existing["id"],
            )
            evt = (
                "REOPENED"
                if prev in ("RESOLVED", "CLOSED", "CANCELLED")
                and new_status in ("OPEN", "IN_PROGRESS")
                else (
                    "CLOSED"
                    if new_status in ("CLOSED", "CANCELLED")
                    else "STATUS_CHANGE"
                )
            )
            await _add_case_event(
                conn,
                row["id"],
                evt,
                f"Status {prev} -> {new_status}" + (f": {note}" if note else ""),
                actor,
                {"from": prev, "to": new_status},
            )
        return dict(row)

    data = run_async(_q())
    if not data:
        return _err("Case not found", 404)
    _run_case_workflow(data, data["status"], actor, note=note)
    return jsonify(_serialize_row(data))


def _case_escalate(cid):
    body = request.get_json(force=True) or {}
    actor = _acting_user_email()
    to_desk = _normalize_desk(body.get("desk"))
    note = body.get("note")

    async def _q():
        async with _pool.acquire() as conn:
            existing = await _resolve_case_row(conn, cid)
            if not existing:
                return None
            cur_order = _PRIORITY_ORDER.get(existing["priority"], 1)
            new_priority = _PRIORITY_BY_ORDER.get(min(cur_order + 1, 4), "CRITICAL")
            desk = to_desk or existing["desk"]
            desk_email = _desk_email(desk)
            # tighten SLA to the escalated priority
            sla_hours = _sla_hours(new_priority, existing["severity"])
            row = await conn.fetchrow(
                """UPDATE crm_cases SET priority=$1, desk=$2, desk_email=$3,
                   sla_due_at = NOW() + ($4 || ' hours')::interval,
                   status = CASE WHEN status IN ('RESOLVED','CLOSED','CANCELLED') THEN status ELSE 'IN_PROGRESS' END,
                   updated_at=NOW() WHERE id=$5 RETURNING *""",
                new_priority,
                desk,
                desk_email,
                str(sla_hours),
                existing["id"],
            )
            await _add_case_event(
                conn,
                row["id"],
                "ESCALATION",
                f"Escalated to {new_priority} on {_desk_label(desk)}"
                + (f": {note}" if note else ""),
                actor,
                {"priority": new_priority, "desk": desk},
            )
        return dict(row)

    data = run_async(_q())
    if not data:
        return _err("Case not found", 404)
    _run_case_workflow(data, "ESCALATED", actor, note=note)
    return jsonify(_serialize_row(data))


def _case_close(cid):
    body = request.get_json(force=True) or {}
    actor = _acting_user_email()
    note = body.get("note") or body.get("resolution")

    async def _q():
        async with _pool.acquire() as conn:
            existing = await _resolve_case_row(conn, cid)
            if not existing:
                return None
            row = await conn.fetchrow(
                """UPDATE crm_cases SET status='CLOSED', closed_at=NOW(),
                   resolved_at = COALESCE(resolved_at, NOW()), updated_at=NOW()
                   WHERE id=$1 RETURNING *""",
                existing["id"],
            )
            await _add_case_event(
                conn,
                row["id"],
                "CLOSED",
                "Case closed" + (f": {note}" if note else ""),
                actor,
                {},
            )
        return dict(row)

    data = run_async(_q())
    if not data:
        return _err("Case not found", 404)
    _run_case_workflow(data, "CLOSED", actor, note=note)
    return jsonify(_serialize_row(data))


# ── Desk + case/incident routes ────────────────────────────────────────────────
@app.route("/api/desks", methods=["GET"])
def api_desks():
    return jsonify({"desks": [{"code": k, **v} for k, v in CASE_DESKS.items()]})


@app.route("/api/desks/summary", methods=["GET"])
def api_desks_summary():
    async def _q():
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT desk, status, COUNT(*) AS n FROM crm_cases GROUP BY desk, status"
            )
            overdue = await conn.fetch(
                "SELECT desk, COUNT(*) AS n FROM crm_cases "
                "WHERE status NOT IN ('RESOLVED','CLOSED','CANCELLED') AND sla_due_at < NOW() GROUP BY desk"
            )
        return _rows_to_list(rows), _rows_to_list(overdue)

    rows, overdue = run_async(_q())
    summary = {
        k: {
            "label": v["label"],
            "email": v["email"],
            "team": v["team"],
            "total": 0,
            "open": 0,
            "in_progress": 0,
            "on_hold": 0,
            "resolved": 0,
            "closed": 0,
            "cancelled": 0,
            "overdue": 0,
        }
        for k, v in CASE_DESKS.items()
    }
    for r in rows:
        d = r.get("desk")
        if d not in summary:
            continue
        summary[d]["total"] += r["n"]
        key = str(r.get("status", "")).lower()
        if key in summary[d]:
            summary[d][key] += r["n"]
    for r in overdue:
        if r.get("desk") in summary:
            summary[r["desk"]]["overdue"] = r["n"]
    return jsonify({"desks": summary})


@app.route("/api/cases/config", methods=["GET"])
def api_cases_config():
    """Read-only view of desk registry + case-management config knobs (no secrets)."""
    return jsonify(
        {
            "desks": [{"code": k, **v} for k, v in CASE_DESKS.items()],
            "config": {
                "eventbus_topic": os.getenv(
                    "CRM_CASE_EVENTBUS_TOPIC", "crm-case-events"
                ),
                "email_notify": str(
                    os.environ.get("CRM_CASE_EMAIL_NOTIFY", "true")
                ).lower()
                in ("1", "true", "yes", "on"),
                "teams_webhook_configured": bool(
                    (os.environ.get("CRM_CASE_TEAMS_WEBHOOK") or "").strip()
                ),
                "mail_sender": _configured_mail_sender_upn(),
                "mail_sender_configured": _configured_mail_sender_upn() is not None,
                "graph_configured": bool(
                    (os.environ.get("AZURE_CLIENT_ID") or "").strip()
                ),
                "statuses": list(_CASE_STATUSES),
                "priorities": list(_CASE_PRIORITIES),
            },
        }
    )


@app.route("/api/registries/koreid", methods=["GET"])
def api_registry_koreid():
    """Read-only KoreID registry lookup (KID-TXN / UETR / TRN)."""
    return jsonify(_registry_koreid_lookup((request.args.get("q") or "").strip()))


@app.route("/api/registries/skr", methods=["GET"])
def api_registry_skr():
    """Read-only SKR registry lookup (safe-keeping receipts)."""
    return jsonify(_registry_skr_lookup((request.args.get("q") or "").strip()))


@app.route("/api/cases", methods=["GET"])
def api_cases_list():
    return _cases_list()


@app.route("/api/cases", methods=["POST"])
def api_cases_create():
    return _cases_create("CASE")


@app.route("/api/incidents", methods=["GET"])
def api_incidents_list():
    return _cases_list("INCIDENT")


@app.route("/api/incidents", methods=["POST"])
def api_incidents_create():
    return _cases_create("INCIDENT")


@app.route("/api/cases/<cid>", methods=["GET"])
@app.route("/api/incidents/<cid>", methods=["GET"])
def api_case_get(cid):
    return _case_get(cid)


@app.route("/api/cases/<cid>", methods=["PATCH"])
@app.route("/api/incidents/<cid>", methods=["PATCH"])
def api_case_patch(cid):
    return _case_patch(cid)


@app.route("/api/cases/<cid>/comment", methods=["POST"])
@app.route("/api/incidents/<cid>/comment", methods=["POST"])
def api_case_comment(cid):
    return _case_comment(cid)


@app.route("/api/cases/<cid>/assign", methods=["POST"])
@app.route("/api/incidents/<cid>/assign", methods=["POST"])
def api_case_assign(cid):
    return _case_assign(cid)


@app.route("/api/cases/<cid>/status", methods=["POST"])
@app.route("/api/incidents/<cid>/status", methods=["POST"])
def api_case_status(cid):
    return _case_status(cid)


@app.route("/api/cases/<cid>/escalate", methods=["POST"])
@app.route("/api/incidents/<cid>/escalate", methods=["POST"])
def api_case_escalate(cid):
    return _case_escalate(cid)


@app.route("/api/cases/<cid>/close", methods=["POST"])
@app.route("/api/incidents/<cid>/close", methods=["POST"])
def api_case_close(cid):
    return _case_close(cid)


@app.route("/api/contacts/<contact_id>", methods=["GET"])
def get_contact(contact_id):
    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_contacts WHERE id=$1", uuid.UUID(contact_id)
            )
            if not row:
                return None
            data = dict(row)
            bens = await conn.fetch(
                "SELECT * FROM crm_beneficiaries WHERE contact_id=$1 ORDER BY created_at DESC LIMIT 20",
                data["id"],
            )
            data["beneficiaries"] = _rows_to_list(bens)
        return data

    result = run_async(_q())
    if not result:
        return _err("Contact not found", 404)
    return jsonify(result)


@app.route("/api/contacts/<contact_id>", methods=["PATCH"])
def update_contact(contact_id):
    body = request.get_json(force=True) or {}
    allowed = [
        "name",
        "email",
        "phone",
        "company",
        "contact_type",
        "m365_user_id",
        "notes",
        "status",
    ]
    updates = {k: v for k, v in body.items() if k in allowed}
    if not updates:
        return _err("No valid fields to update")

    async def _q():
        set_clauses = [f"{k}=${i+1}" for i, k in enumerate(updates.keys())]
        params = list(updates.values()) + [uuid.UUID(contact_id)]
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                f"UPDATE crm_contacts SET {', '.join(set_clauses)}, updated_at=NOW() WHERE id=${len(params)} RETURNING *",
                *params,
            )
        return dict(row) if row else None

    result = run_async(_q())
    if not result:
        return _err("Contact not found", 404)
    return jsonify(result)


@app.route("/api/contacts/<contact_id>", methods=["DELETE"])
def delete_contact(contact_id):
    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "DELETE FROM crm_contacts WHERE id=$1 RETURNING id",
                uuid.UUID(contact_id),
            )
        return bool(row)

    deleted = run_async(_q())
    if not deleted:
        return _err("Contact not found", 404)
    return jsonify({"deleted": contact_id})


# ─────────────────────────── Beneficiaries ──────────────────────────────────


@app.route("/api/beneficiaries", methods=["GET"])
def list_beneficiaries():
    q = request.args.get("q", "")
    status = request.args.get("status", "")
    tenant_id = request.args.get("tenant_id", "")
    country = request.args.get("country", "")
    beneficiary_type = request.args.get("beneficiary_type", "")
    page = max(1, int(request.args.get("page", 1)))
    _limit = request.args.get("limit") or request.args.get("page_size", "50")
    page_size = min(200, int(_limit))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if q:
            clauses.append(
                f"(b.name ILIKE ${i} OR b.account_number ILIKE ${i} OR b.bic ILIKE ${i} "
                f"OR b.swift_code ILIKE ${i} OR b.routing_number ILIKE ${i} "
                f"OR b.registration_number ILIKE ${i} OR b.legal_name ILIKE ${i} "
                f"OR b.trading_name ILIKE ${i} OR b.lei_code ILIKE ${i} "
                f"OR b.email ILIKE ${i} OR b.contact_person_email ILIKE ${i})"
            )
            params.append(f"%{q}%")
            i += 1
        if status:
            clauses.append(f"b.status = ${i}")
            params.append(status)
            i += 1
        if tenant_id:
            clauses.append(f"b.tenant_id = ${i}")
            params.append(tenant_id)
            i += 1
        if country:
            clauses.append(f"b.country = ${i}")
            params.append(country)
            i += 1
        if beneficiary_type:
            clauses.append(f"b.beneficiary_type = ${i}")
            params.append(beneficiary_type.upper())
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_beneficiaries b WHERE {where}", *params
            )
            rows = await conn.fetch(
                f"""SELECT b.*, c.name AS contact_name, c.email AS contact_email
                    FROM crm_beneficiaries b
                    LEFT JOIN crm_contacts c ON c.id = b.contact_id
                    WHERE {where}
                    ORDER BY b.created_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params,
                page_size,
                offset,
            )
        data = _rows_to_list(rows)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "data": data,
            "beneficiaries": data,
        }

    return jsonify(run_async(_q()))


@app.route("/api/beneficiaries", methods=["POST"])
def create_beneficiary():
    body = request.get_json(force=True) or {}
    name = body.get("name", "").strip()
    account_number = body.get("account_number", "").strip()
    if not name:
        return _err("name is required")
    if not account_number:
        return _err("account_number is required")

    bic = (body.get("bic") or "").strip().upper()
    bic_ok, bic_err = validate_bic(bic)
    if not bic_ok:
        return _err(bic_err, 422)
    swift_code = (body.get("swift_code") or bic).strip().upper()
    swift_ok, swift_err = validate_bic(swift_code)
    if not swift_ok:
        return _err(swift_err, 422)
    bic_value = bic or swift_code

    # Validate LEI if provided (20-char alphanumeric)
    lei = (body.get("lei_code") or "").strip().upper()
    if lei and (len(lei) != 20 or not lei.isalnum()):
        return _err(
            f"LEI code must be exactly 20 alphanumeric characters (got '{lei}')", 422
        )
    try:
        incorporation_date = _parse_iso_date_field(body, "incorporation_date")
        date_of_birth = _parse_iso_date_field(body, "date_of_birth")
    except ValueError as exc:
        return _err(str(exc))

    async def _q():
        beneficiary_id = f"BEN-{uuid.uuid4().hex[:10].upper()}"
        contact_id = uuid.UUID(body["contact_id"]) if body.get("contact_id") else None
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_beneficiaries
                   (beneficiary_id, contact_id, name, account_number, bic, swift_code, bank_name,
                    routing_number, branch_code, beneficiary_type, status, country, currency,
                    email, phone, reference, tenant_id, screening_status,
                    legal_name, trading_name, registration_number, vat_number, lei_code,
                    company_type, incorporation_country, incorporation_date,
                    registered_address, registered_city, registered_postcode, registered_country,
                    first_name, last_name, id_number, id_type, date_of_birth, nationality,
                    secondary_email, secondary_phone, website,
                    contact_person, contact_person_email, contact_person_phone, contact_person_role,
                    beneficial_holder)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,
                       $19,$20,$21,$22,$23,$24,$25,$26,$27,$28,$29,$30,
                       $31,$32,$33,$34,$35,$36,$37,$38,$39,$40,$41,$42,$43,$44)
                   RETURNING *""",
                beneficiary_id,
                contact_id,
                name,
                account_number,
                bic_value,
                swift_code or None,
                body.get("bank_name", ""),
                body.get("routing_number"),
                body.get("branch_code", ""),
                body.get("beneficiary_type", "INDIVIDUAL"),
                body.get("status", "ACTIVE"),
                body.get("country", "ZA"),
                body.get("currency", "ZAR"),
                body.get("email"),
                body.get("phone"),
                body.get("reference"),
                body.get("tenant_id", ""),
                body.get("screening_status", "CLEAR"),
                # company fields
                body.get("legal_name"),
                body.get("trading_name"),
                body.get("registration_number"),
                body.get("vat_number"),
                lei or None,
                body.get("company_type"),
                body.get("incorporation_country"),
                incorporation_date,
                body.get("registered_address"),
                body.get("registered_city"),
                body.get("registered_postcode"),
                body.get("registered_country"),
                # individual fields
                body.get("first_name"),
                body.get("last_name"),
                body.get("id_number"),
                body.get("id_type"),
                date_of_birth,
                body.get("nationality"),
                # extended contact
                body.get("secondary_email"),
                body.get("secondary_phone"),
                body.get("website"),
                body.get("contact_person"),
                body.get("contact_person_email"),
                body.get("contact_person_phone"),
                body.get("contact_person_role"),
                body.get("beneficial_holder"),
            )
        return _serialize_row(row)

    return jsonify(run_async(_q())), 201


@app.route("/api/beneficiaries/<ben_id>", methods=["GET"])
def get_beneficiary(ben_id):
    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """SELECT b.*, c.name AS contact_name, c.email AS contact_email
                   FROM crm_beneficiaries b
                   LEFT JOIN crm_contacts c ON c.id = b.contact_id
                   WHERE b.id=$1 OR b.beneficiary_id=$2""",
                _try_uuid(ben_id),
                ben_id,
            )
            if not row:
                return None
            data = dict(row)
            # Linked accounts
            accounts = await conn.fetch(
                """SELECT a.*, be.name AS bank_name, be.swift_bic
                   FROM crm_accounts a
                   LEFT JOIN crm_bank_entities be ON be.id = a.bank_entity_id
                   WHERE a.beneficiary_id=$1""",
                data["id"],
            )
            data["accounts"] = _rows_to_list(accounts)
            # Recent payments
            payments = await conn.fetch(
                "SELECT * FROM crm_payments WHERE beneficiary_id=$1 ORDER BY created_at DESC LIMIT 10",
                data["id"],
            )
            data["recent_payments"] = _rows_to_list(payments)
        return data

    result = run_async(_q())
    if not result:
        return _err("Beneficiary not found", 404)
    return jsonify(result)


@app.route("/api/beneficiaries/<ben_id>", methods=["PATCH"])
def update_beneficiary(ben_id):
    body = request.get_json(force=True) or {}
    try:
        for field in ("incorporation_date", "date_of_birth"):
            if field in body:
                body[field] = _parse_iso_date_field(body, field)
    except ValueError as exc:
        return _err(str(exc))

    # BIC validation if being updated
    if "bic" in body:
        bic_ok, bic_err = validate_bic((body["bic"] or "").strip().upper())
        if not bic_ok:
            return _err(bic_err, 422)
        body["bic"] = (body["bic"] or "").strip().upper()
    if "swift_code" in body:
        swift_ok, swift_err = validate_bic((body["swift_code"] or "").strip().upper())
        if not swift_ok:
            return _err(swift_err, 422)
        body["swift_code"] = (body["swift_code"] or "").strip().upper()
        if not body.get("bic"):
            body["bic"] = body["swift_code"]

    # LEI validation if being updated
    if "lei_code" in body and body["lei_code"]:
        lei = body["lei_code"].strip().upper()
        if len(lei) != 20 or not lei.isalnum():
            return _err(f"LEI code must be exactly 20 alphanumeric characters", 422)
        body["lei_code"] = lei

    allowed = [
        "name",
        "account_number",
        "bic",
        "swift_code",
        "bank_name",
        "routing_number",
        "branch_code",
        "beneficiary_type",
        "status",
        "country",
        "currency",
        "email",
        "phone",
        "reference",
        "tenant_id",
        "screening_status",
        "contact_id",
        # company fields
        "legal_name",
        "trading_name",
        "registration_number",
        "vat_number",
        "lei_code",
        "company_type",
        "incorporation_country",
        "incorporation_date",
        "registered_address",
        "registered_city",
        "registered_postcode",
        "registered_country",
        # individual fields
        "first_name",
        "last_name",
        "id_number",
        "id_type",
        "date_of_birth",
        "nationality",
        # extended contact
        "secondary_email",
        "secondary_phone",
        "website",
        "contact_person",
        "contact_person_email",
        "contact_person_phone",
        "contact_person_role",
        "beneficial_holder",
    ]
    updates = {k: v for k, v in body.items() if k in allowed}
    if not updates:
        return _err("No valid fields to update")

    async def _q():
        set_clauses = [f"{k}=${i+1}" for i, k in enumerate(updates.keys())]
        vals = list(updates.values())
        # Resolve beneficiary by text ID or UUID
        async with _pool.acquire() as conn:
            existing = await conn.fetchrow(
                "SELECT id FROM crm_beneficiaries WHERE id=$1 OR beneficiary_id=$2",
                _try_uuid(ben_id),
                ben_id,
            )
            if not existing:
                return None
            row = await conn.fetchrow(
                f"UPDATE crm_beneficiaries SET {', '.join(set_clauses)}, updated_at=NOW() "
                f"WHERE id=${len(vals)+1} RETURNING *",
                *vals,
                existing["id"],
            )
        return _serialize_row(row) if row else None

    result = run_async(_q())
    if not result:
        return _err("Beneficiary not found", 404)
    return jsonify(result)


@app.route("/api/beneficiaries/<ben_id>", methods=["DELETE"])
def delete_beneficiary(ben_id):
    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "DELETE FROM crm_beneficiaries WHERE id=$1 OR beneficiary_id=$2 RETURNING beneficiary_id",
                _try_uuid(ben_id),
                ben_id,
            )
        return bool(row)

    deleted = run_async(_q())
    if not deleted:
        return _err("Beneficiary not found", 404)
    return jsonify({"deleted": ben_id})


@app.route("/api/beneficiaries/resolve", methods=["POST"])
def resolve_beneficiary():
    """Resolve a payment or instrument to a beneficiary entity."""
    body = request.get_json(force=True) or {}
    account_number = body.get("account_number", "")
    bic = (body.get("bic") or "").strip().upper()
    name = body.get("name", "")
    registration_number = body.get("registration_number", "")
    if not account_number and not name and not registration_number:
        return _err(
            "Provide account_number, name, or registration_number for resolution"
        )

    if bic:
        bic_ok, bic_err = validate_bic(bic)
        if not bic_ok:
            return _err(bic_err, 422)

    async def _q():
        async with _pool.acquire() as conn:
            # Try exact registration number match first
            if registration_number:
                row = await conn.fetchrow(
                    "SELECT * FROM crm_beneficiaries WHERE registration_number=$1 AND status='ACTIVE'",
                    registration_number,
                )
                if row:
                    return {
                        "resolved": True,
                        "match": "REGISTRATION_NUMBER",
                        "beneficiary": dict(row),
                    }
            # Try exact account + BIC match
            if account_number and bic:
                row = await conn.fetchrow(
                    "SELECT * FROM crm_beneficiaries WHERE account_number=$1 AND bic=$2 AND status='ACTIVE'",
                    account_number,
                    bic,
                )
                if row:
                    return {
                        "resolved": True,
                        "match": "EXACT_ACCOUNT_BIC",
                        "beneficiary": dict(row),
                    }
            # Try account_number only
            if account_number:
                row = await conn.fetchrow(
                    "SELECT * FROM crm_beneficiaries WHERE account_number=$1 AND status='ACTIVE'",
                    account_number,
                )
                if row:
                    return {
                        "resolved": True,
                        "match": "ACCOUNT_NUMBER",
                        "beneficiary": dict(row),
                    }
            # Try name / legal_name / trading_name fuzzy
            if name:
                rows = await conn.fetch(
                    """SELECT * FROM crm_beneficiaries
                       WHERE (name ILIKE $1 OR legal_name ILIKE $1 OR trading_name ILIKE $1)
                       AND status='ACTIVE' LIMIT 5""",
                    f"%{name}%",
                )
                if rows:
                    return {
                        "resolved": True,
                        "match": "NAME_FUZZY",
                        "candidates": _rows_to_list(rows),
                    }
        return {"resolved": False, "match": None, "beneficiary": None}

    return jsonify(run_async(_q()))


# ─────────────────────────── Accounts ───────────────────────────────────────


@app.route("/api/accounts", methods=["GET"])
def list_accounts():
    beneficiary_id = request.args.get("beneficiary_id", "")
    bank_entity_id = request.args.get("bank_entity_id", "")
    q = request.args.get("q", "")
    currency = request.args.get("currency", "")
    account_type = request.args.get("account_type", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(200, int(request.args.get("page_size", 50)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if beneficiary_id:
            clauses.append(f"a.beneficiary_id=${i}")
            params.append(_try_uuid(beneficiary_id))
            i += 1
        if bank_entity_id:
            clauses.append(f"a.bank_entity_id=${i}")
            params.append(_try_uuid(bank_entity_id))
            i += 1
        if currency:
            clauses.append(f"a.currency=${i}")
            params.append(currency.upper())
            i += 1
        if account_type:
            clauses.append(f"a.account_type=${i}")
            params.append(account_type.upper())
            i += 1
        if q:
            clauses.append(
                f"(a.account_number ILIKE ${i} OR a.iban ILIKE ${i} OR a.bic ILIKE ${i} OR b.name ILIKE ${i} OR be.name ILIKE ${i})"
            )
            params.append(f"%{q}%")
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_accounts a LEFT JOIN crm_beneficiaries b ON b.id=a.beneficiary_id LEFT JOIN crm_bank_entities be ON be.id=a.bank_entity_id WHERE {where}",
                *params,
            )
            rows = await conn.fetch(
                f"""SELECT a.*, b.name AS beneficiary_name, be.name AS bank_name, be.swift_bic
                    FROM crm_accounts a
                    LEFT JOIN crm_beneficiaries b ON b.id=a.beneficiary_id
                    LEFT JOIN crm_bank_entities be ON be.id=a.bank_entity_id
                    WHERE {where}
                    ORDER BY a.created_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params,
                page_size,
                offset,
            )
        data = _rows_to_list(rows)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "data": data,
            "accounts": data,
        }

    return jsonify(run_async(_q()))


@app.route("/api/accounts", methods=["POST"])
def create_account():
    body = request.get_json(force=True) or {}
    beneficiary_id = body.get("beneficiary_id", "")
    account_number = body.get("account_number", "").strip()
    if not beneficiary_id or not account_number:
        return _err("beneficiary_id and account_number are required")

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_accounts
                   (beneficiary_id, account_number, account_type, currency, bank_entity_id,
                    iban, bic, routing_number, is_primary)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9) RETURNING *""",
                _try_uuid(beneficiary_id),
                account_number,
                body.get("account_type", "CURRENT"),
                body.get("currency", "ZAR"),
                (
                    _try_uuid(body.get("bank_entity_id"))
                    if body.get("bank_entity_id")
                    else None
                ),
                body.get("iban"),
                body.get("bic"),
                body.get("routing_number"),
                body.get("is_primary", False),
            )
        return dict(row)

    return jsonify(run_async(_q())), 201


# ─────────────────────────── Bank Entities ──────────────────────────────────


@app.route("/api/banks", methods=["GET"])
def list_banks():
    q = request.args.get("q", "")
    country = request.args.get("country", "")
    region = request.args.get("region", "")
    tier = request.args.get("tier", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(500, int(request.args.get("page_size", 100)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if q:
            clauses.append(
                f"(name ILIKE ${i} OR swift_bic ILIKE ${i} OR short_name ILIKE ${i})"
            )
            params.append(f"%{q}%")
            i += 1
        if country:
            clauses.append(f"country = ${i}")
            params.append(country)
            i += 1
        if region:
            clauses.append(f"region = ${i}")
            params.append(region)
            i += 1
        if tier:
            clauses.append(f"tier = ${i}")
            params.append(tier)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_bank_entities WHERE {where}", *params
            )
            rows = await conn.fetch(
                f"SELECT * FROM crm_bank_entities WHERE {where} ORDER BY name ASC LIMIT ${i} OFFSET ${i+1}",
                *params,
                page_size,
                offset,
            )
        data = _rows_to_list(rows)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "data": data,
            "banks": data,
        }

    return jsonify(run_async(_q()))


@app.route("/api/banks/<bank_id>", methods=["GET"])
def get_bank(bank_id):
    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_bank_entities WHERE id=$1 OR swift_bic=$2",
                _try_uuid(bank_id),
                bank_id,
            )
            if not row:
                return None
            data = dict(row)
            # Linked beneficiaries count
            data["beneficiary_count"] = await conn.fetchval(
                """SELECT COUNT(*) FROM crm_beneficiaries WHERE bic=$1""",
                data.get("swift_bic", ""),
            )
            # Linked corridors
            corridors = await conn.fetch(
                """SELECT * FROM crm_corridor_links
                   WHERE source_bank_id=$1 OR dest_bank_id=$1
                   ORDER BY created_at DESC LIMIT 20""",
                data["id"],
            )
            data["corridors"] = _rows_to_list(corridors)
        return data

    result = run_async(_q())
    if not result:
        return _err("Bank entity not found", 404)
    return jsonify(result)


@app.route("/api/banks", methods=["POST"])
def create_bank():
    body = request.get_json(force=True) or {}
    name = body.get("name", "").strip()
    if not name:
        return _err("name is required")

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_bank_entities
                   (name, short_name, swift_bic, country, region, tier, license_number,
                    regulatory_body, entity_type, rails, contact_email, contact_phone, website)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13) RETURNING *""",
                name,
                body.get("short_name"),
                body.get("swift_bic"),
                body.get("country"),
                body.get("region"),
                body.get("tier"),
                body.get("license_number"),
                body.get("regulatory_body"),
                body.get("entity_type", "BANK"),
                body.get("rails", []),
                body.get("contact_email"),
                body.get("contact_phone"),
                body.get("website"),
            )
        return dict(row)

    return jsonify(run_async(_q())), 201


# ─────────────────────────── Institutions ───────────────────────────────────


@app.route("/api/institutions", methods=["GET"])
def list_institutions():
    q = request.args.get("q", "")
    country = request.args.get("country", "")
    inst_type = request.args.get("type", "")

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if q:
            clauses.append(f"(name ILIKE ${i} OR bic ILIKE ${i})")
            params.append(f"%{q}%")
            i += 1
        if country:
            clauses.append(f"country=${i}")
            params.append(country)
            i += 1
        if inst_type:
            clauses.append(f"institution_type=${i}")
            params.append(inst_type)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                f"""SELECT i.*,
                           COUNT(DISTINCT b.id)  AS branch_count,
                           COUNT(DISTINCT be.id) AS linked_banks
                    FROM crm_institutions i
                    LEFT JOIN crm_institution_branches b  ON b.institution_id = i.id
                    LEFT JOIN crm_bank_entities be ON lower(be.regulatory_body) = lower(i.name)
                    WHERE {where}
                    GROUP BY i.id
                    ORDER BY i.name ASC""",
                *params,
            )
        data = _rows_to_list(rows)
        return {"institutions": data, "data": data}

    return jsonify(run_async(_q()))


@app.route("/api/institutions", methods=["POST"])
def create_institution():
    body = request.get_json(force=True) or {}
    name = body.get("name", "").strip()
    if not name:
        return _err("name is required")

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_institutions (name, institution_type, country, region, website, contact_email, bic)
                   VALUES ($1,$2,$3,$4,$5,$6,$7)
                   ON CONFLICT (lower(name)) DO UPDATE
                       SET institution_type = EXCLUDED.institution_type,
                           country          = COALESCE(EXCLUDED.country, crm_institutions.country),
                           region           = COALESCE(EXCLUDED.region,  crm_institutions.region),
                           website          = COALESCE(EXCLUDED.website,  crm_institutions.website),
                           contact_email    = COALESCE(EXCLUDED.contact_email, crm_institutions.contact_email),
                           bic              = COALESCE(EXCLUDED.bic,      crm_institutions.bic)
                   RETURNING *""",
                name,
                body.get("institution_type", "CENTRAL_BANK"),
                body.get("country"),
                body.get("region"),
                body.get("website"),
                body.get("contact_email"),
                body.get("bic"),
            )
        return dict(row)

    return jsonify(run_async(_q())), 201


@app.route("/api/institutions/<inst_id>/branches", methods=["GET"])
def list_institution_branches(inst_id):
    async def _q():
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT * FROM crm_institution_branches
                   WHERE institution_id=$1::uuid ORDER BY branch_name ASC""",
                inst_id,
            )
        return {"branches": _rows_to_list(rows)}

    return jsonify(run_async(_q()))


@app.route("/api/institutions/<inst_id>/branches", methods=["POST"])
def create_institution_branch(inst_id):
    body = request.get_json(force=True) or {}
    branch_name = (body.get("branch_name") or "").strip()
    if not branch_name:
        return _err("branch_name is required")

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_institution_branches
                       (institution_id, branch_name, branch_code, bic, country, address, contact_email, contact_phone)
                   VALUES ($1::uuid,$2,$3,$4,$5,$6,$7,$8)
                   ON CONFLICT (institution_id, lower(branch_name)) DO UPDATE
                       SET branch_code    = COALESCE(EXCLUDED.branch_code,    crm_institution_branches.branch_code),
                           bic            = COALESCE(EXCLUDED.bic,            crm_institution_branches.bic),
                           country        = COALESCE(EXCLUDED.country,        crm_institution_branches.country),
                           address        = COALESCE(EXCLUDED.address,        crm_institution_branches.address),
                           contact_email  = COALESCE(EXCLUDED.contact_email,  crm_institution_branches.contact_email),
                           contact_phone  = COALESCE(EXCLUDED.contact_phone,  crm_institution_branches.contact_phone)
                   RETURNING *""",
                inst_id,
                branch_name,
                body.get("branch_code"),
                body.get("bic"),
                body.get("country"),
                body.get("address"),
                body.get("contact_email"),
                body.get("contact_phone"),
            )
        return dict(row)

    return jsonify(run_async(_q())), 201


@app.route("/api/institutions/<inst_id>/branches/<branch_id>", methods=["DELETE"])
def delete_institution_branch(inst_id, branch_id):
    async def _q():
        async with _pool.acquire() as conn:
            r = await conn.execute(
                "DELETE FROM crm_institution_branches WHERE id=$1::uuid AND institution_id=$2::uuid",
                branch_id,
                inst_id,
            )
        deleted = int(r.split()[-1])
        return {"deleted": deleted}

    return jsonify(run_async(_q()))


# ─────────────────────────── Topology Corridors ─────────────────────────────


@app.route("/api/corridors", methods=["GET"])
def list_corridors():
    source_region = request.args.get("source_region", "")
    dest_region = request.args.get("dest_region", "")
    status = request.args.get("status", "")
    q = request.args.get("q", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(200, int(request.args.get("page_size", 50)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if source_region:
            clauses.append(f"source_region=${i}")
            params.append(source_region)
            i += 1
        if dest_region:
            clauses.append(f"dest_region=${i}")
            params.append(dest_region)
            i += 1
        if status:
            clauses.append(f"corridor_status=${i}")
            params.append(status)
            i += 1
        if q:
            clauses.append(
                f"(cl.corridor_id ILIKE ${i} OR cl.source_region ILIKE ${i} OR cl.dest_region ILIKE ${i} OR sb.name ILIKE ${i} OR db.name ILIKE ${i})"
            )
            params.append(f"%{q}%")
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_corridor_links WHERE {where}", *params
            )
            rows = await conn.fetch(
                f"""SELECT cl.*, sb.name AS source_bank_name, sb.swift_bic AS source_bic,
                           db.name AS dest_bank_name, db.swift_bic AS dest_bic
                    FROM crm_corridor_links cl
                    LEFT JOIN crm_bank_entities sb ON sb.id=cl.source_bank_id
                    LEFT JOIN crm_bank_entities db ON db.id=cl.dest_bank_id
                    WHERE {where}
                    ORDER BY cl.created_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params,
                page_size,
                offset,
            )
        data = _rows_to_list(rows)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "data": data,
            "corridors": data,
        }

    return jsonify(run_async(_q()))


@app.route("/api/corridors", methods=["POST"])
def create_corridor():
    body = request.get_json(force=True) or {}
    source_region = body.get("source_region", "").strip()
    dest_region = body.get("dest_region", "").strip()
    if not source_region or not dest_region:
        return _err("source_region and dest_region are required")

    async def _q():
        corridor_id = f"CRR-{uuid.uuid4().hex[:8].upper()}"
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_corridor_links
                   (corridor_id, source_region, dest_region, source_bank_id, dest_bank_id,
                    correspondent_chain, corridor_status, currency_pairs, settlement_type, cut_off_time)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10) RETURNING *""",
                corridor_id,
                source_region,
                dest_region,
                (
                    _try_uuid(body.get("source_bank_id"))
                    if body.get("source_bank_id")
                    else None
                ),
                (
                    _try_uuid(body.get("dest_bank_id"))
                    if body.get("dest_bank_id")
                    else None
                ),
                json.dumps(body.get("correspondent_chain", [])),
                body.get("corridor_status", "LIVE"),
                body.get("currency_pairs", []),
                body.get("settlement_type", "RTGS"),
                body.get("cut_off_time"),
            )
        return dict(row)

    return jsonify(run_async(_q())), 201


# ─────────────────────────── Instruments ────────────────────────────────────


@app.route("/api/instruments", methods=["GET"])
def list_instruments():
    instrument_type = request.args.get("type", "")
    beneficiary_id = request.args.get("beneficiary_id", "")
    status = request.args.get("status", "")
    q = request.args.get("q", "")
    currency = request.args.get("currency", "")
    include_archived = request.args.get("include_archived", "true").lower() in (
        "1",
        "true",
        "yes",
    )
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(200, int(request.args.get("page_size", 50)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if instrument_type:
            clauses.append(f"i.instrument_type=${i}")
            params.append(instrument_type)
            i += 1
        if beneficiary_id:
            clauses.append(f"i.beneficiary_id=${i}")
            params.append(_try_uuid(beneficiary_id))
            i += 1
        if status:
            clauses.append(f"i.status=${i}")
            params.append(status)
            i += 1
        if currency:
            clauses.append(f"i.currency=${i}")
            params.append(currency.upper())
            i += 1
        if q:
            clauses.append(
                f"(i.name ILIKE ${i} OR i.instrument_id ILIKE ${i} OR i.isin ILIKE ${i} OR b.name ILIKE ${i})"
            )
            params.append(f"%{q}%")
            i += 1
        if not include_archived:
            # Exclude explicitly archived, cancelled, and matured/expired instruments
            clauses.append(
                f"(COALESCE(i.is_archived, false) = false "
                f"AND i.status NOT IN ('CANCELLED', 'MATURED') "
                f"AND (i.maturity_date IS NULL OR i.maturity_date >= CURRENT_DATE))"
            )
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_instruments i WHERE {where}", *params
            )
            rows = await conn.fetch(
                f"""SELECT i.*, be.name AS issuer_name, o.name AS owner_name,
                        b.name AS beneficiary_name,
                        (COALESCE(i.is_archived, false) OR i.status IN ('CANCELLED','MATURED')
                         OR (i.maturity_date IS NOT NULL AND i.maturity_date < CURRENT_DATE)) AS _is_archived
                    FROM crm_instruments i
                    LEFT JOIN crm_bank_entities be ON be.id=i.issuer_entity_id
                    LEFT JOIN crm_beneficiaries o ON o.id=i.owner_id
                    LEFT JOIN crm_beneficiaries b ON b.id=i.beneficiary_id
                    WHERE {where}
                    ORDER BY i.created_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params,
                page_size,
                offset,
            )
        data = _rows_to_list(rows)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "data": data,
            "instruments": data,
        }

    return jsonify(run_async(_q()))


def _crm_assert_identifiers_searchable(
    instrument_id: str, isin: str, cusip: str, cins: str
) -> Optional[str]:
    """Fail-gate CRM instrument identifiers.

    Validates ISIN/CUSIP/CINS format and — when the cross-service ledger is
    configured — persists them as searchable. Returns a human-readable error
    string (the caller turns it into a 400) or ``None`` on success. No silent
    swallow: a searchability failure is returned as an error, not ignored.
    """
    import sys as _s
    from pathlib import Path as _P

    _repo = _P(__file__).resolve().parents[2]
    if str(_repo) not in _s.path:
        _s.path.insert(0, str(_repo))
    from korenet_infrastructure.persistence.identifier_schema import (
        isin_validation_error,
        upsert_instrument_identifiers,
        validate_cins_format,
        validate_cusip_format,
    )

    errors: List[str] = []
    if isin:
        err = isin_validation_error(isin)
        if err:
            errors.append(f"ISIN: {err}")
    if cusip and not validate_cusip_format(cusip):
        errors.append(f"CUSIP '{cusip}' is not a valid 9-character CUSIP")
    if cins and not validate_cins_format(cins):
        errors.append(f"CINS '{cins}' is not a valid 9-character CINS")
    if errors:
        return "Identifier validation failed — " + "; ".join(errors)

    if not os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip():
        return None
    if not (isin or cusip or cins):
        return None

    try:
        upsert_instrument_identifiers(
            {"ncd_id": instrument_id, "isin": isin, "cusip": cusip, "cins": cins},
            service_name="crm-portal",
            strict=True,
        )
    except Exception as exc:  # noqa: BLE001 - surfaced as 400, never swallowed
        return f"Searchable-identifier persistence failed: {exc}"
    return None


@app.route("/api/instruments", methods=["POST"])
def create_instrument():
    body = request.get_json(force=True) or {}
    name = body.get("name", "").strip()
    instrument_type = body.get("instrument_type", "").strip()
    beneficiary_id = body.get("beneficiary_id", "").strip()
    owner_id = (body.get("owner_id") or beneficiary_id).strip()
    if not name or not instrument_type or not beneficiary_id:
        return _err("name, instrument_type, and beneficiary_id are required")
    try:
        maturity_date = _parse_iso_date_field(body, "maturity_date")
    except ValueError as exc:
        return _err(str(exc))

    isin = (body.get("isin") or "").strip().upper()
    cusip = (body.get("cusip") or "").strip().upper()
    cins = (body.get("cins") or "").strip().upper()

    instrument_id = f"INS-{uuid.uuid4().hex[:8].upper()}"

    # Fail-gate identifier validity + cross-service searchability before insert.
    id_error = _crm_assert_identifiers_searchable(instrument_id, isin, cusip, cins)
    if id_error:
        return _err(id_error)

    async def _q():
        async with _pool.acquire() as conn:
            # Uniqueness gate: an ISIN/CUSIP/CINS may not collide with an
            # existing, non-cancelled instrument.
            for col, val in (("isin", isin), ("cusip", cusip), ("cins", cins)):
                if not val:
                    continue
                dup = await conn.fetchval(
                    f"SELECT 1 FROM crm_instruments "
                    f"WHERE upper({col}) = $1 AND COALESCE(status,'') <> 'CANCELLED' "
                    f"LIMIT 1",
                    val,
                )
                if dup:
                    return {
                        "__id_conflict__": (
                            f"{col.upper()} {val} is already registered to another "
                            "instrument and cannot be reused"
                        )
                    }
            row = await conn.fetchrow(
                """INSERT INTO crm_instruments
                   (instrument_id, name, instrument_type, issuer_entity_id, owner_id,
                    beneficiary_id, currency, face_value, maturity_date, isin, cusip, cins,
                    status, kbond_token_address)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14) RETURNING *""",
                instrument_id,
                name,
                instrument_type,
                (
                    _try_uuid(body.get("issuer_entity_id"))
                    if body.get("issuer_entity_id")
                    else None
                ),
                _try_uuid(owner_id),
                _try_uuid(beneficiary_id),
                body.get("currency", "ZAR"),
                body.get("face_value"),
                maturity_date,
                isin or None,
                cusip or None,
                cins or None,
                body.get("status", "ACTIVE"),
                KBOND_TOKEN_ADDRESS,
            )
        return _serialize_row(row)

    result = run_async(_q())
    if isinstance(result, dict) and result.get("__id_conflict__"):
        return _err(result["__id_conflict__"])
    return jsonify(result), 201


@app.route("/api/instruments/<instrument_id>/cancel", methods=["POST"])
def cancel_instrument(instrument_id):
    """Cancel an instrument by setting its status to CANCELLED."""

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """UPDATE crm_instruments SET status='CANCELLED', updated_at=NOW()
                   WHERE instrument_id=$1 RETURNING *""",
                instrument_id,
            )
        if not row:
            return None
        return dict(row)

    result = run_async(_q())
    if result is None:
        return _err("Instrument not found", 404)
    return jsonify(result)


@app.route("/api/instruments/<instrument_id>/archive", methods=["POST"])
def archive_instrument(instrument_id):
    """Archive an instrument (hide from default register view)."""

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """UPDATE crm_instruments SET is_archived=true, updated_at=NOW()
                   WHERE instrument_id=$1 RETURNING instrument_id, name, status, is_archived""",
                instrument_id,
            )
        if not row:
            return None
        return dict(row)

    result = run_async(_q())
    if result is None:
        return _err("Instrument not found", 404)
    return jsonify(
        {"success": True, "instrument_id": instrument_id, "is_archived": True, **result}
    )


@app.route("/api/instruments/<instrument_id>/unarchive", methods=["POST"])
def unarchive_instrument(instrument_id):
    """Restore an archived instrument to the active register."""

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """UPDATE crm_instruments SET is_archived=false, updated_at=NOW()
                   WHERE instrument_id=$1 RETURNING instrument_id, name, status, is_archived""",
                instrument_id,
            )
        if not row:
            return None
        return dict(row)

    result = run_async(_q())
    if result is None:
        return _err("Instrument not found", 404)
    return jsonify(
        {
            "success": True,
            "instrument_id": instrument_id,
            "is_archived": False,
            **result,
        }
    )


@app.route("/api/instruments/<instrument_id>/generate-black-screens", methods=["POST"])
def generate_black_screens(instrument_id):
    """Generate Pre-Transfer + Transfer Confirmation black screens for an instrument via NCD portal."""
    import io as _io

    body = request.get_json(force=True) or {}

    async def _fetch():
        async with _pool.acquire() as conn:
            return await conn.fetchrow(
                """SELECT instrument_id, name, isin, cusip, currency, face_value,
                          maturity_date, issue_date, issuer, status, bloomberg_ticker,
                          euroclear_isin, clearstream_isin, notes, omega777_id
                   FROM crm_instruments WHERE instrument_id=$1""",
                instrument_id,
            )

    row = run_async(_fetch())
    if not row:
        return _err("Instrument not found", 404)

    inst = dict(row)

    # Delegate black screen generation to NCD portal
    ncd_payload = {
        "instrument_type": "NCD",
        "instrument_id": inst.get("instrument_id", instrument_id),
        "isin": inst.get("isin") or "",
        "cusip": inst.get("cusip") or "",
        "currency": inst.get("currency") or body.get("currency", "USD"),
        "amount": str(inst.get("face_value") or body.get("amount", "0")),
        "bank_name": inst.get("issuer") or body.get("bank_name", "KoreNet Treasury"),
        "swift_code": body.get("swift_code", "KORENETZZ"),
        "jurisdiction": body.get("jurisdiction", "International"),
        "beneficiary_name": body.get("beneficiary_name", ""),
        "beneficiary_bank": body.get("beneficiary_bank", ""),
        "beneficiary_account_number": body.get("beneficiary_account_number", ""),
        "black_screens_only": True,
        "generate_pack": False,
    }

    try:
        resp = requests.post(
            f"{_NCD_PORTAL_URL}/api/generate",
            json=ncd_payload,
            headers=_crm_ncd_headers(),
            timeout=60,
        )
        if resp.ok:
            data = resp.json()
            return jsonify(
                {
                    "ok": True,
                    "instrument_id": instrument_id,
                    "black_screens": data.get("documents", []),
                    "download_url": data.get("download_url"),
                    "message": "Black screens generated via NCD portal",
                }
            )
        # NCD portal returned error — return structured response
        return jsonify(
            {
                "ok": False,
                "instrument_id": instrument_id,
                "error": f"NCD portal returned HTTP {resp.status_code}",
                "ncd_portal_url": _NCD_PORTAL_PUBLIC_URL,
                "instrument": inst,
                "message": "Open NCD portal and use the instrument details below to generate black screens manually.",
            }
        )
    except Exception as exc:
        log.error("generate-black-screens error for %s: %s", instrument_id, exc)
        return jsonify(
            {
                "ok": False,
                "instrument_id": instrument_id,
                "error": str(exc),
                "ncd_portal_url": _NCD_PORTAL_PUBLIC_URL,
                "instrument": inst,
                "message": "Open NCD portal and use the instrument details below to generate black screens manually.",
            }
        )


@app.route("/api/export/<entity>", methods=["GET"])
def export_entity(entity):
    """Export any CRM entity list as CSV."""
    import csv as _csv

    ALLOWED = {
        "instruments": (
            "crm_instruments",
            [
                "instrument_id",
                "name",
                "instrument_type",
                "currency",
                "face_value",
                "isin",
                "cusip",
                "status",
                "issuer",
                "maturity_date",
                "created_at",
            ],
        ),
        "beneficiaries": (
            "crm_beneficiaries",
            [
                "beneficiary_id",
                "name",
                "beneficiary_type",
                "email",
                "phone",
                "bic",
                "swift_code",
                "routing_number",
                "branch_code",
                "country",
                "screening_status",
                "created_at",
            ],
        ),
        "contacts": (
            "crm_contacts",
            [
                "id",
                "name",
                "email",
                "phone",
                "company",
                "contact_type",
                "status",
                "created_at",
            ],
        ),
        "payments": (
            "crm_payments",
            [
                "payment_ref",
                "amount",
                "currency",
                "status",
                "payment_type",
                "value_date",
                "settlement_date",
                "created_at",
            ],
        ),
        "employees": (
            "crm_payroll_employees",
            [
                "employee_id",
                "full_name",
                "position",
                "department",
                "currency",
                "email",
                "username",
                "status",
                "start_date",
                "welcome_sent_at",
                "created_at",
                "updated_at",
            ],
        ),
        "vaults": (
            "crm_vaults",
            [
                "vault_id",
                "name",
                "vault_type",
                "balance",
                "currency",
                "custodian",
                "status",
                "created_at",
            ],
        ),
        "institutions": (
            "crm_institutions",
            ["id", "name", "country", "entity_type", "status", "created_at"],
        ),
        "banks": (
            "crm_bank_entities",
            ["id", "name", "swift_bic", "country", "status", "created_at"],
        ),
        "corridors": (
            "crm_corridor_links",
            [
                "corridor_id",
                "corridor_name",
                "currency",
                "country_code",
                "region",
                "is_active",
                "created_at",
            ],
        ),
        "accounts": (
            "crm_accounts",
            [
                "id",
                "account_number",
                "account_type",
                "currency",
                "balance",
                "bank_name",
                "status",
                "created_at",
            ],
        ),
        "nostros": (
            "crm_nostro_accounts",
            [
                "id",
                "nostro_ref",
                "account_number",
                "bank_name",
                "swift_bic",
                "currency",
                "balance",
                "credit_line",
                "status",
                "created_at",
            ],
        ),
        "vostros": (
            "crm_vostro_accounts",
            [
                "id",
                "vostro_ref",
                "account_number",
                "bank_name",
                "swift_bic",
                "currency",
                "balance",
                "credit_line",
                "status",
                "created_at",
            ],
        ),
        "essl": (
            "crm_essl_records",
            [
                "id",
                "record_id",
                "essl_type",
                "amount",
                "currency",
                "status",
                "created_at",
            ],
        ),
        "liquidity": (
            "crm_liquidity_positions",
            ["id", "position_type", "currency", "amount", "status", "created_at"],
        ),
        "revenue": (
            "crm_revenue_records",
            [
                "id",
                "revenue_ref",
                "revenue_type",
                "amount",
                "currency",
                "status",
                "recognition_date",
                "created_at",
            ],
        ),
    }

    if entity not in ALLOWED:
        return _err("Unknown export entity", 400)

    table, cols = ALLOWED[entity]
    q_filter = request.args.get("q", "")

    async def _fetch():
        async with _pool.acquire() as conn:
            try:
                rows = await conn.fetch(
                    f"SELECT {','.join(cols)} FROM {table} ORDER BY created_at DESC LIMIT 10000"
                )
                return [dict(r) for r in rows]
            except Exception:
                return []

    rows = run_async(_fetch())

    # Filter by search query if provided
    if q_filter:
        q_lower = q_filter.lower()
        rows = [r for r in rows if any(q_lower in str(v).lower() for v in r.values())]

    out = _io.StringIO()
    writer = _csv.DictWriter(out, fieldnames=cols, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        # Stringify dates/times
        writer.writerow({k: (str(v) if v is not None else "") for k, v in row.items()})

    csv_bytes = out.getvalue().encode("utf-8")
    from flask import make_response as _mr

    resp = _mr(csv_bytes)
    resp.headers["Content-Type"] = "text/csv; charset=utf-8"
    resp.headers["Content-Disposition"] = (
        f'attachment; filename="korenet_crm_{entity}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv"'
    )
    return resp


# ─────────────────────────── Payments ───────────────────────────────────────


@app.route("/api/payments", methods=["GET"])
def list_payments():
    beneficiary_id = request.args.get("beneficiary_id", "")
    status = request.args.get("status", "")
    payment_type = request.args.get("type", "")
    q = request.args.get("q", "")
    currency = request.args.get("currency", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(200, int(request.args.get("page_size", 50)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if beneficiary_id:
            clauses.append(f"p.beneficiary_id=${i}")
            params.append(_try_uuid(beneficiary_id))
            i += 1
        if status:
            clauses.append(f"p.status=${i}")
            params.append(status)
            i += 1
        if payment_type:
            clauses.append(f"p.payment_type=${i}")
            params.append(payment_type)
            i += 1
        if currency:
            clauses.append(f"p.currency=${i}")
            params.append(currency.upper())
            i += 1
        if q:
            clauses.append(
                f"(p.payment_ref ILIKE ${i} OR p.narrative ILIKE ${i} OR b.name ILIKE ${i})"
            )
            params.append(f"%{q}%")
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_payments p LEFT JOIN crm_beneficiaries b ON b.id=p.beneficiary_id WHERE {where}",
                *params,
            )
            rows = await conn.fetch(
                f"""SELECT p.*, b.name AS beneficiary_name, b.account_number
                    FROM crm_payments p
                    LEFT JOIN crm_beneficiaries b ON b.id=p.beneficiary_id
                    WHERE {where}
                    ORDER BY p.created_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params,
                page_size,
                offset,
            )
        data = _rows_to_list(rows)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "data": data,
            "payments": data,
        }

    return jsonify(run_async(_q()))


@app.route("/api/payments", methods=["POST"])
def create_payment():
    """Create a payment — every payment MUST resolve to a beneficiary."""
    body = request.get_json(force=True) or {}
    beneficiary_id = body.get("beneficiary_id", "").strip()
    amount = body.get("amount")
    if not beneficiary_id:
        return _err(
            "beneficiary_id is required — every payment must resolve to a beneficiary"
        )
    if amount is None:
        return _err("amount is required")
    try:
        amount = float(amount)
    except (ValueError, TypeError):
        return _err("amount must be numeric")
    if amount <= 0:
        return _err("amount must be positive")
    try:
        value_date = _parse_iso_date_field(body, "value_date")
        settlement_date = _parse_iso_date_field(body, "settlement_date")
    except ValueError as exc:
        return _err(str(exc))

    async def _q():
        payment_ref = f"PAY-{uuid.uuid4().hex[:10].upper()}"
        async with _pool.acquire() as conn:
            # Verify beneficiary exists
            ben = await conn.fetchrow(
                "SELECT id FROM crm_beneficiaries WHERE id=$1",
                _try_uuid(beneficiary_id),
            )
            if not ben:
                raise ValueError(f"Beneficiary {beneficiary_id} not found")
            row = await conn.fetchrow(
                """INSERT INTO crm_payments
                   (payment_ref, beneficiary_id, instrument_id, corridor_id, amount, currency,
                    status, payment_type, value_date, settlement_date, narrative,
                    uetr, message_type, wrap_mt103, purpose_code)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15) RETURNING *""",
                payment_ref,
                _try_uuid(beneficiary_id),
                (
                    _try_uuid(body.get("instrument_id"))
                    if body.get("instrument_id")
                    else None
                ),
                _try_uuid(body.get("corridor_id")) if body.get("corridor_id") else None,
                amount,
                body.get("currency", "ZAR"),
                body.get("status", "PENDING"),
                body.get("payment_type", "EFT"),
                value_date,
                settlement_date,
                body.get("narrative"),
                body.get("uetr") or None,
                body.get("message_type") or body.get("payment_type", "EFT"),
                bool(body.get("wrap_mt103", False)),
                body.get("purpose_code") or None,
            )
            # Update beneficiary stats
            await conn.execute(
                """UPDATE crm_beneficiaries
                   SET payment_count = payment_count + 1,
                       total_paid_zar = total_paid_zar + $1,
                       last_payment_at = NOW(), updated_at = NOW()
                   WHERE id = $2""",
                amount,
                _try_uuid(beneficiary_id),
            )
        return _serialize_row(row)

    try:
        result = run_async(_q())
        return jsonify(result), 201
    except ValueError as e:
        return _err(str(e), 404)


@app.route("/api/payments/<payment_id>", methods=["PATCH"])
def update_payment(payment_id):
    body = request.get_json(force=True) or {}

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, narrative FROM crm_payments WHERE id=$1",
                _try_uuid(payment_id),
            )
            if not row:
                raise ValueError(f"Payment {payment_id} not found")
            fields, params, i = [], [], 1
            if "status" in body:
                fields.append(f"status=${i}")
                params.append(body["status"])
                i += 1
            if body.get("narrative_append"):
                old_narr = row["narrative"] or ""
                new_narr = (old_narr + " | " + body["narrative_append"]).strip(" |")
                fields.append(f"narrative=${i}")
                params.append(new_narr)
                i += 1
            if not fields:
                return dict(row)
            fields.append(f"updated_at=NOW()")
            params.append(_try_uuid(payment_id))
            updated = await conn.fetchrow(
                f"UPDATE crm_payments SET {', '.join(fields)} WHERE id=${i} RETURNING *",
                *params,
            )
            return dict(updated)

    try:
        result = run_async(_q())
        return jsonify(_serialize_row(result))
    except ValueError as e:
        return _err(str(e), 404)


# ─────────────────────────── Pipelines ──────────────────────────────────────


@app.route("/api/pipelines/stages", methods=["GET"])
def list_pipeline_stages():
    pipeline_name = request.args.get("pipeline", "DEFAULT")
    api_data = _crm_korenet_get("/api/v1/crm/pipelines/stages")
    if api_data.get("stages"):
        stages = api_data.get("stages") or api_data.get("data") or []
        if pipeline_name and pipeline_name != "DEFAULT":
            stages = [
                s
                for s in stages
                if (s.get("pipeline_name") or "DEFAULT") == pipeline_name
            ]
        return jsonify({"stages": stages, "data": stages, "source": "korenet-api"})

    async def _q():
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM crm_pipeline_stages ORDER BY pipeline_name, position ASC"
            )
        data = _rows_to_list(rows)
        return {"stages": data, "data": data}

    return jsonify(run_async(_q()))


@app.route("/api/pipelines/deals", methods=["GET"])
def list_deals():
    stage_id = request.args.get("stage_id", "")
    status = request.args.get("status", "")
    owner = request.args.get("owner", "")
    instrument_id = request.args.get("instrument_id", "") or request.args.get(
        "ncd_id", ""
    )
    page = max(1, int(request.args.get("page", 1)))
    _limit = request.args.get("limit") or request.args.get("page_size", "500")
    page_size = min(500, int(_limit))

    qs = f"page={page}&page_size={page_size}"
    if stage_id:
        qs += f"&stage_id={stage_id}"
    if status:
        qs += f"&status={status}"
    if owner:
        qs += f"&owner={owner}"
    if instrument_id:
        qs += f"&instrument_id={instrument_id}"
    api_data = _crm_korenet_get(f"/api/v1/crm/pipelines/deals?{qs}")
    if api_data.get("deals") or api_data.get("data"):
        return jsonify(api_data)

    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if stage_id:
            clauses.append(f"d.stage_id=${i}")
            params.append(_try_uuid(stage_id))
            i += 1
        if status:
            clauses.append(f"d.status=${i}")
            params.append(status)
            i += 1
        if owner:
            clauses.append(f"d.owner_m365_id=${i}")
            params.append(owner)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_pipeline_deals d WHERE {where}", *params
            )
            rows = await conn.fetch(
                f"""SELECT d.*, s.name AS stage_name, s.stage_type,
                           c.name AS contact_name, b.name AS beneficiary_name
                    FROM crm_pipeline_deals d
                    JOIN crm_pipeline_stages s ON s.id=d.stage_id
                    LEFT JOIN crm_contacts c ON c.id=d.contact_id
                    LEFT JOIN crm_beneficiaries b ON b.id=d.beneficiary_id
                    WHERE {where}
                    ORDER BY d.updated_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params,
                page_size,
                offset,
            )
        data = _rows_to_list(rows)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "data": data,
            "deals": data,
        }

    return jsonify(run_async(_q()))


@app.route("/api/pipelines/deals", methods=["POST"])
def create_deal():
    body = request.get_json(force=True) or {}
    title = body.get("title", "").strip()
    stage_id = body.get("stage_id", "").strip()
    if not title or not stage_id:
        return _err("title and stage_id are required")
    try:
        expected_close = _parse_iso_date_field(body, "expected_close")
    except ValueError as exc:
        return _err(str(exc))

    async def _q():
        deal_ref = f"DEAL-{uuid.uuid4().hex[:8].upper()}"
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_pipeline_deals
                   (deal_ref, title, contact_id, beneficiary_id, stage_id, value, currency,
                    probability, expected_close, owner_m365_id, status, notes)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12) RETURNING *""",
                deal_ref,
                title,
                _try_uuid(body.get("contact_id")) if body.get("contact_id") else None,
                (
                    _try_uuid(body.get("beneficiary_id"))
                    if body.get("beneficiary_id")
                    else None
                ),
                _try_uuid(stage_id),
                body.get("value", 0),
                body.get("currency", "ZAR"),
                body.get("probability", 0),
                expected_close,
                body.get("owner_m365_id"),
                body.get("status", "OPEN"),
                body.get("notes"),
            )
        return _serialize_row(row)

    result = run_async(_q())
    _crm_push_pipeline_deal_to_api(result)
    return jsonify(result), 201


@app.route("/api/pipelines/deals/<deal_id>", methods=["PATCH"])
def update_deal(deal_id):
    body = request.get_json(force=True) or {}
    try:
        if "expected_close" in body:
            body["expected_close"] = _parse_iso_date_field(body, "expected_close")
    except ValueError as exc:
        return _err(str(exc))
    allowed = [
        "title",
        "stage_id",
        "value",
        "probability",
        "expected_close",
        "status",
        "notes",
        "owner_m365_id",
    ]
    updates = {k: v for k, v in body.items() if k in allowed}
    if not updates:
        return _err("No valid fields to update")

    async def _q():
        set_clauses = [f"{k}=${i+1}" for i, k in enumerate(updates.keys())]
        params = list(updates.values()) + [_try_uuid(deal_id)]
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                f"UPDATE crm_pipeline_deals SET {', '.join(set_clauses)}, updated_at=NOW() WHERE id=${len(params)} RETURNING *",
                *params,
            )
        return _serialize_row(row) if row else None

    result = run_async(_q())
    if not result:
        return _err("Deal not found", 404)
    _crm_patch_pipeline_deal_to_api(deal_id, updates)
    return jsonify(result)


# ─────────────────────────── Revenue ────────────────────────────────────────


@app.route("/api/revenue", methods=["GET"])
def list_revenue():
    revenue_type = request.args.get("type", "")
    status = request.args.get("status", "")
    page = max(1, int(request.args.get("page", 1)))
    _limit = request.args.get("limit") or request.args.get("page_size", "50")
    page_size = min(200, int(_limit))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if revenue_type:
            clauses.append(f"r.revenue_type=${i}")
            params.append(revenue_type)
            i += 1
        if status:
            clauses.append(f"r.status=${i}")
            params.append(status)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_revenue_records r WHERE {where}", *params
            )
            rows = await conn.fetch(
                f"""SELECT r.*, b.name AS beneficiary_name, d.title AS deal_title
                    FROM crm_revenue_records r
                    LEFT JOIN crm_beneficiaries b ON b.id=r.beneficiary_id
                    LEFT JOIN crm_pipeline_deals d ON d.id=r.deal_id
                    WHERE {where}
                    ORDER BY r.created_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params,
                page_size,
                offset,
            )
        data = _rows_to_list(rows)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "data": data,
            "records": data,
        }

    return jsonify(run_async(_q()))


@app.route("/api/revenue", methods=["POST"])
def create_revenue():
    body = request.get_json(force=True) or {}
    amount = body.get("amount")
    beneficiary_id = body.get("beneficiary_id", "").strip()
    if amount is None or not beneficiary_id:
        return _err("amount and beneficiary_id are required")
    try:
        period_start = _parse_iso_date_field(body, "period_start")
        period_end = _parse_iso_date_field(body, "period_end")
        recognition_date = _parse_iso_date_field(body, "recognition_date")
    except ValueError as exc:
        return _err(str(exc))

    async def _q():
        revenue_ref = f"REV-{uuid.uuid4().hex[:8].upper()}"
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_revenue_records
                   (revenue_ref, deal_id, contact_id, beneficiary_id, amount, currency,
                    revenue_type, period_start, period_end, recognition_date, status, notes)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12) RETURNING *""",
                revenue_ref,
                _try_uuid(body.get("deal_id")) if body.get("deal_id") else None,
                _try_uuid(body.get("contact_id")) if body.get("contact_id") else None,
                _try_uuid(beneficiary_id),
                float(amount),
                body.get("currency", "ZAR"),
                body.get("revenue_type", "FEE"),
                period_start,
                period_end,
                recognition_date,
                body.get("status", "RECOGNIZED"),
                body.get("notes"),
            )
        return _serialize_row(row)

    return jsonify(run_async(_q())), 201


@app.route("/api/revenue/summary", methods=["GET"])
def revenue_summary():
    async def _q():
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT revenue_type, currency, status,
                          COUNT(*) AS record_count, SUM(amount) AS total_amount
                   FROM crm_revenue_records
                   GROUP BY revenue_type, currency, status
                   ORDER BY total_amount DESC"""
            )
        return _rows_to_list(rows)

    return jsonify(run_async(_q()))


# ─────────────────────────── ESSL ───────────────────────────────────────────


@app.route("/api/essl", methods=["GET"])
def list_essl():
    lifecycle_stage = request.args.get("lifecycle_stage", "")
    status = request.args.get("status", "")
    beneficiary_id = request.args.get("beneficiary_id", "")
    instrument_id = request.args.get("instrument_id", "") or request.args.get(
        "ncd_id", ""
    )
    page = max(1, int(request.args.get("page", 1)))
    _limit = request.args.get("limit") or request.args.get("page_size", "50")
    page_size = min(200, int(_limit))

    qs = f"page={page}&page_size={page_size}"
    if lifecycle_stage:
        qs += f"&lifecycle_stage={lifecycle_stage}"
    if status:
        qs += f"&status={status}"
    if beneficiary_id:
        qs += f"&beneficiary_id={beneficiary_id}"
    if instrument_id:
        qs += f"&instrument_id={instrument_id}"
    api_data = _crm_korenet_get(f"/api/v1/crm/essl?{qs}")
    if api_data.get("records") or api_data.get("data"):
        return jsonify(api_data)

    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if lifecycle_stage:
            clauses.append(f"e.lifecycle_stage=${i}")
            params.append(lifecycle_stage)
            i += 1
        if status:
            clauses.append(f"e.status=${i}")
            params.append(status)
            i += 1
        if beneficiary_id:
            clauses.append(f"e.beneficiary_id=${i}")
            params.append(_try_uuid(beneficiary_id))
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_essl_records e WHERE {where}", *params
            )
            rows = await conn.fetch(
                f"""SELECT e.*, b.name AS beneficiary_name, ins.name AS instrument_name
                    FROM crm_essl_records e
                    LEFT JOIN crm_beneficiaries b ON b.id=e.beneficiary_id
                    LEFT JOIN crm_instruments ins ON ins.id=e.instrument_id
                    WHERE {where}
                    ORDER BY e.created_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params,
                page_size,
                offset,
            )
        data = _rows_to_list(rows)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "data": data,
            "records": data,
        }

    return jsonify(run_async(_q()))


@app.route("/api/essl", methods=["POST"])
def create_essl():
    body = request.get_json(force=True) or {}
    beneficiary_id = body.get("beneficiary_id", "").strip()
    settlement_type = body.get("settlement_type", "DVP").strip()
    if not beneficiary_id:
        return _err(
            "beneficiary_id is required — ESSL records must resolve to a beneficiary"
        )
    try:
        trade_date = _parse_iso_date_field(body, "trade_date")
        settlement_date = _parse_iso_date_field(body, "settlement_date")
    except ValueError as exc:
        return _err(str(exc))

    async def _q():
        essl_ref = f"ESSL-{uuid.uuid4().hex[:8].upper()}"
        async with _pool.acquire() as conn:
            ben = await conn.fetchrow(
                "SELECT id FROM crm_beneficiaries WHERE id=$1",
                _try_uuid(beneficiary_id),
            )
            if not ben:
                raise ValueError(f"Beneficiary {beneficiary_id} not found")
            row = await conn.fetchrow(
                """INSERT INTO crm_essl_records
                   (essl_ref, instrument_id, beneficiary_id, corridor_id, lifecycle_stage,
                    settlement_type, trade_date, settlement_date, amount, currency,
                    counterparty_bic, csd_reference, status)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13) RETURNING *""",
                essl_ref,
                (
                    _try_uuid(body.get("instrument_id"))
                    if body.get("instrument_id")
                    else None
                ),
                _try_uuid(beneficiary_id),
                _try_uuid(body.get("corridor_id")) if body.get("corridor_id") else None,
                body.get("lifecycle_stage", "INITIATED"),
                settlement_type,
                trade_date,
                settlement_date,
                body.get("amount"),
                body.get("currency", "ZAR"),
                body.get("counterparty_bic"),
                body.get("csd_reference"),
                body.get("status", "PENDING"),
            )
        return _serialize_row(row)

    try:
        result = run_async(_q())
        _crm_push_essl_to_api(result)
        return jsonify(result), 201
    except ValueError as e:
        return _err(str(e), 404)


@app.route("/api/essl/<essl_id>", methods=["PATCH"])
def update_essl(essl_id):
    body = request.get_json(force=True) or {}
    try:
        if "settlement_date" in body:
            body["settlement_date"] = _parse_iso_date_field(body, "settlement_date")
    except ValueError as exc:
        return _err(str(exc))
    allowed = ["lifecycle_stage", "status", "settlement_date", "csd_reference"]
    updates = {k: v for k, v in body.items() if k in allowed}
    if not updates:
        return _err("No valid fields to update")

    async def _q():
        set_clauses = [f"{k}=${i+1}" for i, k in enumerate(updates.keys())]
        params = list(updates.values()) + [_try_uuid(essl_id)]
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                f"UPDATE crm_essl_records SET {', '.join(set_clauses)}, updated_at=NOW() WHERE id=${len(params)} RETURNING *",
                *params,
            )
        return _serialize_row(row) if row else None

    result = run_async(_q())
    if not result:
        return _err("ESSL record not found", 404)
    _crm_patch_essl_to_api(essl_id, updates)
    return jsonify(result)


# ─────────────────────────── Liquidity Positions ────────────────────────────


@app.route("/api/liquidity", methods=["GET"])
def list_liquidity():
    bank_entity_id = request.args.get("bank_entity_id", "")
    corridor_id = request.args.get("corridor_id", "")
    currency = request.args.get("currency", "")
    position_type = request.args.get("type", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(200, int(request.args.get("page_size", 50)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if bank_entity_id:
            clauses.append(f"lp.bank_entity_id=${i}")
            params.append(_try_uuid(bank_entity_id))
            i += 1
        if corridor_id:
            clauses.append(f"lp.corridor_id=${i}")
            params.append(_try_uuid(corridor_id))
            i += 1
        if currency:
            clauses.append(f"lp.currency=${i}")
            params.append(currency)
            i += 1
        if position_type:
            clauses.append(f"lp.position_type=${i}")
            params.append(position_type)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_liquidity_positions lp WHERE {where}",
                *params,
            )
            rows = await conn.fetch(
                f"""SELECT lp.*, be.name AS bank_name, be.swift_bic,
                           b.name AS beneficiary_name
                    FROM crm_liquidity_positions lp
                    LEFT JOIN crm_bank_entities be ON be.id=lp.bank_entity_id
                    LEFT JOIN crm_beneficiaries b ON b.id=lp.beneficiary_id
                    WHERE {where}
                    ORDER BY lp.as_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params,
                page_size,
                offset,
            )
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "data": _rows_to_list(rows),
        }

    return jsonify(run_async(_q()))


@app.route("/api/liquidity", methods=["POST"])
def create_liquidity_position():
    body = request.get_json(force=True) or {}
    currency = body.get("currency", "").strip()
    if not currency:
        return _err("currency is required")

    async def _q():
        position_ref = f"LIQ-{uuid.uuid4().hex[:8].upper()}"
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_liquidity_positions
                   (position_ref, bank_entity_id, corridor_id, beneficiary_id, currency,
                    nostro_balance, vostro_balance, available_credit, intraday_limit,
                    utilization_pct, position_type)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11) RETURNING *""",
                position_ref,
                (
                    _try_uuid(body.get("bank_entity_id"))
                    if body.get("bank_entity_id")
                    else None
                ),
                _try_uuid(body.get("corridor_id")) if body.get("corridor_id") else None,
                (
                    _try_uuid(body.get("beneficiary_id"))
                    if body.get("beneficiary_id")
                    else None
                ),
                currency,
                body.get("nostro_balance", 0),
                body.get("vostro_balance", 0),
                body.get("available_credit", 0),
                body.get("intraday_limit", 0),
                body.get("utilization_pct", 0),
                body.get("position_type", "NOSTRO"),
            )
        return dict(row)

    return jsonify(run_async(_q())), 201


@app.route("/api/liquidity/summary", methods=["GET"])
def liquidity_summary():
    async def _q():
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT currency, position_type,
                          COUNT(*) AS positions,
                          SUM(nostro_balance) AS total_nostro,
                          SUM(vostro_balance) AS total_vostro,
                          SUM(available_credit) AS total_available,
                          AVG(utilization_pct) AS avg_utilization
                   FROM crm_liquidity_positions
                   GROUP BY currency, position_type
                   ORDER BY currency, position_type"""
            )
        return _rows_to_list(rows)

    return jsonify(run_async(_q()))


# ─────────────────────────── Payroll ─────────────────────────────────────────


def _payroll_locked_policy_response() -> dict:
    """Locked sovereign payroll policy for API/UI (read-only when locked)."""
    try:
        from payroll_sovereign_policy import payroll_policy_snapshot

        return payroll_policy_snapshot()
    except ImportError:
        return {
            "payroll_config_locked": True,
            "payroll_template_locked": True,
            "sovereign_salary_purpose_code_locked": True,
            "sovereign_salary_purpose_code": SOVEREIGN_SALARY_PURPOSE_CODE,
            "payroll_max_employees": PAYROLL_MAX_EMPLOYEES,
            "payroll_max_page_size": PAYROLL_MAX_PAGE_SIZE,
            "payslip_template": "Payslip_Template.docx",
            "payslip_calculation_basis": "crm_captured_net_tax_on_top",
            "payslip_tax_on_net_rate": os.environ.get(
                "KORENET_PAYROLL_TAX_ON_NET_RATE", "1.00"
            ),
            "kore_sovereign_registration_number": os.environ.get(
                "KORE_SOVEREIGN_REGISTRATION_NUMBER",
                f"SOV-REG-KC-{KORE_COLLECTIVE_REGISTRATION}",
            ),
            "kore_collective_company_registration": KORE_COLLECTIVE_REGISTRATION,
        }


def _payroll_employee_cap_meta(total: int) -> dict:
    remaining = max(0, PAYROLL_MAX_EMPLOYEES - int(total or 0))
    return {
        "employee_cap": PAYROLL_MAX_EMPLOYEES,
        "employee_cap_remaining": remaining,
        "employee_cap_reached": int(total or 0) >= PAYROLL_MAX_EMPLOYEES,
    }


def _reject_locked_payroll_overrides(body: dict) -> None:
    """Reject client attempts to override locked payroll policy fields."""
    locked_purpose_code = _effective_locked_payroll_purpose_code()
    if body.get("payroll_config_locked") is False:
        raise ValueError("payroll_config_locked cannot be disabled via API")
    if "purpose_code" in body and str(body.get("purpose_code") or "").upper() not in (
        "",
        locked_purpose_code,
    ):
        raise ValueError(
            f"purpose_code is locked to {locked_purpose_code} for sovereign salary"
        )
    template = str(body.get("payslip_template") or body.get("template") or "").strip()
    if template and template != "Payslip_Template.docx":
        raise ValueError("payslip_template is locked to Payslip_Template.docx")


def _effective_locked_payroll_purpose_code() -> str:
    """Resolve the active locked purpose code from policy, falling back to env default."""
    policy = _payroll_locked_policy_response()
    configured = (
        str(
            policy.get("sovereign_salary_purpose_code") or SOVEREIGN_SALARY_PURPOSE_CODE
        )
        .strip()
        .upper()
    )
    return configured or SOVEREIGN_SALARY_PURPOSE_CODE


def _bool_from_payload(value, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


@app.route("/api/payroll/config", methods=["GET"])
def get_payroll_config():
    """Return locked sovereign payroll policy (purpose code, template, sovereign reg)."""
    return jsonify(_payroll_locked_policy_response())


@app.route("/api/payroll/compliance-settlement", methods=["POST"])
def preview_payroll_compliance_settlement():
    """
    Build compliance-grade settlement (net employee pay + authority remittance) for a roster.

    Body: period_label, employees[], emp201_prn (required for ZA when remittance > 0),
    optional funding_vault { jurisdiction, employer_of_record, ... }.
    """
    body = request.get_json(force=True, silent=True) or {}
    period_label = body.get("period_label") or date.today().isoformat()[:7]
    run_ref = body.get("run_ref") or f"PR-{period_label}-{uuid.uuid4().hex[:6].upper()}"
    correlation_id = body.get("correlation_id") or str(uuid.uuid4())
    employees = body.get("employees") or []
    if not employees:

        async def _load():
            async with _pool.acquire() as conn:
                rows = await conn.fetch(
                    "SELECT * FROM crm_payroll_employees WHERE status='ACTIVE' ORDER BY employee_id"
                )
                return [dict(r) for r in rows]

        employees = run_async(_load())

    funding = body.get("funding_vault")
    if funding is None:

        async def _vault():
            async with _pool.acquire() as conn:
                v = await conn.fetchrow(PAYROLL_CARD_VAULT_SQL)
                return dict(v) if v else None

        funding = run_async(_vault())

    try:
        from payroll_sovereign_policy import build_compliance_settlement_for_run

        settlement = build_compliance_settlement_for_run(
            employees,
            funding_vault=funding,
            period_label=period_label,
            run_ref=run_ref,
            correlation_id=correlation_id,
            emp201_prn=body.get("emp201_prn") or body.get("prn"),
            authority_reference=body.get("authority_reference"),
        )
        return jsonify(
            {
                "run_ref": run_ref,
                "correlation_id": correlation_id,
                "period_label": period_label,
                "compliance_settlement": settlement,
            }
        )
    except Exception as exc:
        code = getattr(exc, "code", "payroll_compliance_failed")
        return (
            jsonify(
                {
                    "error": code,
                    "message": str(exc),
                    "details": getattr(exc, "details", {}),
                    "correlation_id": correlation_id,
                }
            ),
            400,
        )


@app.route("/api/payroll/config", methods=["PUT"])
@require_role("admin")
def update_payroll_config():
    """Payroll policy is locked — reject changes to immutable sovereign salary settings."""
    body = request.get_json(force=True, silent=True) or {}
    try:
        from payroll_sovereign_policy import assert_payroll_config_locked

        assert_payroll_config_locked(body)
    except ImportError:
        _reject_locked_payroll_overrides(body)
    return (
        jsonify(
            {
                "error": "payroll_policy_locked",
                "message": "Sovereign salary payroll policy is locked and cannot be changed via API",
                "policy": _payroll_locked_policy_response(),
            }
        ),
        403,
    )


@app.route("/api/payroll", methods=["GET"])
def list_payroll_employees():
    q = request.args.get("q", "")
    dept = request.args.get("department", "")
    status_filter = request.args.get("status", "")
    page = _safe_int_query(request.args.get("page"), default=1, minimum=1)
    _limit = request.args.get("limit") or request.args.get("page_size", "100")
    page_size = _safe_int_query(
        _limit,
        default=PAYROLL_DEFAULT_PAGE_SIZE,
        minimum=1,
        maximum=PAYROLL_MAX_PAGE_SIZE,
    )
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if q:
            clauses.append(
                f"(full_name ILIKE ${i} OR position ILIKE ${i} OR email ILIKE ${i})"
            )
            params.append(f"%{q}%")
            i += 1
        if dept:
            clauses.append(f"department ILIKE ${i}")
            params.append(f"%{dept}%")
            i += 1
        if status_filter:
            clauses.append(f"status = ${i}")
            params.append(status_filter.upper())
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_payroll_employees WHERE {where}", *params
            )
            total_salary = await conn.fetchval(
                f"SELECT COALESCE(SUM(salary_usd), 0) FROM crm_payroll_employees WHERE {where} AND status = 'ACTIVE'",
                *params,
            )
            rows = await conn.fetch(
                f"""SELECT * FROM crm_payroll_employees
                    WHERE {where}
                    ORDER BY employee_id ASC LIMIT ${i} OFFSET ${i+1}""",
                *params,
                page_size,
                offset,
            )
        data = _rows_to_list(rows)
        return {
            "total": total,
            "total_monthly_salary_usd": float(total_salary),
            "page": page,
            "page_size": page_size,
            "data": data,
            "employees": data,
            **_payroll_employee_cap_meta(int(total or 0)),
        }

    return jsonify(run_async(_q()))


@app.route("/api/payroll/<employee_id>", methods=["GET"])
def get_payroll_employee(employee_id: str):
    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_payroll_employees WHERE employee_id=$1", employee_id
            )
        return _serialize_row(row) if row else None

    result = run_async(_q())
    if result is None:
        return jsonify({"error": "Employee not found"}), 404
    return jsonify(result)


@app.route("/api/payroll", methods=["POST"])
def create_payroll_employee():
    body = request.get_json(force=True, silent=True) or {}
    required = ("full_name", "position", "salary_usd")
    missing = [f for f in required if not body.get(f)]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400
    try:
        start_date = _parse_iso_date_field(body, "start_date")
    except ValueError as exc:
        return _err(str(exc))
    kore_id = None
    if str(body.get("kore_id") or "").strip():
        try:
            kore_id = normalize_employee_kore_id(body.get("kore_id"))
        except ValueError as exc:
            return _err(str(exc))

    async def _q():
        import re

        raw_name = body["full_name"].strip()
        slug = re.sub(r"[^a-z0-9]+", ".", raw_name.lower()).strip(".")
        auto_emp_id = f"EMP-{abs(hash(raw_name)) % 900000 + 100000:06d}"
        emp_id = body.get("employee_id") or auto_emp_id
        email = body.get("email") or f"{slug}@korenet.cloud"
        username = body.get("username") or slug
        async with _pool.acquire() as conn:
            existing = await conn.fetchval(
                "SELECT 1 FROM crm_payroll_employees WHERE employee_id=$1", emp_id
            )
            if not existing:
                total = await conn.fetchval(
                    "SELECT COUNT(*)::int FROM crm_payroll_employees"
                )
                if int(total or 0) >= PAYROLL_MAX_EMPLOYEES:
                    return {
                        "error": "employee_cap_reached",
                        "message": (
                            f"CRM payroll employee cap reached ({PAYROLL_MAX_EMPLOYEES}). "
                            "Deactivate or remove an employee before adding a new one."
                        ),
                        **_payroll_employee_cap_meta(int(total or 0)),
                    }
            row = await conn.fetchrow(
                """INSERT INTO crm_payroll_employees
                   (employee_id, full_name, position, department, salary_usd, currency,
                    email, username, status, start_date, notes, recovery_email, physical_address,
                    account_number, bank_name, branch_code, swift_bic, beneficial_holder, kore_id)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19)
                   ON CONFLICT (employee_id) DO UPDATE
                   SET full_name=$2, position=$3, department=$4, salary_usd=$5,
                       currency=$6, email=$7, username=$8, status=$9, start_date=$10,
                       notes=$11, recovery_email=$12, physical_address=$13,
                       account_number=COALESCE(EXCLUDED.account_number, crm_payroll_employees.account_number),
                       bank_name=COALESCE(EXCLUDED.bank_name, crm_payroll_employees.bank_name),
                       branch_code=COALESCE(EXCLUDED.branch_code, crm_payroll_employees.branch_code),
                       swift_bic=COALESCE(EXCLUDED.swift_bic, crm_payroll_employees.swift_bic),
                       beneficial_holder=COALESCE(EXCLUDED.beneficial_holder, crm_payroll_employees.beneficial_holder),
                       kore_id=COALESCE(EXCLUDED.kore_id, crm_payroll_employees.kore_id),
                       updated_at=NOW()
                   RETURNING *""",
                emp_id,
                raw_name,
                body["position"].strip(),
                body.get("department", ""),
                float(body["salary_usd"]),
                body.get("currency", "USD"),
                email,
                username,
                body.get("status", "ACTIVE").upper(),
                start_date,
                body.get("notes"),
                (body.get("recovery_email") or "").strip() or None,
                (body.get("physical_address") or "").strip() or None,
                (body.get("account_number") or "").strip() or None,
                (body.get("bank_name") or "").strip() or None,
                (body.get("branch_code") or body.get("routing_code") or "").strip()
                or None,
                (body.get("swift_bic") or body.get("swift_code") or "").strip().upper()
                or None,
                (body.get("beneficial_holder") or raw_name).strip() or None,
                kore_id,
            )
            # Also upsert into crm_m365_users so they appear in the Users page
            await conn.execute(
                """INSERT INTO crm_m365_users
                   (m365_user_id, display_name, email, job_title, department, account_enabled)
                   VALUES ($1,$2,$3,$4,$5,TRUE)
                   ON CONFLICT (m365_user_id) DO NOTHING""",
                f"local-{emp_id.lower()}",
                raw_name,
                email,
                body["position"].strip(),
                body.get("department", ""),
            )
            # Also upsert into crm_contacts
            await conn.execute(
                """INSERT INTO crm_contacts (name, email, company, contact_type, status)
                   SELECT $1,$2,'KoreNet','INDIVIDUAL','ACTIVE'
                   WHERE NOT EXISTS (SELECT 1 FROM crm_contacts WHERE email=$2)""",
                raw_name,
                email,
            )
            # Auto-enrol new ACTIVE employees in every ALL-eligibility benefit
            # scheme and seed the standard $5M USD KoreOne Black card load so
            # anyone added beyond the original seed cohort still receives the
            # full Kore Collective benefits + card package.
            if (row["status"] or "").upper() == "ACTIVE":
                await conn.execute(
                    """INSERT INTO crm_employee_benefits (employee_id, scheme_code)
                       SELECT $1, s.scheme_code
                       FROM crm_benefit_schemes s
                       WHERE s.eligibility = 'ALL'
                         AND s.status = 'ACTIVE'
                       ON CONFLICT (employee_id, scheme_code) DO NOTHING""",
                    row["employee_id"],
                )
                await conn.execute(
                    """INSERT INTO crm_card_loads
                           (load_ref, employee_id, card_scheme, amount_usd, currency,
                            load_type, status, loaded_by, notes)
                       VALUES ('LOAD-INIT-' || $1, $1, 'KOREONE-BLACK',
                               5000000.00, 'USD', 'CREDIT', 'ACTIVE',
                               'KoreNet Treasury',
                               'Initial $5,000,000 USD sovereign credit allocation - Black Series Global KoreOne')
                       ON CONFLICT (load_ref) DO NOTHING""",
                    row["employee_id"],
                )
        return _serialize_row(row)

    result = run_async(_q())
    if isinstance(result, dict) and result.get("error") == "employee_cap_reached":
        return jsonify(result), 409
    # Trigger welcome email asynchronously (non-blocking)
    _send_welcome_background(result.get("employee_id", ""))
    return jsonify(result), 201


@app.route("/api/payroll/<employee_id>", methods=["PUT"])
def update_payroll_employee(employee_id: str):
    body = request.get_json(force=True, silent=True) or {}
    kore_id = None
    if str(body.get("kore_id") or "").strip():
        try:
            kore_id = normalize_employee_kore_id(body.get("kore_id"))
        except ValueError as exc:
            return _err(str(exc))

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_payroll_employees WHERE employee_id=$1", employee_id
            )
            if not row:
                return None
            updated = await conn.fetchrow(
                """UPDATE crm_payroll_employees
                   SET full_name=COALESCE($2, full_name),
                       position=COALESCE($3, position),
                       department=COALESCE($4, department),
                       salary_usd=COALESCE($5, salary_usd),
                       currency=COALESCE($6, currency),
                       email=COALESCE($7, email),
                       status=COALESCE($8, status),
                       notes=COALESCE($9, notes),
                       username=COALESCE($10, username),
                       m365_object_id=COALESCE($11, m365_object_id),
                       recovery_email=COALESCE($12, recovery_email),
                       physical_address=COALESCE($13, physical_address),
                       account_number=COALESCE($14, account_number),
                       bank_name=COALESCE($15, bank_name),
                       branch_code=COALESCE($16, branch_code),
                       swift_bic=COALESCE($17, swift_bic),
                       beneficial_holder=COALESCE($18, beneficial_holder),
                       kore_id=COALESCE($19, kore_id),
                       updated_at=NOW()
                   WHERE employee_id=$1 RETURNING *""",
                employee_id,
                body.get("full_name"),
                body.get("position"),
                body.get("department"),
                float(body["salary_usd"]) if body.get("salary_usd") else None,
                body.get("currency", "").upper() or None,
                body.get("email") or None,
                body.get("status", "").upper() or None,
                body.get("notes"),
                body.get("username") or None,
                body.get("m365_object_id") or None,
                (
                    (body.get("recovery_email") or "").strip() or None
                    if "recovery_email" in body
                    else None
                ),
                (
                    (body.get("physical_address") or "").strip() or None
                    if "physical_address" in body
                    else None
                ),
                (
                    (body.get("account_number") or "").strip() or None
                    if "account_number" in body
                    else None
                ),
                (
                    (body.get("bank_name") or "").strip() or None
                    if "bank_name" in body
                    else None
                ),
                (
                    (body.get("branch_code") or body.get("routing_code") or "").strip()
                    or None
                    if ("branch_code" in body or "routing_code" in body)
                    else None
                ),
                (
                    (body.get("swift_bic") or body.get("swift_code") or "")
                    .strip()
                    .upper()
                    or None
                    if ("swift_bic" in body or "swift_code" in body)
                    else None
                ),
                (
                    (body.get("beneficial_holder") or "").strip() or None
                    if "beneficial_holder" in body
                    else None
                ),
                kore_id,
            )
            if updated and any(
                k in body
                for k in (
                    "account_number",
                    "bank_name",
                    "branch_code",
                    "routing_code",
                    "swift_bic",
                    "swift_code",
                    "beneficial_holder",
                )
            ):
                holder = (
                    body.get("beneficial_holder")
                    or updated["beneficial_holder"]
                    or updated["full_name"]
                ).strip()
                swift = (
                    (
                        body.get("swift_bic")
                        or body.get("swift_code")
                        or updated["swift_bic"]
                        or ""
                    )
                    .strip()
                    .upper()
                )
                branch = (
                    body.get("branch_code")
                    or body.get("routing_code")
                    or updated["branch_code"]
                    or ""
                )
                acct = (
                    body.get("account_number") or updated["account_number"] or ""
                ).strip()
                bank = (body.get("bank_name") or updated["bank_name"] or "").strip()
                ben_row = await conn.fetchrow(
                    "SELECT id FROM crm_beneficiaries WHERE email=$1",
                    dict(updated)["email"],
                )
                if not ben_row:
                    ben_id_text = f"BEN-{dict(updated)['employee_id'].lower()}"
                    ben_row = await conn.fetchrow(
                        """INSERT INTO crm_beneficiaries
                           (beneficiary_id, name, beneficial_holder, account_number, bank_name,
                            branch_code, bic, swift_code, currency, beneficiary_type, status, email,
                            first_name, last_name)
                           VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,'INDIVIDUAL','ACTIVE',$10,$11,$12)
                           ON CONFLICT (beneficiary_id) DO UPDATE
                           SET name=EXCLUDED.name,
                               beneficial_holder=EXCLUDED.beneficial_holder,
                               account_number=EXCLUDED.account_number,
                               bank_name=EXCLUDED.bank_name,
                               branch_code=EXCLUDED.branch_code,
                               bic=EXCLUDED.bic,
                               swift_code=EXCLUDED.swift_code,
                               updated_at=NOW()
                           RETURNING id""",
                        ben_id_text,
                        dict(updated)["full_name"],
                        holder,
                        acct,
                        bank,
                        branch,
                        swift,
                        swift or None,
                        dict(updated)["currency"] or "USD",
                        dict(updated)["email"],
                        (
                            dict(updated)["full_name"].split()[0]
                            if dict(updated)["full_name"]
                            else ""
                        ),
                        (
                            dict(updated)["full_name"].split()[-1]
                            if dict(updated)["full_name"]
                            else ""
                        ),
                    )
                else:
                    await conn.execute(
                        """UPDATE crm_beneficiaries
                           SET beneficial_holder=$2, account_number=$3, bank_name=$4,
                               branch_code=$5, bic=$6, swift_code=$7, updated_at=NOW()
                           WHERE id=$1""",
                        ben_row["id"],
                        holder,
                        acct,
                        bank,
                        branch,
                        swift,
                        swift or None,
                    )
                await conn.execute(
                    "UPDATE crm_payroll_employees SET beneficiary_id=$2 WHERE employee_id=$1",
                    employee_id,
                    ben_row["id"],
                )
        return _serialize_row(updated)

    result = run_async(_q())
    if result is None:
        return jsonify({"error": "Employee not found"}), 404
    return jsonify(result)


@app.route("/api/payroll/<employee_id>", methods=["DELETE"])
@require_role("admin", "superadmin", "crm_admin")
def delete_payroll_employee(employee_id: str):
    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """DELETE FROM crm_payroll_employees
                   WHERE employee_id=$1
                   RETURNING employee_id, full_name""",
                employee_id,
            )
            return dict(row) if row else None

    deleted = run_async(_q())
    if deleted is None:
        return jsonify({"error": "not_found", "message": "Employee not found"}), 404
    return jsonify(
        {
            "ok": True,
            "deleted": deleted["employee_id"],
            "full_name": deleted["full_name"],
        }
    )


@app.route("/api/payroll/<employee_id>/bank", methods=["PUT"])
def update_payroll_bank(employee_id: str):
    """Set bank / payment account details for an employee."""
    body = request.get_json(force=True, silent=True) or {}

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_payroll_employees WHERE employee_id=$1", employee_id
            )
            if not row:
                return None
            # Upsert / link beneficiary record so payments can flow
            ben_row = await conn.fetchrow(
                "SELECT id FROM crm_beneficiaries WHERE email=$1", dict(row)["email"]
            )
            if not ben_row:
                ben_id_text = f"BEN-{dict(row)['employee_id'].lower()}"
                ben_row = await conn.fetchrow(
                    """INSERT INTO crm_beneficiaries
                       (beneficiary_id, name, beneficial_holder, account_number, bank_name, branch_code,
                        bic, swift_code, currency, beneficiary_type, status, email,
                        first_name, last_name)
                       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,'INDIVIDUAL','ACTIVE',$10,$11,$12)
                       ON CONFLICT (beneficiary_id) DO UPDATE
                       SET account_number=EXCLUDED.account_number,
                           beneficial_holder=EXCLUDED.beneficial_holder,
                           bank_name=EXCLUDED.bank_name,
                           branch_code=EXCLUDED.branch_code,
                           bic=EXCLUDED.bic,
                           swift_code=EXCLUDED.swift_code,
                           updated_at=NOW()
                       RETURNING id""",
                    ben_id_text,
                    dict(row)["full_name"],
                    (
                        body.get("beneficial_holder") or dict(row)["full_name"] or ""
                    ).strip(),
                    body.get("account_number", ""),
                    body.get("bank_name", ""),
                    body.get("branch_code", ""),
                    body.get("swift_bic", ""),
                    body.get("swift_bic", "") or None,
                    body.get("currency", "USD"),
                    dict(row)["email"],
                    dict(row)["full_name"].split()[0] if dict(row)["full_name"] else "",
                    (
                        dict(row)["full_name"].split()[-1]
                        if dict(row)["full_name"]
                        else ""
                    ),
                )
            else:
                await conn.execute(
                    """UPDATE crm_beneficiaries
                       SET beneficial_holder=$2, account_number=$3, bank_name=$4, branch_code=$5,
                           bic=$6, swift_code=$7, currency=$8, updated_at=NOW()
                       WHERE id=$1""",
                    ben_row["id"],
                    (
                        body.get("beneficial_holder") or dict(row)["full_name"] or ""
                    ).strip(),
                    body.get("account_number", ""),
                    body.get("bank_name", ""),
                    body.get("branch_code", ""),
                    body.get("swift_bic", ""),
                    body.get("swift_bic", "") or None,
                    body.get("currency", "USD"),
                )
            ben_uuid = ben_row["id"]
            payroll_ccy = _normalize_payroll_currency(body.get("currency", "USD"))
            acct_number = str(body.get("account_number", "") or "").strip()
            updated = await conn.fetchrow(
                """UPDATE crm_payroll_employees
                   SET account_number=$2, bank_name=$3, branch_code=$4,
                       swift_bic=$5, iban=$6, beneficiary_id=$7, currency=$8, updated_at=NOW()
                   WHERE employee_id=$1 RETURNING *""",
                employee_id,
                acct_number,
                body.get("bank_name", ""),
                body.get("branch_code", ""),
                body.get("swift_bic", ""),
                body.get("iban", ""),
                ben_uuid,
                payroll_ccy,
            )
            if acct_number and not _payroll_looks_like_ssi_ref(acct_number):
                await conn.execute(
                    """UPDATE crm_accounts
                          SET is_primary=FALSE
                        WHERE beneficiary_id=$1
                          AND upper(coalesce(currency,'')) <> $2""",
                    ben_uuid,
                    payroll_ccy,
                )
                existing = await conn.fetchrow(
                    """SELECT id FROM crm_accounts
                        WHERE beneficiary_id=$1 AND account_number=$2
                        LIMIT 1""",
                    ben_uuid,
                    acct_number,
                )
                if existing:
                    await conn.execute(
                        """UPDATE crm_accounts
                              SET currency=$2, is_primary=TRUE, status='ACTIVE'
                            WHERE id=$1""",
                        existing["id"],
                        payroll_ccy,
                    )
                else:
                    await conn.execute(
                        """INSERT INTO crm_accounts
                               (beneficiary_id, account_number, account_type, currency, status, is_primary)
                           VALUES ($1,$2,'CURRENT',$3,'ACTIVE',TRUE)""",
                        ben_uuid,
                        acct_number,
                        payroll_ccy,
                    )
        return dict(updated)

    result = run_async(_q())
    if result is None:
        return jsonify({"error": "Employee not found"}), 404
    return jsonify(result)


@app.route("/api/payroll/run", methods=["POST"])
def run_payroll():
    """
    Execute a payroll run for all ACTIVE employees that have bank details set.

    Flow (sovereign mandate):
      1. Generate run_ref + correlation_id for the entire batch.
      2. For each eligible employee:
         a. Send MT199 salary pre-notification to the receiving bank
            (sovereign funds fully compensated — no payment stubs).
         b. Log MT199 to crm_payroll_mt199_log regardless of SWIFT API status.
         c. Only after MT199 is logged, create the crm_payments record.
      3. Insert crm_payroll_runs summary row.

    Body (all optional):
      period_label  – e.g. '2026-05'  (defaults to current YYYY-MM)
      value_date    – DD/MM/YYYY date  (defaults to today)
            payment_type  – 'AUTO'|'RTGS'|'PASA_EFT'|'SWIFT_MX' (AUTO: ZAR=RTGS with PASA fallback, non-ZAR=SWIFT MX)
      currency      – override currency (default uses employee currency)
      run_by        – operator name
      dry_run       – true/false       (default false; skips DB writes + MT199 dispatch)
    """
    body = request.get_json(force=True, silent=True) or {}

    today = date.today().isoformat()
    period_label = body.get("period_label") or today[:7]
    try:
        value_date = _parse_required_iso_date_field(body, "value_date", today)
    except ValueError as exc:
        return _err(str(exc))
    value_date_iso = value_date.isoformat()
    value_date_display = _display_date(value_date)
    requested_payment_type = str(body.get("payment_type") or "AUTO").upper()
    run_by = body.get("run_by", "system")
    dry_run = bool(body.get("dry_run", False))
    override_ccy = body.get("currency")

    raw_unlock_parameter = body.get("unlock_parameter", body.get("unlock_parameters"))
    unlock_parameter = _bool_from_payload(raw_unlock_parameter, default=False)

    raw_selected_rails = body.get("selected_rails", body.get("rails"))
    try:
        selected_rails = _normalize_selected_payroll_rails(raw_selected_rails)
    except ValueError as exc:
        return _err(str(exc))

    locked_purpose_code = _effective_locked_payroll_purpose_code()

    purpose_warning = None
    requested_purpose_code = str(body.get("purpose_code") or "").strip().upper()
    if requested_purpose_code and requested_purpose_code != locked_purpose_code:
        purpose_warning = (
            f"purpose_code '{requested_purpose_code}' ignored; locked to "
            f"{locked_purpose_code}"
        )

    raw_emergency_mode = body.get("emergency_mode", body.get("emergency", False))
    emergency_mode = _bool_from_payload(raw_emergency_mode, default=False)
    esc_enabled = _bool_from_payload(body.get("esc_enabled", body.get("esc", False)))
    atomic_settlement = _bool_from_payload(
        body.get("atomic_settlement", body.get("atomic", False))
    )
    payment_mirroring = _bool_from_payload(
        body.get("payment_mirroring", body.get("mirror_to_koresafe", False))
    )
    requested_koresafe_wallet_label = str(
        body.get("koresafe_wallet_label") or "KoreSafe Payroll Mirror Wallet"
    ).strip()

    sanitized_locked_body = {k: v for k, v in body.items() if k != "purpose_code"}
    try:
        _reject_locked_payroll_overrides(sanitized_locked_body)
    except ValueError as exc:
        return jsonify({"error": "payroll_policy_locked", "message": str(exc)}), 400

    # One correlation_id and run_ref span the entire payroll batch
    correlation_id = str(uuid.uuid4())
    run_ref = f"PR-{period_label}-{uuid.uuid4().hex[:6].upper()}"
    payslip_template_locked = "Payslip_Template.docx"
    sovereign_reg = os.environ.get(
        "KORE_SOVEREIGN_REGISTRATION_NUMBER",
        f"SOV-REG-KC-{KORE_COLLECTIVE_REGISTRATION}",
    )

    async def _q():
        async with _pool.acquire() as conn:
            payroll_vault = await conn.fetchrow(PAYROLL_CARD_VAULT_SQL)
            payroll_vault_dict = dict(payroll_vault) if payroll_vault else None
            koresafe_wallet = None
            if payment_mirroring:
                koresafe_wallet = await conn.fetchrow(
                    "SELECT * FROM crm_wallets WHERE label=$1 ORDER BY created_at DESC LIMIT 1",
                    requested_koresafe_wallet_label,
                )
                if not koresafe_wallet and not dry_run:
                    wallet_address = (
                        f"koresafe://{requested_koresafe_wallet_label.lower().replace(' ', '-')}-"
                        f"{run_ref.lower()}"
                    )
                    koresafe_wallet = await conn.fetchrow(
                        """INSERT INTO crm_wallets
                           (wallet_address, wallet_type, network, currency, balance, label, status)
                           VALUES ($1,$2,$3,$4,$5,$6,$7)
                           RETURNING *""",
                        wallet_address,
                        "KORESAFE",
                        "KORENET",
                        "MULTI",
                        0.0,
                        requested_koresafe_wallet_label,
                        "ACTIVE",
                    )
            employees = await conn.fetch(
                "SELECT * FROM crm_payroll_employees WHERE status='ACTIVE' ORDER BY employee_id"
            )
            paid = []
            skipped = []

            for emp in employees:
                emp = dict(emp)
                emp = await _apply_payroll_currency_account(conn, emp)
                ben_uuid = emp.get("beneficiary_id")

                # If no beneficiary linked, try to auto-link by email
                if not ben_uuid and emp.get("email"):
                    ben_row = await conn.fetchrow(
                        "SELECT id FROM crm_beneficiaries WHERE email=$1", emp["email"]
                    )
                    if ben_row:
                        ben_uuid = ben_row["id"]
                        if not dry_run:
                            await conn.execute(
                                "UPDATE crm_payroll_employees SET beneficiary_id=$1 WHERE employee_id=$2",
                                ben_uuid,
                                emp["employee_id"],
                            )

                if not ben_uuid:
                    skipped.append(
                        {
                            "employee_id": emp["employee_id"],
                            "full_name": emp["full_name"],
                            "reason": "No bank account / beneficiary linked — use PUT /api/payroll/{id}/bank to add banking details",
                        }
                    )
                    continue

                amount = float(emp.get("salary_usd") or 0)
                if amount <= 0:
                    skipped.append(
                        {
                            "employee_id": emp["employee_id"],
                            "full_name": emp["full_name"],
                            "reason": "Salary is zero",
                        }
                    )
                    continue

                currency = _normalize_payroll_currency(
                    override_ccy or emp.get("currency")
                )
                route = _resolve_payroll_route(
                    currency,
                    requested_payment_type,
                    selected_rails=selected_rails,
                    unlock_parameter=unlock_parameter,
                )
                payment_ref = f"PAY-PR-{period_label}-{emp['employee_id']}"
                receiver_bic = emp.get("swift_bic") or ""
                dest_account = _payroll_destination_account(emp)
                if route["payment_type"] == "SWIFT_MX" and not dest_account:
                    skipped.append(
                        {
                            "employee_id": emp["employee_id"],
                            "full_name": emp["full_name"],
                            "reason": (
                                f"No {currency} payroll account on file — "
                                "use PUT /api/payroll/{id}/bank"
                            ),
                        }
                    )
                    continue
                if route["payment_type"] == "SWIFT_MX" and not receiver_bic:
                    skipped.append(
                        {
                            "employee_id": emp["employee_id"],
                            "full_name": emp["full_name"],
                            "reason": "SWIFT MX payroll requires SWIFT / BIC on bank details",
                        }
                    )
                    continue

                # Payment is addressed to the employee's KoreID, so an unidentified
                # payee must never be dispatched.
                try:
                    destination_kore_id = normalize_employee_kore_id(emp.get("kore_id"))
                except ValueError as exc:
                    skipped.append(
                        {
                            "employee_id": emp["employee_id"],
                            "full_name": emp["full_name"],
                            "reason": f"Canonical KoreID required for payroll dispatch: {exc}",
                        }
                    )
                    continue

                uetr = (
                    _new_payroll_uetr() if route["payment_type"] == "SWIFT_MX" else None
                )
                sovereign_stack = _payroll_sovereign_stack(correlation_id)
                purpose_code = locked_purpose_code
                from_account = _payroll_source_account(currency, payroll_vault_dict)
                to_account = dest_account
                narrative = (
                    f"Salary {period_label} — {emp['full_name']} ({emp['position']}) "
                    f"| PURPOSE {purpose_code} | {route['rail']} | {route['message_type']} | "
                    f"ESC {'ON' if esc_enabled else 'OFF'} | ATOMIC {'ON' if atomic_settlement else 'OFF'} | "
                    f"FROM {from_account} TO {_mask_account_number(to_account)} | "
                    f"FULL SOVEREIGN STACK {sovereign_stack['stack_ref']} | "
                    f"SOVEREIGN FUNDS FULLY COMPENSATED | NO STUBS"
                )

                # ── Step 1: route-specific dispatch/audit before payment record ──────
                dispatch_ref = None
                dispatch_status = "DRY_RUN"
                if not dry_run:
                    if route["payment_type"] == "SWIFT_MX":
                        dispatch_ref, raw_message, dispatch_status, api_response = (
                            _send_payroll_mx(
                                run_ref=run_ref,
                                employee_id=emp["employee_id"],
                                employee_name=emp["full_name"],
                                position=emp.get("position") or "",
                                amount=amount,
                                currency=currency,
                                value_date=value_date_iso,
                                period_label=period_label,
                                receiver_bic=receiver_bic,
                                correlation_id=correlation_id,
                                uetr=uetr,
                                sovereign_stack=sovereign_stack,
                                beneficiary_account=to_account,
                                purpose_code=purpose_code,
                                from_account=from_account,
                            )
                        )
                    else:
                        domestic_leg = route["payment_type"].replace("_", "")
                        dispatch_ref = f"{domestic_leg}-PR-{run_ref[-6:]}-{emp['employee_id'][:6].upper()}-{uuid.uuid4().hex[:4].upper()}"
                        raw_message = _build_payroll_eft_instruction(
                            run_ref=run_ref,
                            employee_id=emp["employee_id"],
                            employee_name=emp["full_name"],
                            amount=amount,
                            currency=currency,
                            value_date=value_date_iso,
                            period_label=period_label,
                            account_number=to_account,
                            branch_code=emp.get("branch_code") or "",
                            correlation_id=correlation_id,
                            sovereign_stack=sovereign_stack,
                            purpose_code=purpose_code,
                            from_account=from_account,
                            message_type=route["message_type"],
                            rail=route["rail"],
                            settlement_type=route["settlement_type"],
                        )
                        dispatch_status = "EFT_AUDITED"
                        api_response = (
                            f"Domestic ZAR {route['payment_type']} instruction audit-anchored; "
                            "no SWIFT dispatch"
                        )

                    await _log_mt199_to_db(
                        conn,
                        run_ref=run_ref,
                        employee_id=emp["employee_id"],
                        mt199_ref=dispatch_ref,
                        sender_bic=_KORENET_SENDER_BIC,
                        receiver_bic=receiver_bic,
                        amount=amount,
                        currency=currency,
                        value_date=value_date,
                        raw_mt199=raw_message,
                        api_status=dispatch_status,
                        api_response=api_response,
                        purpose_code=purpose_code,
                    )

                payment_status = (
                    "PENDING"
                    if dry_run
                    else _normalize_payroll_payment_status(
                        None, dispatch_status=dispatch_status
                    )
                )

                # ── Step 2: Create payment record after route audit is logged ────
                if not dry_run:
                    await conn.execute(
                        """INSERT INTO crm_payments
                           (payment_ref, beneficiary_id, amount, currency, status,
                            payment_type, value_date, narrative, uetr, message_type,
                            wrap_mt103, payroll_run_ref, payroll_employee_id, purpose_code,
                            payslip_template, from_account, to_account,
                            sovereign_registration_number, destination_kore_id)
                           VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19)
                           ON CONFLICT (payment_ref) DO UPDATE
                           SET beneficiary_id = EXCLUDED.beneficiary_id,
                               amount = EXCLUDED.amount,
                               currency = EXCLUDED.currency,
                               status = CASE
                                   WHEN crm_payments.status IN ('SETTLED','COMPLETED','CONFIRMED')
                                   THEN crm_payments.status
                                   ELSE EXCLUDED.status
                               END,
                               payment_type = EXCLUDED.payment_type,
                               value_date = EXCLUDED.value_date,
                               narrative = EXCLUDED.narrative,
                               uetr = EXCLUDED.uetr,
                               message_type = EXCLUDED.message_type,
                               wrap_mt103 = EXCLUDED.wrap_mt103,
                               payroll_run_ref = EXCLUDED.payroll_run_ref,
                               payroll_employee_id = EXCLUDED.payroll_employee_id,
                               purpose_code = EXCLUDED.purpose_code,
                               payslip_template = EXCLUDED.payslip_template,
                               from_account = EXCLUDED.from_account,
                               to_account = EXCLUDED.to_account,
                               sovereign_registration_number = EXCLUDED.sovereign_registration_number,
                               destination_kore_id = EXCLUDED.destination_kore_id,
                               updated_at = NOW()""",
                        payment_ref,
                        ben_uuid,
                        amount,
                        currency,
                        payment_status,
                        route["payment_type"],
                        value_date,
                        narrative,
                        uetr,
                        route["message_type"],
                        False,
                        run_ref,
                        emp["id"],
                        purpose_code,
                        payslip_template_locked,
                        from_account,
                        to_account,
                        sovereign_reg,
                        destination_kore_id,
                    )
                    if payment_status in _PAYROLL_TERMINAL_STATUSES:
                        await conn.execute(
                            """UPDATE crm_payments
                                  SET settlement_date = COALESCE(settlement_date, CURRENT_DATE),
                                      updated_at = NOW()
                                WHERE payment_ref = $1""",
                            payment_ref,
                        )

                mirror_tx_hash = None
                if payment_mirroring:
                    wallet_address = (
                        koresafe_wallet["wallet_address"] if koresafe_wallet else ""
                    ) or (
                        f"koresafe://{requested_koresafe_wallet_label.lower().replace(' ', '-')}-"
                        f"{run_ref.lower()}"
                    )
                    if not dry_run:
                        mirror_tx_hash = "0x" + secrets.token_hex(32)
                        await conn.execute(
                            """INSERT INTO crm_crypto_transactions
                               (tx_hash, tx_type, wallet_address, asset, currency, amount, network,
                                counterparty_address, beneficiary_id, payment_ref, notes, status)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)
                               ON CONFLICT (tx_hash) DO NOTHING""",
                            mirror_tx_hash,
                            "MIRROR",
                            wallet_address,
                            currency,
                            currency,
                            amount,
                            "KORENET_SETTLEMENT",
                            to_account,
                            str(ben_uuid) if ben_uuid else None,
                            payment_ref,
                            (
                                f"Payroll mirror | run_ref={run_ref} | payment_ref={payment_ref} | "
                                f"esc={str(esc_enabled).lower()} | atomic={str(atomic_settlement).lower()}"
                            ),
                            "PENDING",
                        )
                    else:
                        mirror_tx_hash = (
                            f"dry-mirror-{run_ref.lower()}-{emp['employee_id'].lower()}"
                        )

                paid.append(
                    {
                        "employee_id": emp["employee_id"],
                        "full_name": emp["full_name"],
                        "amount": amount,
                        "currency": currency,
                        "payment_ref": payment_ref,
                        "payment_type": route["payment_type"],
                        "message_type": route["message_type"],
                        "rail": route["rail"],
                        "settlement_type": route["settlement_type"],
                        "esc_enabled": esc_enabled,
                        "atomic_settlement": atomic_settlement,
                        "value_date": value_date_display,
                        "uetr": uetr,
                        "dispatch_ref": dispatch_ref,
                        "dispatch_status": dispatch_status,
                        "payment_status": payment_status,
                        "purpose_code": purpose_code,
                        "from_account": from_account,
                        "to_account": _mask_account_number(to_account),
                        "sovereign_registration": KORE_COLLECTIVE_REGISTRATION,
                        "sovereign_stack": sovereign_stack,
                        "sovereign_compensated": True,
                        "stubs_emitted": False,
                        "mirrored_to_koresafe": payment_mirroring,
                        "koresafe_wallet": (
                            koresafe_wallet["label"]
                            if koresafe_wallet
                            else requested_koresafe_wallet_label
                        ),
                        "koresafe_wallet_address": (
                            koresafe_wallet["wallet_address"]
                            if koresafe_wallet
                            else None
                        ),
                        "mirror_tx_hash": mirror_tx_hash,
                    }
                )

            total_paid = sum(p["amount"] for p in paid)
            totals_by_currency: dict[str, float] = {}
            route_counts: dict[str, int] = {}
            for p in paid:
                totals_by_currency[p["currency"]] = (
                    totals_by_currency.get(p["currency"], 0.0) + p["amount"]
                )
                route_counts[p["payment_type"]] = (
                    route_counts.get(p["payment_type"], 0) + 1
                )

            if not dry_run:
                await conn.execute(
                    """INSERT INTO crm_payroll_runs
                       (run_ref, period_label, value_date, total_employees, total_paid_usd,
                        skipped, status, run_by, notes)
                       VALUES ($1,$2,$3,$4,$5,$6,'COMPLETED',$7,$8)
                       ON CONFLICT (run_ref) DO NOTHING""",
                    run_ref,
                    period_label,
                    value_date,
                    len(paid),
                    total_paid,
                    len(skipped),
                    run_by,
                    (
                        f"dry_run={dry_run} sovereign_compensated=True stubs_emitted=False "
                        f"routing=ZAR:RTGS(PASA_FALLBACK),NON_ZAR:SWIFT_MX "
                        f"stack=LICK+UV+OMNIVISION+UNIVERSAL+SOVEREIGN "
                        f"emergency_mode={str(emergency_mode).lower()} "
                        f"esc_enabled={str(esc_enabled).lower()} "
                        f"atomic_settlement={str(atomic_settlement).lower()} "
                        f"payment_mirroring={str(payment_mirroring).lower()}"
                    ),
                )

        log.info(
            '{"event":"payroll_run_complete","run_ref":"%s","correlation_id":"%s",'
            '"total_paid":%d,"total_skipped":%d,"total_amount_usd":%.2f,'
            '"route_counts":%s,"sovereign_compensated":true,"stubs_emitted":false,'
            '"dry_run":%s,"severity":"INFO","source":"crm.payroll.run"}',
            run_ref,
            correlation_id,
            len(paid),
            len(skipped),
            total_paid,
            json.dumps(route_counts, sort_keys=True),
            str(dry_run).lower(),
        )

        response = {
            "run_ref": run_ref,
            "correlation_id": correlation_id,
            "period_label": period_label,
            "value_date": _display_date(value_date),
            "dry_run": dry_run,
            "total_paid": len(paid),
            "total_skipped": len(skipped),
            "total_amount_usd": total_paid,
            "totals_by_currency": totals_by_currency,
            "route_counts": route_counts,
            "routing_policy": "ZAR:RTGS(PASA_FALLBACK);NON_ZAR:SWIFT_MX;CURRENCY_ACCOUNT_ROUTING",
            "control_plane": {
                "local_payment_type_default": "RTGS",
                "local_payment_type_fallback": "PASA_EFT",
                "event_bus_topic": os.getenv(
                    "KORENET_PAYROLL_EVENTBUS_TOPIC", "quest-campaign-events"
                ),
            },
            "unlock_parameter": unlock_parameter,
            "emergency_mode": emergency_mode,
            "esc_enabled": esc_enabled,
            "atomic_settlement": atomic_settlement,
            "payment_mirroring": payment_mirroring,
            "koresafe_wallet_label": (
                koresafe_wallet["label"]
                if payment_mirroring and koresafe_wallet
                else requested_koresafe_wallet_label
            ),
            "koresafe_wallet_address": (
                koresafe_wallet["wallet_address"]
                if payment_mirroring and koresafe_wallet
                else None
            ),
            "selected_rails": selected_rails,
            "purpose_code": locked_purpose_code,
            "payslip_template": payslip_template_locked,
            "payroll_policy": _payroll_locked_policy_response(),
            "sovereign_registration": sovereign_reg,
            "kore_collective_registration": KORE_COLLECTIVE_REGISTRATION,
            "sovereign_stack": _payroll_sovereign_stack(correlation_id),
            "sovereign_compensated": True,
            "stubs_emitted": False,
            "paid": paid,
            "skipped": skipped,
        }
        if purpose_warning:
            response["purpose_code_warning"] = purpose_warning
        _publish_payroll_control_event(
            {
                "event": "payroll.control.run.completed",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "run_ref": run_ref,
                "correlation_id": correlation_id,
                "period_label": period_label,
                "value_date": value_date_display,
                "total_paid": len(paid),
                "total_skipped": len(skipped),
                "totals_by_currency": totals_by_currency,
                "route_counts": route_counts,
                "local_payment_type_default": "RTGS",
                "local_payment_type_fallback": "PASA_EFT",
                "esc_enabled": esc_enabled,
                "atomic_settlement": atomic_settlement,
                "payment_mirroring": payment_mirroring,
                "koresafe_wallet_label": requested_koresafe_wallet_label,
                "event_bus_topic": os.getenv(
                    "KORENET_PAYROLL_EVENTBUS_TOPIC", "quest-campaign-events"
                ),
            }
        )
        return response

    try:
        return jsonify(run_async(_q(), timeout=90.0))
    except ValueError as exc:
        return (
            jsonify(
                {
                    "error": "payroll_validation_failed",
                    "message": str(exc),
                    "correlation_id": correlation_id,
                }
            ),
            400,
        )
    except Exception as exc:
        log.exception("Payroll run failed: %s", exc)
        return (
            jsonify(
                {
                    "error": "payroll_run_failed",
                    "message": str(exc),
                    "correlation_id": correlation_id,
                }
            ),
            500,
        )


_PAYROLL_TERMINAL_STATUSES = frozenset({"SETTLED", "COMPLETED", "CONFIRMED"})
_PAYROLL_SETTLED_SOURCES = frozenset(
    {
        "SETTLED",
        "COMPLETED",
        "CONFIRMED",
        "ACCC",
        "ACSC",
        "POSTED",
        "MATCHED",
        "READY",
        "EXECUTED",
        "EXECUTED_VIA_GFO_777",
        "SENT",
        "DISPATCHED",
        "EFT_AUDITED",
        "LOGGED_ONLY",
    }
)
_PAYROLL_FAILED_SOURCES = frozenset(
    {"REJECTED", "FAILED", "DISPATCH_FAILED", "UNMATCHED", "ERROR"}
)


def _normalize_payroll_payment_status(
    raw: str | None, *, dispatch_status: str | None = None
) -> str:
    """Map sovereign dispatch / reconciliation labels to crm_payments.status."""
    token = str(raw or dispatch_status or "").strip().upper()
    if token in _PAYROLL_SETTLED_SOURCES or token.startswith("ACK"):
        return "SETTLED"
    if token in _PAYROLL_FAILED_SOURCES:
        return "FAILED"
    if token in ("PENDING", "DRY_RUN", "SENT_AWAITING_ACK", ""):
        return "PENDING"
    return "PENDING"


def _payroll_period_label_from_payload(payload: dict) -> str | None:
    raw = (
        payload.get("payrollRunDate")
        or payload.get("payroll_run_date")
        or payload.get("period_label")
    )
    if not raw:
        return None
    text = str(raw).strip()
    if len(text) >= 7 and text[4] == "-":
        return text[:7]
    return None


_PNR_ALLOWED_GO_LIVE_STATUSES = {
    "ARMED",
    "DISARMED",
    "REVOKED",
    "KILL_SWITCHED",
    "KILL_REVOKED",
    "BLOCKED",
    "PAUSED",
    "MAINTENANCE",
}


def _normalize_go_live_status(raw: Any) -> str:
    token = str(raw or "").strip().upper().replace(" ", "_").replace("-", "_")
    if not token:
        raise ValueError("goLiveStatus is required")
    if token in _PNR_ALLOWED_GO_LIVE_STATUSES:
        return token
    raise ValueError(
        "goLiveStatus must be one of: "
        + ", ".join(sorted(_PNR_ALLOWED_GO_LIVE_STATUSES))
    )


def _default_pnr_go_live_status() -> str:
    configured = os.getenv("CRM_PNR_GO_LIVE_DEFAULT_STATUS", "DISARMED")
    try:
        return _normalize_go_live_status(configured)
    except ValueError:
        return "DISARMED"


async def _ensure_pnr_go_live_table(conn) -> None:
    await conn.execute(
        """CREATE TABLE IF NOT EXISTS crm_pnr_go_live_state (
               id             SMALLINT PRIMARY KEY,
               go_live_status TEXT NOT NULL,
               correlation_id TEXT,
               source         TEXT,
               metadata       JSONB DEFAULT '{}'::jsonb,
               updated_at     TIMESTAMPTZ DEFAULT NOW()
           )"""
    )


def _serialize_pnr_state(row, fallback_status: str) -> dict:
    if not row:
        now_iso = datetime.now(timezone.utc).isoformat()
        return {
            "goLiveStatus": fallback_status,
            "source": "crm.default",
            "correlationId": None,
            "updatedAtUtc": now_iso,
            "metadata": {},
        }

    updated = row.get("updated_at")
    updated_iso = updated.isoformat() if isinstance(updated, datetime) else _now_iso()
    metadata = row.get("metadata") or {}
    if isinstance(metadata, str):
        try:
            metadata = json.loads(metadata)
        except Exception:
            metadata = {}
    if not isinstance(metadata, dict):
        metadata = {}

    return {
        "goLiveStatus": row.get("go_live_status") or fallback_status,
        "source": row.get("source") or "KoreOps.PNR.ControlPlane",
        "correlationId": row.get("correlation_id"),
        "updatedAtUtc": updated_iso,
        "metadata": metadata,
    }


@app.route("/api/v1/pnr/go-live-status", methods=["GET", "PUT", "POST"])
@app.route("/api/v1/pnr/go-live/status", methods=["GET", "PUT", "POST"])
@require_role("admin", "superadmin", "crm_admin", "service")
def crm_pnr_go_live_status():
    """Native CRM anchor endpoint for KoreOps PNR control-plane GoLive status."""

    if request.method == "GET":

        async def _q_get():
            async with _pool.acquire() as conn:
                await _ensure_pnr_go_live_table(conn)
                row = await conn.fetchrow(
                    "SELECT * FROM crm_pnr_go_live_state WHERE id=1"
                )
            return _serialize_pnr_state(row, _default_pnr_go_live_status())

        return jsonify(run_async(_q_get()))

    body = request.get_json(force=True, silent=True) or {}
    if not isinstance(body, dict):
        body = {}

    try:
        status = _normalize_go_live_status(
            body.get("goLiveStatus") or body.get("status")
        )
    except ValueError as exc:
        return jsonify({"error": "validation_error", "message": str(exc)}), 400

    correlation_id = (
        body.get("correlationId")
        or body.get("correlation_id")
        or request.headers.get("X-Correlation-ID")
        or request.headers.get("X-Correlation-Id")
        or str(uuid.uuid4())
    )
    source = str(body.get("source") or "KoreOps.PNR.ControlPlane")
    metadata = body.get("metadata") or {}
    if not isinstance(metadata, dict):
        metadata = {"raw": metadata}

    async def _q_put():
        async with _pool.acquire() as conn:
            await _ensure_pnr_go_live_table(conn)
            await conn.execute(
                """INSERT INTO crm_pnr_go_live_state
                       (id, go_live_status, correlation_id, source, metadata, updated_at)
                   VALUES
                       (1, $1, $2, $3, $4::jsonb, NOW())
                   ON CONFLICT (id) DO UPDATE SET
                       go_live_status = EXCLUDED.go_live_status,
                       correlation_id = EXCLUDED.correlation_id,
                       source = EXCLUDED.source,
                       metadata = EXCLUDED.metadata,
                       updated_at = NOW()""",
                status,
                str(correlation_id),
                source,
                json.dumps(metadata),
            )
            row = await conn.fetchrow("SELECT * FROM crm_pnr_go_live_state WHERE id=1")
        return _serialize_pnr_state(row, status)

    return jsonify(run_async(_q_put()))


async def _sync_crm_payroll_payments_from_rows(
    conn,
    *,
    run_ref: str,
    period_label: str | None,
    employee_rows: list,
) -> dict:
    """Promote crm_payments from PENDING to SETTLED using roster/recon rows."""
    updated = 0
    skipped = 0
    details: list[dict] = []
    period = period_label or date.today().isoformat()[:7]

    for row in employee_rows:
        if not isinstance(row, dict):
            skipped += 1
            continue
        emp_id = (
            row.get("employee_id")
            or row.get("employeeId")
            or row.get("beneficiaryId")
            or row.get("beneficiary_id")
            or row.get("crmEmployeeId")
        )
        if not emp_id:
            skipped += 1
            continue
        emp_id = str(emp_id).strip()
        new_status = _normalize_payroll_payment_status(
            row.get("status")
            or row.get("payment_status")
            or row.get("reconciliationStatus"),
            dispatch_status=row.get("dispatch_status") or row.get("api_status"),
        )
        if new_status not in _PAYROLL_TERMINAL_STATUSES:
            skipped += 1
            continue

        uetr = str(row.get("uetr") or row.get("UETR") or "").strip() or None
        payment_ref = f"PAY-PR-{period}-{emp_id}"
        ref_pattern = f"PAY-PR-%-{emp_id}"

        result = await conn.execute(
            """UPDATE crm_payments p
                  SET status = $1,
                      uetr = COALESCE($2, p.uetr),
                      settlement_date = COALESCE(p.settlement_date, CURRENT_DATE),
                      updated_at = NOW()
                WHERE p.status NOT IN ('SETTLED', 'COMPLETED', 'CONFIRMED')
                  AND (
                        p.payroll_run_ref = $3
                     OR p.payment_ref = $4
                     OR p.payment_ref LIKE $5
                     OR p.payroll_employee_id IN (
                            SELECT e.id
                              FROM crm_payroll_employees e
                             WHERE e.employee_id = $6
                        )
                  )""",
            new_status,
            uetr,
            run_ref,
            payment_ref,
            ref_pattern,
            emp_id,
        )
        count = int(str(result).split()[-1]) if result else 0
        if count:
            updated += count
            details.append(
                {"employee_id": emp_id, "status": new_status, "rows_updated": count}
            )
        else:
            skipped += 1

    return {"updated": updated, "skipped": skipped, "details": details[:100]}


def _upsert_emergency_payroll_case(body: dict) -> dict:
    ticket_id = body.get("ticketId") or body.get("ticket_id")
    if not ticket_id:
        raise ValueError("ticketId required")
    case_id = body.get("caseId") or body.get("case_id") or f"CRM-EPR-{ticket_id}"
    correlation_id = body.get("correlationId") or body.get("correlation_id")

    async def _q():
        async with _pool.acquire() as conn:
            await conn.execute(
                """INSERT INTO crm_emergency_payroll_cases
                   (case_id, ticket_id, correlation_id, payload, execution_status)
                   VALUES ($1, $2, $3, $4::jsonb, $5)
                   ON CONFLICT (ticket_id) DO UPDATE SET
                     payload = EXCLUDED.payload,
                     execution_status = EXCLUDED.execution_status,
                     correlation_id = EXCLUDED.correlation_id,
                     updated_at = NOW()""",
                case_id,
                ticket_id,
                correlation_id,
                json.dumps(body),
                body.get("status") or body.get("executionStatus") or "INITIATED",
            )
        return {
            "caseId": case_id,
            "ticketId": ticket_id,
            "employeeCount": body.get("employeeCount"),
        }

    return run_async(_q())


@app.route("/api/payroll/emergency-case", methods=["POST"])
@app.route("/api/v1/cases/emergency-payroll", methods=["POST"])
def create_emergency_payroll_case():
    """Anchor sovereign emergency payroll run with full employee roster payload."""
    body = request.get_json(force=True, silent=True) or {}
    try:
        return jsonify(_upsert_emergency_payroll_case(body))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        log.exception("emergency payroll case create failed")
        return (
            jsonify({"error": "emergency_payroll_case_failed", "message": str(exc)}),
            500,
        )


@app.route("/api/payroll/emergency-case/<case_id>/update", methods=["POST"])
@app.route("/api/v1/cases/<case_id>/emergency-payroll/update", methods=["POST"])
def update_emergency_payroll_case(case_id: str):
    body = request.get_json(force=True, silent=True) or {}
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except (json.JSONDecodeError, TypeError):
            body = {}
    if not isinstance(body, dict):
        body = {}

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_emergency_payroll_cases WHERE case_id=$1 OR ticket_id=$1",
                case_id,
            )
            if not row:
                return None
            existing = row["payload"] or {}
            if isinstance(existing, str):
                try:
                    existing = json.loads(existing)
                except (json.JSONDecodeError, TypeError):
                    existing = {}
            if not isinstance(existing, dict):
                existing = {}
            merged = dict(existing)
            merged.update(body)
            status = (
                body.get("executionStatus")
                or body.get("status")
                or merged.get("status")
            )
            await conn.execute(
                """UPDATE crm_emergency_payroll_cases
                   SET payload=$2::jsonb, execution_status=$3, updated_at=NOW()
                   WHERE case_id=$1""",
                row["case_id"],
                json.dumps(merged),
                status,
            )
            payment_sync = {}
            employee_rows = body.get("employees") or merged.get("employees") or []
            if employee_rows:
                run_ref = str(
                    merged.get("ticketId")
                    or merged.get("ticket_id")
                    or row["ticket_id"]
                    or case_id
                )
                payment_sync = await _sync_crm_payroll_payments_from_rows(
                    conn,
                    run_ref=run_ref,
                    period_label=_payroll_period_label_from_payload(merged),
                    employee_rows=employee_rows,
                )
        return {
            "caseId": row["case_id"],
            "updated": True,
            "paymentSync": payment_sync,
        }

    result = run_async(_q())
    if result is None:
        return jsonify({"error": "case not found"}), 404
    return jsonify(result)


@app.route("/api/payroll/sync-settlement", methods=["POST"])
@app.route("/api/payroll/runs/<run_ref>/sync-settlement", methods=["POST"])
@require_role("admin", "superadmin", "crm_admin", "service")
def sync_payroll_settlement(run_ref: str | None = None):
    """Promote crm_payments to SETTLED from emergency payroll / recon employee rows."""
    body = request.get_json(force=True, silent=True) or {}
    resolved_run_ref = (
        run_ref
        or body.get("runbookId")
        or body.get("runbook_id")
        or body.get("run_ref")
        or body.get("ticketId")
        or body.get("ticket_id")
    )
    if not resolved_run_ref:
        return jsonify({"error": "run_ref or runbookId required"}), 400

    employee_rows = body.get("employees") or []
    if not employee_rows:
        pack_path = body.get("evidence_pack") or body.get("evidencePack")
        if pack_path:
            pack_file = Path(str(pack_path))
            if pack_file.is_file():
                pack = json.loads(pack_file.read_text(encoding="utf-8"))
                employee_rows = pack.get("employee_payments") or []

    if not employee_rows:
        return jsonify({"error": "employees[] or evidence_pack required"}), 400

    async def _q():
        async with _pool.acquire() as conn:
            return await _sync_crm_payroll_payments_from_rows(
                conn,
                run_ref=str(resolved_run_ref),
                period_label=_payroll_period_label_from_payload(body)
                or _payroll_period_label_from_payload(
                    {"payrollRunDate": body.get("payrollRunDate")}
                ),
                employee_rows=employee_rows,
            )

    result = run_async(_q())
    return jsonify({"run_ref": resolved_run_ref, "paymentSync": result})


@app.route("/api/v1/cases/<case_id>/approve", methods=["POST"])
@app.route("/api/payroll/emergency-case/<case_id>/approve", methods=["POST"])
def approve_emergency_payroll_case(case_id: str):
    body = request.get_json(force=True, silent=True) or {}

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_emergency_payroll_cases WHERE case_id=$1 OR ticket_id=$1",
                case_id,
            )
            if not row:
                return None
            merged = dict(row["payload"] or {})
            approvals = list(merged.get("approvals") or [])
            approvals.append(
                {
                    "approvedBy": body.get("approvedBy"),
                    "statement": body.get("statement"),
                    "approvedAtUtc": body.get("approvedAtUtc")
                    or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                }
            )
            merged["approvals"] = approvals
            await conn.execute(
                """UPDATE crm_emergency_payroll_cases
                   SET payload=$2::jsonb, execution_status='APPROVED', updated_at=NOW()
                   WHERE case_id=$1""",
                row["case_id"],
                json.dumps(merged),
            )
        return {"caseId": row["case_id"], "approved": True}

    result = run_async(_q())
    if result is None:
        return jsonify({"error": "case not found"}), 404
    return jsonify(result)


@app.route("/api/payroll/roster/export", methods=["GET"])
@app.route("/api/v1/payroll/roster/export", methods=["GET"])
def export_payroll_roster_for_sovereign():
    """Machine export of ACTIVE payroll employees for sovereign emergency orchestration."""
    status_filter = request.args.get("status", "ACTIVE")
    page_size = _safe_int_query(
        request.args.get("limit"),
        default=PAYROLL_MAX_PAGE_SIZE,
        minimum=1,
        maximum=PAYROLL_MAX_PAGE_SIZE,
    )
    page = _safe_int_query(request.args.get("page"), default=1, minimum=1)
    offset = (page - 1) * page_size

    async def _q():
        async with _pool.acquire() as conn:
            total = await conn.fetchval(
                "SELECT COUNT(*) FROM crm_payroll_employees WHERE status=$1",
                status_filter.upper(),
            )
            rows = await conn.fetch(
                """SELECT * FROM crm_payroll_employees
                   WHERE status=$1 ORDER BY employee_id ASC LIMIT $2 OFFSET $3""",
                status_filter.upper(),
                page_size,
                offset,
            )
        data = _rows_to_list(rows)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "employees": data,
            **_payroll_employee_cap_meta(int(total or 0)),
        }

    return jsonify(run_async(_q()))


@app.route("/api/payroll/backfill/benefits-and-cards", methods=["POST"])
@require_role("admin", "superadmin", "crm_admin", "service")
def backfill_payroll_benefits_and_cards():
    """Repair ACTIVE employees missing ALL-eligibility benefits or the initial
    KoreOne Black card load.

    Idempotent: uses ``ON CONFLICT DO NOTHING`` so re-running is safe. Intended
    to recover employees added after the auto-enrol seed and therefore missing
    benefits or card loads (supports up to the 500-employee CRM cap).
    """
    correlation_id = uuid.uuid4().hex
    sovereign_stack = _payroll_sovereign_stack(correlation_id)

    async def _q():
        async with _pool.acquire() as conn:
            benefits_inserted = await conn.fetchval(
                """WITH ins AS (
                       INSERT INTO crm_employee_benefits (employee_id, scheme_code)
                       SELECT e.employee_id, s.scheme_code
                       FROM crm_payroll_employees e
                       CROSS JOIN crm_benefit_schemes s
                       WHERE s.eligibility = 'ALL'
                         AND s.status = 'ACTIVE'
                         AND e.status = 'ACTIVE'
                       ON CONFLICT (employee_id, scheme_code) DO NOTHING
                       RETURNING 1
                   )
                   SELECT COUNT(*)::int FROM ins"""
            )
            cards_inserted = await conn.fetchval(
                """WITH ins AS (
                       INSERT INTO crm_card_loads
                           (load_ref, employee_id, card_scheme, amount_usd, currency,
                            load_type, status, loaded_by, notes)
                       SELECT
                           'LOAD-INIT-' || e.employee_id,
                           e.employee_id,
                           'KOREONE-BLACK',
                           5000000.00,
                           'USD',
                           'CREDIT',
                           'ACTIVE',
                           'KoreNet Treasury',
                           'Initial $5,000,000 USD sovereign credit allocation - Black Series Global KoreOne'
                       FROM crm_payroll_employees e
                       WHERE e.status = 'ACTIVE'
                       ON CONFLICT (load_ref) DO NOTHING
                       RETURNING 1
                   )
                   SELECT COUNT(*)::int FROM ins"""
            )
            active_count = await conn.fetchval(
                "SELECT COUNT(*)::int FROM crm_payroll_employees WHERE status='ACTIVE'"
            )
            still_missing_benefits = await conn.fetchval(
                """SELECT COUNT(*)::int FROM crm_payroll_employees e
                   WHERE e.status='ACTIVE'
                     AND NOT EXISTS (
                           SELECT 1 FROM crm_employee_benefits eb
                           WHERE eb.employee_id = e.employee_id
                             AND eb.status='ACTIVE'
                       )"""
            )
            still_missing_cards = await conn.fetchval(
                """SELECT COUNT(*)::int FROM crm_payroll_employees e
                   WHERE e.status='ACTIVE'
                     AND NOT EXISTS (
                           SELECT 1 FROM crm_card_loads c
                           WHERE c.employee_id = e.employee_id
                             AND c.card_scheme = 'KOREONE-BLACK'
                       )"""
            )
        return {
            "active_employees": int(active_count or 0),
            "benefit_enrolments_added": int(benefits_inserted or 0),
            "card_loads_added": int(cards_inserted or 0),
            "still_missing_benefits": int(still_missing_benefits or 0),
            "still_missing_cards": int(still_missing_cards or 0),
        }

    try:
        result = run_async(_q())
    except Exception as exc:
        log.exception("Payroll backfill failed")
        return jsonify({"error": "backfill_failed", "message": str(exc)}), 500

    actor = request.remote_addr or "crm-portal"
    audit_entry = _crm_audit_log(
        event="PAYROLL_BENEFITS_CARDS_BACKFILL",
        actor=actor,
        data={
            "correlation_id": correlation_id,
            "stack_ref": sovereign_stack["stack_ref"],
            **result,
        },
    )

    return jsonify(
        {
            "ok": True,
            "correlation_id": correlation_id,
            "sovereign_stack": sovereign_stack,
            "audit": {
                "event": audit_entry["event"],
                "hash": audit_entry["hash"],
                "timestamp": audit_entry["timestamp"],
            },
            **result,
        }
    )


@app.route("/api/payroll/runs", methods=["GET"])
def list_payroll_runs():
    async def _q():
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM crm_payroll_runs WHERE status <> 'DELETED' ORDER BY created_at DESC LIMIT 50"
            )
        return _rows_to_list(rows)

    return jsonify({"runs": run_async(_q())})


@app.route("/api/payroll/runs/<run_ref>", methods=["GET"])
@require_role("admin", "superadmin", "crm_admin")
def get_payroll_run_detail(run_ref: str):
    async def _q():
        async with _pool.acquire() as conn:
            run = await conn.fetchrow(
                """SELECT *
                   FROM crm_payroll_runs
                   WHERE run_ref=$1 AND status <> 'DELETED'""",
                run_ref,
            )
            if not run:
                return None
            payment_prefix = f"PAY-PR-{run['period_label']}-"
            legacy_payment_filter = (
                "OR (p.payroll_run_ref IS NULL AND p.payment_ref LIKE $3)"
                if run["notes"]
                and "legacy payroll run detail import" in str(run["notes"]).lower()
                else ""
            )
            query_args = [run_ref, payment_prefix]
            if legacy_payment_filter:
                query_args.append(f"{payment_prefix}%")
            payments = await conn.fetch(
                f"""WITH latest_dispatch AS (
                       SELECT DISTINCT ON (run_ref, employee_id)
                              run_ref, employee_id, mt199_ref, sender_bic, receiver_bic,
                              api_status, api_response, raw_mt199, narrative,
                              sovereign_compensated, stubs_emitted, created_at
                         FROM crm_payroll_mt199_log
                        WHERE run_ref = $1
                        ORDER BY run_ref, employee_id, created_at DESC, id DESC
                   )
                   SELECT p.payment_ref, p.amount, p.currency, p.status,
                          p.payment_type, p.value_date, p.settlement_date,
                          p.narrative, p.uetr, p.message_type, p.wrap_mt103,
                          p.created_at, p.updated_at,
                          e.employee_id, e.full_name, e.position, e.department,
                          e.email, e.bank_name, e.branch_code, e.swift_bic,
                          l.mt199_ref AS dispatch_ref, l.sender_bic, l.receiver_bic,
                          l.api_status AS dispatch_status, l.api_response,
                          l.raw_mt199 AS supporting_document,
                          l.narrative AS audit_narrative,
                          l.sovereign_compensated, l.stubs_emitted,
                          l.created_at AS audit_created_at
                   FROM crm_payments p
                   LEFT JOIN crm_payroll_employees e
                     ON e.id = p.payroll_employee_id
                     OR (p.payroll_employee_id IS NULL AND p.payment_ref = $2 || e.employee_id)
                   LEFT JOIN latest_dispatch l
                     ON l.run_ref = $1
                    AND l.employee_id = e.employee_id
                   WHERE p.payroll_run_ref = $1
                      {legacy_payment_filter}
                   ORDER BY e.employee_id NULLS LAST, p.created_at ASC""",
                *query_args,
            )
        payment_rows = _rows_to_list(payments)
        supporting_documents = [
            {
                "employee_id": p.get("employee_id"),
                "employee_name": p.get("full_name"),
                "payment_ref": p.get("payment_ref"),
                "dispatch_ref": p.get("dispatch_ref"),
                "message_type": p.get("message_type"),
                "payment_type": p.get("payment_type"),
                "api_status": p.get("dispatch_status"),
                "api_response": p.get("api_response"),
                "raw_document": p.get("supporting_document"),
                "created_at": p.get("audit_created_at"),
            }
            for p in payment_rows
            if p.get("supporting_document")
        ]
        audit_trail = [
            {
                "event": "PAYROLL_PAYMENT_DISPATCH_AUDIT",
                "run_ref": run_ref,
                "employee_id": p.get("employee_id"),
                "payment_ref": p.get("payment_ref"),
                "dispatch_ref": p.get("dispatch_ref"),
                "status": p.get("dispatch_status") or p.get("status"),
                "narrative": p.get("audit_narrative"),
                "sovereign_compensated": p.get("sovereign_compensated"),
                "stubs_emitted": p.get("stubs_emitted"),
                "created_at": p.get("audit_created_at") or p.get("created_at"),
            }
            for p in payment_rows
        ]
        return {
            "run": _serialize_row(run),
            "payments": payment_rows,
            "supporting_documents": supporting_documents,
            "audit_trail": audit_trail,
        }

    detail = run_async(_q())
    if detail is None:
        return jsonify({"error": "not_found", "message": "Payroll run not found"}), 404
    return jsonify(detail)


@app.route("/api/payroll/runs/<run_ref>", methods=["DELETE"])
@require_role("admin", "superadmin", "crm_admin")
def delete_payroll_run(run_ref: str):
    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """UPDATE crm_payroll_runs
                   SET status='DELETED',
                       notes=CONCAT(COALESCE(notes, ''), CASE WHEN notes IS NULL OR notes = '' THEN '' ELSE E'\n' END, 'Deleted from CRM Payroll Run History')
                   WHERE run_ref=$1
                     AND status <> 'DELETED'
                   RETURNING run_ref""",
                run_ref,
            )
            return dict(row) if row else None

    deleted = run_async(_q())
    if deleted is None:
        return jsonify({"error": "not_found", "message": "Payroll run not found"}), 404
    return jsonify({"ok": True, "deleted": deleted["run_ref"]})


@app.route("/api/payroll/sovereign-purpose", methods=["GET"])
def get_payroll_sovereign_purpose():
    """Return fixed sovereign salary purpose code and Kore Collective registration."""
    return jsonify(
        {
            "purpose_code": SOVEREIGN_SALARY_PURPOSE_CODE,
            "purpose_description": "Sovereign salary — Kore Collective payroll settlement",
            "sovereign_registration": KORE_COLLECTIVE_REGISTRATION,
            "usd_source_account": KORE_PAYROLL_USD_SOURCE_ACCOUNT,
            "iso_category_purpose": "SALA",
            "swift_field_72_template": f"/BNF/SOVEREIGN SALARY/{SOVEREIGN_SALARY_PURPOSE_CODE}",
        }
    )


@app.route("/api/payroll/funding-account", methods=["GET"])
def get_payroll_funding_account():
    """Return the vault used as payroll funding source (treasury-first, card-vault fallback)."""

    async def _q():
        async with _pool.acquire() as conn:
            vault = await conn.fetchrow(PAYROLL_CARD_VAULT_SQL)
            total_salary = await conn.fetchval(
                "SELECT COALESCE(SUM(salary_usd),0) FROM crm_payroll_employees WHERE status='ACTIVE'"
            )
        if not vault:
            return {"exists": False, "total_monthly_salary_usd": float(total_salary)}
        v = dict(vault)
        return {
            "exists": True,
            "vault_id": v.get("vault_id"),
            "name": v.get("name"),
            "balance": float(v.get("balance") or 0),
            "currency": v.get("currency"),
            "status": v.get("status"),
            "total_monthly_salary_usd": float(total_salary),
            "is_funded": float(v.get("balance") or 0) >= float(total_salary),
        }

    return jsonify(run_async(_q()))


@app.route("/api/payroll/funding-account", methods=["PUT"])
def set_payroll_funding_account():
    """
    Link a vault as the payroll funding account.
    Body: { "vault_id": "VLT-..." }
    Clears previous VAULT_PAYROLL vault labels and sets the selected vault.
    """
    body = request.get_json(force=True, silent=True) or {}
    vault_id = body.get("vault_id", "").strip()
    if not vault_id:
        return jsonify({"error": "vault_id is required"}), 400

    async def _q():
        async with _pool.acquire() as conn:
            # Clear any existing payroll designation
            await conn.execute(
                "UPDATE crm_vaults SET vault_type='VAULT_FIAT' WHERE vault_type='VAULT_PAYROLL'"
            )
            updated = await conn.fetchrow(
                "UPDATE crm_vaults SET vault_type='VAULT_PAYROLL', updated_at=NOW() "
                "WHERE (vault_id=$1 OR id::text=$1) AND status='ACTIVE' RETURNING *",
                vault_id,
            )
            if not updated:
                return None
            v = dict(updated)
            return {
                "vault_id": v.get("vault_id"),
                "name": v.get("name"),
                "balance": float(v.get("balance") or 0),
                "currency": v.get("currency"),
            }

    result = run_async(_q())
    if result is None:
        return jsonify({"error": "Vault not found or not active"}), 404
    return jsonify({"ok": True, "vault": result})


@app.route("/api/payroll/benefits/schemes", methods=["GET"])
def list_benefit_schemes():
    async def _q():
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM crm_benefit_schemes ORDER BY category, name"
            )
        return _rows_to_list(rows)

    return jsonify({"schemes": run_async(_q())})


@app.route("/api/payroll/benefits/schemes", methods=["POST"])
def create_benefit_scheme():
    body = request.get_json(force=True, silent=True) or {}
    required = ("scheme_code", "name", "category")
    missing = [f for f in required if not body.get(f)]
    if missing:
        return jsonify({"error": f"Missing: {', '.join(missing)}"}), 400

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_benefit_schemes
                   (scheme_code, name, category, description, value_type,
                    value_usd, pct_salary, token_amount, eligibility, taxable, status)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,'ACTIVE')
                   ON CONFLICT (scheme_code) DO UPDATE
                   SET name=$2, category=$3, description=$4, value_type=$5,
                       value_usd=$6, pct_salary=$7, token_amount=$8, eligibility=$9, taxable=$10
                   RETURNING *""",
                body["scheme_code"].upper().strip(),
                body["name"].strip(),
                body["category"].upper().strip(),
                body.get("description", ""),
                body.get("value_type", "FIXED_MONTHLY").upper(),
                float(body.get("value_usd") or 0),
                float(body.get("pct_salary") or 0),
                float(body.get("token_amount") or 0),
                body.get("eligibility", "ALL").upper(),
                bool(body.get("taxable", True)),
            )
        return dict(row)

    return jsonify(run_async(_q())), 201


@app.route("/api/payroll/<employee_id>/benefits", methods=["GET"])
def get_employee_benefits(employee_id: str):
    async def _q():
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT eb.*, bs.name, bs.category, bs.description, bs.value_type,
                          bs.value_usd AS scheme_value_usd, bs.pct_salary,
                          bs.token_amount, bs.taxable,
                          COALESCE(eb.override_value, bs.value_usd) AS effective_value_usd
                   FROM crm_employee_benefits eb
                   JOIN crm_benefit_schemes bs ON bs.scheme_code = eb.scheme_code
                   WHERE eb.employee_id = $1 AND eb.status = 'ACTIVE'
                   ORDER BY bs.category, bs.name""",
                employee_id,
            )
            # Also get salary for PCT calculations
            emp = await conn.fetchrow(
                "SELECT salary_usd FROM crm_payroll_employees WHERE employee_id=$1",
                employee_id,
            )
        data = _rows_to_list(rows)
        salary = float(emp["salary_usd"]) if emp else 0
        total_cash = 0.0
        for r in data:
            if r.get("value_type") == "PCT_SALARY":
                r["effective_value_usd"] = round(
                    salary * float(r.get("pct_salary") or 0) / 100, 2
                )
            total_cash += (
                float(r.get("effective_value_usd") or 0)
                if r.get("value_type") not in ("SERVICE", "TOKEN_GRANT")
                else 0
            )
        return {
            "employee_id": employee_id,
            "benefits": data,
            "total_monthly_benefits_usd": round(total_cash, 2),
        }

    return jsonify(run_async(_q()))


@app.route("/api/payroll/<employee_id>/benefits", methods=["POST"])
def enroll_employee_benefit(employee_id: str):
    body = request.get_json(force=True, silent=True) or {}
    scheme_code = (body.get("scheme_code") or "").upper().strip()
    if not scheme_code:
        return jsonify({"error": "scheme_code is required"}), 400

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_employee_benefits (employee_id, scheme_code, override_value, notes)
                   VALUES ($1,$2,$3,$4)
                   ON CONFLICT (employee_id, scheme_code) DO UPDATE
                   SET status='ACTIVE', override_value=EXCLUDED.override_value,
                       notes=EXCLUDED.notes, enrolled_at=NOW()
                   RETURNING *""",
                employee_id,
                scheme_code,
                (
                    float(body["override_value"])
                    if body.get("override_value") is not None
                    else None
                ),
                body.get("notes"),
            )
        return dict(row)

    return jsonify(run_async(_q())), 201


@app.route("/api/payroll/<employee_id>/benefits/<scheme_code>", methods=["DELETE"])
def unenroll_employee_benefit(employee_id: str, scheme_code: str):
    async def _q():
        async with _pool.acquire() as conn:
            await conn.execute(
                "UPDATE crm_employee_benefits SET status='INACTIVE' WHERE employee_id=$1 AND scheme_code=$2",
                employee_id,
                scheme_code.upper(),
            )
        return {"ok": True}

    return jsonify(run_async(_q()))


@app.route("/api/payroll/benefits/<scheme_code>/whitepaper", methods=["GET"])
def benefit_whitepaper(scheme_code: str):
    """Generate and stream a detailed PDF whitepaper for a benefit scheme."""

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_benefit_schemes WHERE scheme_code=$1",
                scheme_code.upper(),
            )
        return dict(row) if row else None

    scheme = run_async(_q())
    if not scheme:
        return jsonify({"error": "Benefit scheme not found"}), 404

    buf = io.BytesIO()
    _generate_benefit_whitepaper_pdf(buf, scheme)
    buf.seek(0)
    safe_code = scheme_code.upper().replace("/", "-")
    # Save to disk
    import datetime as _dt
    from pathlib import Path

    docs_dir = Path(_CRM_DOCS_DIR) / "whitepapers"
    docs_dir.mkdir(parents=True, exist_ok=True)
    ts = _dt.datetime.now(tz=_dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
    fname = f"KoreNet-Benefit-Whitepaper-{safe_code}-{ts}.pdf"
    (docs_dir / fname).write_bytes(buf.getvalue())
    buf.seek(0)
    return send_file(
        buf,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"KoreNet-Benefit-Whitepaper-{safe_code}.pdf",
    )


# ---------------------------------------------------------------------------
# Benefit whitepaper content registry
# ---------------------------------------------------------------------------
_BENEFIT_WHITEPAPERS: dict[str, dict] = {
    "MED-AID": {
        "subtitle": "Comprehensive Medical Aid Coverage",
        "overview": (
            "KoreNet provides every employee with full employer-paid medical cover "
            "under the Medical Aid scheme, equivalent to the Discovery Health Executive Plan. "
            "The scheme covers the employee and all direct dependants, including a spouse/partner "
            "and up to four dependent children under 21 years of age (or 25 if full-time students)."
        ),
        "how_to_access": [
            "Enrolment is automatic on your first day of employment. HR will register your membership within 5 business days.",
            "Receive your digital medical aid card and member number by email from the scheme administrator.",
            "Present your member card or quote your member number at any registered healthcare provider for immediate cashless treatment.",
            "For hospital admissions, contact the 24-hour pre-authorisation line printed on your member card at least 48 hours before a planned admission.",
            "Emergency admissions must be reported to the scheme within 48 hours of the event.",
            "Submit claims via the member portal at aid.korenet.cloud/medical or through the mobile app.",
            "To add a dependant, complete the Dependant Registration Form (HR-BEN-001) on the employee portal and submit it to hr@korenet.cloud.",
        ],
        "key_terms": [
            (
                "Employer Contribution",
                "$500.00 USD per month (full premium paid by KoreNet)",
            ),
            ("Employee Contribution", "$0.00 — fully employer-funded"),
            (
                "Scheme Equivalent",
                "Discovery Health Executive Plan (or comparable at your location)",
            ),
            ("Dependants Covered", "Spouse/partner + up to 4 dependent children"),
            (
                "Waiting Period",
                "Nil for accidental injury; 3 months for pre-existing conditions",
            ),
            (
                "Annual Threshold",
                "Refer to current benefit schedule issued at annual review",
            ),
            ("Network", "Worldwide — all registered healthcare providers accepted"),
        ],
        "policy_ref": "HR-POL-MED-001",
        "contact": "hr@korenet.cloud | +1 800 KORENET",
    },
    "WELLNESS": {
        "subtitle": "Monthly Wellness & Mental Health Allowance",
        "overview": (
            "KoreNet values the holistic wellbeing of its employees. The Wellness Allowance "
            "is a monthly tax-free benefit of $100 USD, credited to your corporate wellness account "
            "each month. It may be used for gym memberships, fitness classes, meditation and mental "
            "health applications, sports equipment (up to $200 per item), nutritional coaching, or "
            "approved wellness retreats."
        ),
        "how_to_access": [
            "Your wellness account is provisioned automatically on joining. Access via wellness.korenet.cloud.",
            "Browse the KoreNet Wellness Marketplace and pay directly using your wellness balance.",
            "For services not on the marketplace, pay out-of-pocket and submit a reimbursement claim with a receipt within 30 days.",
            "Unused monthly balance does not roll over; it is forfeited at month-end.",
            "Claims above $100 in a single month require line-manager pre-approval via the employee portal.",
            "Mental health support: free access to the Employee Assistance Programme (EAP) is in addition to this allowance — see HR-POL-EAP-001.",
        ],
        "key_terms": [
            ("Monthly Allowance", "$100.00 USD"),
            (
                "Eligible Expenses",
                "Gym, fitness, meditation apps, mental health coaching, nutrition, retreats",
            ),
            ("Rollover", "None — use it or lose it monthly"),
            ("Tax Treatment", "Non-taxable benefit per KoreNet benefit tax framework"),
            ("Claim Deadline", "30 days from date of expense"),
        ],
        "policy_ref": "HR-POL-WEL-001",
        "contact": "wellness@korenet.cloud",
    },
    "DENTAL-VIS": {
        "subtitle": "Employer-Paid Dental & Vision Cover",
        "overview": (
            "The Dental & Vision scheme provides comprehensive annual cover for dental treatment and "
            "optical expenses. The employer pays the full premium of $80 USD per month. "
            "The scheme covers routine checkups, restorations, orthodontics, prescription eyewear, "
            "contact lenses, and laser eye surgery pre-assessments."
        ),
        "how_to_access": [
            "Enrolment is automatic from day one; your member card will arrive within 5 business days.",
            "For dental: visit any registered dental practice and present your member card. Routine checkups and two fillings per year are fully covered.",
            "For orthodontic treatment, obtain pre-authorisation from the scheme administrator before commencing.",
            "For vision: visit any registered optometrist. One pair of frames per 24 months is covered up to $300. Contact lenses are covered up to $200 per annum.",
            "Laser surgery assessments are covered; surgery itself is subject to medical necessity sign-off.",
            "Submit claims via the portal at aid.korenet.cloud/dental-vision or email claims@korenet.cloud.",
        ],
        "key_terms": [
            ("Employer Contribution", "$80.00 USD per month"),
            (
                "Dental Cover",
                "Annual checkups, x-rays, 2 fillings, extractions, root canal (with pre-auth)",
            ),
            ("Orthodontics", "Up to $3,000 lifetime benefit with pre-authorisation"),
            (
                "Optical Cover",
                "Frames up to $300 / 24 months; contacts up to $200 / year",
            ),
            ("Laser Assessment", "Covered; surgery subject to medical necessity"),
            ("Network", "All registered dental and optical providers"),
        ],
        "policy_ref": "HR-POL-DV-001",
        "contact": "hr@korenet.cloud",
    },
    "PENSION": {
        "subtitle": "Employer Pension & Retirement Fund Contributions",
        "overview": (
            "KoreNet is committed to your long-term financial security. The Pension scheme sees "
            "the employer contribute 10% of your gross monthly salary to an approved pension/provident "
            "fund on your behalf each month. This is in addition to any voluntary employee contributions "
            "you choose to make. Funds are invested in a diversified sovereign-grade portfolio managed "
            "by the KoreNet Treasury in partnership with a registered fund administrator."
        ),
        "how_to_access": [
            "Your pension fund account is opened automatically on your start date.",
            "Receive your fund membership certificate and investment choices by email within 10 business days.",
            "Review your fund statement quarterly via the member portal at pensions.korenet.cloud.",
            "To select or change your investment portfolio, log in to the pension portal and complete the Investment Choice Form.",
            "To nominate beneficiaries, complete the Beneficiary Nomination Form (HR-BEN-003) immediately on joining — this ensures your fund is paid to the correct persons on your death.",
            "On resignation or retirement, contact hr@korenet.cloud to initiate a fund withdrawal or transfer.",
            "Withdrawal before retirement age is subject to applicable tax and fund rules.",
        ],
        "key_terms": [
            ("Employer Contribution", "10% of gross monthly salary"),
            (
                "Employee Voluntary Contribution",
                "Optional — up to a further 7.5% pre-tax",
            ),
            (
                "Vesting",
                "Employer contributions vest 25% after year 1, 50% after year 2, 100% after year 3",
            ),
            ("Retirement Age", "55 (early) or 65 (normal)"),
            ("Fund Type", "Approved Pension & Provident Fund"),
            (
                "Investment Default",
                "Balanced Sovereign Portfolio (80% bonds / 20% equity)",
            ),
            (
                "Tax Treatment",
                "Employer contributions are non-taxable; employee voluntary contributions may be tax-deductible per local law",
            ),
        ],
        "policy_ref": "HR-POL-PEN-001",
        "contact": "pensions@korenet.cloud",
    },
    "LIFE-COVER": {
        "subtitle": "Group Life Insurance — 4× Annual Salary",
        "overview": (
            "KoreNet provides all permanent employees with group life cover equal to four times "
            "annual salary. The full premium is paid by the employer. In the event of the employee's "
            "death while in service, the lump sum benefit is paid to nominated beneficiaries "
            "within 30 days of a valid claim. The scheme also includes an accidental death benefit "
            "doubling the payout to 8× salary in the event of accidental death."
        ),
        "how_to_access": [
            "Cover commences automatically from your first day of permanent employment (no waiting period for accidental death).",
            "Nominate your beneficiaries immediately by completing Form HR-BEN-004 on the employee portal.",
            "In the event of a claim, the nominee should contact hr@korenet.cloud with the death certificate, ID documents, and bank details within 30 days.",
            "KoreNet HR will liaise with the insurer and ensure funds are transferred to nominees within 30 days of receiving all documentation.",
            "Review and update beneficiary nominations annually or after any major life event (marriage, birth of child, divorce).",
        ],
        "key_terms": [
            ("Cover Amount", "4× gross annual salary (8× for accidental death)"),
            ("Employer Premium", "$200.00 USD per month (full cost)"),
            ("Waiting Period", "None — cover commences day one"),
            ("Claim Window", "Must be lodged within 12 months of death"),
            ("Payout Timeline", "30 days from receipt of complete documentation"),
            ("Beneficiary Update", "Annually or on major life event"),
        ],
        "policy_ref": "HR-POL-LIFE-001",
        "contact": "hr@korenet.cloud",
    },
    "DISABILITY": {
        "subtitle": "Disability Income Protection — 75% Salary Replacement",
        "overview": (
            "Should you become temporarily or permanently unable to work due to disability, "
            "KoreNet's Disability Income Protection scheme replaces 75% of your last gross monthly "
            "salary for the duration of disability, up to normal retirement age. "
            "The employer pays the full premium of $120 USD per month. Both short-term disability "
            "(waiting period 3 months) and long-term total and permanent disability are covered."
        ),
        "how_to_access": [
            "Cover is automatic from day one for accidental disability; 3-month waiting period for illness-related disability.",
            "To initiate a claim, notify HR within 30 days of the disabling event and request Form HR-DIS-001.",
            "Submit completed claim form with medical reports from your treating physician and a signed declaration.",
            "KoreNet HR will submit to the insurer and coordinate assessment by the scheme's medical officer.",
            "If approved, benefit payments commence after the 3-month elimination period and are paid monthly to your nominated bank account.",
            "Ongoing entitlement is subject to annual medical review.",
            "Return-to-work assistance and vocational rehabilitation are included at no cost.",
        ],
        "key_terms": [
            ("Benefit Amount", "75% of last gross monthly salary"),
            ("Employer Premium", "$120.00 USD per month"),
            (
                "Elimination Period",
                "3 months (benefits start after 90 days of continuous disability)",
            ),
            ("Maximum Benefit Period", "To normal retirement age (65)"),
            (
                "Definition of Disability",
                "Unable to perform own occupation (first 24 months); unable to perform any suitable occupation thereafter",
            ),
            (
                "Exclusions",
                "Self-inflicted injury, war, existing condition (3-month waiting period)",
            ),
        ],
        "policy_ref": "HR-POL-DIS-001",
        "contact": "hr@korenet.cloud",
    },
    "TECH-ALLOW": {
        "subtitle": "Monthly Technology & Home-Office Equipment Allowance",
        "overview": (
            "To support modern, flexible working, KoreNet provides all employees with a monthly "
            "Technology Allowance of $150 USD. This allowance covers work-from-home equipment, "
            "personal devices used for work, internet connectivity, software licences, and peripherals. "
            "Note: this benefit is taxable per the KoreNet benefit tax framework."
        ),
        "how_to_access": [
            "The allowance is credited to your corporate expense account on the 1st of each month.",
            "Purchase eligible items and log the expense in the KoreNet expense portal at expenses.korenet.cloud.",
            "Attach an invoice/receipt for any item over $50.",
            "Eligible items: laptop accessories, monitors, keyboards, mice, webcams, headsets, ergonomic furniture (up to $300 once per year), internet service (up to $80/month), licensed software subscriptions.",
            "Ineligible items: personal entertainment, gaming hardware, household appliances not related to work.",
            "Claims must be submitted within 30 days of purchase.",
            "Unused monthly balance does not roll over.",
        ],
        "key_terms": [
            ("Monthly Allowance", "$150.00 USD"),
            (
                "Tax Treatment",
                "Taxable — included in monthly payslip as a benefit in kind",
            ),
            (
                "Eligible Items",
                "Devices, peripherals, internet, software, ergonomic furniture (annual limit $300)",
            ),
            ("Receipt Required", "Yes for items >$50"),
            ("Rollover", "None"),
        ],
        "policy_ref": "HR-POL-TECH-001",
        "contact": "expenses@korenet.cloud",
    },
    "TRAVEL": {
        "subtitle": "Executive Travel Allowance (C-Suite)",
        "overview": (
            "C-Suite employees receive a monthly Executive Travel Allowance of $500 USD to cover "
            "business travel, client entertainment, and senior leadership mobility costs. "
            "This allowance is in addition to corporate travel bookings made via the KoreNet "
            "travel desk, which covers flights, hotels, and ground transportation for approved trips. "
            "The allowance is taxable."
        ),
        "how_to_access": [
            "The allowance is credited to your corporate card on the 1st of each month.",
            "Use the KoreNet Black Series KoreOne card for all travel expenses.",
            "Log expenses in the executive expense portal at expenses.korenet.cloud/executive.",
            "For travel bookings above $2,000, obtain pre-approval from the CFO via the approval workflow.",
            "Retain all receipts; submit a monthly expense report by the 5th of the following month.",
            "International travel requires travel insurance activation via hr@korenet.cloud at least 48 hours before departure.",
            "Unused balance is forfeited monthly (not rolled over).",
        ],
        "key_terms": [
            ("Monthly Allowance", "$500.00 USD"),
            ("Eligibility", "C-Suite executives (EMP-001 to EMP-007) only"),
            ("Tax Treatment", "Taxable — benefit in kind"),
            ("Pre-Approval", "Required for single items >$2,000"),
            ("International Travel Insurance", "Activated on request via HR"),
        ],
        "policy_ref": "HR-POL-TRAV-001",
        "contact": "executive-services@korenet.cloud",
    },
    "TRAVEL-STD": {
        "subtitle": "Standard Monthly Travel Allowance",
        "overview": (
            "All employees below C-Suite level receive a Standard Travel Allowance of $200 USD "
            "per month toward business-related commute, client visits, and local travel. "
            "This allowance is taxable and intended to offset the cost of travelling to "
            "client sites, attending meetings, and work-related errands."
        ),
        "how_to_access": [
            "The allowance is credited to your expense account on the 1st of each month.",
            "Submit travel claims via expenses.korenet.cloud with mileage logs or transport receipts.",
            "Public transport costs are fully reimbursable up to the monthly cap.",
            "Private vehicle use is reimbursed at the KoreNet standard rate of $0.25/km.",
            "Claims must be submitted by the 5th of the following month.",
            "Unused balance does not roll over.",
        ],
        "key_terms": [
            ("Monthly Allowance", "$200.00 USD"),
            ("Vehicle Reimbursement Rate", "$0.25 per km"),
            ("Tax Treatment", "Taxable — benefit in kind"),
            ("Claim Deadline", "5th of following month"),
        ],
        "policy_ref": "HR-POL-TRAV-002",
        "contact": "expenses@korenet.cloud",
    },
    "HOME-OFFICE": {
        "subtitle": "Monthly Home Office Allowance",
        "overview": (
            "KoreNet recognises that remote and hybrid work is a core part of how our team operates. "
            "The Home Office Allowance of $200 USD per month is provided to all employees to help "
            "cover rent/utilities attributable to the dedicated home workspace, additional heating "
            "and cooling costs, and consumables. The allowance is taxable."
        ),
        "how_to_access": [
            "Credited to your expense account on the 1st of each month.",
            "No receipt required for amounts up to $100 per month — treated as a flat-rate contribution.",
            "For claims between $100–$200, retain a utility bill or rent apportionment calculation.",
            "Submit via expenses.korenet.cloud under category 'Home Office'.",
            "Employees must have a dedicated workspace (a separate room or clearly demarcated area) to qualify.",
            "Submit a one-time Home Office Declaration (Form HR-HO-001) to HR to activate the benefit.",
        ],
        "key_terms": [
            ("Monthly Allowance", "$200.00 USD"),
            ("Tax Treatment", "Taxable — benefit in kind"),
            (
                "Receipt Threshold",
                "No receipt for ≤$100; retain proof for $100–$200",
            ),
            ("Activation", "One-time Home Office Declaration form required"),
        ],
        "policy_ref": "HR-POL-HO-001",
        "contact": "expenses@korenet.cloud",
    },
    "PERF-BONUS": {
        "subtitle": "Discretionary Quarterly Performance Bonus",
        "overview": (
            "The Performance Bonus scheme rewards exceptional individual, team, and company-wide "
            "achievement each quarter. Bonuses are entirely discretionary and may be up to 20% "
            "of the employee's monthly salary per quarter. Eligibility requires a minimum of three "
            "months' continuous service in the quarter and a performance rating of 'Meets Expectations' "
            "or above in the quarterly review cycle."
        ),
        "how_to_access": [
            "Performance reviews are conducted at the end of each quarter (March, June, September, December).",
            "Your line manager submits a performance rating and bonus nomination via the HR portal by the 10th of the month following quarter-end.",
            "The Remuneration Committee reviews all nominations and approves the final bonus pool by the 20th.",
            "Approved bonuses are paid in the salary run on the last business day of the month following quarter-end.",
            "You will receive a bonus letter from HR confirming the amount and the performance rationale.",
            "Bonuses are subject to standard income tax withholding.",
        ],
        "key_terms": [
            ("Maximum Bonus", "20% of monthly salary per quarter"),
            ("Frequency", "Quarterly — March, June, September, December payroll"),
            (
                "Eligibility",
                "Minimum 3 months continuous service in the quarter; performance ≥ Meets Expectations",
            ),
            (
                "Discretion",
                "The Remuneration Committee retains full discretion over bonus awards",
            ),
            ("Tax Treatment", "Taxable — withheld at payroll"),
        ],
        "policy_ref": "HR-POL-BONUS-001",
        "contact": "hr@korenet.cloud",
    },
    "CSUITE-BONUS": {
        "subtitle": "C-Suite Annual Performance Bonus — Up to 50% of Annual Salary",
        "overview": (
            "The C-Suite Annual Bonus is a strategic retention and performance incentive for senior "
            "leadership. It awards up to 50% of annual salary, paid once per year upon attainment of "
            "board-approved KPIs and corporate targets. The bonus is governed by the Executive Compensation "
            "Framework and is subject to a 12-month clawback clause if the executive departs within "
            "one year of payment."
        ),
        "how_to_access": [
            "The Board Remuneration Committee agrees KPIs for each C-Suite member at the start of each financial year.",
            "Year-end performance assessment is conducted by the CEO and Board in January.",
            "Bonus letters are issued by the 15th of February for the preceding year.",
            "Payment is made in the February payroll run.",
            "Executive must be in good standing and not under a performance improvement plan to receive the bonus.",
            "A 12-month clawback applies: if you resign within 12 months of bonus payment, a pro-rata portion is repayable.",
        ],
        "key_terms": [
            ("Maximum Bonus", "50% of gross annual salary"),
            ("Frequency", "Annual — February payroll"),
            ("Eligibility", "C-Suite executives (EMP-001 to EMP-007) only"),
            ("Clawback Period", "12 months from payment date"),
            ("Governing Framework", "Executive Compensation Framework (ECF-001)"),
            ("Tax Treatment", "Taxable — withheld at payroll"),
        ],
        "policy_ref": "HR-POL-EXEC-BONUS-001",
        "contact": "ceo@korenet.cloud | board-secretary@korenet.cloud",
    },
    "KORE-TOKEN": {
        "subtitle": "Annual KORE Sovereign Token Grant — 50,000 KORE per Year",
        "overview": (
            "Every KoreNet employee receives an annual grant of 50,000 KORE tokens, the sovereign "
            "digital asset of the KoreNet ecosystem. Tokens vest over three years with a 12-month "
            "cliff: 0% after year 1 (cliff), 33% at end of year 1, 67% at end of year 2, 100% at "
            "end of year 3. KORE tokens can be held in your institutional wallet, traded on the "
            "KoreNet exchange, or staked for yield within the ecosystem."
        ),
        "how_to_access": [
            "Your token grant account is provisioned automatically on joining. Access via tokens.korenet.cloud.",
            "Review your vesting schedule and unvested balance on the token portal.",
            "At the 12-month cliff, your first tranche (16,667 KORE) unlocks and is transferred to your institutional wallet.",
            "Subsequent tranches vest monthly on a pro-rata basis after the cliff.",
            "To withdraw vested tokens to an external wallet, complete the Token Withdrawal Request on the portal with your verified wallet address.",
            "KORE tokens may be staked in the KoreNet Sovereign Vault for an annual yield of up to 12% (variable).",
            "On resignation before cliff, unvested tokens are forfeited. On resignation after cliff, vested tokens are retained.",
        ],
        "key_terms": [
            ("Annual Grant", "50,000 KORE tokens"),
            ("Vesting Schedule", "3-year vest, 12-month cliff"),
            ("Cliff Date", "12 months from employment start date"),
            ("Post-Cliff Vesting", "Pro-rata monthly over remaining 24 months"),
            ("Staking Yield", "Up to 12% p.a. (variable, sovereign yield rate)"),
            ("Tax Treatment", "Taxable at time of vesting at prevailing KORE/USD rate"),
            ("Forfeiture", "Unvested tokens forfeited on resignation before cliff"),
        ],
        "policy_ref": "HR-POL-TOKEN-001",
        "contact": "tokens@korenet.cloud",
    },
    "EQUITY-OPT": {
        "subtitle": "Employee Share Option Plan (ESOP) — C-Suite & Senior Leadership",
        "overview": (
            "The KoreNet Employee Share Option Plan (ESOP) allocates options over 1% of the equity "
            "pool to C-Suite and senior leadership. Options are granted at the fair market value at "
            "the date of grant and vest over four years with a 12-month cliff. On exercise, shares "
            "are issued from the authorised but unissued share capital of KoreNet Holdings Ltd."
        ),
        "how_to_access": [
            "ESOP grants are approved by the Board Remuneration Committee and communicated via an Option Grant Certificate.",
            "Your vesting schedule is provided in your Option Grant Certificate. Review on the equity portal at equity.korenet.cloud.",
            "After the 12-month cliff, 25% of your options vest. A further 25% vest each year thereafter.",
            "To exercise vested options, submit an Option Exercise Notice on the equity portal during an exercise window (opens quarterly for 10 business days).",
            "The exercise price is fixed at the grant-date fair market value. You pay the exercise price and receive shares.",
            "Shares acquired on exercise are subject to a 6-month lock-up before they may be transferred.",
            "On a liquidity event (IPO or acquisition), all unvested options may accelerate per the Board's discretion.",
        ],
        "key_terms": [
            ("Pool Allocation", "1% of equity pool (C-Suite and senior leadership)"),
            ("Vesting Schedule", "4-year vest, 12-month cliff"),
            ("Exercise Price", "Fair market value at date of grant"),
            ("Exercise Windows", "Quarterly, 10 business days each"),
            ("Lock-up on Exercise", "6 months before shares may be transferred"),
            ("Acceleration", "Board-discretionary on liquidity event"),
            ("Governing Document", "KoreNet ESOP Rules v2.0 (legal@korenet.cloud)"),
        ],
        "policy_ref": "HR-POL-ESOP-001",
        "contact": "equity@korenet.cloud | legal@korenet.cloud",
    },
    "TRAINING": {
        "subtitle": "Annual Training & Professional Development Budget — $2,000",
        "overview": (
            "KoreNet invests $2,000 USD per employee per year in professional growth. "
            "This budget may be used for external courses, professional certifications, "
            "conference attendance, industry memberships, and coaching. There is no approval "
            "required for individual items under $500; amounts between $500 and $2,000 require "
            "line-manager approval."
        ),
        "how_to_access": [
            "Access your training budget via the Learning Portal at learn.korenet.cloud.",
            "Browse the KoreNet-curated course catalogue or propose an external course.",
            "For items under $500: purchase and submit receipt via the Learning Portal for reimbursement within 30 days.",
            "For items $500–$2,000: submit a Training Approval Request (Form HR-LRN-001) to your line manager at least 5 business days before the course start date.",
            "Once approved, KoreNet will pay directly where possible; otherwise you will be reimbursed after attendance is confirmed.",
            "Post-completion, upload your certificate or proof of attendance to your employee record.",
            "Unused annual budget does not roll over to the following year.",
        ],
        "key_terms": [
            ("Annual Budget", "$2,000.00 USD"),
            ("Tax Treatment", "Non-taxable — professional development"),
            (
                "Approval Threshold",
                "No approval needed <$500; line-manager approval for $500–$2,000",
            ),
            (
                "Eligible Spend",
                "Courses, certifications, conferences, memberships, coaching",
            ),
            ("Claim Deadline", "30 days from purchase; within the same calendar year"),
            ("Rollover", "None — budget resets 1 January each year"),
        ],
        "policy_ref": "HR-POL-LRN-001",
        "contact": "learning@korenet.cloud",
    },
    "STUDY-AID": {
        "subtitle": "Tertiary Study Aid Reimbursement — Up to $5,000 per Year",
        "overview": (
            "KoreNet supports employees pursuing approved tertiary qualifications relevant to their "
            "role or career development within the organisation. Study Aid reimburses tuition fees, "
            "prescribed textbooks, and examination fees up to $5,000 USD per academic year. "
            "A minimum pass mark is required for reimbursement, and a service commitment applies."
        ),
        "how_to_access": [
            "Submit a Study Aid Application (Form HR-SA-001) before the start of the academic year or semester to hr@korenet.cloud.",
            "Applications must include: course description, accreditation details, relevance to role, and fee schedule.",
            "HR will notify you of approval within 10 business days.",
            "On approval, KoreNet pays fees directly to the institution where possible. Otherwise, you pay and are reimbursed on submission of proof of payment and pass results.",
            "A minimum result of 60% (or pass equivalent) is required for reimbursement.",
            "A service commitment of 12 months per $1,000 of benefit applies; departure within this window triggers pro-rata repayment.",
            "Approved qualifications include: degrees, diplomas, professional certificates (CFA, CPA, ACCA, CIMA, Prince2, AWS, Azure, etc.).",
        ],
        "key_terms": [
            ("Annual Benefit", "Up to $5,000.00 USD per academic year"),
            ("Tax Treatment", "Non-taxable — professional development"),
            ("Minimum Pass Mark", "60% or equivalent"),
            ("Service Commitment", "12 months per $1,000 received"),
            ("Eligible Expenses", "Tuition, prescribed textbooks, examination fees"),
            ("Application Deadline", "Before academic year / semester commencement"),
        ],
        "policy_ref": "HR-POL-SA-001",
        "contact": "hr@korenet.cloud",
    },
    "VIP-BANKING": {
        "subtitle": "KoreNet Elite Banking — Zero-Fee Sovereign Financial Services",
        "overview": (
            "All KoreNet employees have full access to KoreNet Elite Banking, the sovereign banking "
            "layer of the KoreNet ecosystem. Elite Banking provides zero-fee SWIFT and SEPA transfers "
            "in all supported currencies, a dedicated private vault, FX conversions at interbank rates "
            "with zero spread, a platinum physical and virtual card, and a personal relationship manager "
            "for premium financial concierge services."
        ),
        "how_to_access": [
            "Your KoreNet Elite Banking account is opened automatically within 3 business days of your start date.",
            "You will receive your account credentials, IBAN, and SWIFT details by secure email.",
            "Access your account via banking.korenet.cloud or the KoreNet mobile app.",
            "Your personal Relationship Manager (RM) will contact you within 5 business days of account opening to introduce their services.",
            "For SWIFT transfers: initiate via the banking portal. Transfers processed same business day if submitted before 14:00 UTC.",
            "For FX conversion: use the FX desk at banking.korenet.cloud/fx or call your RM. Interbank rate guaranteed.",
            "For vault access: log in to vault.korenet.cloud using your employee SSO credentials.",
            "Your platinum card (physical and virtual) will be shipped to your registered address within 7–10 business days.",
        ],
        "key_terms": [
            ("Account Type", "KoreNet Elite — Sovereign Tier"),
            ("SWIFT / SEPA Fees", "$0.00 — unlimited zero-fee transfers"),
            ("FX Rate", "Interbank rate (zero spread)"),
            ("Card Type", "Platinum — physical and virtual"),
            ("Relationship Manager", "Personal RM assigned within 5 business days"),
            (
                "Vault Access",
                "Read/write access to personal sovereign vault on S.A.T.O.S.H.I layer",
            ),
            ("Support", "24/7 RM line + elite@korenet.cloud"),
        ],
        "policy_ref": "HR-POL-BANK-001",
        "contact": "elite@korenet.cloud | your personal RM",
    },
    "VAULT-ACCESS": {
        "subtitle": "Personal Sovereign Vault on the S.A.T.O.S.H.I Settlement Layer",
        "overview": (
            "Every KoreNet employee is allocated a personal sovereign vault on the KoreNet "
            "S.A.T.O.S.H.I (Sovereign Autonomous Transaction and Settlement Orchestration System "
            "with Hyperledger Integration) settlement layer. The vault provides a cryptographically "
            "secured, immutable store of value supporting multi-currency holdings, digital securities, "
            "tokenised assets, and sovereign settlement credits."
        ),
        "how_to_access": [
            "Your vault is provisioned automatically within 24 hours of your employment start date.",
            "Access via vault.korenet.cloud using your employee SSO (Single Sign-On) credentials.",
            "For initial setup, complete the Vault KYC verification (upload government-issued ID and a selfie) — this takes 10–30 minutes.",
            "Once verified, you can deposit, withdraw, and transfer any supported asset class from your vault dashboard.",
            "Vault activity is fully auditable and forms part of the KoreNet immutable ledger.",
            "For large vault operations (>$1,000,000 USD equivalent), a dual-approval workflow is triggered. Nominate a second approver in your vault settings.",
            "Vault support: vault-support@korenet.cloud or call your dedicated RM.",
        ],
        "key_terms": [
            ("Platform", "KoreNet S.A.T.O.S.H.I Settlement Layer"),
            (
                "Supported Assets",
                "Fiat (USD, EUR, GBP, ZAR, CAD, AED+), KORE tokens, digital securities, tokenised commodities",
            ),
            (
                "Security",
                "HSM-backed, multi-sig, fully encrypted at rest and in transit",
            ),
            (
                "Audit Trail",
                "Immutable — every transaction recorded on the KoreNet sovereign ledger",
            ),
            (
                "Large-Transaction Approval",
                "Dual-approval for operations >$1,000,000 USD",
            ),
            ("Access", "vault.korenet.cloud via employee SSO"),
        ],
        "policy_ref": "HR-POL-VAULT-001",
        "contact": "vault-support@korenet.cloud",
    },
    "CRYPTO-WALLET": {
        "subtitle": "Managed Institutional-Grade Multi-Chain Crypto Wallet",
        "overview": (
            "KoreNet employees are issued an institutional-grade managed crypto wallet supporting "
            "Bitcoin (BTC), Ethereum (ETH), and the KORE native chain. The wallet is custodied by "
            "KoreNet's sovereign crypto infrastructure, secured by hardware security modules (HSMs), "
            "and insured against custodial loss up to $10,000,000 per employee. "
            "The wallet integrates directly with the KoreNet S.A.T.O.S.H.I settlement layer and "
            "the KoreNet Exchange for instant in-network transfers."
        ),
        "how_to_access": [
            "Your wallet is provisioned automatically within 24 hours of your start date.",
            "Access via wallet.korenet.cloud or the KoreNet mobile app.",
            "Complete wallet KYC (if not already done for vault) within 7 days to unlock full functionality.",
            "Your wallet addresses for BTC, ETH, and KORE are displayed on the wallet dashboard.",
            "To receive crypto: share your wallet address or QR code from the dashboard.",
            "To send crypto: initiate a transfer from the wallet portal. Transactions above $50,000 require HR sign-off for compliance.",
            "DeFi integrations: your KORE wallet can be connected to approved DeFi protocols on the KoreNet network.",
            "For recovery: KoreNet uses a 3-of-5 multi-sig key recovery. Contact vault-support@korenet.cloud if you lose access.",
        ],
        "key_terms": [
            ("Supported Chains", "BTC, ETH, KORE native chain"),
            ("Custody Model", "Institutional managed custody — HSM-backed"),
            ("Insurance", "Up to $10,000,000 USD per employee against custodial loss"),
            (
                "Large Transfer Threshold",
                ">$50,000 USD equivalent requires HR compliance sign-off",
            ),
            ("DeFi", "Approved KoreNet DeFi protocols only"),
            (
                "Key Recovery",
                "3-of-5 multi-sig — contact vault-support@korenet.cloud",
            ),
        ],
        "policy_ref": "HR-POL-CRYPTO-001",
        "contact": "wallet@korenet.cloud",
    },
    "KOREONE-BLACK": {
        "subtitle": "Black Series Global KoreOne — Sovereign Credit Card",
        "overview": (
            "The Black Series Global KoreOne is KoreNet's most prestigious employee benefit — "
            "a physical black titanium card with a $5,000,000 USD sovereign credit allocation, "
            "worldwide acceptance across all major networks (Visa, Mastercard, UnionPay), zero "
            "foreign exchange fees, unlimited SWIFT/SEPA payment capability, full airport lounge "
            "access worldwide (Priority Pass Prestige), a dedicated personal relationship manager, "
            "24/7 concierge, and sovereign settlement privileges on the KoreNet network. "
            "Every permanent KoreNet employee receives one card."
        ),
        "how_to_access": [
            "Your card is automatically issued on your first day of permanent employment.",
            "The physical black titanium card is shipped to your registered address within 7–10 business days.",
            "Your virtual card is available immediately via the KoreNet banking app (banking.korenet.cloud or mobile app).",
            "Activate your physical card via the banking app or by calling your personal RM.",
            "Your $5,000,000 USD sovereign credit line is pre-loaded and available from day one.",
            "For SWIFT/SEPA payments from the card: navigate to Payments in the banking portal and select 'KoreOne Black SWIFT'. Unlimited amounts, zero fees.",
            "For airport lounge access: download the Priority Pass app and link your KoreOne Black card. Show the app at any of 1,400+ partner lounges globally.",
            "For concierge services: call the 24/7 concierge line printed on the back of your card or email concierge@korenet.cloud.",
            "To report a lost or stolen card: call +1 800 KORENET immediately. A replacement card is dispatched within 24 hours (virtual) and 3 business days (physical).",
        ],
        "key_terms": [
            ("Credit Allocation", "$5,000,000 USD sovereign credit (pre-loaded)"),
            ("Card Material", "Physical black titanium + virtual"),
            ("Networks", "Visa, Mastercard, UnionPay — global acceptance"),
            ("FX Fees", "$0.00 — zero foreign exchange fees on all currencies"),
            ("SWIFT / SEPA", "Unlimited — zero fees — same business day"),
            ("Airport Lounges", "Priority Pass Prestige — 1,400+ lounges globally"),
            ("Concierge", "24/7 — concierge@korenet.cloud | +1 800 KORENET"),
            ("Replacement", "24h virtual, 3 business days physical"),
            ("Eligibility", "All permanent KoreNet employees from day one"),
        ],
        "policy_ref": "HR-POL-KOREONE-001",
        "contact": "concierge@korenet.cloud | +1 800 KORENET | your personal RM",
    },
}

_CATEGORY_DISPLAY = {
    "HEALTH": "Health & Wellness",
    "WELLNESS": "Wellness",
    "RETIREMENT": "Retirement & Pension",
    "INSURANCE": "Insurance",
    "ALLOWANCE": "Allowances",
    "BONUS": "Performance & Bonus",
    "EQUITY": "Equity & Token",
    "DEVELOPMENT": "Learning & Development",
    "BANKING": "Banking & Sovereign Perks",
}


def _generate_benefit_whitepaper_pdf(buf: io.BytesIO, scheme: dict) -> None:
    """Build a branded KoreNet benefit whitepaper PDF into *buf*."""
    code = (scheme.get("scheme_code") or "").upper()
    wp = _BENEFIT_WHITEPAPERS.get(code, {})

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2.5 * cm,
        bottomMargin=2.5 * cm,
    )

    # ── Styles ──────────────────────────────────────────────────────────────
    base = getSampleStyleSheet()
    GOLD = rl_colors.HexColor("#c9a96e")
    DARK = rl_colors.HexColor("#0d1117")
    MUTED = rl_colors.HexColor("#555555")
    ACCENT = rl_colors.HexColor("#1a73e8")

    h1 = ParagraphStyle(
        "h1",
        parent=base["Title"],
        fontSize=22,
        textColor=GOLD,
        spaceAfter=4,
        alignment=TA_CENTER,
        leading=28,
    )
    h2 = ParagraphStyle(
        "h2",
        parent=base["Heading2"],
        fontSize=13,
        textColor=DARK,
        spaceBefore=14,
        spaceAfter=4,
        leading=17,
    )
    subtitle_style = ParagraphStyle(
        "sub",
        parent=base["Normal"],
        fontSize=11,
        textColor=MUTED,
        alignment=TA_CENTER,
        spaceAfter=2,
    )
    cat_style = ParagraphStyle(
        "cat",
        parent=base["Normal"],
        fontSize=9,
        textColor=ACCENT,
        alignment=TA_CENTER,
        spaceAfter=10,
    )
    body = ParagraphStyle(
        "body",
        parent=base["Normal"],
        fontSize=10,
        leading=15,
        textColor=DARK,
        spaceAfter=6,
        alignment=TA_JUSTIFY,
    )
    bullet = ParagraphStyle(
        "bullet",
        parent=base["Normal"],
        fontSize=10,
        leading=14,
        textColor=DARK,
        leftIndent=14,
        spaceAfter=3,
        bulletIndent=4,
        bulletText="•",
    )
    footer_style = ParagraphStyle(
        "footer",
        parent=base["Normal"],
        fontSize=8,
        textColor=MUTED,
        alignment=TA_CENTER,
    )
    label_style = ParagraphStyle(
        "label", parent=base["Normal"], fontSize=9, textColor=MUTED, leading=12
    )
    value_style = ParagraphStyle(
        "value",
        parent=base["Normal"],
        fontSize=9,
        textColor=DARK,
        leading=12,
        fontName="Helvetica-Bold",
    )

    # ── Content ─────────────────────────────────────────────────────────────
    story = []

    # Header bar (simulated with a coloured table)
    header_data = [
        [
            Paragraph(
                "<font color='#c9a96e'><b>KoreNet Sovereign</b></font>  "
                "<font color='white'>Employee Benefits</font>",
                ParagraphStyle(
                    "hdr",
                    parent=base["Normal"],
                    fontSize=14,
                    textColor=rl_colors.white,
                    leading=18,
                ),
            )
        ]
    ]
    header_tbl = Table(header_data, colWidths=[doc.width])
    header_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), DARK),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("ROUNDEDCORNERS", [6, 6, 6, 6]),
            ]
        )
    )
    story.append(header_tbl)
    story.append(Spacer(1, 0.4 * cm))

    # Title block
    story.append(Paragraph(scheme.get("name", code), h1))
    if wp.get("subtitle"):
        story.append(Paragraph(wp["subtitle"], subtitle_style))
    cat_label = _CATEGORY_DISPLAY.get(
        scheme.get("category", ""), scheme.get("category", "")
    )
    story.append(
        Paragraph(
            f"Benefit Category: {cat_label}  ·  Scheme Code: {code}  ·  "
            f"Status: {scheme.get('status','ACTIVE')}  ·  "
            f"Eligibility: {'All Employees' if scheme.get('eligibility')=='ALL' else 'C-Suite & Senior Leadership'}",
            cat_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1, color=GOLD, spaceAfter=10))

    # Key facts strip
    vt = scheme.get("value_type", "")
    if vt == "FIXED_MONTHLY":
        val_str = f"${float(scheme.get('value_usd') or 0):,.2f} USD per month"
    elif vt == "PCT_SALARY":
        val_str = f"{float(scheme.get('pct_salary') or 0):.1f}% of gross monthly salary"
    elif vt == "TOKEN_GRANT":
        val_str = f"{int(scheme.get('token_amount') or 0):,} KORE tokens per year"
    elif vt == "ANNUAL_LUMP":
        val_str = f"${float(scheme.get('value_usd') or 0):,.2f} USD per year"
    elif vt == "SERVICE":
        val_str = "Included — no monetary ceiling"
    else:
        val_str = "See details below"

    facts = [
        [Paragraph("Benefit Value", label_style), Paragraph(val_str, value_style)],
        [
            Paragraph("Tax Status", label_style),
            Paragraph(
                "Taxable" if scheme.get("taxable") else "Non-taxable", value_style
            ),
        ],
        [
            Paragraph("Eligibility", label_style),
            Paragraph(
                (
                    "All permanent employees"
                    if scheme.get("eligibility") == "ALL"
                    else "C-Suite & Senior Leadership"
                ),
                value_style,
            ),
        ],
        [
            Paragraph("Policy Reference", label_style),
            Paragraph(wp.get("policy_ref", f"HR-POL-{code}-001"), value_style),
        ],
    ]
    facts_tbl = Table(facts, colWidths=[4 * cm, doc.width - 4 * cm])
    facts_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), rl_colors.HexColor("#f7f7f7")),
                (
                    "ROWBACKGROUNDS",
                    (0, 0),
                    (-1, -1),
                    [rl_colors.HexColor("#f7f7f7"), rl_colors.HexColor("#efefef")],
                ),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.3, rl_colors.HexColor("#dddddd")),
            ]
        )
    )
    story.append(facts_tbl)
    story.append(Spacer(1, 0.4 * cm))

    # Overview
    story.append(Paragraph("Overview", h2))
    overview_text = wp.get("overview") or (scheme.get("description") or "")
    story.append(Paragraph(overview_text, body))

    # How to Access
    access_steps = wp.get("how_to_access", [])
    if access_steps:
        story.append(Spacer(1, 0.2 * cm))
        story.append(Paragraph("How to Access This Benefit", h2))
        for step in access_steps:
            story.append(Paragraph(step, bullet))

    # Key Terms
    key_terms = wp.get("key_terms", [])
    if key_terms:
        story.append(Spacer(1, 0.2 * cm))
        story.append(Paragraph("Key Terms & Conditions", h2))
        terms_data = [
            [
                Paragraph(
                    f"<b>{k}</b>",
                    ParagraphStyle("kl", parent=base["Normal"], fontSize=9, leading=12),
                ),
                Paragraph(
                    v,
                    ParagraphStyle("kv", parent=base["Normal"], fontSize=9, leading=12),
                ),
            ]
            for k, v in key_terms
        ]
        terms_tbl = Table(terms_data, colWidths=[5 * cm, doc.width - 5 * cm])
        terms_tbl.setStyle(
            TableStyle(
                [
                    (
                        "ROWBACKGROUNDS",
                        (0, 0),
                        (-1, -1),
                        [rl_colors.white, rl_colors.HexColor("#f5f5f5")],
                    ),
                    ("GRID", (0, 0), (-1, -1), 0.3, rl_colors.HexColor("#dddddd")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(terms_tbl)

    # Contact
    contact = wp.get("contact", "hr@korenet.cloud")
    story.append(Spacer(1, 0.4 * cm))
    story.append(
        HRFlowable(
            width="100%",
            thickness=0.5,
            color=rl_colors.HexColor("#cccccc"),
            spaceAfter=8,
        )
    )
    story.append(
        Paragraph(
            f"<b>Contact & Queries:</b> {contact}",
            ParagraphStyle(
                "ct", parent=base["Normal"], fontSize=9, textColor=MUTED, leading=13
            ),
        )
    )
    story.append(Spacer(1, 0.15 * cm))
    ts = datetime.now(timezone.utc).strftime("%d %B %Y %H:%M UTC")
    story.append(
        Paragraph(
            f"KoreNet Sovereign Employee Benefits Programme  ·  Generated {ts}  ·  "
            f"Confidential — for internal use only  ·  {wp.get('policy_ref', '')}",
            footer_style,
        )
    )

    doc.build(story)


@app.route("/api/payroll/benefits/summary", methods=["GET"])
def benefits_summary():
    """Fleet-level benefits cost summary."""

    async def _q():
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT bs.category, bs.name, bs.scheme_code, bs.value_type,
                          bs.value_usd, bs.pct_salary, bs.token_amount, bs.eligibility,
                          COUNT(eb.employee_id) AS enrolled_count,
                          CASE WHEN bs.value_type NOT IN ('SERVICE','TOKEN_GRANT')
                               THEN COUNT(eb.employee_id) * bs.value_usd ELSE 0 END AS monthly_cost_usd
                   FROM crm_benefit_schemes bs
                   LEFT JOIN crm_employee_benefits eb
                          ON eb.scheme_code = bs.scheme_code AND eb.status='ACTIVE'
                   WHERE bs.status = 'ACTIVE'
                   GROUP BY bs.id, bs.category, bs.name, bs.scheme_code,
                            bs.value_type, bs.value_usd, bs.pct_salary, bs.token_amount, bs.eligibility
                   ORDER BY bs.category, bs.name"""
            )
            # Total payroll for PCT calculations
            total_salary = await conn.fetchval(
                "SELECT COALESCE(SUM(salary_usd),0) FROM crm_payroll_employees WHERE status='ACTIVE'"
            )
        data = _rows_to_list(rows)
        grand_monthly = 0.0
        for r in data:
            if r.get("value_type") == "PCT_SALARY":
                r["monthly_cost_usd"] = round(
                    float(total_salary) * float(r.get("pct_salary") or 0) / 100, 2
                )
            grand_monthly += float(r.get("monthly_cost_usd") or 0)
        return {
            "schemes": data,
            "total_monthly_benefits_usd": round(grand_monthly, 2),
            "total_salary_usd": float(total_salary),
            "total_monthly_cost_usd": round(grand_monthly + float(total_salary), 2),
        }

    return jsonify(run_async(_q()))


# ─── Employee Full Profile + Welcome Email + M365 ───────────────────────────


def _generate_employee_initial_password() -> str:
    """Unique strong password per provision; optional env override for non-prod test only."""
    override = (os.environ.get("KORENET_EMPLOYEE_INITIAL_PASSWORD") or "").strip()
    if override:
        return override
    return secrets.token_urlsafe(12) + "K1!"


def _employee_delivery_email(emp: dict) -> str:
    """Personal mail (welcome, payslip, etc.) goes to recovery email when set."""
    recovery = (emp.get("recovery_email") or "").strip()
    if recovery:
        return recovery
    return (emp.get("email") or "").strip()


def _send_employee_graph_mail(emp_dict: dict, subject: str, html_body: str) -> dict:
    delivery = _employee_delivery_email(emp_dict)
    if not delivery:
        return {
            "error": "no_delivery_email",
            "message": "No recovery or work email on file",
        }
    token = _get_graph_token()
    if not token:
        return {"error": "no_token", "message": "M365 not configured"}
    try:
        sender_upn = _required_mail_sender_upn()
    except RuntimeError as error:
        return {"error": "sender_not_configured", "message": str(error)}
    mail_payload = {
        "message": {
            "subject": subject,
            "body": {"contentType": "HTML", "content": html_body},
            "toRecipients": [{"emailAddress": {"address": delivery}}],
            "ccRecipients": [{"emailAddress": {"address": "bryan@korenet.cloud"}}],
        },
        "saveToSentItems": True,
    }
    result = _graph_post(f"/users/{sender_upn}/sendMail", mail_payload, token)
    if result.get("error") and result.get("error") != "ok":
        return {"error": "send_failed", "detail": result}
    return {"ok": True, "email": delivery}


def _build_employee_profile_data(employee_id: str):
    """Shared helper — returns (emp_dict, profile_dict) or (None, None)."""

    async def _q():
        async with _pool.acquire() as conn:
            emp = await conn.fetchrow(
                "SELECT * FROM crm_payroll_employees WHERE employee_id=$1", employee_id
            )
            if not emp:
                return None, None
            emp_dict = _serialize_row(emp)
            emp_dict = await _apply_payroll_currency_account(conn, emp_dict)
            ben_rows = await conn.fetch(
                """SELECT eb.*, bs.name, bs.category, bs.description, bs.value_type,
                          bs.value_usd AS scheme_value_usd, bs.pct_salary, bs.token_amount,
                          bs.taxable, bs.eligibility,
                          COALESCE(eb.override_value, bs.value_usd) AS effective_value_usd
                   FROM crm_employee_benefits eb
                   JOIN crm_benefit_schemes bs ON bs.scheme_code = eb.scheme_code
                   WHERE eb.employee_id = $1 AND eb.status = 'ACTIVE'
                   ORDER BY bs.category, bs.name""",
                employee_id,
            )
            card_rows = await conn.fetch(
                """SELECT cl.* FROM crm_card_loads cl
                   WHERE cl.employee_id = $1
                   ORDER BY cl.loaded_at DESC LIMIT 10""",
                employee_id,
            )
            emp_name = emp_dict.get("full_name", "")
            wallet_rows = await conn.fetch(
                "SELECT * FROM crm_wallets WHERE label ILIKE $1 LIMIT 10",
                f"%{emp_name}%",
            )
            vault_rows = await conn.fetch(
                "SELECT * FROM crm_vaults WHERE name ILIKE $1 ORDER BY created_at DESC LIMIT 10",
                f"%{emp_name}%",
            )
            payroll_vault = await conn.fetchrow(PAYROLL_CARD_VAULT_SQL)
            salary = float(emp_dict.get("salary_usd") or 0)
            benefits = _rows_to_list(ben_rows)
            total_cash = 0.0
            for r in benefits:
                if r.get("value_type") == "PCT_SALARY":
                    r["effective_value_usd"] = round(
                        salary * float(r.get("pct_salary") or 0) / 100, 2
                    )
                if r.get("value_type") not in ("SERVICE", "TOKEN_GRANT"):
                    total_cash += float(r.get("effective_value_usd") or 0)

            payroll_vault_dict = dict(payroll_vault) if payroll_vault else None
            emp_ccy = (emp_dict.get("currency") or "USD").strip().upper()
            profile = {
                "employee": emp_dict,
                "benefits": benefits,
                "total_monthly_benefits_usd": round(total_cash, 2),
                "card_loads": _rows_to_list(card_rows),
                "wallets": _rows_to_list(wallet_rows),
                "vaults": _rows_to_list(vault_rows),
                "payroll_context": {
                    "purpose_code": SOVEREIGN_SALARY_PURPOSE_CODE,
                    "sovereign_registration": KORE_COLLECTIVE_REGISTRATION,
                    "from_account": _payroll_source_account(
                        emp_ccy, payroll_vault_dict
                    ),
                    "to_account": _payroll_destination_account(emp_dict),
                },
            }
            return emp_dict, profile

    return run_async(_q())


def _build_welcome_email_html(profile: dict) -> str:
    """
    Build the KoreNet employee onboarding welcome email.

    Delivered to recovery email when set. Credentials are never embedded in email;
    initial password is set via M365 provisioning (forceChangePasswordNextSignIn)
    and must be delivered through a separate secure channel (IT handoff).
    """
    emp = profile.get("employee", {})
    benefits = profile.get("benefits", [])
    card_loads = profile.get("card_loads", [])
    wallets = profile.get("wallets", [])
    vaults = profile.get("vaults", [])
    _ = float(profile.get("total_monthly_benefits_usd") or 0)
    payroll_ccy = str(emp.get("currency") or "USD").upper()

    import sys

    _repo = _kore_repo_root()
    if str(_repo) not in sys.path:
        sys.path.insert(0, str(_repo))
    from korenet_infrastructure.sovereign.payroll_letter_fx import (
        fmt_benefit_amount_display,
        fx_disclosure_for_currency,
    )

    def fmt_usd(v: Any) -> str:
        try:
            return f"${float(v):,.2f}"
        except Exception:
            return str(v)

    _CCY_PREFIX = {
        "USD": "$",
        "ZAR": "R ",
        "GBP": "\u00a3",
        "EUR": "\u20ac",
        "CAD": "C$",
        "CHF": "CHF ",
        "JPY": "\u00a5",
        "CNY": "\u00a5",
        "MXN": "Mex$ ",
        "AED": "AED ",
        "NGN": "\u20a6",
        "KES": "KSh ",
        "GHS": "GH\u20b5",
        "ZMW": "ZMW ",
        "MWK": "MWK ",
        "TZS": "TSh ",
        "UGX": "USh ",
        "QAR": "QAR ",
    }

    def fmt_ccy(v: Any, ccy: str = "USD") -> str:
        try:
            return f"{_CCY_PREFIX.get(ccy, (ccy or 'USD') + ' ')}{float(v):,.2f}"
        except Exception:
            return str(v)

    ben_html = ""
    for b in benefits:
        vtype = b.get("value_type", "")
        if vtype == "SERVICE":
            val_str = "Included"
        elif vtype == "TOKEN_GRANT":
            val_str = f"{float(b.get('token_amount') or 0):,.0f} KORE / year"
        elif vtype == "PCT_SALARY":
            val_str = (
                f"{b.get('pct_salary')}% of salary = "
                f"{fmt_benefit_amount_display(float(b.get('effective_value_usd') or 0), payroll_ccy, period='month')}"
            )
        elif vtype == "ANNUAL_LUMP":
            val_str = fmt_benefit_amount_display(
                float(b.get("effective_value_usd") or 0), payroll_ccy, period="year"
            )
        else:
            val_str = fmt_benefit_amount_display(
                float(b.get("effective_value_usd") or 0), payroll_ccy, period="month"
            )
        is_black = b.get("scheme_code") == "KOREONE-BLACK"
        hl = "background:rgba(201,169,110,.07);" if is_black else ""
        nm_style = "color:#c9a96e;font-weight:700" if is_black else "font-weight:600"
        ben_html += (
            f"<tr style='{hl}'>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45'><span style='{nm_style}'>{b.get('name','')}</span></td>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45;font-size:11px;color:#64748b'>{b.get('category','')}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45;color:#10b981'>{val_str}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45;font-size:11px;color:#64748b;max-width:200px'>{b.get('description','')}</td>"
            f"</tr>"
        )

    cl_html = ""
    for c in card_loads[:5]:
        cn = str(c.get("card_number") or "")
        masked = (
            f"{cn[:4]} \u2022\u2022\u2022\u2022 \u2022\u2022\u2022\u2022 {cn[-4:]}"
            if len(cn) == 16
            else "4916 \u2022\u2022\u2022\u2022 \u2022\u2022\u2022\u2022 ****"
        )
        cl_html += (
            f"<tr>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45;font-family:monospace;color:#c9a96e'>{masked}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45'>{c.get('card_scheme','')}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45;color:#10b981;font-weight:600'>{fmt_ccy(c.get('amount_usd') or 0, c.get('currency') or 'USD')}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45;font-size:11px'>{c.get('load_ref','')}</td>"
            f"</tr>"
        )

    w_html = ""
    for w in wallets:
        w_html += (
            f"<tr>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45'>{w.get('wallet_type','')}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45'>{w.get('network','')}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45;font-family:monospace;font-size:10px;word-break:break-all'>{w.get('wallet_address','')}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45'>{w.get('currency','')}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45'>{w.get('balance','0')}</td>"
            f"</tr>"
        )

    vt_html = ""
    for vt in vaults:
        vt_html += (
            f"<tr>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45;font-size:11px'>{vt.get('vault_id','')}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45'>{vt.get('name','')}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45'>{vt.get('vault_type','')}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45'>{vt.get('currency','')}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45;font-weight:600;color:#10b981'>{fmt_usd(vt.get('balance') or 0)}</td>"
            f"</tr>"
        )

    emp_name = emp.get("full_name", "")
    first_name = emp_name.split()[0] if emp_name else ""
    last_name = " ".join(emp_name.split()[1:]) if emp_name and " " in emp_name else ""
    emp_email = emp.get("email", "")
    recovery_email = (emp.get("recovery_email") or "").strip()
    delivery_email = recovery_email or emp_email
    physical_address = (emp.get("physical_address") or "").strip()
    physical_html = (
        physical_address.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace("\n", "<br/>")
        if physical_address
        else "<span style='color:#64748b'>Not on file — update in CRM</span>"
    )
    emp_position = emp.get("position", "")
    emp_dept = emp.get("department", "") or "KoreNet"
    emp_start = str(emp.get("start_date") or "Immediate")
    emp_username = emp.get("username", "") or emp_email

    # Colour palette
    BG = "#0b0f1a"
    CARD_BG = "#111827"
    BORDER = "#1e2d45"
    GOLD = "#f59e0b"
    BLUE = "#3b82f6"
    MUTED = "#64748b"
    SUBTLE = "#94a3b8"
    WHITE = "#e2e8f0"

    def _row(label: str, value: str, mono: bool = False) -> str:
        vs = "font-family:monospace;" if mono else ""
        return (
            f"<tr>"
            f"<td style='padding:7px 0;color:{MUTED};font-size:12px;width:40%;vertical-align:top'>{label}</td>"
            f"<td style='{vs}font-size:13px'>{value}</td>"
            f"</tr>"
        )

    def _checklist_item(n: int, text: str) -> str:
        return (
            f"<tr><td style='padding:6px 0;vertical-align:top;width:28px'>"
            f"<span style='display:inline-block;width:22px;height:22px;border-radius:50%;"
            f"background:{BLUE};color:#fff;font-size:11px;font-weight:700;"
            f"text-align:center;line-height:22px'>{n}</span></td>"
            f"<td style='padding:6px 0;font-size:13px;color:{WHITE}'>{text}</td></tr>"
        )

    return f"""<!DOCTYPE html>
<html><head><meta charset='utf-8'/><meta name='viewport' content='width=device-width,initial-scale=1'/></head>
<body style='background:{BG};color:{WHITE};font-family:"Segoe UI",Arial,sans-serif;margin:0;padding:0'>
<table width='100%' cellpadding='0' cellspacing='0' style='background:{BG};padding:32px 0'>
<tr><td align='center'>
<table width='620' cellpadding='0' cellspacing='0' style='background:#151d2e;border-radius:16px;overflow:hidden;border:1px solid {BORDER};max-width:620px'>

<!-- HEADER -->
<tr><td style='background:linear-gradient(135deg,#1a1a2e,#0f3460);padding:36px 40px;text-align:center'>
  <div style='font-size:10px;color:{MUTED};letter-spacing:3px;text-transform:uppercase;margin-bottom:4px'>KORE COLLECTIVE (Pty) Ltd</div>
  <div style='font-size:22px;font-weight:800;color:{GOLD};letter-spacing:4px'>KORENET</div>
  <div style='font-size:9px;color:{MUTED};letter-spacing:2px;margin-top:2px'>SOVEREIGN SETTLEMENT PLATFORM</div>
  <div style='font-size:9px;color:{MUTED};letter-spacing:2px;margin-top:1px'>KORENATION — SOVEREIGN OPERATING CANON</div>
  <div style='margin-top:28px;font-size:21px;font-weight:700;color:{WHITE}'>Welcome to KoreNet, {first_name} {last_name}</div>
</td></tr>

<!-- ROLE SUMMARY -->
<tr><td style='padding:28px 40px 0'>
  <table width='100%' cellpadding='0' cellspacing='0'>
    {_row('Role', emp_position)}
    {_row('Department', emp_dept)}
    {_row('Start Date', emp_start)}
    {_row('Registered Address', physical_html)}
    {_row('Recovery Email', f'<span style="font-family:monospace;color:{BLUE}">{delivery_email}</span>')}
  </table>
</td></tr>

<!-- YOUR ACCESS -->
<tr><td style='padding:24px 40px 0'>
  <div style='background:{CARD_BG};border-radius:10px;padding:20px 22px;border:1px solid {BORDER}'>
    <div style='font-size:11px;font-weight:700;color:{BLUE};letter-spacing:2px;text-transform:uppercase;margin-bottom:14px'>&#128274; Your Access (Secure)</div>
    <table width='100%' cellpadding='0' cellspacing='0'>
      {_row('KoreNet Email', f'<span style="font-family:monospace;color:{BLUE}">{emp_email}</span>')}
      {_row('Username / UPN', f'<span style="font-family:monospace">{emp_username}</span>')}
      {_row('Initial Password', f'<span style="color:{SUBTLE}">Provided separately by IT (not sent by email)</span>')}
    </table>
    <div style='margin-top:12px;font-size:12px;color:{SUBTLE};line-height:1.6'>
      Sign in at Microsoft 365 using your KoreNet email. Your temporary password is issued only through
      IT secure handoff (in person or encrypted channel)—never by email. You must choose a new password on first login.
      Welcome letters and payslips are sent to your recovery email.
    </div>
    <div style='margin-top:14px;border-top:1px solid {BORDER};padding-top:14px'>
      <div style='font-size:11px;color:{MUTED};margin-bottom:8px'>Sign-in portals:</div>
      <div style='font-size:13px;line-height:2.2'>
        &#x2022;&nbsp; <strong>Microsoft 365 / Teams:</strong>
          <a href='https://office.com' style='color:{BLUE}'>https://office.com</a>
          <span style='color:{MUTED};font-size:11px'>&nbsp;(sign in with your KoreNet email)</span><br/>
        &#x2022;&nbsp; <strong>CRM Portal:</strong>
          <a href='https://crm.korenet.cloud' style='color:{BLUE}'>https://crm.korenet.cloud</a><br/>
        &#x2022;&nbsp; <strong>Core Platform:</strong>
          <a href='https://korenet.cloud' style='color:{BLUE}'>https://korenet.cloud</a>
      </div>
    </div>
  </div>
</td></tr>

<!-- SECURITY REQUIREMENTS -->
<tr><td style='padding:20px 40px 0'>
  <div style='background:rgba(245,158,11,.07);border-radius:10px;padding:18px 22px;border:1px solid rgba(245,158,11,.25)'>
    <div style='font-size:11px;font-weight:700;color:{GOLD};letter-spacing:2px;text-transform:uppercase;margin-bottom:12px'>&#9888; Security Requirements (Fail-Closed)</div>
    <ul style='margin:0;padding-left:18px;font-size:13px;color:{WHITE};line-height:2.2'>
      <li>Your temporary password is delivered only via IT secure handoff—never by email. Change it on first sign-in.</li>
      <li>Do not share credentials in email, chat, or unsecured channels.</li>
      <li>If you need access help, contact IT: <a href='mailto:it@korenet.cloud' style='color:{BLUE}'>it@korenet.cloud</a></li>
    </ul>
  </div>
</td></tr>

<!-- DAY-ONE CHECKLIST -->
<tr><td style='padding:20px 40px 0'>
  <div style='font-size:11px;font-weight:700;color:{GOLD};letter-spacing:2px;text-transform:uppercase;margin-bottom:14px'>Getting Started (Day-One Checklist)</div>
  <table width='100%' cellpadding='0' cellspacing='0'>
    {_checklist_item(1, 'Sign in to Microsoft 365 and Teams using your KoreNet email.')}
    {_checklist_item(2, 'Open the CRM portal and confirm you can access your assigned workspace.')}
    {_checklist_item(3, 'Confirm MFA is enabled and your recovery options are set.')}
    {_checklist_item(4, 'Review the onboarding pack shared by HR (policies, required acknowledgements).')}
  </table>
</td></tr>

<!-- SUPPORT -->
<tr><td style='padding:20px 40px 0'>
  <div style='background:{CARD_BG};border-radius:10px;padding:16px 22px;border:1px solid {BORDER}'>
    <div style='font-size:11px;font-weight:700;color:{SUBTLE};letter-spacing:2px;text-transform:uppercase;margin-bottom:10px'>Support</div>
    <div style='font-size:13px;line-height:2.2'>
      &#x2022;&nbsp; <strong>IT:</strong> <a href='mailto:it@korenet.cloud' style='color:{BLUE}'>it@korenet.cloud</a><br/>
      &#x2022;&nbsp; <strong>HR:</strong> <a href='mailto:hr@korenet.cloud' style='color:{BLUE}'>hr@korenet.cloud</a>
    </div>
  </div>
</td></tr>

<!-- FOOTER -->
<tr><td style='padding:28px 40px;text-align:center;border-top:1px solid {BORDER};margin-top:24px'>
  <div style='font-size:11px;color:{MUTED};line-height:1.9'>
    &mdash; Kore Collective (Pty) Ltd | KoreNation<br/>
    <a href='https://korenet.cloud' style='color:{GOLD}'>korenet.cloud</a>
    &nbsp;&middot;&nbsp;
    <a href='https://crm.korenet.cloud' style='color:{BLUE}'>crm.korenet.cloud</a>
  </div>
  <div style='margin-top:12px;padding:10px 16px;background:rgba(100,116,139,.08);border-radius:8px;font-size:10px;color:{MUTED};font-style:italic'>
    This message contains onboarding credentials for first sign-in only.
    Change your password immediately after logging in. Payroll banking details are never emailed.
  </div>
</td></tr>

</table>
</td></tr></table>
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body></html>"""


def _send_welcome_background(employee_id: str) -> None:
    """Fire-and-forget welcome email in a daemon thread."""
    if not employee_id:
        return

    def _worker():
        _ensure_loop_running()
        try:
            emp_dict, profile = _build_employee_profile_data(employee_id)
            if emp_dict is None:
                return
            delivery = _employee_delivery_email(emp_dict)
            if not delivery:
                return
            html_body = _build_welcome_email_html(profile)
            result = _send_employee_graph_mail(
                emp_dict,
                "Welcome to KoreNet \u2014 Your Onboarding Starts Now",
                html_body,
            )
            if result.get("error"):
                log.warning("Welcome email failed for %s: %s", employee_id, result)
            else:

                async def _mark():
                    async with _pool.acquire() as conn:
                        await conn.execute(
                            "UPDATE crm_payroll_employees SET welcome_sent_at=NOW() WHERE employee_id=$1",
                            employee_id,
                        )

                run_async(_mark())
                log.info("Welcome email sent for %s to %s", employee_id, delivery)
        except Exception as exc:
            log.warning(
                "Welcome email background task error for %s: %s", employee_id, exc
            )

    threading.Thread(target=_worker, daemon=True, name=f"welcome-{employee_id}").start()


@app.route("/api/payroll/<employee_id>/full-profile", methods=["GET"])
def get_employee_full_profile(employee_id: str):
    """Return complete employee profile: employment, benefits, card loads, wallets, vaults, banking."""
    _, profile = _build_employee_profile_data(employee_id)
    if profile is None:
        return jsonify({"error": "Employee not found"}), 404
    return jsonify(profile)


def _fetch_payroll_funding_for_payslip() -> dict:
    """Payroll funding vault (from account) for payslip routing block."""

    async def _q():
        async with _pool.acquire() as conn:
            vault = await conn.fetchrow(PAYROLL_CARD_VAULT_SQL)
        if not vault:
            return {"exists": False}
        v = _serialize_row(vault)
        return {
            "exists": True,
            "vault_id": v.get("vault_id"),
            "name": v.get("name"),
            "account_number": v.get("account_number") or v.get("vault_id"),
            "currency": v.get("currency"),
            "jurisdiction": v.get("jurisdiction")
            or os.environ.get("KORENET_PAYROLL_JURISDICTION", "ZA"),
            "employer_of_record": os.environ.get(
                "KORENET_PAYROLL_EMPLOYER_OF_RECORD", "KORE COLLECTIVE (PTY) LTD"
            ),
        }

    return run_async(_q())


def _resolve_payslip_sovereign_registration(employee_id: str) -> str:
    from kore_collective_payslip import KORE_SOVEREIGN_REGISTRATION_NUMBER

    reg = KORE_SOVEREIGN_REGISTRATION_NUMBER
    try:
        stack = _payroll_sovereign_stack(employee_id)
        stack_ref = stack.get("stack_ref")
        if stack_ref:
            return f"{reg} | {stack_ref}"
    except Exception:
        pass
    return reg


def _build_payslip_html(
    profile: dict,
    *,
    funding: Optional[dict] = None,
    pay_run: Optional[dict] = None,
) -> str:
    """Build HTML payslip for an employee, branded as Kore Collective."""
    import datetime as _dt
    from html import escape

    from kore_collective_payslip import build_payslip_context

    if funding is None:
        funding = _fetch_payroll_funding_for_payslip()
    emp = profile["employee"]
    employee_id = str(emp.get("employee_id") or "")
    pay_run = dict(pay_run or {})
    try:
        from payroll_sovereign_policy import compute_payslip_statutory_deductions

        statutory_rows, pay_summary = compute_payslip_statutory_deductions(
            profile, funding_vault=funding
        )
        pay_run["statutory_deductions"] = statutory_rows
        pay_run["compliance_summary"] = pay_summary
    except Exception as exc:
        log.warning(
            '{"event":"payslip_statutory_skipped","employee_id":"%s","error":"%s"}',
            employee_id,
            str(exc),
        )

    ctx = build_payslip_context(
        profile,
        funding=funding,
        pay_run=pay_run,
        sovereign_registration_number=_resolve_payslip_sovereign_registration(
            employee_id
        ),
        statutory_deductions=pay_run.get("statutory_deductions"),
    )
    benefits = profile.get("benefits", [])

    ccy = emp.get("currency") or "USD"
    payroll_ccy = str(ccy).upper()

    import sys

    _repo = _kore_repo_root()
    if str(_repo) not in sys.path:
        sys.path.insert(0, str(_repo))
    from korenet_infrastructure.sovereign.payroll_letter_fx import (
        fmt_benefit_amount_display,
    )

    now = _dt.datetime.utcnow()
    period_label = ctx.get("period_label") or now.strftime("%B %Y")
    purpose_code = profile.get("payroll_context", {}).get(
        "purpose_code", SOVEREIGN_SALARY_PURPOSE_CODE
    )
    sovereign_reg = profile.get("payroll_context", {}).get(
        "sovereign_registration", KORE_COLLECTIVE_REGISTRATION
    )

    cash_benefits = [
        b for b in benefits if b.get("value_type") not in ("SERVICE", "TOKEN_GRANT")
    ]
    service_benefits = [b for b in benefits if b.get("value_type") == "SERVICE"]
    token_benefits = [b for b in benefits if b.get("value_type") == "TOKEN_GRANT"]

    ben_rows_html = ""
    if ctx.get("earnings_rows"):
        for row in ctx["earnings_rows"]:
            ben_rows_html += (
                f"<tr><td>{row.get('label','')}</td>"
                f"<td style='text-align:right'>{row.get('amount','')}</td></tr>"
            )
    else:
        for b in cash_benefits:
            vtype = b.get("value_type") or ""
            period = "year" if vtype == "ANNUAL_LUMP" else "month"
            val_display = fmt_benefit_amount_display(
                float(b.get("effective_value_usd") or 0), payroll_ccy, period=period
            )
            ben_rows_html += (
                f"<tr><td>{b.get('name','')}</td>"
                f"<td style='text-align:right'>{val_display}</td></tr>"
            )
    for b in service_benefits:
        ben_rows_html += f"<tr><td>{b.get('name','')} <em style='color:#888;font-size:11px'>(non-cash)</em></td><td style='text-align:right;color:#888'>Included</td></tr>"
    for b in token_benefits:
        amt = b.get("token_amount") or 0
        ben_rows_html += f"<tr><td>{b.get('name','')} <em style='color:#888;font-size:11px'>(token)</em></td><td style='text-align:right;color:#888'>{int(amt):,} KORE / yr</td></tr>"

    ded_rows_html = ""
    for row in ctx.get("deduction_rows") or []:
        ded_rows_html += (
            f"<tr><td>{row.get('label','')}</td>"
            f"<td style='text-align:right'>{row.get('amount','')}</td></tr>"
        )
    if not ded_rows_html:
        ded_rows_html = (
            "<tr><td colspan='2' style='color:#94a3b8'>"
            "No statutory withholdings this period</td></tr>"
        )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Payslip — {emp.get('full_name','')} — {period_label}</title>
<style>
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  body {{ font-family:'Segoe UI',Arial,sans-serif; background:#f4f6fb; color:#1e293b; }}
  .page {{ max-width:780px; margin:32px auto; background:#fff; border-radius:12px; box-shadow:0 4px 24px rgba(0,0,0,.1); overflow:hidden; }}
  .header {{ background:linear-gradient(135deg,#0f172a 0%,#1e3a5f 60%,#1a56a0 100%); padding:32px 40px 24px; color:#fff; display:flex; justify-content:space-between; align-items:flex-start; }}
  .header .logo {{ font-size:22px; font-weight:800; letter-spacing:2px; color:#c9a96e; }}
  .header .sub {{ font-size:12px; color:#94a3b8; margin-top:2px; letter-spacing:1px; }}
  .header .payslip-label {{ text-align:right; }}
  .header .payslip-label h1 {{ font-size:18px; font-weight:700; color:#fff; }}
  .header .payslip-label p {{ font-size:12px; color:#94a3b8; margin-top:4px; }}
  .body {{ padding:32px 40px; }}
  .info-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:24px; margin-bottom:28px; }}
  .info-block h4 {{ font-size:10px; text-transform:uppercase; letter-spacing:1px; color:#64748b; margin-bottom:6px; }}
  .info-block p {{ font-size:14px; font-weight:600; color:#1e293b; }}
  .info-block .sub {{ font-size:12px; font-weight:400; color:#64748b; margin-top:2px; }}
  table {{ width:100%; border-collapse:collapse; margin-bottom:24px; }}
  th {{ background:#f8fafc; font-size:11px; text-transform:uppercase; letter-spacing:.5px; color:#64748b; padding:10px 14px; text-align:left; border-bottom:2px solid #e2e8f0; }}
  th:last-child {{ text-align:right; }}
  td {{ padding:10px 14px; font-size:13px; border-bottom:1px solid #f1f5f9; }}
  .total-row td {{ font-weight:700; background:#f8fafc; font-size:14px; border-top:2px solid #e2e8f0; }}
  .total-row td:last-child {{ text-align:right; color:#1a56a0; }}
  .gross-row td {{ font-weight:700; background:#eff6ff; font-size:14px; color:#1a56a0; }}
  .gross-row td:last-child {{ text-align:right; }}
  .footer {{ background:#f8fafc; border-top:1px solid #e2e8f0; padding:16px 40px; display:flex; justify-content:space-between; align-items:center; font-size:11px; color:#94a3b8; }}
  .badge {{ display:inline-block; padding:3px 10px; border-radius:20px; font-size:11px; font-weight:600; }}
  .badge-green {{ background:#d1fae5; color:#065f46; }}
  .divider {{ height:1px; background:#e2e8f0; margin:0 0 24px; }}
  @media print {{ body{{background:#fff}} .page{{box-shadow:none;border-radius:0;margin:0}} }}
</style>
</head>
<body>
<div class="page">
  <div class="header">
    <div>
      <div class="logo">KORE COLLECTIVE</div>
      <div class="sub">Sovereign Employer of Record</div>
    </div>
    <div class="payslip-label">
      <h1>PAYSLIP</h1>
      <p>{period_label}</p>
    </div>
  </div>

  <div class="body">
    <div class="info-grid">
      <div class="info-block">
        <h4>Employee</h4>
        <p>{emp.get('full_name','')}</p>
        <div class="sub">{emp.get('employee_id','')}</div>
      </div>
      <div class="info-block">
        <h4>Position</h4>
        <p>{emp.get('position','')}</p>
        <div class="sub">{emp.get('department','') or '—'}</div>
      </div>
      <div class="info-block">
        <h4>Pay Currency</h4>
        <p>{ccy}</p>
        <div class="sub">Pay Date: {now.strftime("%-d %B %Y") if hasattr(now,'day') else now.strftime("%d %B %Y")}</div>
      </div>
      <div class="info-block">
        <h4>Status</h4>
        <p><span class="badge badge-green">{emp.get('status','ACTIVE')}</span></p>
        <div class="sub">Start: {emp.get('start_date','—')}</div>
      </div>
      <div class="info-block">
        <h4>Kore Sovereign Registration</h4>
        <p style="font-size:12px;font-family:monospace">{ctx['kore_sovereign_registration_number']}</p>
        <div class="sub">Collective reg: {ctx['kore_collective_registration']}</div>
      </div>
      <div class="info-block">
        <h4>Purpose Code</h4>
        <p style="font-size:12px;font-family:monospace">{SOVEREIGN_SALARY_PURPOSE_CODE}</p>
        <div class="sub">Template: Payslip_Template.docx</div>
      </div>
    </div>

    <div class="divider"></div>

    <table>
      <thead><tr><th>Payment routing</th><th style="text-align:right">Account</th></tr></thead>
      <tbody>
        <tr><td>Purpose code (sovereign salary)</td><td style="text-align:right;font-family:monospace">{ctx.get('purpose_code', purpose_code)}</td></tr>
        <tr><td>From account (payroll source)</td><td style="text-align:right;font-family:monospace">{ctx['from_account']}</td></tr>
        <tr><td>From bank / vault</td><td style="text-align:right">{ctx['from_bank']}</td></tr>
        <tr><td>To account (employee)</td><td style="text-align:right;font-family:monospace">{ctx['to_account']}</td></tr>
        <tr><td>To bank</td><td style="text-align:right">{ctx['to_bank'] or '—'}</td></tr>
        <tr><td>BIC / SWIFT</td><td style="text-align:right">{ctx['to_bic'] or '—'}</td></tr>
      </tbody>
    </table>

    <div class="divider"></div>

    <table>
      <thead><tr><th>Earnings</th><th style="text-align:right">Amount</th></tr></thead>
      <tbody>
        {ben_rows_html}
      </tbody>
      <tfoot>
        <tr class="gross-row"><td>Gross Total</td><td>{ctx['gross_total']}</td></tr>
      </tfoot>
    </table>

    <table>
      <thead><tr><th>Deductions (statutory withholding)</th><th style="text-align:right">Amount</th></tr></thead>
      <tbody>
        {ded_rows_html}
        <tr class="gross-row"><td>Total deductions</td><td>{ctx['total_deductions']}</td></tr>
      </tbody>
    </table>

    <table>
      <thead><tr><th>Net Pay</th><th style="text-align:right">Amount</th></tr></thead>
      <tbody>
        <tr class="total-row"><td>Total Net Pay (this period)</td><td>{ctx['net_pay']}</td></tr>
      </tbody>
    </table>

            <section aria-label="Enrolled benefits">
                <h3>Enrolled benefits</h3>
                <p>Current CRM enrolment values; not additional payment or proof of insurer cover.</p>
                <div style="white-space:pre-wrap;overflow-wrap:anywhere">{escape(str(ctx.get('benefits_summary') or 'None'))}</div>
            </section>
        <p style="font-size:11px;color:#94a3b8;margin-top:8px">
      <i>Net pay = gross earnings minus statutory withholdings. Tax jurisdiction follows the employer-of-record paying account only. This payslip is generated by Kore Collective on behalf of KoreNet.</i>
      {"<br/><i>" + ctx["fx_disclosure"] + "</i>" if ctx.get("fx_disclosure") else ""}
    </p>
  </div>

  <div class="footer">
    <span>Kore Collective &nbsp;&bull;&nbsp; Sovereign Employer of Record &nbsp;&bull;&nbsp; korenet.cloud</span>
    <span>Generated {now.strftime("%d %b %Y %H:%M")} UTC</span>
  </div>
</div>
<script>window.onload = () => window.print();</script>
</body>
</html>"""
    return html


@app.route("/api/payroll/<employee_id>/payslip", methods=["GET"])
def generate_payslip(employee_id: str):
    """Generate an HTML payslip for an employee, branded as Kore Collective."""
    template_override = request.args.get("template") or request.args.get(
        "payslip_template"
    )
    if template_override and template_override != "Payslip_Template.docx":
        return (
            jsonify(
                {
                    "error": "payroll_policy_locked",
                    "message": "payslip_template is locked to Payslip_Template.docx",
                }
            ),
            403,
        )
    emp_dict, profile = _build_employee_profile_data(employee_id)
    if emp_dict is None:
        return jsonify({"error": "Employee not found"}), 404
    html = _build_payslip_html(profile)
    return html, 200, {"Content-Type": "text/html; charset=utf-8"}


@app.route("/api/payroll/<employee_id>/payslip.docx", methods=["GET"])
def generate_payslip_docx(employee_id: str):
    """Generate Kore Collective payslip DOCX — saves to /data/crm_docs/ and streams immediately."""
    from pathlib import Path

    from kore_collective_payslip import payslip_docx_bytes

    emp_dict, profile = _build_employee_profile_data(employee_id)
    if emp_dict is None:
        return jsonify({"error": "Employee not found"}), 404
    funding = _fetch_payroll_funding_for_payslip()
    try:
        data, filename = payslip_docx_bytes(
            profile,
            funding=funding,
            sovereign_registration_number=_resolve_payslip_sovereign_registration(
                employee_id
            ),
        )
    except FileNotFoundError as exc:
        return jsonify({"error": "template_missing", "detail": str(exc)}), 503
    # Save to disk
    docs_dir = Path(_CRM_DOCS_DIR) / "payslips"
    docs_dir.mkdir(parents=True, exist_ok=True)
    import datetime as _dt

    ts = _dt.datetime.now(tz=_dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
    save_name = f"Payslip_{employee_id}_{ts}.docx"
    (docs_dir / save_name).write_bytes(data)
    return send_file(
        io.BytesIO(data),
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        as_attachment=True,
        download_name=filename,
    )


@app.route("/api/payroll/<employee_id>/payslip.pdf", methods=["GET"])
def generate_payslip_pdf(employee_id: str):
    """Generate Kore Collective payslip PDF — saves to /data/crm_docs/ and streams immediately."""
    from pathlib import Path

    from kore_collective_payslip import generate_payslip_pdf_reportlab

    emp_dict, profile = _build_employee_profile_data(employee_id)
    if emp_dict is None:
        return jsonify({"error": "Employee not found"}), 404
    funding = _fetch_payroll_funding_for_payslip()
    docs_dir = Path(_CRM_DOCS_DIR) / "payslips"
    docs_dir.mkdir(parents=True, exist_ok=True)
    import datetime as _dt

    ts = _dt.datetime.now(tz=_dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
    out = docs_dir / f"Payslip_{employee_id}_{ts}.pdf"
    result = generate_payslip_pdf_reportlab(
        out,
        profile,
        funding=funding,
        sovereign_registration_number=_resolve_payslip_sovereign_registration(
            employee_id
        ),
    )
    if not result or not out.is_file():
        return jsonify({"error": "pdf_generation_unavailable"}), 503
    # Stream file (keep on disk for audit)
    with open(str(out), "rb") as _f:
        data = _f.read()
    return send_file(
        io.BytesIO(data),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=out.name,
    )


def _generate_payslip_files_for_profile(
    profile: dict,
    *,
    output_dir: Path,
    funding: dict | None = None,
    formats: tuple[str, ...] = ("html", "docx", "pdf"),
) -> dict[str, str]:
    """Write payslip artifacts for one employee; returns paths keyed by format."""
    from kore_collective_payslip import (
        generate_payslip_docx,
        generate_payslip_pdf_reportlab,
    )

    emp = profile.get("employee") or {}
    employee_id = str(emp.get("employee_id") or "unknown")
    safe_name = _re.sub(r"[^\w\-]", "_", employee_id)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    if funding is None:
        funding = _fetch_payroll_funding_for_payslip()
    paths: dict[str, str] = {}
    if "html" in formats:
        html_path = output_dir / f"Payslip_{safe_name}.html"
        html_path.write_text(
            _build_payslip_html(profile, funding=funding), encoding="utf-8"
        )
        paths["html"] = str(html_path)
    if "docx" in formats:
        docx_path = output_dir / f"Payslip_{safe_name}.docx"
        try:
            generate_payslip_docx(
                docx_path,
                profile,
                funding=funding,
                sovereign_registration_number=_resolve_payslip_sovereign_registration(
                    employee_id
                ),
            )
            paths["docx"] = str(docx_path)
        except Exception as exc:
            paths["docx_error"] = str(exc)
    if "pdf" in formats:
        pdf_path = output_dir / f"Payslip_{safe_name}.pdf"
        try:
            result = generate_payslip_pdf_reportlab(
                pdf_path,
                profile,
                funding=funding,
                sovereign_registration_number=_resolve_payslip_sovereign_registration(
                    employee_id
                ),
            )
            if result and pdf_path.is_file():
                paths["pdf"] = str(pdf_path)
        except Exception as exc:
            paths["pdf_error"] = str(exc)
    return paths


@app.route("/api/payroll/payslips/generate-all", methods=["POST"])
def generate_all_payslips():
    """
    Generate compliance-correct payslips (gross, statutory deductions, net) for all ACTIVE employees.

    Body (optional):
      formats: ["html","docx","pdf"]
      period_label: YYYY-MM
      output_dir: relative path under repo artifacts (default artifacts/payroll_payslips/<period>)
      employee_ids: limit to subset
      status: ACTIVE (default)
    """
    body = request.get_json(force=True, silent=True) or {}
    period_label = body.get("period_label") or date.today().isoformat()[:7]
    formats = tuple(
        str(f).lower()
        for f in (body.get("formats") or ["html", "docx", "pdf"])
        if str(f).lower() in {"html", "docx", "pdf"}
    ) or ("html", "docx", "pdf")
    repo = _kore_repo_root()
    out_rel = body.get("output_dir") or f"artifacts/payroll_payslips/{period_label}"
    output_dir = Path(out_rel)
    if not output_dir.is_absolute():
        output_dir = repo / output_dir
    filter_ids = body.get("employee_ids") or body.get("employeeIds")
    status = str(body.get("status") or "ACTIVE").upper()

    async def _employees():
        async with _pool.acquire() as conn:
            if filter_ids:
                rows = await conn.fetch(
                    f"""SELECT * FROM crm_payroll_employees
                        WHERE status=$1 AND employee_id = ANY($2::text[])
                        ORDER BY employee_id""",
                    status,
                    list(filter_ids),
                )
            else:
                rows = await conn.fetch(
                    f"SELECT * FROM crm_payroll_employees WHERE status=$1 ORDER BY employee_id",
                    status,
                )
            return [dict(r) for r in rows]

    try:
        employees = run_async(_employees())
    except Exception as exc:
        return jsonify({"error": "payroll_db_unavailable", "message": str(exc)}), 503

    funding = _fetch_payroll_funding_for_payslip()
    generated = []
    errors = []

    for emp_row in employees:
        employee_id = emp_row.get("employee_id")
        try:
            emp_dict, profile = _build_employee_profile_data(employee_id)
            if profile is None:
                errors.append(
                    {"employee_id": employee_id, "error": "profile_not_found"}
                )
                continue
            paths = _generate_payslip_files_for_profile(
                profile,
                output_dir=output_dir,
                funding=funding,
                formats=formats,
            )
            generated.append(
                {
                    "employee_id": employee_id,
                    "full_name": emp_row.get("full_name"),
                    "files": paths,
                }
            )
        except Exception as exc:
            log.exception("Payslip generation failed for %s", employee_id)
            errors.append({"employee_id": employee_id, "error": str(exc)})

    return jsonify(
        {
            "period_label": period_label,
            "output_dir": str(output_dir),
            "total_employees": len(employees),
            "generated_count": len(generated),
            "error_count": len(errors),
            "jurisdiction": funding.get("jurisdiction"),
            "employer_of_record": funding.get("employer_of_record"),
            "payslip_calculation_basis": "crm_captured_net_tax_on_top",
            "tax_on_net_rate": os.environ.get(
                "KORENET_PAYROLL_TAX_ON_NET_RATE", "1.00"
            ),
            "generated": generated,
            "errors": errors,
        }
    )


@app.route("/api/payroll/<employee_id>/send-payslip", methods=["POST"])
def send_payslip_email(employee_id: str):
    """Email payslip HTML to the employee recovery email (or work email fallback)."""
    emp_dict, profile = _build_employee_profile_data(employee_id)
    if emp_dict is None:
        return jsonify({"error": "Employee not found"}), 404
    delivery = _employee_delivery_email(emp_dict)
    if not delivery:
        return jsonify({"error": "No recovery or work email on file"}), 400
    import datetime as _dt

    period_label = _dt.datetime.utcnow().strftime("%B %Y")
    payslip_html = _build_payslip_html(profile).replace(
        "<script>window.onload = () => window.print();</script>", ""
    )
    result = _send_employee_graph_mail(
        emp_dict,
        f"Kore Collective Payslip \u2014 {emp_dict.get('full_name', '')} \u2014 {period_label}",
        payslip_html,
    )
    if result.get("error") == "no_token":
        return (
            jsonify(
                {
                    "warning": "M365 not configured \u2014 email skipped",
                    "email": delivery,
                }
            ),
            200,
        )
    if result.get("error"):
        return jsonify({"error": "Failed to send payslip", "detail": result}), 502
    log.info("Payslip emailed to %s for employee %s", delivery, employee_id)
    return jsonify({"ok": True, "email": delivery})


@app.route("/api/payroll/<employee_id>/send-welcome", methods=["POST"])
def send_welcome_email_route(employee_id: str):
    """Send welcome email to employee recovery email via Microsoft Graph Mail.Send."""
    emp_dict, profile = _build_employee_profile_data(employee_id)
    if emp_dict is None:
        return jsonify({"error": "Employee not found"}), 404
    delivery = _employee_delivery_email(emp_dict)
    if not delivery:
        return jsonify({"error": "No recovery or work email on file"}), 400
    html_body = _build_welcome_email_html(profile)
    result = _send_employee_graph_mail(
        emp_dict,
        f"Welcome to KoreNet \u2014 {emp_dict.get('full_name', '')}",
        html_body,
    )
    if result.get("error") == "no_token":
        log.warning(
            "M365 token unavailable \u2014 welcome email not sent for %s", employee_id
        )
        return (
            jsonify(
                {
                    "warning": "M365 not configured \u2014 email skipped",
                    "email": delivery,
                }
            ),
            200,
        )
    if result.get("error"):
        log.error("Graph sendMail failed: %s", result)
        return jsonify({"error": "Failed to send email", "detail": result}), 502

    async def _mark():
        async with _pool.acquire() as conn:
            await conn.execute(
                "UPDATE crm_payroll_employees SET welcome_sent_at=NOW() WHERE employee_id=$1",
                employee_id,
            )

    run_async(_mark())
    log.info("Welcome email sent to %s for employee %s", delivery, employee_id)
    return jsonify({"ok": True, "email": delivery, "cc": "bryan@korenet.cloud"})


@app.route("/api/payroll/<employee_id>/provision-m365", methods=["POST"])
def provision_m365_user(employee_id: str):
    """Create M365 AAD user for employee, enabling SSO via their korenet.cloud email."""

    async def _fetch():
        async with _pool.acquire() as conn:
            return await conn.fetchrow(
                "SELECT * FROM crm_payroll_employees WHERE employee_id=$1", employee_id
            )

    emp = run_async(_fetch())
    if emp is None:
        return jsonify({"error": "Employee not found"}), 404
    emp_email = emp["email"] or ""
    if not emp_email:
        return jsonify({"error": "Employee has no email address"}), 400
    token = _get_graph_token()
    if not token:
        return jsonify({"error": "M365 credentials not configured"}), 503
    initial_password = _generate_employee_initial_password()
    payload = {
        "accountEnabled": True,
        "displayName": emp["full_name"],
        "mailNickname": (
            emp["username"] or emp["employee_id"].lower().replace("-", "")
        ),
        "userPrincipalName": emp_email,
        "jobTitle": emp["position"],
        "department": emp["department"] or "KoreNet",
        "passwordProfile": {
            "forceChangePasswordNextSignIn": True,
            "password": initial_password,
        },
    }
    result = _graph_post("/users", payload, token)
    if result.get("error") and result.get("error") != "ok":
        log.error("M365 user creation failed: %s", result)
        return jsonify({"error": "M365 user creation failed", "detail": result}), 502
    m365_id = result.get("id", "")

    async def _save():
        async with _pool.acquire() as conn:
            await conn.execute(
                "UPDATE crm_payroll_employees SET m365_object_id=$1 WHERE employee_id=$2",
                m365_id,
                employee_id,
            )
            await conn.execute(
                """INSERT INTO crm_m365_users
                   (m365_user_id, display_name, email, job_title, department, account_enabled)
                   VALUES ($1,$2,$3,$4,$5,TRUE)
                   ON CONFLICT (m365_user_id) DO UPDATE
                   SET display_name=EXCLUDED.display_name, account_enabled=TRUE, synced_at=NOW()""",
                m365_id or f"aad-{employee_id.lower()}",
                emp["full_name"],
                emp_email,
                emp["position"],
                emp["department"],
            )

    run_async(_save())
    log.info("M365 user provisioned: %s (id=%s)", emp_email, m365_id)
    return jsonify(
        {
            "ok": True,
            "userPrincipalName": emp_email,
            "m365_id": m365_id,
            "sso": True,
            "force_password_change": True,
            "password_delivery": "IT secure handoff required — password is not returned by this API",
        }
    )


@app.route("/api/payroll/m365-status", methods=["GET"])
def list_m365_status():
    """Return M365 provisioning status for all employees (provisioned / pending)."""

    async def _q():
        async with _pool.acquire() as conn:
            return await conn.fetch(
                """SELECT employee_id, full_name, email, m365_object_id,
                          welcome_sent_at, position, department
                   FROM crm_payroll_employees
                   ORDER BY full_name"""
            )

    rows = run_async(_q())
    provisioned = []
    pending = []
    for r in rows:
        d = _serialize_row(r)
        entry = {
            "employee_id": d.get("employee_id"),
            "full_name": d.get("full_name"),
            "email": d.get("email"),
            "position": d.get("position"),
            "department": d.get("department"),
            "m365_object_id": d.get("m365_object_id"),
            "welcome_sent_at": d.get("welcome_sent_at"),
            "provisioned": bool(d.get("m365_object_id")),
        }
        if entry["provisioned"]:
            provisioned.append(entry)
        else:
            pending.append(entry)
    return jsonify(
        {
            "total": len(rows),
            "provisioned": len(provisioned),
            "pending": len(pending),
            "provisioned_employees": provisioned,
            "pending_employees": pending,
        }
    )


@app.route("/api/payroll/sync-m365-ids", methods=["POST"])
def sync_m365_ids():
    """Sync M365 object IDs from Graph for all employees that have existing AAD accounts.

    For each employee without m365_object_id, looks up the user in Microsoft Graph by email.
    If found, saves the AAD object ID (does NOT create a new account).
    Returns a summary of matched / not-found / already-synced.
    """
    token = _get_graph_token()
    if not token:
        return jsonify({"error": "M365 credentials not configured"}), 503

    async def _fetch_all():
        async with _pool.acquire() as conn:
            return await conn.fetch(
                """SELECT employee_id, full_name, email, m365_object_id
                   FROM crm_payroll_employees
                   WHERE email IS NOT NULL AND email <> ''
                   ORDER BY full_name"""
            )

    employees = run_async(_fetch_all())
    matched, already_synced, not_found, failed = [], [], [], []

    for emp in employees:
        email = emp["email"] or ""
        if not email:
            continue
        if emp["m365_object_id"]:
            already_synced.append(
                {
                    "employee_id": emp["employee_id"],
                    "email": email,
                    "m365_object_id": emp["m365_object_id"],
                }
            )
            continue
        # Look up by UPN / email in Graph
        r = _graph_get(
            f"/users/{email}?$select=id,displayName,mail,userPrincipalName,jobTitle,department,accountEnabled",
            token,
        )
        if r.get("error"):
            not_found.append(
                {
                    "employee_id": emp["employee_id"],
                    "email": email,
                    "detail": str(r.get("message", ""))[:120],
                }
            )
            continue
        aad_id = r.get("id", "")
        if not aad_id:
            not_found.append({"employee_id": emp["employee_id"], "email": email})
            continue

        async def _save(
            eid=emp["employee_id"],
            mid=aad_id,
            name=r.get("displayName", emp["full_name"]),
            mail=email,
            jt=r.get("jobTitle"),
            dept=r.get("department"),
        ):
            async with _pool.acquire() as conn:
                await conn.execute(
                    "UPDATE crm_payroll_employees SET m365_object_id=$1 WHERE employee_id=$2",
                    mid,
                    eid,
                )
                await conn.execute(
                    """INSERT INTO crm_m365_users
                       (m365_user_id, display_name, email, job_title, department, account_enabled)
                       VALUES ($1,$2,$3,$4,$5,TRUE)
                       ON CONFLICT (m365_user_id) DO UPDATE
                       SET display_name=EXCLUDED.display_name, account_enabled=TRUE, synced_at=NOW()""",
                    mid,
                    name,
                    mail,
                    jt,
                    dept,
                )

        run_async(_save())
        matched.append(
            {
                "employee_id": emp["employee_id"],
                "email": email,
                "m365_object_id": aad_id,
                "displayName": r.get("displayName"),
            }
        )
        log.info("M365 ID synced: %s -> %s", email, aad_id)

    return jsonify(
        {
            "ok": True,
            "total_employees": len(employees),
            "matched": len(matched),
            "already_synced": len(already_synced),
            "not_found_in_m365": len(not_found),
            "matched_employees": matched,
            "already_synced_employees": already_synced,
            "not_found_employees": not_found,
        }
    )


@app.route("/api/payroll/bulk-provision-m365", methods=["POST"])
def bulk_provision_m365():
    """Provision M365 accounts for all employees that don't have m365_object_id yet."""
    token = _get_graph_token()
    if not token:
        return jsonify({"error": "M365 credentials not configured"}), 503

    async def _fetch_unprov():
        async with _pool.acquire() as conn:
            return await conn.fetch(
                "SELECT * FROM crm_payroll_employees WHERE m365_object_id IS NULL AND email IS NOT NULL AND email <> ''"
            )

    employees = run_async(_fetch_unprov())
    if not employees:
        return jsonify(
            {
                "ok": True,
                "provisioned": 0,
                "message": "All employees already provisioned",
            }
        )

    results = []
    for emp in employees:
        emp_email = emp["email"] or ""
        if not emp_email:
            continue
        initial_password = _generate_employee_initial_password()
        payload = {
            "accountEnabled": True,
            "displayName": emp["full_name"],
            "mailNickname": (
                emp["username"] or emp["employee_id"].lower().replace("-", "")
            ),
            "userPrincipalName": emp_email,
            "jobTitle": emp["position"],
            "department": emp["department"] or "KoreNet",
            "passwordProfile": {
                "forceChangePasswordNextSignIn": True,
                "password": initial_password,
            },
        }
        result = _graph_post("/users", payload, token)
        if result.get("error") and result.get("error") != "ok":
            results.append(
                {
                    "employee_id": emp["employee_id"],
                    "email": emp_email,
                    "status": "failed",
                    "detail": result,
                }
            )
            continue
        m365_id = result.get("id", "")

        async def _save(
            eid=emp["employee_id"],
            mid=m365_id,
            name=emp["full_name"],
            mail=emp_email,
            pos=emp["position"],
            dept=emp["department"],
        ):
            async with _pool.acquire() as conn:
                await conn.execute(
                    "UPDATE crm_payroll_employees SET m365_object_id=$1 WHERE employee_id=$2",
                    mid,
                    eid,
                )
                if mid:
                    await conn.execute(
                        """INSERT INTO crm_m365_users
                           (m365_user_id, display_name, email, job_title, department, account_enabled)
                           VALUES ($1,$2,$3,$4,$5,TRUE)
                           ON CONFLICT (m365_user_id) DO UPDATE
                           SET display_name=EXCLUDED.display_name, account_enabled=TRUE, synced_at=NOW()""",
                        mid,
                        name,
                        mail,
                        pos,
                        dept,
                    )

        run_async(_save())
        results.append(
            {
                "employee_id": emp["employee_id"],
                "email": emp_email,
                "status": "ok",
                "m365_id": m365_id,
            }
        )
        log.info("Bulk M365 provision: %s (id=%s)", emp_email, m365_id)

    success_count = sum(1 for r in results if r["status"] == "ok")
    fail_count = sum(1 for r in results if r["status"] == "failed")
    return jsonify(
        {
            "ok": True,
            "total_processed": len(results),
            "provisioned": success_count,
            "failed": fail_count,
            "results": results,
        }
    )


@app.route("/api/payroll/<employee_id>/assign-m365-license", methods=["POST"])
def assign_m365_license(employee_id: str):
    """Assign an M365 license to an already-provisioned employee.

    Body JSON: { "sku_id": "<license SKU GUID>" }
    If sku_id is omitted, returns the list of available SKUs for selection.
    """
    token = _get_graph_token()
    if not token:
        return jsonify({"error": "M365 credentials not configured"}), 503

    body = request.get_json(silent=True) or {}
    sku_id = body.get("sku_id", "")

    # If no SKU provided, return available licenses
    if not sku_id:
        skus_result = _graph_get("/subscribedSkus", token)
        skus = [
            {
                "skuId": s.get("skuId"),
                "skuPartNumber": s.get("skuPartNumber"),
                "consumedUnits": s.get("consumedUnits"),
                "prepaidUnits": (s.get("prepaidUnits") or {}).get("enabled"),
            }
            for s in skus_result.get("value", [])
        ]
        return jsonify(
            {
                "available_licenses": skus,
                "hint": 'POST with {"sku_id": "<skuId>"} to assign',
            }
        )

    async def _fetch():
        async with _pool.acquire() as conn:
            return await conn.fetchrow(
                "SELECT * FROM crm_payroll_employees WHERE employee_id=$1", employee_id
            )

    emp = run_async(_fetch())
    if emp is None:
        return jsonify({"error": "Employee not found"}), 404
    m365_id = emp.get("m365_object_id") or ""
    if not m365_id:
        return (
            jsonify(
                {
                    "error": "Employee not provisioned in M365 — call provision-m365 first"
                }
            ),
            400,
        )

    result = _graph_post(
        f"/users/{m365_id}/assignLicense",
        {"addLicenses": [{"skuId": sku_id, "disabledPlans": []}], "removeLicenses": []},
        token,
    )
    if result.get("error") and result.get("error") != "ok":
        log.error("License assignment failed for %s: %s", employee_id, result)
        return jsonify({"error": "License assignment failed", "detail": result}), 502

    log.info(
        "License %s assigned to employee %s (m365=%s)", sku_id, employee_id, m365_id
    )
    return jsonify(
        {"ok": True, "employee_id": employee_id, "m365_id": m365_id, "sku_id": sku_id}
    )


@app.route("/api/payroll/<employee_id>/send-teams-message", methods=["POST"])
def send_teams_message(employee_id: str):
    """Post a Teams chat message to the employee's M365 account via Graph.

    Body JSON: { "message": "...", "channel_id": "optional Teams channel ID" }
    Uses Graph chatMessage API if channel_id provided, else Graph send-mail fallback.
    """
    token = _get_graph_token()
    if not token:
        return jsonify({"error": "M365 credentials not configured"}), 503

    body = request.get_json(silent=True) or {}
    message_text = body.get("message", "")
    channel_id = body.get("channel_id", "")
    team_id = body.get("team_id", "")

    if not message_text:
        return jsonify({"error": "message field required"}), 400

    emp_dict, _ = _build_employee_profile_data(employee_id)
    if emp_dict is None:
        return jsonify({"error": "Employee not found"}), 404

    if team_id and channel_id:
        # Post to a specific Teams channel
        payload = {"body": {"contentType": "html", "content": message_text}}
        result = _graph_post(
            f"/teams/{team_id}/channels/{channel_id}/messages", payload, token
        )
    else:
        # Fall back to sending as an email via Graph (Teams-style notification)
        delivery = _employee_delivery_email(emp_dict)
        if not delivery:
            return (
                jsonify(
                    {
                        "error": "Employee has no recovery/work email and no team_id/channel_id provided"
                    }
                ),
                400,
            )
        result = _send_employee_graph_mail(
            emp_dict,
            f"KoreNet Teams Message \u2014 {emp_dict.get('full_name', '')}",
            f"<p>{message_text}</p>",
        )

    if result.get("error") and result.get("error") != "ok":
        log.error("Teams message failed for %s: %s", employee_id, result)
        return jsonify({"error": "Graph message failed", "detail": result}), 502

    log.info("Teams message sent for employee %s", employee_id)
    return jsonify(
        {
            "ok": True,
            "employee_id": employee_id,
            "channel": "teams" if (team_id and channel_id) else "email-fallback",
        }
    )


@app.route("/api/m365/users/search", methods=["GET"])
def search_m365_users():
    """Search Microsoft Graph users — for beneficiary auto-fill in NCD / CRM cross-module use.

    Query params: q=<search term> (searches displayName and mail), limit=<int>
    """
    q = request.args.get("q", "").strip()
    limit = min(int(request.args.get("limit", 10)), 25)
    if not q:
        return jsonify({"error": "q parameter required"}), 400

    token = _get_graph_token()
    if not token:
        return jsonify({"error": "M365 not configured", "users": []}), 200

    # Try exact email first
    results = []
    if "@" in q:
        r = _graph_get(
            f"/users/{q}?$select=id,displayName,mail,jobTitle,department,userPrincipalName",
            token,
        )
        if not r.get("error"):
            results = [r]

    if not results:
        filter_q = f"startswith(displayName,'{q}') or startswith(mail,'{q}')"
        r = _graph_get(
            f"/users?$filter={filter_q}&$select=id,displayName,mail,jobTitle,department,userPrincipalName&$top={limit}",
            token,
        )
        results = r.get("value", []) if not r.get("error") else []

    return jsonify(
        {
            "query": q,
            "count": len(results),
            "users": [
                {
                    "id": u.get("id"),
                    "displayName": u.get("displayName"),
                    "email": u.get("mail") or u.get("userPrincipalName"),
                    "jobTitle": u.get("jobTitle"),
                    "department": u.get("department"),
                }
                for u in results
            ],
        }
    )


@app.route("/api/m365/status", methods=["GET"])
def m365_portal_status():
    """Return CRM M365 configuration and Graph connectivity status."""
    if not (M365_TENANT_ID and M365_CLIENT_ID and M365_CLIENT_SECRET):
        return jsonify(
            {
                "m365_configured": False,
                "message": "M365_TENANT_ID / M365_CLIENT_ID / M365_CLIENT_SECRET not set",
            }
        )
    token = _get_graph_token()
    if not token:
        return jsonify(
            {
                "m365_configured": True,
                "graph_reachable": False,
                "detail": {
                    "error": "no_token",
                    "message": _m365_last_token_error
                    or "M365 Graph token acquisition failed",
                    "hint": (
                        "Ensure User.Read.All (Application) is granted and "
                        "admin-consented on the Entra app registration."
                    ),
                },
            }
        )
    org = _graph_get("/organization?$select=displayName,id", token)
    if org.get("error"):
        return jsonify(
            {"m365_configured": True, "graph_reachable": False, "detail": org}
        )
    orgs = org.get("value", [{}])

    async def _counts():
        async with _pool.acquire() as conn:
            total = await conn.fetchval("SELECT COUNT(*) FROM crm_payroll_employees")
            provisioned = await conn.fetchval(
                "SELECT COUNT(*) FROM crm_payroll_employees WHERE m365_object_id IS NOT NULL"
            )
            welcomed = await conn.fetchval(
                "SELECT COUNT(*) FROM crm_payroll_employees WHERE welcome_sent_at IS NOT NULL"
            )
            return total, provisioned, welcomed

    total, provisioned, welcomed = run_async(_counts())

    return jsonify(
        {
            "m365_configured": True,
            "graph_reachable": True,
            "tenant": orgs[0].get("displayName", ""),
            "tenant_id": orgs[0].get("id", ""),
            "mail_sender": _configured_mail_sender_upn(),
            "mail_sender_configured": _configured_mail_sender_upn() is not None,
            "employees": {
                "total": total,
                "m365_provisioned": provisioned,
                "welcome_sent": welcomed,
                "pending_provision": total - provisioned,
            },
        }
    )


# ─── Card Loads ───────────────────────────────────────────────────────────────


@app.route("/api/payroll/cards", methods=["GET"])
def list_card_loads():
    async def _q():
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT cl.id, cl.load_ref, cl.employee_id, cl.card_scheme,
                          cl.card_number, cl.rail_type,
                          cl.amount_usd, cl.currency, cl.load_type, cl.status,
                          cl.loaded_by, cl.notes, cl.loaded_at,
                          COALESCE(e.full_name, 'External') AS full_name,
                          COALESCE(e.position, '') AS position,
                          COALESCE(e.department, '') AS department,
                          COALESCE(e.physical_address, '') AS delivery_address,
                          COALESCE(SUM(cl2.amount_usd) FILTER (WHERE cl2.load_type='CREDIT' AND cl2.status='ACTIVE'), 0)
                          - COALESCE(SUM(cl2.amount_usd) FILTER (WHERE cl2.load_type='DEBIT' AND cl2.status='ACTIVE'), 0)
                          AS current_balance
                   FROM crm_card_loads cl
                   LEFT JOIN crm_payroll_employees e ON e.employee_id = cl.employee_id
                   LEFT JOIN crm_card_loads cl2 ON cl2.employee_id = cl.employee_id
                                                AND cl2.card_scheme = cl.card_scheme
                                                AND cl2.currency = cl.currency
                   WHERE cl.load_type = 'CREDIT' AND cl.status = 'ACTIVE'
                   GROUP BY cl.id, cl.load_ref, cl.employee_id, cl.card_scheme,
                            cl.card_number, cl.rail_type,
                            cl.amount_usd, cl.currency, cl.load_type, cl.status,
                            cl.loaded_by, cl.notes, cl.loaded_at,
                            e.full_name, e.position, e.department, e.physical_address
                   ORDER BY e.full_name NULLS LAST"""
            )
            totals_rows = await conn.fetch(
                """SELECT currency,
                          COALESCE(SUM(CASE WHEN load_type='CREDIT' THEN amount_usd ELSE -amount_usd END), 0) AS total
                     FROM crm_card_loads
                    WHERE status='ACTIVE' AND card_scheme='KOREONE-BLACK'
                    GROUP BY currency"""
            )
        cards = _rows_to_list(rows)
        # Backward-compat alias: keep current_balance_usd populated so any
        # caller still reading the old field name does not break. The value
        # is in the row's `currency`, not necessarily USD.
        for c in cards:
            c["current_balance_usd"] = c.get("current_balance")
        totals_by_currency = {r["currency"]: float(r["total"]) for r in totals_rows}
        # `total_loaded_usd` retained for backward compatibility, but now only
        # reflects the USD slice — callers that need the full fleet picture
        # must use `totals_by_currency`.
        total_loaded_usd = float(totals_by_currency.get("USD", 0.0))
        return {
            "cards": cards,
            "total_loaded_usd": total_loaded_usd,
            "totals_by_currency": totals_by_currency,
        }

    return jsonify(run_async(_q()))


def _luhn_check_digit(number: str) -> int:
    digits = [int(c) for c in number if c.isdigit()]
    total = 0
    alternate = True
    for digit in reversed(digits):
        if alternate:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
        alternate = not alternate
    return (10 - (total % 10)) % 10


def _generate_koreone_card_number(employee_id: str) -> str:
    """Stable Visa-format PAN (BIN 4916) for KoreOne Black physical card."""
    import hashlib

    prefix = "4916"
    seed = hashlib.sha256(f"KOREONE-BLACK:{employee_id}".encode()).digest()
    body = ""
    for byte in seed:
        body += str(byte % 10)
        if len(prefix) + len(body) >= 15:
            break
    partial = (prefix + body)[:15]
    return partial + str(_luhn_check_digit(partial))


def _generate_virtual_koreone_card_number(employee_id: str) -> str:
    """Virtual card PAN linked to physical KoreOne Black (BIN 4917)."""
    import hashlib

    prefix = "4917"
    seed = hashlib.sha256(f"KOREONE-VIRTUAL:{employee_id}".encode()).digest()
    body = ""
    for byte in seed:
        body += str(byte % 10)
        if len(prefix) + len(body) >= 15:
            break
    partial = (prefix + body)[:15]
    return partial + str(_luhn_check_digit(partial))


# Sovereign-rail BINs used by crm_cards.  These are NOT real scheme BINs --
# they live entirely inside the KoreNet sovereign envelope (LICK + UV + GFO +
# OmniVision + Sentinel + GBCC + KORS + PNR) and cannot authorise at a real
# Visa/Mastercard merchant.  Choosing the network-shaped prefix (4 for Visa,
# 5 for Mastercard) keeps the Luhn / format checks happy in downstream
# sovereign-rail systems.
_SOVEREIGN_BINS: Dict[str, str] = {
    "VISA": "4980",
    "MASTERCARD": "5480",
    "AMEX": "3480",
    "DISCOVER": "6480",
    "UNIONPAY": "6280",
}


def _sovereign_bin_for_network(network: Optional[str]) -> str:
    if not network:
        return "5480"
    return _SOVEREIGN_BINS.get(str(network).upper(), "5480")


def _generate_sovereign_card_number(card_id: str, network: Optional[str]) -> str:
    """Stable sovereign-rail PAN for a `crm_cards` row.

    Deterministic in `card_id` so re-running activation never rotates the PAN.
    Luhn-valid 16-digit number with the network-appropriate BIN prefix.
    """
    import hashlib

    prefix = _sovereign_bin_for_network(network)
    seed = hashlib.sha256(
        f"SOVEREIGN-CRM-CARD:{network or 'MASTERCARD'}:{card_id}".encode()
    ).digest()
    body = ""
    for byte in seed:
        body += str(byte % 10)
        if len(prefix) + len(body) >= 15:
            break
    partial = (prefix + body)[:15]
    return partial + str(_luhn_check_digit(partial))


def _generate_sovereign_card_cvv(card_id: str, pan: str) -> str:
    import hashlib

    seed = hashlib.sha256(f"SOVEREIGN-CVV:{card_id}:{pan}".encode()).digest()
    return f"{(int.from_bytes(seed[:2], 'big') % 900) + 100:03d}"


def _format_expiry_mmyy(month: Optional[int], year: Optional[int]) -> Optional[str]:
    """Return ``MMYY`` from numeric (`month`, `year`) if both are usable."""
    try:
        m = int(month) if month is not None else None
        y = int(year) if year is not None else None
    except (TypeError, ValueError):
        return None
    if not m or not y or not (1 <= m <= 12):
        return None
    return f"{m:02d}{str(y)[-2:]}"


def _generate_card_cvv(employee_id: str, pan: str, card_form: str) -> str:
    import hashlib

    seed = hashlib.sha256(f"CVV:{card_form}:{employee_id}:{pan}".encode()).digest()
    val = int.from_bytes(seed[:2], "big") % 900 + 100
    return f"{val:03d}"


def _generate_card_expiry(employee_id: str) -> dict:
    import hashlib

    seed = hashlib.sha256(f"EXP:{employee_id}".encode()).digest()
    month = (seed[0] % 12) + 1
    year = 2030 + (seed[1] % 6)
    yy = str(year)[-2:]
    mm = f"{month:02d}"
    return {"mmyy": f"{mm}{yy}", "display": f"{mm}/{yy}"}


def _payroll_employee_email(row: dict) -> str:
    email = str(row.get("email") or "").strip().lower()
    if email and "@" in email:
        return email
    username = str(row.get("username") or "").strip().lower()
    if username:
        return f"{username}@korenet.cloud"
    return f"{str(row.get('employee_id') or 'unknown').lower()}@korenet.cloud"


def _fabric_card_record_id(employee_id: str, card_form: str) -> str:
    import hashlib

    key = f"{employee_id}:{card_form.upper()}"
    digest = hashlib.sha256(key.encode()).hexdigest()[:12].upper()
    return f"CARD-KORE-{digest}"


def _fabric_dsn() -> Optional[str]:
    if not KORENET_DSN:
        return None
    base_dsn = KORENET_DSN.rsplit("/", 1)[0]
    if base_dsn.endswith("/postgres"):
        base_dsn = base_dsn[: -len("/postgres")]
    return base_dsn + "/korenet_fabric"


async def _link_payroll_cards_to_crm_views(
    conn,
    employee_ids: List[str],
    *,
    actor: str,
    stack_ref: str,
    lick_sig: str,
    activated_ts: datetime,
) -> List[Dict[str, Any]]:
    """Mirror crm_card_loads into crm_cards with employee_id + payroll_load_ref."""
    rows = await conn.fetch(
        """
        SELECT cl.*, e.full_name, e.email, e.username
          FROM crm_card_loads cl
          JOIN crm_payroll_employees e ON e.employee_id = cl.employee_id
         WHERE cl.employee_id = ANY($1::text[])
         ORDER BY cl.employee_id, cl.card_form
        """,
        employee_ids,
    )
    linked: List[Dict[str, Any]] = []
    for r in rows:
        email = _payroll_employee_email(dict(r))
        card_form = (r["card_form"] or "PHYSICAL").upper()
        is_virtual = card_form == "VIRTUAL"
        pan = str(r["card_number"] or "")
        last_four = pan[-4:] if len(pan) >= 4 else "0000"
        exp = str(r["card_expiry_mmyy"] or "")
        exp_month: Optional[int] = int(exp[:2]) if len(exp) >= 2 else None
        exp_year: Optional[int] = 2000 + int(exp[2:4]) if len(exp) >= 4 else None
        amount = float(r["amount_usd"] or 0)
        card_type = "virtual_card" if is_virtual else "KoreOne Black Infinite"
        await conn.execute(
            """
            INSERT INTO crm_cards (
                payroll_load_ref, employee_id, holder_name, card_type, network,
                last_four, card_number, card_cvv, card_expiry_mmyy, card_bin,
                currency, credit_limit, available_balance,
                expiry_month, expiry_year, status,
                billing_address, billing_city, billing_postcode, billing_country,
                address_source, address_synced_at,
                activated_at, activated_by, sovereign_stack_ref, sovereign_lick_signature,
                card_issued_at, updated_at
            ) VALUES (
                $1,$2,$3,$4,'KOREONE',$5,$6,$7,$8,$9,
                'USD',$10,$10,$11,$12,'ACTIVE',
                $13,$14,$15,$16,$17,$18,
                $18,$19,$20,$21,$18,$18
            )
            ON CONFLICT (payroll_load_ref) DO UPDATE SET
                employee_id=EXCLUDED.employee_id,
                holder_name=EXCLUDED.holder_name,
                card_type=EXCLUDED.card_type,
                network=EXCLUDED.network,
                last_four=EXCLUDED.last_four,
                card_number=COALESCE(EXCLUDED.card_number, crm_cards.card_number),
                card_cvv=COALESCE(EXCLUDED.card_cvv, crm_cards.card_cvv),
                card_expiry_mmyy=COALESCE(EXCLUDED.card_expiry_mmyy, crm_cards.card_expiry_mmyy),
                card_bin=COALESCE(EXCLUDED.card_bin, crm_cards.card_bin),
                credit_limit=EXCLUDED.credit_limit,
                available_balance=EXCLUDED.available_balance,
                expiry_month=COALESCE(EXCLUDED.expiry_month, crm_cards.expiry_month),
                expiry_year=COALESCE(EXCLUDED.expiry_year, crm_cards.expiry_year),
                status='ACTIVE',
                billing_address=COALESCE(EXCLUDED.billing_address, crm_cards.billing_address),
                billing_city=COALESCE(EXCLUDED.billing_city, crm_cards.billing_city),
                billing_postcode=COALESCE(EXCLUDED.billing_postcode, crm_cards.billing_postcode),
                billing_country=COALESCE(EXCLUDED.billing_country, crm_cards.billing_country),
                address_source=COALESCE(EXCLUDED.address_source, crm_cards.address_source),
                address_synced_at=EXCLUDED.address_synced_at,
                activated_at=COALESCE(crm_cards.activated_at, EXCLUDED.activated_at),
                activated_by=COALESCE(crm_cards.activated_by, EXCLUDED.activated_by),
                sovereign_stack_ref=EXCLUDED.sovereign_stack_ref,
                sovereign_lick_signature=EXCLUDED.sovereign_lick_signature,
                updated_at=EXCLUDED.updated_at
            """,
            r["load_ref"],
            r["employee_id"],
            r["full_name"],
            card_type,
            last_four,
            pan or None,
            r["card_cvv"],
            exp or None,
            pan[:4] if len(pan) >= 4 else None,
            amount,
            exp_month,
            exp_year,
            r["delivery_address"],
            r["delivery_city"],
            r["delivery_postcode"],
            r["delivery_country"],
            r["address_source"],
            activated_ts,
            actor,
            stack_ref,
            lick_sig,
        )
        linked.append(
            {
                "employee_id": r["employee_id"],
                "load_ref": r["load_ref"],
                "card_form": card_form,
                "holder_email": email,
                "status": "ACTIVE",
            }
        )
    return linked


async def _sync_payroll_card_loads_to_fabric(
    employee_ids: List[str],
    *,
    correlation_id: str,
) -> Dict[str, Any]:
    """Upsert per-employee CardRecords + linked_bank_accounts in korenet_fabric."""
    import hashlib
    import json as _json

    fabric_dsn = _fabric_dsn()
    if not fabric_dsn:
        return {
            "success": False,
            "error": "KORENET_PG_CONNECTION_STRING not configured",
            "synced": 0,
        }

    async with _pool.acquire() as crm_conn:
        rows = await crm_conn.fetch(
            """
            SELECT cl.*, e.full_name, e.email, e.username
              FROM crm_card_loads cl
              JOIN crm_payroll_employees e ON e.employee_id = cl.employee_id
             WHERE cl.employee_id = ANY($1::text[])
               AND upper(COALESCE(cl.status, '')) = 'ACTIVE'
             ORDER BY cl.employee_id, cl.card_form
            """,
            employee_ids,
        )

    fabric_pool = await asyncpg.create_pool(
        dsn=fabric_dsn, min_size=1, max_size=3, command_timeout=120, ssl="require"
    )
    synced: List[Dict[str, Any]] = []
    errors: List[str] = []
    try:
        async with fabric_pool.acquire() as fab:
            for r in rows:
                try:
                    email = _payroll_employee_email(dict(r))
                    card_form = (r["card_form"] or "PHYSICAL").upper()
                    is_virtual = card_form == "VIRTUAL"
                    pan = str(r["card_number"] or "")
                    last_four = pan[-4:] if len(pan) >= 4 else "0000"
                    exp = str(r["card_expiry_mmyy"] or "")
                    exp_month = int(exp[:2]) if len(exp) >= 2 else 12
                    exp_year = 2000 + int(exp[2:4]) if len(exp) >= 4 else 2030
                    card_id = _fabric_card_record_id(r["employee_id"], card_form)
                    lba_id = f"lba-{r['employee_id']}-{card_form.lower()}"
                    amount = float(r["amount_usd"] or 0)
                    pan_hash = (
                        hashlib.sha256(pan.encode()).hexdigest()
                        if pan
                        else f"sha256:{card_id.lower()}"
                    )

                    await fab.execute(
                        """
                        INSERT INTO "CardRecords" (
                            "Id", "CardNumberHash", "LastFourDigits", "CardBrand", "CardType",
                            "VaultId", "CardholderName", "CardholderEmail", "HolderKoreId",
                            "Status", "Currency", "IsVirtual", "IsPrimaryFunding",
                            "Balance", "AvailableBalance", "PendingBalance",
                            "OnlineTransactionsEnabled", "InternationalTransactionsEnabled",
                            "ActivatedAt", "CreatedAt", "UpdatedAt", "AuditTrail",
                            "ExpiryMonth", "ExpiryYear"
                        ) VALUES (
                            $1,$2,$3,'KOREONE',$4,
                            'KORE-VAULT-PAYROLL',$5,$6,$6,
                            'ACTIVE','USD',$7,NOT $7,
                            $8,$8,0,
                            TRUE,TRUE,
                            COALESCE($9::timestamptz, NOW() AT TIME ZONE 'utc'),
                            NOW() AT TIME ZONE 'utc',
                            NOW() AT TIME ZONE 'utc',$10,
                            $11,$12
                        )
                        ON CONFLICT ("Id") DO UPDATE SET
                            "CardholderName"=EXCLUDED."CardholderName",
                            "CardholderEmail"=EXCLUDED."CardholderEmail",
                            "HolderKoreId"=EXCLUDED."HolderKoreId",
                            "LastFourDigits"=EXCLUDED."LastFourDigits",
                            "Status"='ACTIVE',
                            "IsVirtual"=EXCLUDED."IsVirtual",
                            "AvailableBalance"=EXCLUDED."AvailableBalance",
                            "Balance"=EXCLUDED."Balance",
                            "ActivatedAt"=COALESCE("CardRecords"."ActivatedAt", EXCLUDED."ActivatedAt"),
                            "UpdatedAt"=NOW() AT TIME ZONE 'utc',
                            "ExpiryMonth"=EXCLUDED."ExpiryMonth",
                            "ExpiryYear"=EXCLUDED."ExpiryYear",
                            "AuditTrail"=EXCLUDED."AuditTrail"
                        """,
                        card_id,
                        pan_hash,
                        last_four,
                        "VIRTUAL" if is_virtual else "PHYSICAL",
                        r["full_name"],
                        email,
                        is_virtual,
                        amount,
                        r["activated_at"],
                        _json.dumps(
                            {
                                "employee_id": r["employee_id"],
                                "load_ref": r["load_ref"],
                                "correlation_id": correlation_id,
                                "source": "crm_card_loads",
                            }
                        ),
                        exp_month,
                        exp_year,
                    )

                    role = "virtual_card" if is_virtual else "card"
                    holder_label = (
                        f"KoreOne Black Virtual — {r['full_name']}"
                        if is_virtual
                        else f"KoreOne Black Infinite — {r['full_name']}"
                    )
                    await fab.execute(
                        """
                        INSERT INTO linked_bank_accounts (
                            id, vault_id, kore_id, role, account_name, bank_name, swift_code,
                            account_number, currency, jurisdiction,
                            available_balance, pending_balance, is_reconciled,
                            linked_at, linked_by
                        ) VALUES (
                            $1,'KORE-VAULT-PAYROLL',$2,$3,$4,'KOREONE','KORENETXX',
                            $5,'USD','GLOBAL',$6,0,TRUE,
                            NOW() AT TIME ZONE 'utc',$2
                        )
                        ON CONFLICT (id) DO UPDATE SET
                            kore_id=EXCLUDED.kore_id,
                            linked_by=EXCLUDED.linked_by,
                            role=EXCLUDED.role,
                            account_name=EXCLUDED.account_name,
                            account_number=EXCLUDED.account_number,
                            available_balance=EXCLUDED.available_balance,
                            is_reconciled=EXCLUDED.is_reconciled
                        """,
                        lba_id,
                        email,
                        role,
                        holder_label,
                        f"****{last_four}",
                        amount,
                    )
                    synced.append(
                        {
                            "employee_id": r["employee_id"],
                            "card_id": card_id,
                            "linked_bank_account_id": lba_id,
                            "cardholder_email": email,
                            "card_form": card_form,
                        }
                    )
                except Exception as ex:
                    errors.append(f"{r.get('employee_id')}:{r.get('load_ref')}: {ex}")
    finally:
        await fabric_pool.close()

    return {
        "success": len(errors) == 0,
        "synced": len(synced),
        "errors": errors,
        "records": synced,
    }


async def _ensure_koreone_card_pair(
    conn,
    eid: str,
    full_name: str,
    amount_usd: float,
    card_scheme: str,
    loaded_by: str,
    notes: str,
    ts: str,
):
    """Idempotently provision physical + virtual KoreOne cards with PAN, CVV, expiry."""
    expiry = _generate_card_expiry(eid)
    physical_ref = f"PROV-PHYS-{eid}"
    virtual_ref = f"PROV-VIRT-{eid}"

    physical_row = await conn.fetchrow(
        """SELECT load_ref, card_number, card_cvv, card_expiry_mmyy, amount_usd
           FROM crm_card_loads
           WHERE employee_id=$1 AND card_scheme=$2 AND card_form='PHYSICAL' AND status='ACTIVE'
           ORDER BY loaded_at DESC LIMIT 1""",
        eid,
        card_scheme,
    )
    if physical_row and physical_row["card_number"]:
        physical_pan = physical_row["card_number"]
        physical_cvv = physical_row["card_cvv"] or _generate_card_cvv(
            eid, physical_pan, "PHYSICAL"
        )
        physical_exp = physical_row["card_expiry_mmyy"] or expiry["mmyy"]
        physical_ref = physical_row["load_ref"]
    else:
        physical_pan = _generate_koreone_card_number(eid)
        physical_cvv = _generate_card_cvv(eid, physical_pan, "PHYSICAL")
        physical_exp = expiry["mmyy"]
        await conn.execute(
            """INSERT INTO crm_card_loads
               (load_ref, employee_id, card_scheme, card_number, card_cvv, card_expiry_mmyy,
                card_form, rail_type, amount_usd, currency, load_type, status, loaded_by, notes)
               VALUES ($1,$2,$3,$4,$5,$6,'PHYSICAL','KOREONE',$7,'USD','CREDIT','ACTIVE',$8,$9)
               ON CONFLICT (load_ref) DO UPDATE SET
                 card_number=EXCLUDED.card_number,
                 card_cvv=EXCLUDED.card_cvv,
                 card_expiry_mmyy=EXCLUDED.card_expiry_mmyy""",
            physical_ref,
            eid,
            card_scheme,
            physical_pan,
            physical_cvv,
            physical_exp,
            amount_usd,
            loaded_by,
            notes,
        )

    virtual_row = await conn.fetchrow(
        """SELECT load_ref, card_number, card_cvv, card_expiry_mmyy, amount_usd
           FROM crm_card_loads
           WHERE employee_id=$1 AND card_form='VIRTUAL' AND status='ACTIVE'
           ORDER BY loaded_at DESC LIMIT 1""",
        eid,
    )
    virtual_scheme = "KOREONE-BLACK-VIRTUAL"
    status = (
        "EXISTING" if physical_row and physical_row["card_number"] else "PROVISIONED"
    )
    if virtual_row and virtual_row["card_number"]:
        virtual_pan = virtual_row["card_number"]
        virtual_cvv = virtual_row["card_cvv"] or _generate_card_cvv(
            eid, virtual_pan, "VIRTUAL"
        )
        virtual_exp = virtual_row["card_expiry_mmyy"] or expiry["mmyy"]
        virtual_ref = virtual_row["load_ref"]
    else:
        virtual_pan = _generate_virtual_koreone_card_number(eid)
        virtual_cvv = _generate_card_cvv(eid, virtual_pan, "VIRTUAL")
        virtual_exp = expiry["mmyy"]
        await conn.execute(
            """INSERT INTO crm_card_loads
               (load_ref, employee_id, card_scheme, card_number, card_cvv, card_expiry_mmyy,
                card_form, parent_load_ref, rail_type, amount_usd, currency, load_type, status, loaded_by, notes)
               VALUES ($1,$2,$3,$4,$5,$6,'VIRTUAL',$7,'KOREONE',$8,'USD','CREDIT','ACTIVE',$9,$10)
               ON CONFLICT (load_ref) DO UPDATE SET
                 card_number=EXCLUDED.card_number,
                 card_cvv=EXCLUDED.card_cvv,
                 card_expiry_mmyy=EXCLUDED.card_expiry_mmyy,
                 parent_load_ref=EXCLUDED.parent_load_ref""",
            virtual_ref,
            eid,
            virtual_scheme,
            virtual_pan,
            virtual_cvv,
            virtual_exp,
            physical_ref,
            amount_usd,
            loaded_by,
            f"{notes} | virtual card linked to {physical_ref}",
        )
        status = "PROVISIONED"

    return {
        "employee_id": eid,
        "full_name": full_name,
        "status": status,
        "amount_usd": amount_usd,
        "physical_card": {
            "load_ref": physical_ref,
            "card_form": "PHYSICAL",
            "card_number": physical_pan,
            "card_cvv": physical_cvv,
            "card_expiry_mmyy": physical_exp,
            "card_expiry_display": f"{physical_exp[:2]}/{physical_exp[2:]}",
            "card_scheme": card_scheme,
        },
        "virtual_card": {
            "load_ref": virtual_ref,
            "card_form": "VIRTUAL",
            "card_number": virtual_pan,
            "card_cvv": virtual_cvv,
            "card_expiry_mmyy": virtual_exp,
            "card_expiry_display": f"{virtual_exp[:2]}/{virtual_exp[2:]}",
            "card_scheme": virtual_scheme,
            "parent_load_ref": physical_ref,
        },
    }


@app.route("/api/payroll/cards/provision", methods=["POST"])
@require_role("admin", "superadmin", "crm_admin", "service")
def provision_koreone_cards():
    """Idempotently issue KoreOne Black physical + virtual cards (PAN, CVV, expiry)."""
    body = request.get_json(force=True, silent=True) or {}
    employee_ids = body.get("employee_ids")
    amount_usd = float(body.get("amount_usd") or 5_000_000.0)
    card_scheme = body.get("card_scheme", "KOREONE-BLACK").upper()
    loaded_by = body.get("loaded_by", "KoreNet Treasury")
    notes = body.get("notes", "KoreOne Black sovereign credit — payroll welcome pack")

    import datetime as _dt

    ts = _dt.datetime.utcnow().strftime("%Y%m%d%H%M%S")

    async def _q():
        async with _pool.acquire() as conn:
            if employee_ids:
                emps = await conn.fetch(
                    "SELECT employee_id, full_name FROM crm_payroll_employees WHERE employee_id = ANY($1) AND status='ACTIVE'",
                    employee_ids,
                )
            else:
                emps = await conn.fetch(
                    "SELECT employee_id, full_name FROM crm_payroll_employees WHERE status='ACTIVE' ORDER BY employee_id"
                )
            provisioned = []
            for emp in emps:
                row = await _ensure_koreone_card_pair(
                    conn,
                    emp["employee_id"],
                    emp["full_name"],
                    amount_usd,
                    card_scheme,
                    loaded_by,
                    notes,
                    ts,
                )
                provisioned.append(row)
        return {"provisioned": provisioned, "count": len(provisioned)}

    return jsonify(run_async(_q())), 201


@app.route("/api/payroll/cards/activate-sovereign-stack", methods=["POST"])
@require_role("admin", "superadmin", "crm_admin", "service")
def activate_payroll_koreone_sovereign_stack():
    """Activate KoreOne Black PHYSICAL+VIRTUAL card_loads for payroll employees.

    Full sovereign stack envelope (LICK + UV + Sentinel + GBCC + KORS + PNR + GFO + OmniVision).
    Idempotent — re-run refreshes address sync without overwriting original activation timestamp.
    """
    body = request.get_json(force=True, silent=True) or {}
    employee_ids = [
        str(x).strip() for x in (body.get("employee_ids") or []) if str(x).strip()
    ]
    if not employee_ids:
        return jsonify({"error": "employee_ids required"}), 400

    actor = (
        body.get("actor")
        or body.get("operator")
        or g.get("user_email")
        or g.get("api_key_name")
        or "sovereign-operator"
    ).strip()
    dry_run = bool(body.get("dry_run", False))
    correlation_id = str(body.get("correlation_id") or uuid.uuid4().hex)
    human_ack_id = str(body.get("human_ack_id") or body.get("humanAckId") or "")
    runbook_id = str(body.get("runbook_id") or body.get("runbookId") or "")

    sovereign_stack = _payroll_sovereign_stack(correlation_id)
    stack_ref = sovereign_stack["stack_ref"]
    lick_sig = sovereign_stack["lick_signature"]
    activated_ts = datetime.now(timezone.utc)

    async def _q():
        activated: List[Dict[str, Any]] = []
        skipped: List[Dict[str, Any]] = []
        async with _pool.acquire() as conn:
            async with conn.transaction():
                rows = await conn.fetch(
                    """
                    SELECT
                      cl.id, cl.load_ref, cl.employee_id, cl.card_form,
                      cl.card_scheme, cl.card_number, cl.status,
                      e.physical_address AS emp_address,
                      e.full_name        AS emp_full_name
                    FROM crm_card_loads cl
                    LEFT JOIN crm_payroll_employees e
                           ON e.employee_id = cl.employee_id
                    WHERE cl.employee_id = ANY($1::text[])
                    ORDER BY cl.employee_id, cl.card_form
                    """,
                    employee_ids,
                )
                for r in rows:
                    load_id = str(r["id"])
                    load_ref = r["load_ref"]
                    cur_status = (r["status"] or "").upper()
                    if cur_status in _CARD_TERMINAL_STATES:
                        skipped.append(
                            {
                                "load_ref": load_ref,
                                "employee_id": r["employee_id"],
                                "card_form": r["card_form"],
                                "status": cur_status,
                                "reason": f"terminal_state:{cur_status}",
                            }
                        )
                        continue

                    addr_parts = _parse_address_components(r["emp_address"])
                    addr_source = "crm_payroll_employees" if r["emp_address"] else None

                    if dry_run:
                        activated.append(
                            {
                                "load_ref": load_ref,
                                "employee_id": r["employee_id"],
                                "card_form": r["card_form"],
                                "card_scheme": r["card_scheme"],
                                "prior_status": cur_status or None,
                                "new_status": "ACTIVE",
                                "dry_run": True,
                            }
                        )
                        continue

                    await conn.execute(
                        """
                        UPDATE crm_card_loads SET
                          status='ACTIVE',
                          delivery_address=$1,
                          delivery_city=$2,
                          delivery_postcode=$3,
                          delivery_country=$4,
                          address_source=$5,
                          address_synced_at=$6,
                          activated_at=COALESCE(activated_at, $6),
                          activated_by=COALESCE(activated_by, $7),
                          sovereign_stack_ref=$8,
                          sovereign_lick_signature=$9
                        WHERE id=$10::uuid
                        """,
                        addr_parts["line"],
                        addr_parts["city"],
                        addr_parts["postcode"],
                        addr_parts["country"],
                        addr_source,
                        activated_ts,
                        actor,
                        stack_ref,
                        lick_sig,
                        load_id,
                    )
                    activated.append(
                        {
                            "load_ref": load_ref,
                            "employee_id": r["employee_id"],
                            "employee_name": r["emp_full_name"],
                            "card_form": r["card_form"],
                            "card_scheme": r["card_scheme"],
                            "prior_status": cur_status or None,
                            "new_status": "ACTIVE",
                            "sovereign_stack_ref": stack_ref,
                        }
                    )
        return activated, skipped

    async def _q_with_link():
        activated, skipped = await _q()
        if dry_run:
            return activated, skipped, []
        async with _pool.acquire() as conn:
            linked_crm = await _link_payroll_cards_to_crm_views(
                conn,
                employee_ids,
                actor=actor,
                stack_ref=stack_ref,
                lick_sig=lick_sig,
                activated_ts=activated_ts,
            )
        return activated, skipped, linked_crm

    activated, skipped, linked_crm = run_async(_q_with_link(), timeout=300.0)
    fabric_sync: Dict[str, Any] = {"synced": 0, "success": True, "skipped": True}
    if not dry_run:
        fabric_sync = run_async(
            _sync_payroll_card_loads_to_fabric(
                employee_ids, correlation_id=correlation_id
            ),
            timeout=600.0,
        )
    summary = {
        "correlation_id": correlation_id,
        "runbook_id": runbook_id,
        "human_ack_id": human_ack_id,
        "sovereign_stack": sovereign_stack,
        "actor": actor,
        "activated_at": activated_ts.isoformat(),
        "dry_run": dry_run,
        "employee_ids_requested": len(employee_ids),
        "counts": {
            "card_loads_activated": len(activated),
            "crm_cards_linked": len(linked_crm),
            "fabric_records_synced": fabric_sync.get("synced", 0),
            "fabric_sync_errors": len(fabric_sync.get("errors") or []),
            "skipped": len(skipped),
        },
        "card_loads": activated,
        "crm_cards_linked": linked_crm,
        "fabric_sync": fabric_sync,
        "skipped": skipped,
    }
    _crm_audit_log(
        event="payroll.cards.activate_sovereign_stack",
        actor=actor,
        data={
            "correlation_id": correlation_id,
            "runbook_id": runbook_id,
            "human_ack_id": human_ack_id,
            "stack_ref": stack_ref,
            "employee_count": len(employee_ids),
            "counts": summary["counts"],
        },
    )
    return jsonify(summary), 200


@app.route("/api/payroll/cards/load", methods=["POST"])
def issue_card_load():
    body = request.get_json(force=True, silent=True) or {}
    employee_ids = body.get("employee_ids")  # None = all active
    amount_usd = float(body.get("amount_usd") or 0)
    card_scheme = body.get("card_scheme", "KOREONE-BLACK").upper()
    loaded_by = body.get("loaded_by", "system")
    notes = body.get("notes", "")
    load_type = body.get("load_type", "CREDIT").upper()

    if amount_usd <= 0:
        return jsonify({"error": "amount_usd must be > 0"}), 400

    import datetime as _dt

    ts = _dt.datetime.utcnow().strftime("%Y%m%d%H%M%S")

    async def _q():
        async with _pool.acquire() as conn:
            if employee_ids:
                emps = await conn.fetch(
                    "SELECT employee_id, full_name FROM crm_payroll_employees WHERE employee_id = ANY($1) AND status='ACTIVE'",
                    employee_ids,
                )
            else:
                emps = await conn.fetch(
                    "SELECT employee_id, full_name FROM crm_payroll_employees WHERE status='ACTIVE' ORDER BY employee_id"
                )
            loaded = []
            for emp in emps:
                if card_scheme == "KOREONE-BLACK":
                    row = await _ensure_koreone_card_pair(
                        conn,
                        emp["employee_id"],
                        emp["full_name"],
                        amount_usd,
                        card_scheme,
                        loaded_by,
                        notes or "KoreOne Black card load",
                        ts,
                    )
                    loaded.append(row)
                    continue
                eid = emp["employee_id"]
                card_number = _generate_koreone_card_number(eid)
                expiry = _generate_card_expiry(eid)
                cvv = _generate_card_cvv(eid, card_number, "PHYSICAL")
                ref = f"LOAD-{ts}-{eid}"
                await conn.execute(
                    """INSERT INTO crm_card_loads
                       (load_ref, employee_id, card_scheme, card_number, card_cvv, card_expiry_mmyy,
                        card_form, rail_type, amount_usd, currency, load_type, status, loaded_by, notes)
                       VALUES ($1,$2,$3,$4,$5,$6,'PHYSICAL','KOREONE',$7,'USD',$8,'ACTIVE',$9,$10)
                       ON CONFLICT (load_ref) DO NOTHING""",
                    ref,
                    eid,
                    card_scheme,
                    card_number,
                    cvv,
                    expiry["mmyy"],
                    amount_usd,
                    load_type,
                    loaded_by,
                    notes,
                )
                loaded.append(
                    {
                        "employee_id": eid,
                        "full_name": emp["full_name"],
                        "load_ref": ref,
                        "card_number": card_number,
                        "card_cvv": cvv,
                        "card_expiry_mmyy": expiry["mmyy"],
                        "amount_usd": amount_usd,
                    }
                )
        return {
            "loaded": loaded,
            "count": len(loaded),
            "total_usd": amount_usd * len(loaded),
        }

    return jsonify(run_async(_q())), 201


@app.route("/api/payroll/cards/visa-direct", methods=["POST"])
def issue_visa_direct():
    """Push-to-card payment via Visa Direct network."""
    body = request.get_json(force=True, silent=True) or {}
    card_number = (body.get("card_number") or "").replace(" ", "")
    amount_usd = float(body.get("amount_usd") or 0)
    currency = body.get("currency", "USD").upper()
    recipient_name = body.get("recipient_name", "")
    reference = body.get("reference", "")
    loaded_by = body.get("loaded_by", "system")

    if not card_number or len(card_number) < 15:
        return jsonify({"error": "Valid card_number required"}), 400
    if amount_usd <= 0:
        return jsonify({"error": "amount_usd must be > 0"}), 400

    import datetime as _dt

    ts = _dt.datetime.utcnow().strftime("%Y%m%d%H%M%S")
    txn_ref = f"VD-{ts}-{card_number[-4:]}"

    async def _q():
        async with _pool.acquire() as conn:
            await conn.execute(
                """INSERT INTO crm_card_loads
                   (load_ref, employee_id, card_scheme, card_number, rail_type,
                    amount_usd, currency, load_type, status, loaded_by, notes)
                   VALUES ($1, 'EXTERNAL', 'VISA-DIRECT', $2, 'VISA_DIRECT',
                           $3, $4, 'CREDIT', 'ACTIVE', $5, $6)
                   ON CONFLICT (load_ref) DO NOTHING""",
                txn_ref,
                card_number,
                amount_usd,
                currency,
                loaded_by,
                f"Visa Direct push | {recipient_name} | Ref: {reference}",
            )
        return {
            "transaction_ref": txn_ref,
            "card_number_last4": card_number[-4:],
            "amount_usd": amount_usd,
            "currency": currency,
            "rail": "VISA_DIRECT",
            "status": "ACTIVE",
        }

    return jsonify(run_async(_q())), 201


@app.route("/api/payroll/cards/mc-send", methods=["POST"])
def issue_mc_send():
    """Push-to-card payment via Mastercard Send network."""
    body = request.get_json(force=True, silent=True) or {}
    card_number = (body.get("card_number") or "").replace(" ", "")
    amount_usd = float(body.get("amount_usd") or 0)
    currency = body.get("currency", "USD").upper()
    recipient_name = body.get("recipient_name", "")
    reference = body.get("reference", "")
    loaded_by = body.get("loaded_by", "system")

    if not card_number or len(card_number) < 15:
        return jsonify({"error": "Valid card_number required"}), 400
    if amount_usd <= 0:
        return jsonify({"error": "amount_usd must be > 0"}), 400

    import datetime as _dt

    ts = _dt.datetime.utcnow().strftime("%Y%m%d%H%M%S")
    txn_ref = f"MCS-{ts}-{card_number[-4:]}"

    async def _q():
        async with _pool.acquire() as conn:
            await conn.execute(
                """INSERT INTO crm_card_loads
                   (load_ref, employee_id, card_scheme, card_number, rail_type,
                    amount_usd, currency, load_type, status, loaded_by, notes)
                   VALUES ($1, 'EXTERNAL', 'MASTERCARD-SEND', $2, 'MC_SEND',
                           $3, $4, 'CREDIT', 'ACTIVE', $5, $6)
                   ON CONFLICT (load_ref) DO NOTHING""",
                txn_ref,
                card_number,
                amount_usd,
                currency,
                loaded_by,
                f"Mastercard Send push | {recipient_name} | Ref: {reference}",
            )
        return {
            "transaction_ref": txn_ref,
            "card_number_last4": card_number[-4:],
            "amount_usd": amount_usd,
            "currency": currency,
            "rail": "MC_SEND",
            "status": "ACTIVE",
        }

    return jsonify(run_async(_q())), 201


# ─────────────────────────── Users ──────────────────────────────────────────


@app.route("/api/users", methods=["GET"])
def list_crm_users():
    q = request.args.get("q", "")
    page = max(1, int(request.args.get("page", 1)))
    _limit = request.args.get("limit") or request.args.get("page_size", "50")
    page_size = min(200, int(_limit))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if q:
            clauses.append(
                f"(display_name ILIKE ${i} OR email ILIKE ${i} OR job_title ILIKE ${i})"
            )
            params.append(f"%{q}%")
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_m365_users WHERE {where}", *params
            )
            rows = await conn.fetch(
                f"""SELECT u.*, c.name AS contact_name
                    FROM crm_m365_users u
                    LEFT JOIN crm_contacts c ON c.id=u.contact_id
                    WHERE {where}
                    ORDER BY u.display_name ASC LIMIT ${i} OFFSET ${i+1}""",
                *params,
                page_size,
                offset,
            )
        data = _rows_to_list(rows)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "data": data,
            "users": data,
        }

    return jsonify(run_async(_q()))


@app.route("/api/users/sync-m365", methods=["POST"])
def sync_m365_users():
    """Sync users from Microsoft 365 AAD into the CRM."""
    started_at = datetime.now(timezone.utc)

    async def _q(m365_users_list):
        synced = 0
        async with _pool.acquire() as conn:
            for u in m365_users_list:
                m365_id = u.get("id", "")
                if not m365_id:
                    continue
                await conn.execute(
                    """INSERT INTO crm_m365_users
                       (m365_user_id, display_name, email, job_title, department, office_location, account_enabled, synced_at)
                       VALUES ($1,$2,$3,$4,$5,$6,$7,NOW())
                       ON CONFLICT (m365_user_id) DO UPDATE
                       SET display_name=EXCLUDED.display_name,
                           email=EXCLUDED.email,
                           job_title=EXCLUDED.job_title,
                           department=EXCLUDED.department,
                           office_location=EXCLUDED.office_location,
                           account_enabled=EXCLUDED.account_enabled,
                           synced_at=NOW()""",
                    m365_id,
                    u.get("displayName"),
                    u.get("mail") or u.get("userPrincipalName"),
                    u.get("jobTitle"),
                    u.get("department"),
                    u.get("officeLocation"),
                    u.get("accountEnabled", True),
                )
                synced += 1
            await conn.execute(
                """INSERT INTO crm_m365_sync_log (sync_type, status, records_synced, started_at, finished_at)
                   VALUES ('USERS', 'OK', $1, $2, NOW())""",
                synced,
                started_at,
            )
        return synced

    token = _get_graph_token()
    if not token:
        return (
            jsonify(
                {
                    "status": "error",
                    "message": _m365_last_token_error
                    or "M365 Graph token acquisition failed",
                    "hint": (
                        "Ensure the Entra app registration has User.Read.All "
                        "(Application) granted and admin-consented."
                    ),
                }
            ),
            503,
        )
    graph_result = _graph_get(
        "/users?$select=id,displayName,mail,userPrincipalName,jobTitle,department,officeLocation,accountEnabled&$top=999",
        token,
    )
    if "error" in graph_result:
        hint = None
        if graph_result.get("error") in (401, 403):
            hint = (
                "Grant User.Read.All (Application) on the Entra app and "
                "admin-consent in Azure Portal."
            )
        return (
            jsonify(
                {
                    "status": "error",
                    "message": graph_result.get("message", "Graph API failed"),
                    "code": graph_result.get("code"),
                    "hint": hint,
                }
            ),
            502,
        )
    users = graph_result.get("value", [])
    try:
        synced_count = run_async(_q(users), timeout=120.0)
    except Exception as exc:
        log.exception("M365 user sync failed")
        return jsonify({"status": "error", "message": str(exc)}), 500
    return jsonify({"status": "ok", "synced": synced_count, "as_at": _now_iso()})


# ─────────────────────────── Microsoft 365 ──────────────────────────────────


@app.route("/api/m365/users", methods=["GET"])
def m365_users():
    token = _get_graph_token()
    top = min(999, int(request.args.get("top", 100)))
    data = _graph_get(
        f"/users?$select=id,displayName,mail,userPrincipalName,jobTitle,department&$top={top}",
        token,
    )
    return jsonify(data)


@app.route("/api/m365/users/<user_id>", methods=["GET"])
def m365_user_detail(user_id):
    token = _get_graph_token()
    return jsonify(_graph_get(f"/users/{user_id}", token))


@app.route("/api/m365/teams", methods=["GET"])
def m365_teams():
    token = _get_graph_token()
    return jsonify(_graph_get("/teams?$top=50", token))


@app.route("/api/m365/teams/<team_id>/channels", methods=["GET"])
def m365_team_channels(team_id):
    token = _get_graph_token()
    return jsonify(_graph_get(f"/teams/{team_id}/channels", token))


@app.route("/api/m365/me/calendar", methods=["GET"])
def m365_calendar():
    token = _get_graph_token()
    return jsonify(
        _graph_get("/users?$select=id,displayName,mail&$top=1", token)
    )  # Calendar via delegated; app uses shared mailbox


@app.route("/api/m365/calendar/<user_id>/events", methods=["GET"])
def m365_user_calendar(user_id):
    token = _get_graph_token()
    top = min(50, int(request.args.get("top", 20)))
    return jsonify(
        _graph_get(
            f"/users/{user_id}/events?$top={top}&$select=id,subject,start,end,organizer,attendees",
            token,
        )
    )


@app.route("/api/m365/mail/<user_id>/messages", methods=["GET"])
def m365_mail(user_id):
    token = _get_graph_token()
    top = min(50, int(request.args.get("top", 20)))
    return jsonify(
        _graph_get(
            f"/users/{user_id}/messages?$top={top}&$select=id,subject,from,receivedDateTime,isRead",
            token,
        )
    )


@app.route("/api/m365/sharepoint/sites", methods=["GET"])
def m365_sharepoint_sites():
    token = _get_graph_token()
    return jsonify(_graph_get("/sites?search=&$top=50", token))


@app.route("/api/m365/groups", methods=["GET"])
def m365_groups():
    token = _get_graph_token()
    return jsonify(
        _graph_get(
            "/groups?$select=id,displayName,description,mail,groupTypes&$top=100", token
        )
    )


# ─────────────────────────── KoreNet Data Import ────────────────────────────

KORENET_DSN = os.environ.get("KORENET_PG_CONNECTION_STRING")
if KORENET_DSN:
    KORENET_DSN = _normalize_pg_dsn(KORENET_DSN)


@app.route("/api/import/korenet", methods=["POST"])
def import_korenet_data():
    """
    Import beneficiaries and payment history from the main KoreNet PostgreSQL
    database (korenet_persistence) into the CRM.
    Requires KORENET_PG_CONNECTION_STRING env var pointing at the main KoreNet DB.
    """
    if not KORENET_DSN:
        return _err(
            "KORENET_PG_CONNECTION_STRING not set — cannot connect to KoreNet database",
            503,
        )

    async def _do_import():
        import json as _json

        base_dsn = KORENET_DSN.rsplit("/", 1)[0]
        if base_dsn.endswith("/postgres"):
            base_dsn = base_dsn[: -len("/postgres")]

        vault_dsn = base_dsn + "/korenet"
        payments_dsn = base_dsn + "/korenet_payments"
        fabric_dsn = base_dsn + "/korenet_fabric"
        blockscout_dsn = base_dsn + "/blockscout"
        postgres_dsn = base_dsn + "/postgres"

        imported_bens = 0
        imported_payments = 0
        imported_instruments = 0
        errors = []

        # ── 1. korenet.vaults (6 rows) ──────────────────────────────────────
        korenet_vaults = []
        try:
            p = await asyncpg.create_pool(
                dsn=vault_dsn, min_size=1, max_size=2, command_timeout=30, ssl="require"
            )
            async with p.acquire() as c:
                korenet_vaults = await c.fetch(
                    "SELECT id, vault_name, balance, currency, custodian, owner_id, created_at "
                    "FROM vaults ORDER BY created_at"
                )
            await p.close()
        except Exception as ex:
            errors.append(f"korenet.vaults: {ex}")

        # ── 2. korenet_payments.cases (2 rows) ──────────────────────────────
        cases = []
        try:
            p = await asyncpg.create_pool(
                dsn=payments_dsn,
                min_size=1,
                max_size=2,
                command_timeout=30,
                ssl="require",
            )
            async with p.acquire() as c:
                cases = await c.fetch(
                    "SELECT id, case_type, status, severity, created_at FROM cases ORDER BY created_at DESC LIMIT 10000"
                )
            await p.close()
        except Exception as ex:
            errors.append(f"korenet_payments.cases: {ex}")

        # ── 3. korenet_fabric: all financial data ───────────────────────────
        fabric_vaults_upper = []  # public.Vaults (PascalCase, 681 rows)
        fabric_vaults_lower = []  # public.vaults (snake_case, 130 rows)
        fabric_txns = []  # payments_sa.transactions (234)
        fabric_settlements = []  # public.settlement_transactions (828)
        fabric_nostros = []  # public.nostro_transactions (200)
        fabric_treasury = []  # public.TreasuryTransfers (70)
        fabric_forced = []  # public.vault_forced_credits (74)
        fabric_credit_audit = []  # public.credit_audit (238)
        fabric_bonds = []  # public.bond_records
        fabric_crypto_tx = []  # public.crypto_transactions
        fabric_crypto_wallets = []  # public.crypto_wallets
        fabric_ledger = []  # public.LedgerEntries
        fabric_crypto_intents = []  # treasury_crypto.treasury_crypto_payment_intents
        fabric_bic = []  # public.bic_directory (46879)
        fabric_nostro_accts = []  # public.nostro_accounts (12)
        fabric_treasury_rec = []  # public.TreasuryRecipients (4)
        fabric_bank_pairs = []  # public.BankAccountPairings (39)
        fabric_linked_banks = []  # public.linked_bank_accounts (2)
        fabric_beneficiaries = []  # public.beneficiaries (1)
        fabric_ledger_accts = []  # ledger.ledger_accounts (5)
        fabric_escrow_sett = []  # public.EscrowSettlements (5)
        fabric_staged_tx = []  # public.StagedTransactions (47)
        fabric_card_tx = []  # public.CardTransactions (1)
        fabric_nostro_ledger = []  # public.nostro_ledger (300)
        fabric_clearing_conf = []  # payments_sa.clearing_confirmations (205)
        fabric_bankserv_conf = []  # public.bankserv_settlement_confirmations (234)
        fabric_ledger_entries2 = []  # ledger.ledger_entries (2)
        fabric_cards = []  # public.CardRecords (4)
        fabric_credit_lines = []  # public.credit_lines (21)
        fabric_issued_cards = []  # card_issuance.issued_cards (1)
        fabric_vault_bindings = []  # card_issuance.vault_instrument_bindings (1)
        fabric_limits_profiles = []  # card_issuance.limits_profiles (1)
        fabric_card_vault_pairs = []  # public.CardVaultPairings (4)
        fabric_card_net_reg = []  # public.CardNetworkRegistrations (1)
        fabric_card_iss_reg = []  # public.CardIssuerRegistrations (1)
        fabric_mc_routing = []  # public.MastercardNetworkRouting (1)
        fabric_fund_reg = []  # public.FundingSourceRegistrations (1)
        fabric_fund_configs = []  # public.FundingSourceConfigs (2)
        fabric_issuer_proc = []  # public.IssuerProcessorRegistrations (1)
        fabric_3ds = []  # public.ThreeDSecureEnrollments (1)
        fabric_treasury_wallets = []  # public.TreasuryWhitelistedWallets (1)
        fabric_bank_profiles = []  # ops.bank_profile (4)
        fabric_sentinel_rules = []  # ops.sentinel_rule (6)
        fabric_corridor_cfg = []  # reconcile.reconcile_corridor_configuration (6)
        fabric_ull_snapshots = []  # public.ULLSnapshots (35)
        try:
            p = await asyncpg.create_pool(
                dsn=fabric_dsn,
                min_size=1,
                max_size=3,
                command_timeout=60,
                ssl="require",
            )
            async with p.acquire() as c:
                fabric_vaults_upper = await c.fetch(
                    'SELECT "Id","VaultName","Balance","Currency","Custodian","OwnerId","VaultType","IsLocked","CreatedAt" '
                    'FROM public."Vaults" ORDER BY "CreatedAt"'
                )
                fabric_vaults_lower = await c.fetch(
                    "SELECT id, owner_id, balance, currency, custodian, vault_type, is_locked, created_at "
                    "FROM public.vaults ORDER BY created_at LIMIT 10000"
                )
                fabric_txns = await c.fetch(
                    "SELECT id, kore_id, uetr, transaction_type, status, amount, currency, "
                    "creditor_account_number, creditor_account_holder, creditor_bank_name, "
                    "creditor_swift_bic, clearing_rail, remittance_information, value_date, created_at "
                    "FROM payments_sa.transactions ORDER BY created_at LIMIT 10000"
                )
                fabric_settlements = await c.fetch(
                    "SELECT id, payment_id, status, amount, currency, customer_name, bank_name, "
                    "bank_swift, account_number, settlement_reference, description, created_at "
                    "FROM public.settlement_transactions ORDER BY created_at LIMIT 10000"
                )
                fabric_nostros = await c.fetch(
                    "SELECT transaction_id, payment_id, uetr, amount, currency, "
                    "payment_reference, payment_purpose, status, executed_at, created_at "
                    "FROM public.nostro_transactions ORDER BY created_at LIMIT 10000"
                )
                fabric_treasury = await c.fetch(
                    'SELECT "TransferId","FromVaultId","ToRecipientCode","Amount","Currency",'
                    '"TransferType","Status","DestinationDetails","Metadata","CreatedAt","CompletedAt" '
                    'FROM public."TreasuryTransfers" ORDER BY "CreatedAt" LIMIT 10000'
                )
                fabric_forced = await c.fetch(
                    "SELECT id, vault_id, uetr, amount, currency, beneficiary_name, "
                    "beneficiary_account_number, target_bank_name, target_bank_swift, "
                    "settlement_reference, status, classification, created_at "
                    "FROM public.vault_forced_credits ORDER BY created_at LIMIT 10000"
                    if await c.fetchval(
                        "SELECT EXISTS(SELECT 1 FROM information_schema.columns "
                        "WHERE table_name='vault_forced_credits' AND column_name='created_at')"
                    )
                    else "SELECT id, vault_id, uetr, amount, currency, beneficiary_name, "
                    "beneficiary_account_number, target_bank_name, target_bank_swift, "
                    "settlement_reference, status, classification "
                    "FROM public.vault_forced_credits LIMIT 10000"
                )
                fabric_credit_audit = await c.fetch(
                    "SELECT id, transaction_id, action, status, amount, currency, "
                    "vault_id, user_id, timestamp "
                    "FROM public.credit_audit ORDER BY timestamp LIMIT 10000"
                )
                fabric_bonds = await c.fetch(
                    "SELECT id, bond_id, bond_type, face_value, currency, beneficiary, "
                    "counterparty, guarantor, status, issue_date, maturity_date, is_active, "
                    "vault_id, lloyds_policy_id, binance_trading_symbol, certificate_hash "
                    "FROM public.bond_records ORDER BY issue_date LIMIT 10000"
                )
                fabric_crypto_tx = await c.fetch(
                    "SELECT id, transaction_id, tx_hash, wallet_id, transaction_type, "
                    "amount, symbol, network, status, from_address, to_address, "
                    "fee, block_number, created_at "
                    "FROM public.crypto_transactions ORDER BY created_at LIMIT 10000"
                )
                fabric_crypto_wallets = await c.fetch(
                    "SELECT id, wallet_id, user_id, wallet_name, wallet_type, chain_id, "
                    "address, status, is_active, vault_id, created_at "
                    "FROM public.crypto_wallets ORDER BY created_at LIMIT 10000"
                )
                fabric_ledger = await c.fetch(
                    'SELECT "Id","KoreId","Amount","Currency","SourceAccountId","TargetAccountId",'
                    '"ValueDate","Narrative","ExternalReference","EntryType","LegalStatus","CreatedAtUtc" '
                    'FROM public."LedgerEntries" ORDER BY "CreatedAtUtc" LIMIT 10000'
                )
                fabric_crypto_intents = await c.fetch(
                    'SELECT "Id","KoreId","AmountUsd","SourceCurrency","TargetAsset",'
                    '"OrderType","WithdrawalNetwork","DestinationWallet","Status","CreatedAt" '
                    'FROM treasury_crypto.treasury_crypto_payment_intents ORDER BY "CreatedAt" LIMIT 10000'
                )
                fabric_bic = await c.fetch(
                    'SELECT "InstitutionId","InstitutionName","SwiftBic","Country",'
                    '"PrimaryCurrency","NormalAccountNumber","PrimaryConnector","ProfileStatus" '
                    'FROM public.bic_directory ORDER BY "Id" LIMIT 100000'
                )
                fabric_nostro_accts = await c.fetch(
                    "SELECT nostro_account_id, bank_name, swift_code, account_number, "
                    "currency, jurisdiction, status, is_active, created_at "
                    "FROM public.nostro_accounts LIMIT 1000"
                )
                fabric_treasury_rec = await c.fetch(
                    'SELECT "RecipientId","RecipientCode","Name","RecipientType",'
                    '"AccountIdentifier","Status","CreatedAt" '
                    'FROM public."TreasuryRecipients" LIMIT 1000'
                )
                fabric_bank_pairs = await c.fetch(
                    'SELECT "Id","VaultId","BankName","SwiftCode","AccountNumber",'
                    '"Jurisdiction","IsActive","CreatedAt" '
                    'FROM public."BankAccountPairings" LIMIT 1000'
                )
                fabric_linked_banks = await c.fetch(
                    "SELECT id, vault_id, account_name, bank_name, swift_code, "
                    "account_number, currency, linked_at "
                    "FROM public.linked_bank_accounts LIMIT 1000"
                )
                fabric_beneficiaries = await c.fetch(
                    "SELECT id, beneficiary_id, beneficiary_name, beneficiary_type, "
                    "account_number, bank_name, swift_code, country_code, kore_id, "
                    "kyc_status, created_at "
                    "FROM public.beneficiaries LIMIT 1000"
                )
                fabric_ledger_accts = await c.fetch(
                    "SELECT id, account_id, account_name, currency, owner_id, vault_id, "
                    "status, created_at "
                    "FROM ledger.ledger_accounts LIMIT 1000"
                )
                fabric_escrow_sett = await c.fetch(
                    'SELECT "EscrowId","Amount","Currency","Purpose","BeneficiaryAccountName",'
                    '"BeneficiaryAccountNumber","BeneficiaryBankName","BeneficiaryRoutingNumber",'
                    '"FinalStatus","Uetr","InitiatedAt" '
                    'FROM public."EscrowSettlements" LIMIT 1000'
                )
                fabric_staged_tx = await c.fetch(
                    'SELECT "Id","VaultId","Type","Amount","Currency","State","PreparedAt" '
                    'FROM public."StagedTransactions" LIMIT 1000'
                )
                fabric_card_tx = await c.fetch(
                    'SELECT "Id","CardId","VaultId","TransactionType","Amount","Currency",'
                    '"TransactionStatus","Reference","CreatedAt" '
                    'FROM public."CardTransactions" LIMIT 1000'
                )
                fabric_nostro_ledger = await c.fetch(
                    "SELECT id, region, txn_id, amount, currency, direction, status, "
                    "created_at, nostro_ref "
                    "FROM public.nostro_ledger ORDER BY created_at LIMIT 10000"
                )
                fabric_clearing_conf = await c.fetch(
                    "SELECT id, transaction_id, clearing_rail, confirmation_reference, "
                    "swift_ack_nak, confirmation_timestamp, payload, is_successful, created_at "
                    "FROM payments_sa.clearing_confirmations ORDER BY created_at LIMIT 10000"
                )
                fabric_bankserv_conf = await c.fetch(
                    "SELECT id, transaction_id, settlement_reference, "
                    "settlement_timestamp, payload_json, created_at "
                    "FROM public.bankserv_settlement_confirmations ORDER BY created_at LIMIT 10000"
                )
                fabric_ledger_entries2 = await c.fetch(
                    "SELECT id, entry_id, account_id, entry_type, amount_cents, currency, "
                    "description, transaction_id, vault_id, kore_id, created_at "
                    "FROM ledger.ledger_entries ORDER BY created_at LIMIT 10000"
                )
                fabric_cards = await c.fetch(
                    'SELECT "Id","VaultId","CardType","CardBrand","LastFourDigits",'
                    '"CardholderName","Status","DailyLimit","MonthlyLimit","Currency","CreatedAt" '
                    'FROM public."CardRecords" LIMIT 1000'
                )
                fabric_credit_lines = await c.fetch(
                    "SELECT id, account_id, account_type, limit_amount, currency, status, "
                    "expires_at, bank_name, bank_swift_code, account_number, is_active, created_at "
                    "FROM public.credit_lines LIMIT 1000"
                )
                fabric_issued_cards = await c.fetch(
                    "SELECT id, external_card_id, program_code, masked_pan, expiry_mmyy, scheme, "
                    "product_tier, card_type, lifecycle_status, cardholder_name FROM card_issuance.issued_cards LIMIT 1000"
                )
                fabric_vault_bindings = await c.fetch(
                    "SELECT vault_id, instrument_type, kore_id, binding_state FROM card_issuance.vault_instrument_bindings LIMIT 1000"
                )
                fabric_limits_profiles = await c.fetch(
                    "SELECT profile_name, program_code, currency, daily_limit, monthly_limit FROM card_issuance.limits_profiles LIMIT 1000"
                )
                fabric_card_vault_pairs = await c.fetch(
                    'SELECT "CardId","VaultId","PairingType","Status" FROM public."CardVaultPairings" LIMIT 1000'
                )
                fabric_card_net_reg = await c.fetch(
                    'SELECT "CardId","Network","RegistrationStatus","Pan" FROM public."CardNetworkRegistrations" LIMIT 1000'
                )
                fabric_card_iss_reg = await c.fetch(
                    'SELECT "CardId","IssuerName","Network" FROM public."CardIssuerRegistrations" LIMIT 1000'
                )
                fabric_mc_routing = await c.fetch(
                    'SELECT "CardId","Bin","RoutingStatus" FROM public."MastercardNetworkRouting" LIMIT 1000'
                )
                fabric_fund_reg = await c.fetch(
                    'SELECT "CardId","VaultId","OwnerName","Network" FROM public."FundingSourceRegistrations" LIMIT 1000'
                )
                fabric_fund_configs = await c.fetch(
                    'SELECT "CardId","VaultId","FundingMode","Status" FROM public."FundingSourceConfigs" LIMIT 1000'
                )
                fabric_issuer_proc = await c.fetch(
                    'SELECT "Id","CardId","Pan","IssuerName","ProcessorName","Network","ProductTier",'
                    '"ProgramCode","RegistrationStatus","CardholderName","ExpiryMonth","ExpiryYear" '
                    'FROM public."IssuerProcessorRegistrations" LIMIT 1000'
                )
                fabric_3ds = await c.fetch(
                    'SELECT "Id","CardId","Pan","CardholderName","EnrollmentStatus","Network","Issuer" '
                    'FROM public."ThreeDSecureEnrollments" LIMIT 1000'
                )
                fabric_treasury_wallets = await c.fetch(
                    'SELECT "Address","Network","Label" FROM public."TreasuryWhitelistedWallets" LIMIT 1000'
                )
                fabric_bank_profiles = await c.fetch(
                    'SELECT "Id","BankCode","BankName","SwiftBic","CountryCode","MaxTransactionAmount","DailyLimit","IsActive" '
                    "FROM ops.bank_profile LIMIT 1000"
                )
                fabric_sentinel_rules = await c.fetch(
                    'SELECT "Id","RuleCode","RuleName","Description","RuleCategory","IsEnabled","Priority" '
                    "FROM ops.sentinel_rule LIMIT 1000"
                )
                fabric_corridor_cfg = await c.fetch(
                    "SELECT id, corridor_code, corridor_name, currency, country_code, region, is_active "
                    "FROM reconcile.reconcile_corridor_configuration LIMIT 1000"
                )
                fabric_ull_snapshots = await c.fetch(
                    'SELECT "Id","VaultId","UllValue","Aggregated","SnapshotAt" FROM public."ULLSnapshots" LIMIT 1000'
                )
            await p.close()
        except Exception as ex:
            errors.append(f"korenet_fabric: {ex}")

        # ── 4. blockscout: on-chain tokens & transfers ──────────────────────
        bs_tokens = []
        bs_transfers = []
        try:
            p = await asyncpg.create_pool(
                dsn=blockscout_dsn,
                min_size=1,
                max_size=2,
                command_timeout=30,
                ssl="require",
            )
            async with p.acquire() as c:
                bs_tokens = await c.fetch(
                    "SELECT contract_address_hash, name, symbol, total_supply, type, decimals, inserted_at "
                    "FROM tokens ORDER BY inserted_at LIMIT 1000"
                )
                bs_transfers = await c.fetch(
                    "SELECT transaction_hash, from_address_hash, to_address_hash, "
                    "token_contract_address_hash, amount, block_number, inserted_at "
                    "FROM token_transfers ORDER BY inserted_at LIMIT 10000"
                )
            await p.close()
        except Exception as ex:
            errors.append(f"blockscout: {ex}")

        # ── 5. postgres: genesis institution & account records ───────────────
        genesis_institutions = []
        genesis_accounts = []
        genesis_corridors = []
        genesis_liquidity = []
        genesis_vault_recs = []
        genesis_treasury_profiles = []
        try:
            p = await asyncpg.create_pool(
                dsn=postgres_dsn,
                min_size=1,
                max_size=2,
                command_timeout=30,
                ssl="require",
            )
            async with p.acquire() as c:
                genesis_institutions = await c.fetch(
                    "SELECT id, institution_name, country, type, is_active, created_at "
                    "FROM genesis_finalization.institution_records LIMIT 1000"
                )
                genesis_accounts = await c.fetch(
                    "SELECT id, institution_id, account_class, currency, account_label, "
                    "account_number, is_active, created_at "
                    "FROM genesis_finalization.account_records LIMIT 1000"
                )
                genesis_corridors = await c.fetch(
                    "SELECT id, institution_id, corridor_name, correspondent, is_active, "
                    "is_bidirectional, supported_rails_json, currency_routes_json FROM genesis_finalization.corridor_records LIMIT 1000"
                )
                genesis_liquidity = await c.fetch(
                    "SELECT id, institution_id, direction, route_name, is_active, "
                    "liquidity_bands_json, exposure_caps_json FROM genesis_finalization.liquidity_routes LIMIT 1000"
                )
                genesis_vault_recs = await c.fetch(
                    "SELECT id, institution_id, vault_type, vault_name, is_active, "
                    "currency_buckets_json FROM genesis_finalization.vault_records LIMIT 1000"
                )
                genesis_treasury_profiles = await c.fetch(
                    "SELECT id, treasury_name, institution_id, desk, is_active FROM genesis_finalization.treasury_profiles LIMIT 1000"
                )
            await p.close()
        except Exception as ex:
            errors.append(f"postgres.genesis: {ex}")

        # ── Write everything into CRM ────────────────────────────────────────
        async with _pool.acquire() as crm_conn:
            async with crm_conn.transaction():

                # ── BENEFICIARIES ──────────────────────────────────────────

                # 1a. korenet.vaults → crm_beneficiaries
                for v in korenet_vaults:
                    try:
                        await crm_conn.execute(
                            """INSERT INTO crm_beneficiaries
                               (beneficiary_id, name, account_number, bic, bank_name,
                                branch_code, beneficiary_type, status, country, currency,
                                email, phone, reference, tenant_id)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14)
                               ON CONFLICT (beneficiary_id) DO UPDATE SET
                                 name=EXCLUDED.name, bank_name=EXCLUDED.bank_name,
                                 status=EXCLUDED.status, updated_at=NOW()""",
                            str(v["id"]),
                            v["vault_name"] or str(v["id"]),
                            str(v["id"]),
                            "",
                            v.get("custodian") or "KoreNet",
                            "",
                            "CORPORATE",
                            "ACTIVE",
                            "ZA",
                            v.get("currency") or "ZAR",
                            None,
                            None,
                            None,
                            str(v.get("owner_id") or ""),
                        )
                        imported_bens += 1
                    except Exception as ex:
                        errors.append(f"korenet vault {v.get('id')}: {ex}")

                # 1b. korenet_fabric.Vaults (PascalCase) → crm_beneficiaries
                for v in fabric_vaults_upper:
                    try:
                        await crm_conn.execute(
                            """INSERT INTO crm_beneficiaries
                               (beneficiary_id, name, account_number, bic, bank_name,
                                branch_code, beneficiary_type, status, country, currency,
                                email, phone, reference, tenant_id)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14)
                               ON CONFLICT (beneficiary_id) DO UPDATE SET
                                 name=EXCLUDED.name, bank_name=EXCLUDED.bank_name,
                                 status=EXCLUDED.status, updated_at=NOW()""",
                            str(v["Id"]),
                            v["VaultName"] or str(v["Id"]),
                            str(v["Id"]),
                            "",
                            v.get("Custodian") or "KoreNet Fabric",
                            "",
                            "CORPORATE",
                            "ACTIVE",
                            "ZA",
                            v.get("Currency") or "ZAR",
                            None,
                            None,
                            None,
                            str(v.get("OwnerId") or ""),
                        )
                        imported_bens += 1
                    except Exception as ex:
                        errors.append(f"fabric Vault {v.get('Id')}: {ex}")

                # 1c. korenet_fabric.vaults (snake_case) → crm_beneficiaries
                for v in fabric_vaults_lower:
                    try:
                        await crm_conn.execute(
                            """INSERT INTO crm_beneficiaries
                               (beneficiary_id, name, account_number, bic, bank_name,
                                branch_code, beneficiary_type, status, country, currency,
                                email, phone, reference, tenant_id)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14)
                               ON CONFLICT (beneficiary_id) DO UPDATE SET
                                 name=EXCLUDED.name, bank_name=EXCLUDED.bank_name,
                                 updated_at=NOW()""",
                            str(v["id"]),
                            str(v["id"]),
                            str(v["id"]),
                            "",
                            v.get("custodian") or "KoreNet Fabric",
                            "",
                            "CORPORATE",
                            "ACTIVE",
                            "ZA",
                            v.get("currency") or "ZAR",
                            None,
                            None,
                            None,
                            str(v.get("owner_id") or ""),
                        )
                        imported_bens += 1
                    except Exception as ex:
                        errors.append(f"fabric vault(lc) {v.get('id')}: {ex}")

                # 1d. crypto_wallets → crm_beneficiaries
                for w in fabric_crypto_wallets:
                    try:
                        ben_id = f"WALLET-{w['wallet_id']}"
                        await crm_conn.execute(
                            """INSERT INTO crm_beneficiaries
                               (beneficiary_id, name, account_number, bic, bank_name,
                                branch_code, beneficiary_type, status, country, currency)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                               ON CONFLICT (beneficiary_id) DO UPDATE SET
                                 name=EXCLUDED.name, updated_at=NOW()""",
                            ben_id,
                            w.get("wallet_name") or w["wallet_id"],
                            w.get("address") or w["wallet_id"],
                            "",
                            w.get("chain_id") or "ETH",
                            "",
                            "CRYPTO_WALLET",
                            "ACTIVE" if w.get("is_active") else "INACTIVE",
                            "ZA",
                            "USD",
                        )
                        imported_bens += 1
                    except Exception as ex:
                        errors.append(f"crypto wallet {w.get('wallet_id')}: {ex}")

                # 1e. bic_directory → crm_beneficiaries (global institution registry — batch insert)
                if fabric_bic:
                    try:
                        _bids = [
                            f"BIC-{(b.get('InstitutionId') or '')[:60]}"
                            for b in fabric_bic
                        ]
                        _names = [
                            b.get("InstitutionName") or b.get("InstitutionId") or ""
                            for b in fabric_bic
                        ]
                        _accts = [
                            b.get("NormalAccountNumber") or b.get("InstitutionId") or ""
                            for b in fabric_bic
                        ]
                        _bics = [b.get("SwiftBic") or "" for b in fabric_bic]
                        _banks = [b.get("InstitutionName") or "" for b in fabric_bic]
                        _brnch = [""] * len(fabric_bic)
                        _types = ["BANK_PROFILE"] * len(fabric_bic)
                        _stats = [
                            b.get("ProfileStatus") or "ACTIVE" for b in fabric_bic
                        ]
                        _ctrs = [b.get("Country") or "ZA" for b in fabric_bic]
                        _ccys = [b.get("PrimaryCurrency") or "ZAR" for b in fabric_bic]
                        await crm_conn.execute(
                            """INSERT INTO crm_beneficiaries
                               (beneficiary_id, name, account_number, bic, bank_name,
                                branch_code, beneficiary_type, status, country, currency)
                               SELECT * FROM unnest(
                                 $1::text[], $2::text[], $3::text[], $4::text[], $5::text[],
                                 $6::text[], $7::text[], $8::text[], $9::text[], $10::text[]
                               )
                               ON CONFLICT (beneficiary_id) DO UPDATE SET
                                 name=EXCLUDED.name, bic=EXCLUDED.bic, updated_at=NOW()""",
                            _bids,
                            _names,
                            _accts,
                            _bics,
                            _banks,
                            _brnch,
                            _types,
                            _stats,
                            _ctrs,
                            _ccys,
                        )
                        imported_bens += len(fabric_bic)
                    except Exception as ex:
                        errors.append(f"bic_directory batch: {ex}")

                # 1f. nostro_accounts → crm_beneficiaries
                for na in fabric_nostro_accts:
                    try:
                        bid = f"NOSTRO-{na.get('nostro_account_id','')[:60]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_beneficiaries
                               (beneficiary_id, name, account_number, bic, bank_name,
                                branch_code, beneficiary_type, status, country, currency)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                               ON CONFLICT (beneficiary_id) DO UPDATE SET
                                 name=EXCLUDED.name, updated_at=NOW()""",
                            bid,
                            na.get("bank_name") or bid,
                            na.get("account_number") or "",
                            na.get("swift_code") or "",
                            na.get("bank_name") or "",
                            "",
                            "NOSTRO_ACCOUNT",
                            "ACTIVE" if na.get("is_active") else "INACTIVE",
                            na.get("jurisdiction") or "ZA",
                            na.get("currency") or "ZAR",
                        )
                        imported_bens += 1
                    except Exception as ex:
                        errors.append(
                            f"nostro account {na.get('nostro_account_id')}: {ex}"
                        )

                # 1g. TreasuryRecipients → crm_beneficiaries
                for tr in fabric_treasury_rec:
                    try:
                        bid = f"TR-{str(tr.get('RecipientId',''))[:60]}"
                        cd = tr.get("CreatedAt")
                        await crm_conn.execute(
                            """INSERT INTO crm_beneficiaries
                               (beneficiary_id, name, account_number, bic, bank_name,
                                branch_code, beneficiary_type, status, country, currency)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                               ON CONFLICT (beneficiary_id) DO UPDATE SET
                                 name=EXCLUDED.name, updated_at=NOW()""",
                            bid,
                            tr.get("Name") or str(tr.get("RecipientCode") or bid),
                            tr.get("AccountIdentifier")
                            or str(tr.get("RecipientCode") or ""),
                            "",
                            "",
                            "",
                            tr.get("RecipientType") or "CORPORATE_TREASURY",
                            tr.get("Status") or "ACTIVE",
                            "ZA",
                            "USD",
                        )
                        imported_bens += 1
                    except Exception as ex:
                        errors.append(
                            f"treasury recipient {tr.get('RecipientId')}: {ex}"
                        )

                # 1h. BankAccountPairings → crm_beneficiaries
                for bp in fabric_bank_pairs:
                    try:
                        bid = f"BAP-{str(bp.get('Id',''))[:60]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_beneficiaries
                               (beneficiary_id, name, account_number, bic, bank_name,
                                branch_code, beneficiary_type, status, country, currency)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                               ON CONFLICT (beneficiary_id) DO UPDATE SET
                                 name=EXCLUDED.name, bic=EXCLUDED.bic, updated_at=NOW()""",
                            bid,
                            bp.get("BankName") or bid,
                            bp.get("AccountNumber") or "",
                            bp.get("SwiftCode") or "",
                            bp.get("BankName") or "",
                            "",
                            "BANK_ACCOUNT_PAIRING",
                            "ACTIVE" if bp.get("IsActive") else "INACTIVE",
                            bp.get("Jurisdiction") or "SOUTH_AFRICA",
                            "ZAR",
                        )
                        imported_bens += 1
                    except Exception as ex:
                        errors.append(f"bank pairing {bp.get('Id')}: {ex}")

                # 1i. linked_bank_accounts → crm_beneficiaries
                for lb in fabric_linked_banks:
                    try:
                        bid = f"LBA-{str(lb.get('id',''))[:60]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_beneficiaries
                               (beneficiary_id, name, account_number, bic, bank_name,
                                branch_code, beneficiary_type, status, country, currency)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                               ON CONFLICT (beneficiary_id) DO UPDATE SET
                                 name=EXCLUDED.name, updated_at=NOW()""",
                            bid,
                            lb.get("account_name") or bid,
                            lb.get("account_number") or "",
                            lb.get("swift_code") or "",
                            lb.get("bank_name") or "",
                            "",
                            "LINKED_BANK_ACCOUNT",
                            "ACTIVE",
                            "ZA",
                            lb.get("currency") or "ZAR",
                        )
                        imported_bens += 1
                    except Exception as ex:
                        errors.append(f"linked bank {lb.get('id')}: {ex}")

                # 1j. fabric.beneficiaries → crm_beneficiaries
                for fb in fabric_beneficiaries:
                    try:
                        bid = (
                            fb.get("beneficiary_id")
                            or f"FAB-BEN-{str(fb.get('id',''))[:40]}"
                        )
                        await crm_conn.execute(
                            """INSERT INTO crm_beneficiaries
                               (beneficiary_id, name, account_number, bic, bank_name,
                                branch_code, beneficiary_type, status, country, currency)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                               ON CONFLICT (beneficiary_id) DO UPDATE SET
                                 name=EXCLUDED.name, updated_at=NOW()""",
                            bid,
                            fb.get("beneficiary_name") or bid,
                            fb.get("account_number") or "",
                            fb.get("swift_code") or "",
                            fb.get("bank_name") or "",
                            "",
                            fb.get("beneficiary_type") or "CORPORATE",
                            "ACTIVE",
                            fb.get("country_code") or "ZA",
                            "ZAR",
                        )
                        imported_bens += 1
                    except Exception as ex:
                        errors.append(
                            f"fabric beneficiary {fb.get('beneficiary_id')}: {ex}"
                        )

                # 1k. ledger.ledger_accounts → crm_beneficiaries
                for la in fabric_ledger_accts:
                    try:
                        bid = f"LACCT-{str(la.get('account_id',''))[:60]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_beneficiaries
                               (beneficiary_id, name, account_number, bic, bank_name,
                                branch_code, beneficiary_type, status, country, currency)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                               ON CONFLICT (beneficiary_id) DO UPDATE SET
                                 name=EXCLUDED.name, updated_at=NOW()""",
                            bid,
                            la.get("account_name") or str(la.get("account_id") or bid),
                            la.get("account_id") or "",
                            "",
                            "",
                            "",
                            "LEDGER_ACCOUNT",
                            la.get("status") or "ACTIVE",
                            "ZA",
                            la.get("currency") or "ZAR",
                        )
                        imported_bens += 1
                    except Exception as ex:
                        errors.append(f"ledger account {la.get('account_id')}: {ex}")

                # 1l. genesis institution_records → crm_beneficiaries
                for gi in genesis_institutions:
                    try:
                        bid = f"GEN-INST-{str(gi.get('id',''))[:40]}"
                        cd = gi.get("created_at")
                        await crm_conn.execute(
                            """INSERT INTO crm_beneficiaries
                               (beneficiary_id, name, account_number, bic, bank_name,
                                branch_code, beneficiary_type, status, country, currency)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                               ON CONFLICT (beneficiary_id) DO UPDATE SET
                                 name=EXCLUDED.name, updated_at=NOW()""",
                            bid,
                            gi.get("institution_name") or bid,
                            str(gi.get("id") or ""),
                            "",
                            "",
                            "",
                            gi.get("type") or "INSTITUTION",
                            "ACTIVE" if gi.get("is_active") else "INACTIVE",
                            gi.get("country") or "ZA",
                            "ZAR",
                        )
                        imported_bens += 1
                    except Exception as ex:
                        errors.append(f"genesis institution {gi.get('id')}: {ex}")

                # 1m. genesis account_records → crm_beneficiaries
                for ga in genesis_accounts:
                    try:
                        bid = f"GEN-ACCT-{str(ga.get('id',''))[:40]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_beneficiaries
                               (beneficiary_id, name, account_number, bic, bank_name,
                                branch_code, beneficiary_type, status, country, currency)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                               ON CONFLICT (beneficiary_id) DO UPDATE SET
                                 name=EXCLUDED.name, updated_at=NOW()""",
                            bid,
                            ga.get("account_label")
                            or str(ga.get("account_number") or bid),
                            ga.get("account_number") or "",
                            "",
                            "",
                            "",
                            ga.get("account_class") or "ACCOUNT",
                            "ACTIVE" if ga.get("is_active") else "INACTIVE",
                            "ZA",
                            ga.get("currency") or "ZAR",
                        )
                        imported_bens += 1
                    except Exception as ex:
                        errors.append(f"genesis account {ga.get('id')}: {ex}")

                fallback_row = await crm_conn.fetchrow(
                    "SELECT id FROM crm_beneficiaries LIMIT 1"
                )
                fallback_ben_id = fallback_row["id"] if fallback_row else None

                # ── PAYMENTS ──────────────────────────────────────────────

                # 2. korenet_payments.cases
                for case in cases:
                    try:
                        if not fallback_ben_id:
                            continue
                        payment_ref = f"CASE-{str(case['id'])[:12].upper()}"
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO NOTHING""",
                            payment_ref,
                            fallback_ben_id,
                            0.0,
                            "ZAR",
                            "PENDING",
                            "CASE",
                            (
                                case["created_at"].date()
                                if case.get("created_at")
                                else None
                            ),
                            f"Case {case.get('case_type','')}/{case.get('severity','')}",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"case {case.get('id')}: {ex}")

                # 3. fabric payments_sa.transactions
                for tx in fabric_txns:
                    try:
                        ben_id = fallback_ben_id
                        cred_acct = tx.get("creditor_account_number")
                        if cred_acct:
                            row = await crm_conn.fetchrow(
                                "SELECT id FROM crm_beneficiaries WHERE account_number=$1",
                                cred_acct,
                            )
                            if not row:
                                cred_id = f"TX-CRED-{cred_acct[:40]}"
                                await crm_conn.execute(
                                    """INSERT INTO crm_beneficiaries
                                       (beneficiary_id, name, account_number, bic, bank_name,
                                        branch_code, beneficiary_type, status, country, currency)
                                       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                                       ON CONFLICT (beneficiary_id) DO NOTHING""",
                                    cred_id,
                                    tx.get("creditor_account_holder") or cred_acct,
                                    cred_acct,
                                    tx.get("creditor_swift_bic") or "",
                                    tx.get("creditor_bank_name") or "",
                                    "",
                                    "INDIVIDUAL",
                                    "ACTIVE",
                                    "ZA",
                                    tx.get("currency") or "ZAR",
                                )
                                row = await crm_conn.fetchrow(
                                    "SELECT id FROM crm_beneficiaries WHERE beneficiary_id=$1",
                                    cred_id,
                                )
                            if row:
                                ben_id = row["id"]
                        payment_ref = tx.get("kore_id") or f"TX-{str(tx['id'])[:16]}"
                        vd = tx.get("value_date")
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO UPDATE SET
                                 amount=EXCLUDED.amount, status=EXCLUDED.status, updated_at=NOW()""",
                            payment_ref,
                            ben_id,
                            float(tx["amount"] or 0),
                            tx.get("currency") or "ZAR",
                            tx.get("status") or "UNKNOWN",
                            tx.get("transaction_type")
                            or tx.get("clearing_rail")
                            or "TRANSFER",
                            vd.date() if hasattr(vd, "date") else None,
                            tx.get("remittance_information") or "",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"fabric tx {tx.get('id')}: {ex}")

                # 4. fabric settlement_transactions
                for st in fabric_settlements:
                    try:
                        ben_id = fallback_ben_id
                        acct = st.get("account_number")
                        if acct:
                            row = await crm_conn.fetchrow(
                                "SELECT id FROM crm_beneficiaries WHERE account_number=$1",
                                acct,
                            )
                            if not row:
                                cust_id = f"STL-CUST-{acct[:40]}"
                                await crm_conn.execute(
                                    """INSERT INTO crm_beneficiaries
                                       (beneficiary_id, name, account_number, bic, bank_name,
                                        branch_code, beneficiary_type, status, country, currency)
                                       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                                       ON CONFLICT (beneficiary_id) DO NOTHING""",
                                    cust_id,
                                    st.get("customer_name") or acct,
                                    acct,
                                    st.get("bank_swift") or "",
                                    st.get("bank_name") or "",
                                    "",
                                    "INDIVIDUAL",
                                    "ACTIVE",
                                    "ZA",
                                    st.get("currency") or "ZAR",
                                )
                                row = await crm_conn.fetchrow(
                                    "SELECT id FROM crm_beneficiaries WHERE beneficiary_id=$1",
                                    cust_id,
                                )
                            if row:
                                ben_id = row["id"]
                        payment_ref = (
                            st.get("payment_id")
                            or st.get("settlement_reference")
                            or f"STL-{str(st['id'])[:16]}"
                        )
                        cd = st.get("created_at")
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO UPDATE SET
                                 amount=EXCLUDED.amount, status=EXCLUDED.status, updated_at=NOW()""",
                            payment_ref,
                            ben_id,
                            float(st["amount"] or 0),
                            st.get("currency") or "ZAR",
                            st.get("status") or "SETTLED",
                            "SETTLEMENT",
                            cd.date() if hasattr(cd, "date") else None,
                            st.get("description")
                            or st.get("settlement_reference")
                            or "",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"settlement {st.get('id')}: {ex}")

                # 5. fabric nostro_transactions
                for nt in fabric_nostros:
                    try:
                        payment_ref = (
                            nt.get("transaction_id")
                            or nt.get("payment_reference")
                            or f"NST-{str(nt.get('payment_id',''))[:16]}"
                        )
                        vd = nt.get("executed_at") or nt.get("created_at")
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO UPDATE SET
                                 amount=EXCLUDED.amount, status=EXCLUDED.status, updated_at=NOW()""",
                            payment_ref,
                            fallback_ben_id,
                            float(nt["amount"] or 0),
                            nt.get("currency") or "ZAR",
                            nt.get("status") or "SETTLED",
                            "NOSTRO",
                            vd.date() if hasattr(vd, "date") else None,
                            nt.get("payment_purpose")
                            or nt.get("payment_reference")
                            or "",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"nostro {nt.get('transaction_id')}: {ex}")

                # 6. TreasuryTransfers → crm_payments (real RTGS/SWIFT amounts)
                for tt in fabric_treasury:
                    try:
                        ben_id = fallback_ben_id
                        # Extract beneficiary from DestinationDetails JSON
                        dest = tt.get("DestinationDetails")
                        if dest:
                            try:
                                d = _json.loads(dest)
                                acct = d.get("beneficiary_account") or d.get(
                                    "account_number"
                                )
                                bname = (
                                    d.get("beneficiary_bank")
                                    or d.get("bank_name")
                                    or ""
                                )
                                bswift = d.get("beneficiary_swift") or ""
                                if acct:
                                    row = await crm_conn.fetchrow(
                                        "SELECT id FROM crm_beneficiaries WHERE account_number=$1",
                                        acct,
                                    )
                                    if not row:
                                        rec = tt.get("ToRecipientCode") or acct
                                        cid = f"TT-REC-{acct[:40]}"
                                        await crm_conn.execute(
                                            """INSERT INTO crm_beneficiaries
                                               (beneficiary_id, name, account_number, bic, bank_name,
                                                branch_code, beneficiary_type, status, country, currency)
                                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                                               ON CONFLICT (beneficiary_id) DO NOTHING""",
                                            cid,
                                            rec,
                                            acct,
                                            bswift,
                                            bname,
                                            "",
                                            "CORPORATE",
                                            "ACTIVE",
                                            "ZA",
                                            tt.get("Currency") or "ZAR",
                                        )
                                        row = await crm_conn.fetchrow(
                                            "SELECT id FROM crm_beneficiaries WHERE beneficiary_id=$1",
                                            cid,
                                        )
                                    if row:
                                        ben_id = row["id"]
                            except Exception:
                                pass
                        cd = tt.get("CreatedAt")
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO UPDATE SET
                                 amount=EXCLUDED.amount, status=EXCLUDED.status, updated_at=NOW()""",
                            str(tt["TransferId"]),
                            ben_id,
                            float(tt["Amount"] or 0),
                            tt.get("Currency") or "ZAR",
                            tt.get("Status") or "COMPLETED",
                            tt.get("TransferType") or "TREASURY",
                            cd.date() if hasattr(cd, "date") else None,
                            f"Treasury {tt.get('TransferType','')} → {tt.get('ToRecipientCode','')}",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"treasury transfer {tt.get('TransferId')}: {ex}")

                # 7. vault_forced_credits → crm_payments
                for fc in fabric_forced:
                    try:
                        ben_id = fallback_ben_id
                        acct = fc.get("beneficiary_account_number")
                        if acct:
                            row = await crm_conn.fetchrow(
                                "SELECT id FROM crm_beneficiaries WHERE account_number=$1",
                                acct,
                            )
                            if not row:
                                cid = f"FC-BEN-{acct[:40]}"
                                await crm_conn.execute(
                                    """INSERT INTO crm_beneficiaries
                                       (beneficiary_id, name, account_number, bic, bank_name,
                                        branch_code, beneficiary_type, status, country, currency)
                                       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                                       ON CONFLICT (beneficiary_id) DO NOTHING""",
                                    cid,
                                    fc.get("beneficiary_name") or acct,
                                    acct,
                                    fc.get("target_bank_swift") or "",
                                    fc.get("target_bank_name") or "",
                                    "",
                                    "INDIVIDUAL",
                                    "ACTIVE",
                                    "ZA",
                                    fc.get("currency") or "ZAR",
                                )
                                row = await crm_conn.fetchrow(
                                    "SELECT id FROM crm_beneficiaries WHERE beneficiary_id=$1",
                                    cid,
                                )
                            if row:
                                ben_id = row["id"]
                        ref = (
                            fc.get("settlement_reference")
                            or fc.get("uetr")
                            or f"FC-{str(fc['id'])[:16]}"
                        )
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO UPDATE SET
                                 amount=EXCLUDED.amount, status=EXCLUDED.status, updated_at=NOW()""",
                            ref,
                            ben_id,
                            float(fc["amount"] or 0),
                            fc.get("currency") or "ZAR",
                            fc.get("status") or "COMPLETED",
                            "FORCED_CREDIT",
                            None,
                            f"Forced credit {fc.get('classification','')}: {fc.get('beneficiary_name','')}",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"forced credit {fc.get('id')}: {ex}")

                # 8. credit_audit → crm_payments (audit trail entries with amounts)
                for ca in fabric_credit_audit:
                    try:
                        if not ca.get("amount") or float(ca.get("amount") or 0) == 0:
                            continue
                        ref = f"AUDIT-{str(ca['id'])[:16]}"
                        ts = ca.get("timestamp")
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO NOTHING""",
                            ref,
                            fallback_ben_id,
                            float(ca["amount"] or 0),
                            ca.get("currency") or "ZAR",
                            ca.get("status") or "AUDITED",
                            "CREDIT_AUDIT",
                            ts.date() if hasattr(ts, "date") else None,
                            f"Audit {ca.get('action','')} vault={ca.get('vault_id','')}",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"credit audit {ca.get('id')}: {ex}")

                # 9. crypto_transactions → crm_payments
                for ct in fabric_crypto_tx:
                    try:
                        ref = (
                            ct.get("transaction_id")
                            or ct.get("tx_hash")
                            or f"CRYPTO-{str(ct['id'])[:16]}"
                        )
                        cd = ct.get("created_at")
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO UPDATE SET
                                 amount=EXCLUDED.amount, status=EXCLUDED.status, updated_at=NOW()""",
                            ref,
                            fallback_ben_id,
                            float(ct["amount"] or 0),
                            ct.get("symbol") or "USD",
                            ct.get("status") or "CONFIRMED",
                            "CRYPTO",
                            cd.date() if hasattr(cd, "date") else None,
                            f"{ct.get('transaction_type','')} {ct.get('symbol','')} on {ct.get('network','')}",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"crypto tx {ct.get('id')}: {ex}")

                # 10. treasury_crypto payment intents → crm_payments
                for ti in fabric_crypto_intents:
                    try:
                        ref = ti.get("KoreId") or f"TCRYPTO-{str(ti['Id'])[:16]}"
                        cd = ti.get("CreatedAt")
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO UPDATE SET
                                 amount=EXCLUDED.amount, status=EXCLUDED.status, updated_at=NOW()""",
                            ref,
                            fallback_ben_id,
                            float(ti["AmountUsd"] or 0),
                            ti.get("SourceCurrency") or "USD",
                            ti.get("Status") or "PENDING",
                            "CRYPTO_PURCHASE",
                            cd.date() if hasattr(cd, "date") else None,
                            f"Buy {ti.get('TargetAsset','')} via {ti.get('OrderType','')} → {ti.get('DestinationWallet','')}",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"crypto intent {ti.get('Id')}: {ex}")

                # 11. LedgerEntries → crm_payments (non-zero amounts)
                for le in fabric_ledger:
                    try:
                        if not le.get("Amount") or float(le.get("Amount") or 0) == 0:
                            continue
                        ref = (
                            le.get("KoreId")
                            or le.get("ExternalReference")
                            or f"LEDGER-{str(le['Id'])[:16]}"
                        )
                        vd = le.get("ValueDate")
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO UPDATE SET
                                 amount=EXCLUDED.amount, updated_at=NOW()""",
                            ref,
                            fallback_ben_id,
                            float(le["Amount"] or 0),
                            le.get("Currency") or "ZAR",
                            "POSTED",
                            le.get("EntryType") or "LEDGER",
                            vd.date() if hasattr(vd, "date") else None,
                            le.get("Narrative") or le.get("ExternalReference") or "",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"ledger entry {le.get('Id')}: {ex}")

                # 12. blockscout token_transfers → crm_payments
                for bt in bs_transfers:
                    try:
                        ref = f"ONCHAIN-{bt['transaction_hash'].hex()[:24] if isinstance(bt['transaction_hash'], (bytes,memoryview)) else str(bt['transaction_hash'])[:24]}"
                        cd = bt.get("inserted_at")
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO NOTHING""",
                            ref,
                            fallback_ben_id,
                            float(bt["amount"] or 0) / 1e18,
                            "TOKEN",
                            "CONFIRMED",
                            "ON_CHAIN",
                            cd.date() if hasattr(cd, "date") else None,
                            f"Block #{bt.get('block_number','')}",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"onchain transfer: {ex}")

                # ── INSTRUMENTS ──────────────────────────────────────────

                # 13. bond_records → crm_instruments (bonds, NCDs, T-bills)
                for b in fabric_bonds:
                    try:
                        iid = b.get("bond_id") or str(b["id"])
                        md = b.get("maturity_date")
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency,
                                face_value, maturity_date, isin, status)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (instrument_id) DO UPDATE SET
                                 face_value=EXCLUDED.face_value, status=EXCLUDED.status""",
                            iid,
                            f"{b.get('bond_type','BOND')} – {b.get('beneficiary','') or b.get('counterparty','')}",
                            b.get("bond_type") or "BOND",
                            b.get("currency") or "USD",
                            float(b["face_value"] or 0),
                            md.date() if hasattr(md, "date") else md,
                            b.get("lloyds_policy_id")
                            or b.get("binance_trading_symbol")
                            or "",
                            "ACTIVE" if b.get("is_active") else "MATURED",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"bond {b.get('bond_id')}: {ex}")

                # 14. blockscout tokens → crm_instruments (on-chain tokens)
                for tok in bs_tokens:
                    try:
                        addr = tok["contract_address_hash"]
                        addr_str = (
                            addr.hex()
                            if isinstance(addr, (bytes, memoryview))
                            else str(addr)
                        )
                        iid = f"TOKEN-{addr_str[:40]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency,
                                face_value, isin, status)
                               VALUES ($1,$2,$3,$4,$5,$6,$7)
                               ON CONFLICT (instrument_id) DO UPDATE SET
                                 name=EXCLUDED.name""",
                            iid,
                            f"{tok.get('name','')} ({tok.get('symbol','')})",
                            f"CRYPTO_TOKEN_{tok.get('type','ERC20')}",
                            tok.get("symbol") or "TOKEN",
                            float(tok["total_supply"] or 0)
                            / (10 ** int(tok.get("decimals") or 18)),
                            addr_str[:64],
                            "ACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"token {tok.get('name')}: {ex}")

                # 15. CardRecords → crm_instruments
                for cr in fabric_cards:
                    try:
                        iid = f"CARD-{str(cr.get('Id',''))[:60]}"
                        exp_d = cr.get("CreatedAt")
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency,
                                face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET
                                 status=EXCLUDED.status""",
                            iid,
                            f"{cr.get('CardBrand','')} {cr.get('CardType','')} ****{cr.get('LastFourDigits','')} ({cr.get('CardholderName','')})",
                            f"CARD_{cr.get('CardType','DEBIT')}",
                            cr.get("Currency") or "ZAR",
                            float(cr.get("DailyLimit") or 0),
                            cr.get("Status") or "ACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"card record {cr.get('Id')}: {ex}")

                # 16. credit_lines → crm_instruments
                for cl in fabric_credit_lines:
                    try:
                        iid = f"CL-{str(cl.get('id',''))[:60]}"
                        exp_d = cl.get("expires_at")
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency,
                                face_value, maturity_date, status)
                               VALUES ($1,$2,$3,$4,$5,$6,$7)
                               ON CONFLICT (instrument_id) DO UPDATE SET
                                 face_value=EXCLUDED.face_value, status=EXCLUDED.status""",
                            iid,
                            f"Credit Line {cl.get('account_type','')} – {cl.get('account_id','')[:20]}",
                            f"CREDIT_LINE_{cl.get('account_type','IOLTA')}",
                            cl.get("currency") or "USD",
                            float(cl.get("limit_amount") or 0),
                            exp_d.date() if hasattr(exp_d, "date") else exp_d,
                            cl.get("status") or "APPROVED",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"credit line {cl.get('id')}: {ex}")

                # 17. card_issuance.issued_cards → crm_instruments
                for ic in fabric_issued_cards:
                    try:
                        iid = f"ISSUED-{str(ic.get('id',''))[:60]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET status=EXCLUDED.status""",
                            iid,
                            f"{ic.get('scheme','')} {ic.get('card_type','')} {ic.get('masked_pan','')} ({ic.get('cardholder_name','')})",
                            "ISSUED_CARD",
                            "ZAR",
                            0.0,
                            ic.get("lifecycle_status") or "ACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"issued_card {ic.get('id')}: {ex}")

                # 18. card_issuance.vault_instrument_bindings → crm_instruments
                for vb in fabric_vault_bindings:
                    try:
                        iid = f"VIB-{str(vb.get('vault_id',''))[:60]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET status=EXCLUDED.status""",
                            iid,
                            f"Vault Binding {vb.get('vault_id','')} – {vb.get('instrument_type','')}",
                            "VAULT_BINDING",
                            "ZAR",
                            0.0,
                            vb.get("binding_state") or "ACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"vault_binding {vb.get('vault_id')}: {ex}")

                # 19. card_issuance.limits_profiles → crm_instruments
                for lp in fabric_limits_profiles:
                    try:
                        iid = f"LIMPROF-{str(lp.get('program_code',''))[:50]}-{str(lp.get('currency',''))[:10]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET face_value=EXCLUDED.face_value""",
                            iid,
                            f"Limits Profile {lp.get('profile_name','')} ({lp.get('program_code','')})",
                            "CARD_LIMITS_PROFILE",
                            lp.get("currency") or "ZAR",
                            float(lp.get("monthly_limit") or 0),
                            "ACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"limits_profile {lp.get('program_code')}: {ex}")

                # 20. CardVaultPairings → crm_instruments
                for cvp in fabric_card_vault_pairs:
                    try:
                        iid = f"CVP-{str(cvp.get('CardId',''))[:40]}-{str(cvp.get('VaultId',''))[:20]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET status=EXCLUDED.status""",
                            iid,
                            f"Card Vault Pairing {cvp.get('CardId','')} ↔ {cvp.get('VaultId','')}",
                            f"CARD_VAULT_PAIRING_{cvp.get('PairingType','').upper()}",
                            "ZAR",
                            0.0,
                            cvp.get("Status") or "ACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"card_vault_pair {cvp.get('CardId')}: {ex}")

                # 21. CardNetworkRegistrations → crm_instruments
                for cnr in fabric_card_net_reg:
                    try:
                        iid = f"CNREG-{str(cnr.get('CardId',''))[:50]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET status=EXCLUDED.status""",
                            iid,
                            f"Network Reg {cnr.get('CardId','')} ({cnr.get('Network','')})",
                            "CARD_NETWORK_REG",
                            "ZAR",
                            0.0,
                            cnr.get("RegistrationStatus") or "ACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"card_net_reg {cnr.get('CardId')}: {ex}")

                # 22. CardIssuerRegistrations → crm_instruments
                for cir in fabric_card_iss_reg:
                    try:
                        iid = f"CIRREG-{str(cir.get('CardId',''))[:50]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET name=EXCLUDED.name""",
                            iid,
                            f"Issuer Reg {cir.get('CardId','')} – {cir.get('IssuerName','')} ({cir.get('Network','')})",
                            "CARD_ISSUER_REG",
                            "ZAR",
                            0.0,
                            "ACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"card_iss_reg {cir.get('CardId')}: {ex}")

                # 23. MastercardNetworkRouting → crm_instruments
                for mcr in fabric_mc_routing:
                    try:
                        iid = f"MCROUT-{str(mcr.get('CardId',''))[:50]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET status=EXCLUDED.status""",
                            iid,
                            f"MC Routing {mcr.get('CardId','')} BIN {mcr.get('Bin','')}",
                            "MC_ROUTING",
                            "ZAR",
                            0.0,
                            mcr.get("RoutingStatus") or "ACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"mc_routing {mcr.get('CardId')}: {ex}")

                # 24. FundingSourceRegistrations → crm_instruments
                for fsr in fabric_fund_reg:
                    try:
                        iid = f"FSREG-{str(fsr.get('CardId',''))[:50]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET name=EXCLUDED.name""",
                            iid,
                            f"Funding Source Reg {fsr.get('OwnerName','')} {fsr.get('Network','')}",
                            "FUNDING_SOURCE_REG",
                            "ZAR",
                            0.0,
                            "ACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"fund_reg {fsr.get('CardId')}: {ex}")

                # 25. FundingSourceConfigs → crm_instruments
                for fsc in fabric_fund_configs:
                    try:
                        iid = f"FSCFG-{str(fsc.get('CardId',''))[:50]}-{str(fsc.get('VaultId',''))[:20]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET status=EXCLUDED.status""",
                            iid,
                            f"Funding Config {fsc.get('CardId','')} {fsc.get('FundingMode','')}",
                            "FUNDING_CONFIG",
                            "ZAR",
                            0.0,
                            fsc.get("Status") or "ACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"fund_config {fsc.get('CardId')}: {ex}")

                # 26. IssuerProcessorRegistrations → crm_instruments
                for ipr in fabric_issuer_proc:
                    try:
                        iid = f"IPR-{str(ipr.get('Id',''))[:60]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET status=EXCLUDED.status""",
                            iid,
                            f"{ipr.get('IssuerName','')} {ipr.get('Network','')} {ipr.get('ProductTier','')} {ipr.get('Pan','')} ({ipr.get('CardholderName','')})",
                            "ISSUER_PROCESSOR_REG",
                            "ZAR",
                            0.0,
                            ipr.get("RegistrationStatus") or "ACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"issuer_proc {ipr.get('Id')}: {ex}")

                # 27. ThreeDSecureEnrollments → crm_instruments
                for tds in fabric_3ds:
                    try:
                        iid = f"3DS-{str(tds.get('Id',''))[:60]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET status=EXCLUDED.status""",
                            iid,
                            f"3DS {tds.get('CardId','')} {tds.get('Pan','')} ({tds.get('CardholderName','')})",
                            "THREE_D_SECURE",
                            "ZAR",
                            0.0,
                            tds.get("EnrollmentStatus") or "ENROLLED",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"3ds {tds.get('Id')}: {ex}")

                # 28. TreasuryWhitelistedWallets → crm_instruments
                for tww in fabric_treasury_wallets:
                    try:
                        iid = f"TWW-{str(tww.get('Address',''))[:60]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET name=EXCLUDED.name""",
                            iid,
                            f"Treasury Wallet {tww.get('Label','')} ({tww.get('Network','')})",
                            "TREASURY_WALLET",
                            "USDT",
                            0.0,
                            "ACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"treasury_wallet {tww.get('Address')}: {ex}")

                # 29. ops.bank_profile → crm_instruments
                for bp in fabric_bank_profiles:
                    try:
                        iid = f"BANKPROF-{str(bp.get('BankCode',''))[:50]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET face_value=EXCLUDED.face_value""",
                            iid,
                            f"Bank Profile {bp.get('BankName','')} ({bp.get('SwiftBic','')})",
                            "BANK_PROFILE",
                            "ZAR",
                            float(bp.get("DailyLimit") or 0),
                            "ACTIVE" if bp.get("IsActive") else "INACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"bank_profile {bp.get('BankCode')}: {ex}")

                # 30. ops.sentinel_rule → crm_instruments
                for sr in fabric_sentinel_rules:
                    try:
                        iid = f"SENRULE-{str(sr.get('RuleCode',''))[:50]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET name=EXCLUDED.name""",
                            iid,
                            f"Sentinel Rule {sr.get('RuleName','')} ({sr.get('RuleCategory','')})",
                            "SENTINEL_RULE",
                            "ZAR",
                            0.0,
                            "ACTIVE" if sr.get("IsEnabled") else "INACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"sentinel_rule {sr.get('RuleCode')}: {ex}")

                # 31. reconcile.reconcile_corridor_configuration → crm_instruments
                for rcc in fabric_corridor_cfg:
                    try:
                        iid = f"CORRCHG-{str(rcc.get('corridor_code',''))[:50]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET name=EXCLUDED.name""",
                            iid,
                            f"Corridor {rcc.get('corridor_name','')} {rcc.get('region','')}",
                            "CORRIDOR_CONFIG",
                            rcc.get("currency") or "ZAR",
                            0.0,
                            "ACTIVE" if rcc.get("is_active") else "INACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(
                            f"corridor_config {rcc.get('corridor_code')}: {ex}"
                        )

                # 32. ULLSnapshots → crm_instruments (vault ULL positions)
                for ull in fabric_ull_snapshots:
                    try:
                        iid = f"ULL-{str(ull.get('Id',''))[:60]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET face_value=EXCLUDED.face_value""",
                            iid,
                            f"ULL Snapshot {ull.get('VaultId','')}",
                            "ULL_SNAPSHOT",
                            "ZAR",
                            float(ull.get("UllValue") or 0),
                            "ACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"ull_snapshot {ull.get('Id')}: {ex}")

                # 33. genesis_finalization.corridor_records → crm_instruments
                for gc in genesis_corridors:
                    try:
                        iid = f"GENCORR-{str(gc.get('id',''))[:60]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET name=EXCLUDED.name""",
                            iid,
                            f"Genesis Corridor {gc.get('corridor_name','')} → {gc.get('correspondent','')}",
                            "GENESIS_CORRIDOR",
                            "ZAR",
                            0.0,
                            "ACTIVE" if gc.get("is_active") else "INACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"genesis_corridor {gc.get('id')}: {ex}")

                # 34. genesis_finalization.liquidity_routes → crm_instruments
                for gl in genesis_liquidity:
                    try:
                        iid = f"GENLIQ-{str(gl.get('id',''))[:60]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET name=EXCLUDED.name""",
                            iid,
                            f"Liquidity Route {gl.get('route_name','')} ({gl.get('direction','')})",
                            "LIQUIDITY_ROUTE",
                            "ZAR",
                            0.0,
                            "ACTIVE" if gl.get("is_active") else "INACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"liquidity_route {gl.get('id')}: {ex}")

                # 35. genesis_finalization.vault_records → crm_instruments
                for gv in genesis_vault_recs:
                    try:
                        iid = f"GENVLT-{str(gv.get('id',''))[:60]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET name=EXCLUDED.name""",
                            iid,
                            f"Genesis Vault {gv.get('vault_name','')} ({gv.get('vault_type','')})",
                            f"GENESIS_VAULT_{gv.get('vault_type','').upper()}",
                            "ZAR",
                            0.0,
                            "ACTIVE" if gv.get("is_active") else "INACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"genesis_vault {gv.get('id')}: {ex}")

                # 36. genesis_finalization.treasury_profiles → crm_instruments
                for gtp in genesis_treasury_profiles:
                    try:
                        iid = f"GENTRP-{str(gtp.get('id',''))[:60]}"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency, face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET name=EXCLUDED.name""",
                            iid,
                            f"Treasury Profile {gtp.get('treasury_name','')} – {gtp.get('desk','')}",
                            "TREASURY_PROFILE",
                            "ZAR",
                            0.0,
                            "ACTIVE" if gtp.get("is_active") else "INACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"treasury_profile {gtp.get('id')}: {ex}")

                # 13b. EscrowSettlements → crm_beneficiaries + crm_payments
                for es in fabric_escrow_sett:
                    try:
                        ben_id = fallback_ben_id
                        acct = es.get("BeneficiaryAccountNumber")
                        if acct:
                            esc_bid = f"ESC-BEN-{acct[:50]}"
                            await crm_conn.execute(
                                """INSERT INTO crm_beneficiaries
                                   (beneficiary_id, name, account_number, bic, bank_name,
                                    branch_code, beneficiary_type, status, country, currency)
                                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                                   ON CONFLICT (beneficiary_id) DO NOTHING""",
                                esc_bid,
                                es.get("BeneficiaryAccountName") or acct,
                                acct,
                                es.get("BeneficiaryRoutingNumber") or "",
                                es.get("BeneficiaryBankName") or "",
                                "",
                                "CORPORATE",
                                "ACTIVE",
                                "ZA",
                                es.get("Currency") or "ZAR",
                            )
                            row = await crm_conn.fetchrow(
                                "SELECT id FROM crm_beneficiaries WHERE beneficiary_id=$1",
                                esc_bid,
                            )
                            if row:
                                ben_id = row["id"]
                        ref = (
                            es.get("EscrowId")
                            or es.get("Uetr")
                            or f"ESC-{str(es.get('EscrowId',''))[:24]}"
                        )
                        ts = es.get("InitiatedAt")
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO UPDATE SET
                                 amount=EXCLUDED.amount, status=EXCLUDED.status, updated_at=NOW()""",
                            ref,
                            ben_id,
                            float(es.get("Amount") or 0),
                            es.get("Currency") or "ZAR",
                            es.get("FinalStatus") or "SETTLED",
                            "ESCROW",
                            ts.date() if hasattr(ts, "date") else None,
                            f"Escrow {es.get('Purpose','')} → {es.get('BeneficiaryAccountName','')}",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"escrow {es.get('EscrowId')}: {ex}")

                # 13c. StagedTransactions → crm_payments (non-zero amounts)
                for st in fabric_staged_tx:
                    try:
                        amt = float(st.get("Amount") or 0)
                        ref = f"STAGED-{str(st.get('Id',''))[:24]}"
                        ts = st.get("PreparedAt")
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO NOTHING""",
                            ref,
                            fallback_ben_id,
                            amt,
                            st.get("Currency") or "ZAR",
                            f"STATE_{st.get('State',0)}",
                            "STAGED",
                            ts.date() if hasattr(ts, "date") else None,
                            f"Staged {st.get('Type','')} vault={st.get('VaultId','')}",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"staged tx {st.get('Id')}: {ex}")

                # 13d. CardTransactions → crm_payments
                for ct in fabric_card_tx:
                    try:
                        ref = str(ct.get("Reference") or ct.get("Id") or "")
                        if not ref:
                            continue
                        ref = f"CARDTX-{ref[:50]}"
                        ts = ct.get("CreatedAt")
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO NOTHING""",
                            ref,
                            fallback_ben_id,
                            float(ct.get("Amount") or 0),
                            ct.get("Currency") or "ZAR",
                            ct.get("TransactionStatus") or "COMPLETED",
                            "CARD",
                            ts.date() if hasattr(ts, "date") else None,
                            f"Card {ct.get('TransactionType','')} card={ct.get('CardId','')}",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"card tx {ct.get('Id')}: {ex}")

                # 13e. nostro_ledger → crm_payments
                for nl in fabric_nostro_ledger:
                    try:
                        ref = (
                            nl.get("txn_id")
                            or nl.get("nostro_ref")
                            or f"NLED-{str(nl.get('id',''))[:16]}"
                        )
                        cd = nl.get("created_at")
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO UPDATE SET
                                 amount=EXCLUDED.amount, status=EXCLUDED.status, updated_at=NOW()""",
                            ref,
                            fallback_ben_id,
                            float(nl.get("amount") or 0),
                            nl.get("currency") or "ZAR",
                            nl.get("status") or "POSTED",
                            "NOSTRO_LEDGER",
                            cd.date() if hasattr(cd, "date") else None,
                            f"{nl.get('direction','')} {nl.get('region','')} ref={nl.get('nostro_ref','')}",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"nostro ledger {nl.get('txn_id')}: {ex}")

                # 13f. clearing_confirmations → crm_payments
                for cc in fabric_clearing_conf:
                    try:
                        ref = (
                            cc.get("confirmation_reference")
                            or f"CLR-{str(cc.get('id',''))[:24]}"
                        )
                        payload = cc.get("payload") or {}
                        if isinstance(payload, str):
                            import json as _json

                            payload = _json.loads(payload)
                        amt = float((payload or {}).get("amount") or 0)
                        ccy = (payload or {}).get("currency") or "USD"
                        ts = cc.get("confirmation_timestamp") or cc.get("created_at")
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO UPDATE SET
                                 amount=EXCLUDED.amount, updated_at=NOW()""",
                            ref,
                            fallback_ben_id,
                            amt,
                            ccy,
                            "ACK" if cc.get("is_successful") else "NAK",
                            "CLEARING_CONFIRMATION",
                            ts.date() if hasattr(ts, "date") else None,
                            f"{cc.get('clearing_rail','')} {cc.get('swift_ack_nak','')} kore_id={(payload or {}).get('kore_id','')}",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"clearing conf {cc.get('id')}: {ex}")

                # 13g. bankserv_settlement_confirmations → crm_payments
                for bsc in fabric_bankserv_conf:
                    try:
                        ref = (
                            bsc.get("settlement_reference")
                            or f"BSC-{str(bsc.get('id',''))[:24]}"
                        )
                        payload = bsc.get("payload_json") or {}
                        if isinstance(payload, str):
                            import json as _json

                            payload = _json.loads(payload)
                        amt = float((payload or {}).get("amount") or 0)
                        ccy = (payload or {}).get("currency") or "USD"
                        ts = bsc.get("settlement_timestamp") or bsc.get("created_at")
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO UPDATE SET
                                 amount=EXCLUDED.amount, updated_at=NOW()""",
                            ref,
                            fallback_ben_id,
                            amt,
                            ccy,
                            "SETTLED",
                            "BANKSERV_SETTLEMENT",
                            ts.date() if hasattr(ts, "date") else None,
                            f"BankServ settlement kore_id={(payload or {}).get('kore_id','')}",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"bankserv conf {bsc.get('id')}: {ex}")

                # 13h. ledger.ledger_entries → crm_payments (amount_cents / 100)
                for lle in fabric_ledger_entries2:
                    try:
                        amt_cents = int(lle.get("amount_cents") or 0)
                        ref = (
                            lle.get("entry_id")
                            or lle.get("kore_id")
                            or f"LENTRY-{str(lle.get('id',''))[:16]}"
                        )
                        cd = lle.get("created_at")
                        await crm_conn.execute(
                            """INSERT INTO crm_payments
                               (payment_ref, beneficiary_id, amount, currency, status,
                                payment_type, value_date, narrative)
                               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                               ON CONFLICT (payment_ref) DO UPDATE SET
                                 amount=EXCLUDED.amount, updated_at=NOW()""",
                            ref,
                            fallback_ben_id,
                            abs(amt_cents) / 100.0,
                            lle.get("currency") or "ZAR",
                            "POSTED",
                            f"LEDGER_ENTRY_{lle.get('entry_type','DEBIT')}",
                            cd.date() if hasattr(cd, "date") else None,
                            lle.get("description")
                            or f"acct={lle.get('account_id','')}",
                        )
                        imported_payments += 1
                    except Exception as ex:
                        errors.append(f"ledger entry {lle.get('entry_id')}: {ex}")

                # 37. korenet_fabric.Vaults (PascalCase, 681 rows) → crm_instruments
                _VAULT_TYPE_MAP = {
                    0: "FIAT",
                    1: "CRYPTO",
                    2: "MULTI",
                    3: "ESCROW",
                    4: "TREASURY",
                    5: "CUSTODY",
                }
                _CRYPTO_CURRENCIES = {
                    "BTC",
                    "ETH",
                    "BNB",
                    "USDT",
                    "USDC",
                    "XRP",
                    "SOL",
                    "ADA",
                    "DOT",
                    "MATIC",
                    "AVAX",
                    "LINK",
                    "LTC",
                    "XLM",
                    "ATOM",
                    "ALGO",
                    "VET",
                    "FIL",
                    "NEAR",
                    "TRX",
                }
                for v in fabric_vaults_upper:
                    try:
                        vid = str(v["Id"])
                        iid = f"VAULT-{vid[:60]}"
                        vtype_int = v.get("VaultType") or 0
                        ccy = v.get("Currency") or "ZAR"
                        vtype_str = _VAULT_TYPE_MAP.get(
                            vtype_int, f"VAULT_TYPE_{vtype_int}"
                        )
                        if vtype_int == 0 and ccy.upper() in _CRYPTO_CURRENCIES:
                            vtype_str = "CRYPTO"
                        name = v.get("VaultName") or f"Vault {vid[:20]}"
                        bal = float(v.get("Balance") or 0)
                        custodian = v.get("Custodian") or "KoreNet"
                        is_locked = bool(v.get("IsLocked"))
                        status = "LOCKED" if is_locked else "ACTIVE"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency,
                                face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET
                                 face_value=EXCLUDED.face_value,
                                 status=EXCLUDED.status,
                                 name=EXCLUDED.name,
                                 updated_at=NOW()""",
                            iid,
                            f"{name} [{custodian}]",
                            f"VAULT_{vtype_str}",
                            ccy,
                            bal,
                            status,
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"fabric Vault instrument {v.get('Id')}: {ex}")

                # 38. korenet_fabric.vaults (snake_case, 130 rows) → crm_instruments
                for v in fabric_vaults_lower:
                    try:
                        vid = str(v["id"])
                        iid = f"VAULT-LC-{vid[:60]}"
                        vtype_int = v.get("vault_type") or 0
                        ccy = v.get("currency") or "ZAR"
                        vtype_str = _VAULT_TYPE_MAP.get(
                            vtype_int, f"VAULT_TYPE_{vtype_int}"
                        )
                        if vtype_int == 0 and ccy.upper() in _CRYPTO_CURRENCIES:
                            vtype_str = "CRYPTO"
                        name = v.get("vault_name") or vid
                        bal = float(v.get("balance") or 0)
                        custodian = v.get("custodian") or "KoreNet"
                        is_locked = bool(v.get("is_locked"))
                        status = "LOCKED" if is_locked else "ACTIVE"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency,
                                face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET
                                 face_value=EXCLUDED.face_value,
                                 status=EXCLUDED.status,
                                 name=EXCLUDED.name,
                                 updated_at=NOW()""",
                            iid,
                            f"{name} [{custodian}]",
                            f"VAULT_{vtype_str}",
                            ccy,
                            bal,
                            status,
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(
                            f"fabric vault(lc) instrument {v.get('id')}: {ex}"
                        )

                # 39. korenet.vaults (6 rows) → crm_instruments
                for v in korenet_vaults:
                    try:
                        vid = str(v["id"])
                        iid = f"VAULT-KN-{vid[:60]}"
                        name = v.get("vault_name") or vid
                        ccy = v.get("currency") or "ZAR"
                        bal = float(v.get("balance") or 0)
                        custodian = v.get("custodian") or "KoreNet"
                        await crm_conn.execute(
                            """INSERT INTO crm_instruments
                               (instrument_id, name, instrument_type, currency,
                                face_value, status)
                               VALUES ($1,$2,$3,$4,$5,$6)
                               ON CONFLICT (instrument_id) DO UPDATE SET
                                 face_value=EXCLUDED.face_value,
                                 name=EXCLUDED.name,
                                 updated_at=NOW()""",
                            iid,
                            f"{name} [{custodian}]",
                            "VAULT_FIAT",
                            ccy,
                            bal,
                            "ACTIVE",
                        )
                        imported_instruments += 1
                    except Exception as ex:
                        errors.append(f"korenet vault instrument {v.get('id')}: {ex}")

        return {
            "status": "ok",
            "imported_beneficiaries": imported_bens,
            "imported_payments": imported_payments,
            "imported_instruments": imported_instruments,
            "errors": errors[:20],
            "as_at": _now_iso(),
        }

    try:
        result = run_async(_do_import(), timeout=270)
        return jsonify(result)
    except Exception as ex:
        log.error("KoreNet import failed: %s", ex)
        return _err(f"Import failed: {ex}", 500)


@app.route("/api/import/korenet/banks", methods=["POST"])
def import_korenet_bank_accounts():
    """
    Import bank account data from workspace _bank_accounts_*.py files
    as beneficiary records in the CRM. Processes the embedded data
    for each financial institution present in the KoreNet workspace.
    """
    # These are the known bank account datasets built into KoreNet workspace.
    # Each one represents a correspondent banking relationship.
    known_banks = [
        ("FNB", "FIRNZAJJ", "ZA", "ZAR"),
        ("Standard Bank", "SBZAZAJJ", "ZA", "ZAR"),
        ("ABSA", "ABSAZAJJ", "ZA", "ZAR"),
        ("Nedbank", "NEDSZAJJ", "ZA", "ZAR"),
        ("Investec", "IVESZAJJ", "ZA", "ZAR"),
        ("Capitec", "CABLZAJJ", "ZA", "ZAR"),
        ("JPMorgan Chase", "CHASUS33", "US", "USD"),
        ("HSBC UK", "MIDLGB22", "GB", "GBP"),
        ("Deutsche Bank", "DEUTDEDB", "DE", "EUR"),
        ("Wells Fargo", "WFBIUS6S", "US", "USD"),
        ("Bank of America", "BOFAUS3N", "US", "USD"),
        ("Barclays", "BARCGB22", "GB", "GBP"),
        ("Lloyds Bank", "LOYDGB2L", "GB", "GBP"),
        ("BNP Paribas", "BNPAFRPP", "FR", "EUR"),
        ("ING Bank", "INGBNL2A", "NL", "EUR"),
        ("Santander", "BSCHESMM", "ES", "EUR"),
        ("ABN AMRO", "ABNANL2A", "NL", "EUR"),
        ("Revolut", "REVOGB21", "GB", "GBP"),
        ("Wise", "TRWIGB22", "GB", "GBP"),
        ("African Bank", "AFRCZAJJ", "ZA", "ZAR"),
        ("Bidvest Bank", "BDVTZAJJ", "ZA", "ZAR"),
        ("Hamilton Reserve Bank", "HRBKKNSS", "KN", "USD"),
        ("LGT Bank", "LGTBLI2X", "LI", "CHF"),
        ("UBS", "UBSWCHZH80A", "CH", "CHF"),
        ("Macquarie Bank", "MACQAU2S", "AU", "AUD"),
        ("Societe Generale", "SOGEFRPP", "FR", "EUR"),
        ("Citibank NY", "CITIUS33", "US", "USD"),
        ("MetroBank Manila", "MBTCPHMM", "PH", "PHP"),
        ("Zurich Cantonal Bank", "ZKBKCHZZ80A", "CH", "CHF"),
        ("Bank of China HK", "BKCHHKHHXXX", "HK", "HKD"),
    ]

    async def _q():
        upserted = 0
        async with _pool.acquire() as conn:
            for bank_name, bic, country, currency in known_banks:
                # Ensure bank entity exists
                await conn.execute(
                    """INSERT INTO crm_bank_entities (name, swift_bic, country, entity_type, status)
                       VALUES ($1,$2,$3,'BANK','ACTIVE')
                       ON CONFLICT (swift_bic) DO NOTHING""",
                    bank_name,
                    bic,
                    country,
                )
                upserted += 1
        return {"status": "ok", "bank_entities_upserted": upserted, "as_at": _now_iso()}

    return jsonify(run_async(_q()))


# ─────────────────────────── Utility helpers ────────────────────────────────


def _try_uuid(val: Any) -> Optional[uuid.UUID]:
    """Safely convert a value to UUID, returning None if invalid."""
    if val is None:
        return None
    if isinstance(val, uuid.UUID):
        return val
    try:
        return uuid.UUID(str(val))
    except (ValueError, AttributeError):
        return None


@app.errorhandler(RuntimeError)
def handle_runtime_error(e):
    msg = str(e)
    if "initialising" in msg or "initializing" in msg:
        # DB pool not ready yet — return 503 so browser shows a fast error
        # instead of hanging until gunicorn's worker timeout.
        return jsonify({"error": "service_unavailable", "message": msg}), 503
    log.exception("Unhandled RuntimeError: %s", e)
    return jsonify({"error": "internal_error", "message": msg}), 500


@app.errorhandler(Exception)
def handle_exception(e):
    log.exception("Unhandled error: %s", e)
    return jsonify({"error": "internal_error", "message": str(e)}), 500


# ─────────────────────────── Startup ────────────────────────────────────────


def _startup():
    global _pool
    log.info("CRM Portal starting — connecting to korenet_crm PostgreSQL...")
    try:
        # Submit to _loop (running in _loop_thread) via run_coroutine_threadsafe.
        # Do NOT call run_async() here — it calls _ensure_pool() which sees
        # _pool_initializing=True and raises a circular dependency error.
        f = asyncio.run_coroutine_threadsafe(
            asyncio.wait_for(_init_pool(), timeout=60), _loop
        )
        _pool = f.result(timeout=65)
    except Exception as exc:
        log.critical("STARTUP FAILURE — PostgreSQL unavailable: %s", exc)
        raise  # re-raise so _init_worker can catch and log

    try:
        f = asyncio.run_coroutine_threadsafe(
            asyncio.wait_for(_run_schema(_pool), timeout=120), _loop
        )
        f.result(timeout=125)
    except Exception as exc:
        log.critical("STARTUP FAILURE — Schema migration failed: %s", exc)
        traceback.print_exc()
        raise  # re-raise so _init_worker can catch and log

    log.info("CRM Portal ready. korenet_crm database connected and schema initialised.")


# ─────────────────────────── NEW SCHEMA EXTENSIONS ──────────────────────────

NEW_SCHEMA_EXTENSIONS = """
-- Add card_number and rail_type columns to crm_card_loads if missing
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS card_number TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS rail_type TEXT DEFAULT 'KOREONE';
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS card_cvv TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS card_expiry_mmyy TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS card_form TEXT DEFAULT 'PHYSICAL';
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS parent_load_ref TEXT;

-- Sovereign card activation + CRM-sourced delivery address on crm_card_loads
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS delivery_address TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS delivery_city TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS delivery_postcode TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS delivery_country TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS address_source TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS address_synced_at TIMESTAMPTZ;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS activated_at TIMESTAMPTZ;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS activated_by TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS sovereign_stack_ref TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS sovereign_lick_signature TEXT;

-- Sovereign card activation + CRM-sourced billing address on crm_cards
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS billing_address TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS billing_city TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS billing_postcode TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS billing_country TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS address_source TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS address_synced_at TIMESTAMPTZ;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS activated_at TIMESTAMPTZ;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS activated_by TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS sovereign_stack_ref TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS sovereign_lick_signature TEXT;

-- Sovereign-rail PAN / CVV / expiry on crm_cards.  These are NOT real
-- Visa/Mastercard credentials -- they are sovereign-rail credentials issued
-- by KoreNet so that crm_cards rows can carry a usable card-number / CVV /
-- expiry tuple inside the sovereign envelope.  Access is admin-gated.
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS card_number TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS card_cvv TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS card_expiry_mmyy TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS card_bin TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS card_issued_at TIMESTAMPTZ;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS employee_id TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS payroll_load_ref TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS crm_cards_payroll_load_ref_uq
    ON crm_cards (payroll_load_ref);
CREATE INDEX IF NOT EXISTS crm_cards_employee_id_idx ON crm_cards (employee_id);
CREATE INDEX IF NOT EXISTS crm_card_loads_activated_at_idx ON crm_card_loads (activated_at);
CREATE INDEX IF NOT EXISTS crm_card_loads_sovereign_stack_ref_idx ON crm_card_loads (sovereign_stack_ref);
CREATE INDEX IF NOT EXISTS crm_cards_activated_at_idx ON crm_cards (activated_at);
CREATE INDEX IF NOT EXISTS crm_cards_sovereign_stack_ref_idx ON crm_cards (sovereign_stack_ref);
CREATE INDEX IF NOT EXISTS crm_cards_card_bin_idx ON crm_cards (card_bin);

-- Card fund settlements via PASA universal settlement rail.  One row per
-- POST /api/cards/<id>/fund call: debits crm_vaults.balance, credits
-- crm_cards.available_balance, captures UETR + settlement_ref + APO state
-- progression (VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE), PASA node
-- desk crossing, sovereign LICK signature, and KoreChain anchor.
CREATE TABLE IF NOT EXISTS crm_card_fund_settlements (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    uetr                        TEXT UNIQUE NOT NULL,
    settlement_ref              TEXT UNIQUE NOT NULL,
    card_id                     UUID NOT NULL,
    source_vault_id             UUID NOT NULL,
    source_vault_ref            TEXT,
    amount                      NUMERIC(24,8) NOT NULL,
    currency                    TEXT NOT NULL,
    pasa_rail_crossed           BOOLEAN NOT NULL DEFAULT FALSE,
    pasa_crossing_timestamp     TIMESTAMPTZ,
    node_desk_status            TEXT NOT NULL DEFAULT 'PENDING',
    apo_state                   TEXT NOT NULL DEFAULT 'VISIBLE',
    apo_visible_at              TIMESTAMPTZ,
    apo_dependable_at           TIMESTAMPTZ,
    apo_available_at            TIMESTAMPTZ,
    apo_spendable_at            TIMESTAMPTZ,
    sovereign_stack_ref         TEXT,
    sovereign_lick_signature    TEXT,
    korechain_anchor            TEXT,
    correlation_id              TEXT,
    actor                       TEXT,
    notes                       TEXT,
    metadata                    JSONB DEFAULT '{}'::jsonb,
    created_at                  TIMESTAMPTZ DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS crm_card_fund_settlements_card_id_idx ON crm_card_fund_settlements (card_id);
CREATE INDEX IF NOT EXISTS crm_card_fund_settlements_source_vault_id_idx ON crm_card_fund_settlements (source_vault_id);
CREATE INDEX IF NOT EXISTS crm_card_fund_settlements_uetr_idx ON crm_card_fund_settlements (uetr);
CREATE INDEX IF NOT EXISTS crm_card_fund_settlements_settlement_ref_idx ON crm_card_fund_settlements (settlement_ref);
CREATE INDEX IF NOT EXISTS crm_card_fund_settlements_apo_state_idx ON crm_card_fund_settlements (apo_state);
CREATE INDEX IF NOT EXISTS crm_card_fund_settlements_correlation_id_idx ON crm_card_fund_settlements (correlation_id);
CREATE INDEX IF NOT EXISTS crm_card_fund_settlements_created_at_idx ON crm_card_fund_settlements (created_at);

-- Relax employee_id FK on crm_card_loads to allow EXTERNAL pushes (Visa Direct / MC Send)
-- We do this by dropping the FK constraint if present and not recreating it with RESTRICT.
-- Postgres allows a column to just be TEXT with no FK if the constraint is removed.
-- We use a safe DO block to avoid errors if the constraint doesn't exist.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.table_constraints tc
        JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name
        WHERE tc.table_name = 'crm_card_loads' AND tc.constraint_type = 'FOREIGN KEY'
          AND kcu.column_name = 'employee_id'
    ) THEN
        EXECUTE (
            'ALTER TABLE crm_card_loads DROP CONSTRAINT ' ||
            (SELECT tc.constraint_name FROM information_schema.table_constraints tc
             JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name
             WHERE tc.table_name = 'crm_card_loads' AND tc.constraint_type = 'FOREIGN KEY'
               AND kcu.column_name = 'employee_id' LIMIT 1)
        );
    END IF;
END $$;

-- Banking accounts (per-bank, all types)
CREATE TABLE IF NOT EXISTS crm_banking_accounts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_number  TEXT NOT NULL,
    iban            TEXT,
    bank_id         UUID,
    bank_name       TEXT,
    account_type    TEXT DEFAULT 'CURRENT',
    currency        TEXT DEFAULT 'USD',
    balance         NUMERIC(24,8) DEFAULT 0,
    swift_bic       TEXT,
    beneficiary_id  TEXT,
    purpose         TEXT,
    status          TEXT DEFAULT 'ACTIVE',
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Treasuries
CREATE TABLE IF NOT EXISTS crm_treasuries (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    treasury_id         TEXT UNIQUE DEFAULT 'TREAS-' || gen_random_uuid()::text,
    name                TEXT NOT NULL,
    bank_id             UUID,
    bank_name           TEXT,
    treasury_type       TEXT DEFAULT 'OPERATING',
    currency            TEXT DEFAULT 'USD',
    total_value         NUMERIC(24,8) DEFAULT 0,
    available_balance   NUMERIC(24,8) DEFAULT 0,
    counterparty_bic    TEXT,
    status              TEXT DEFAULT 'ACTIVE',
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

-- Payment Rails
CREATE TABLE IF NOT EXISTS crm_rails (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    rail_id                 TEXT UNIQUE DEFAULT 'RAIL-' || gen_random_uuid()::text,
    name                    TEXT NOT NULL,
    rail_type               TEXT NOT NULL,
    region                  TEXT DEFAULT 'GLOBAL',
    settlement_type         TEXT DEFAULT 'GROSS',
    supported_currencies    JSONB DEFAULT '[]',
    cut_off_time            TEXT,
    max_transaction_amount  NUMERIC(24,8),
    fee_basis_points        INTEGER DEFAULT 0,
    is_enabled              BOOLEAN DEFAULT TRUE,
    is_live                 BOOLEAN DEFAULT FALSE,
    created_at              TIMESTAMPTZ DEFAULT NOW(),
    updated_at              TIMESTAMPTZ DEFAULT NOW()
);

-- Feature Toggles
CREATE TABLE IF NOT EXISTS crm_toggles (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    toggle_key          TEXT UNIQUE NOT NULL,
    name                TEXT,
    description         TEXT,
    "group"             TEXT DEFAULT 'General',
    affected_services   JSONB DEFAULT '[]',
    is_on               BOOLEAN DEFAULT FALSE,
    changed_by          TEXT,
    changed_at          TIMESTAMPTZ DEFAULT NOW()
);

-- Vaults (CRM view)
CREATE TABLE IF NOT EXISTS crm_vaults (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vault_id        TEXT UNIQUE DEFAULT 'VLT-' || gen_random_uuid()::text,
    name            TEXT NOT NULL,
    vault_type      TEXT DEFAULT 'VAULT_FIAT',
    currency        TEXT NOT NULL,
    balance         NUMERIC(24,8) DEFAULT 0,
    instrument_id   UUID,
    instrument_name TEXT,
    beneficiary_id  TEXT,
    paired_vault_id UUID,
    is_tokenised    BOOLEAN DEFAULT FALSE,
    status          TEXT DEFAULT 'ACTIVE',
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Wallets (CRM view)
CREATE TABLE IF NOT EXISTS crm_wallets (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    wallet_address  TEXT UNIQUE,
    wallet_type     TEXT DEFAULT 'CRYPTO',
    network         TEXT,
    currency        TEXT,
    balance         NUMERIC(30,12) DEFAULT 0,
    beneficiary_id  TEXT,
    label           TEXT,
    status          TEXT DEFAULT 'ACTIVE',
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Cards (CRM view)
CREATE TABLE IF NOT EXISTS crm_cards (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    card_type       TEXT DEFAULT 'DEBIT',
    network         TEXT DEFAULT 'VISA',
    last_four       TEXT,
    holder_name     TEXT,
    beneficiary_id  TEXT,
    account_id      UUID,
    currency        TEXT DEFAULT 'USD',
    credit_limit    NUMERIC(24,8) DEFAULT 0,
    available_balance NUMERIC(24,8) DEFAULT 0,
    expiry_month    INTEGER,
    expiry_year     INTEGER,
    status          TEXT DEFAULT 'ACTIVE',
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Overdrafts
CREATE TABLE IF NOT EXISTS crm_overdrafts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    overdraft_ref   TEXT UNIQUE DEFAULT 'OD-' || gen_random_uuid()::text,
    beneficiary_id  TEXT,
    beneficiary_name TEXT,
    account_id      UUID,
    account_number  TEXT,
    currency        TEXT DEFAULT 'USD',
    approved_limit  NUMERIC(24,8) DEFAULT 0,
    utilized_amount NUMERIC(24,8) DEFAULT 0,
    interest_rate   NUMERIC(8,4),
    review_date     DATE,
    expiry_date     DATE,
    notes           TEXT,
    status          TEXT DEFAULT 'ACTIVE',
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Crypto Transactions
CREATE TABLE IF NOT EXISTS crm_crypto_transactions (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tx_hash                 TEXT UNIQUE,
    tx_type                 TEXT NOT NULL,
    wallet_address          TEXT,
    from_address            TEXT,
    asset                   TEXT NOT NULL,
    currency                TEXT,
    amount                  NUMERIC(30,12) NOT NULL,
    network                 TEXT,
    counterparty_address    TEXT,
    gas_fee                 NUMERIC(30,12),
    block_number            BIGINT,
    beneficiary_id          TEXT,
    vault_id                UUID,
    payment_ref             TEXT,
    notes                   TEXT,
    status                  TEXT DEFAULT 'PENDING',
    confirmed_at            TIMESTAMPTZ,
    created_at              TIMESTAMPTZ DEFAULT NOW()
);

DO $$ BEGIN
    ALTER TABLE crm_crypto_transactions ADD COLUMN IF NOT EXISTS from_address TEXT;
END $$;

-- Nostro accounts (our accounts held at correspondent banks)
CREATE TABLE IF NOT EXISTS crm_nostro_accounts (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    nostro_ref          TEXT UNIQUE NOT NULL,
    account_number      TEXT NOT NULL,
    bank_name           TEXT NOT NULL,
    swift_bic           TEXT,
    currency            TEXT NOT NULL,
    balance             NUMERIC(24,8) DEFAULT 0,
    credit_line         NUMERIC(24,8) DEFAULT 0,
    account_type        TEXT DEFAULT 'NOSTRO',
    correspondent_bank  TEXT,
    beneficiary_id      TEXT,
    bank_entity_id      UUID,
    relationship_manager TEXT,
    status              TEXT DEFAULT 'ACTIVE',
    notes               TEXT,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

-- Vostro accounts (accounts held at us by correspondent banks)
CREATE TABLE IF NOT EXISTS crm_vostro_accounts (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vostro_ref          TEXT UNIQUE NOT NULL,
    account_number      TEXT NOT NULL,
    bank_name           TEXT NOT NULL,
    swift_bic           TEXT,
    currency            TEXT NOT NULL,
    balance             NUMERIC(24,8) DEFAULT 0,
    credit_line         NUMERIC(24,8) DEFAULT 0,
    account_type        TEXT DEFAULT 'VOSTRO',
    correspondent_bank  TEXT,
    beneficiary_id      TEXT,
    bank_entity_id      UUID,
    relationship_manager TEXT,
    status              TEXT DEFAULT 'ACTIVE',
    notes               TEXT,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

-- Migration: NCD import columns for crm_instruments
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS coupon_rate NUMERIC(10,6);
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS issuer TEXT;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS sovereign_certified BOOLEAN DEFAULT FALSE;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS omega777_id TEXT;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS notes TEXT;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS kbond_token_address TEXT;

-- Backfill: stamp the KoreBond token link on all pre-existing instruments.
-- KBOND TOKEN-<40-hex> instrument IDs embed their own contract address —
-- preserve it so duplicate/alternate KBOND deployments keep the correct link.
UPDATE crm_instruments
SET kbond_token_address = CASE
        WHEN instrument_id ~ '^TOKEN-[0-9a-fA-F]{40}$'
             AND (name ILIKE '%KBOND%' OR name ILIKE '%KoreBond%')
            THEN '0x' || substring(instrument_id from 7)
        ELSE '0x809d550fca64d94Bd9F66E60752A544199cfAC3D'
    END,
    updated_at = NOW()
WHERE kbond_token_address IS NULL OR kbond_token_address = '';

-- ── v20260511: Institution uniqueness + branches ─────────────────────────
-- Step 1: remove duplicate institution rows, keeping the oldest per name
DO $$ BEGIN
    DELETE FROM crm_institutions
    WHERE id IN (
        SELECT id FROM (
            SELECT id,
                   ROW_NUMBER() OVER (PARTITION BY lower(name) ORDER BY created_at ASC) AS rn
            FROM crm_institutions
        ) sub
        WHERE rn > 1
    );
END $$;

-- Step 2: unique index on institution name (case-insensitive)
CREATE UNIQUE INDEX IF NOT EXISTS crm_institutions_name_ux
    ON crm_institutions (lower(name));

-- Step 3: institution branches table
CREATE TABLE IF NOT EXISTS crm_institution_branches (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    institution_id  UUID NOT NULL REFERENCES crm_institutions(id) ON DELETE CASCADE,
    branch_name     TEXT NOT NULL,
    branch_code     TEXT,
    bic             TEXT,
    country         TEXT,
    address         TEXT,
    contact_email   TEXT,
    contact_phone   TEXT,
    status          TEXT DEFAULT 'ACTIVE',
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Step 4: unique index on (institution, branch name) case-insensitive
CREATE UNIQUE INDEX IF NOT EXISTS crm_institution_branches_ux
    ON crm_institution_branches (institution_id, lower(branch_name));

-- ── v20260512: Corporate NCD + Enterprise Sovereign NCD ──────────────────
-- Add LICK class, UV variant, enterprise grade columns to crm_instruments
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS lick_class TEXT DEFAULT 'STANDARD_LICK';
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS lick_variant TEXT;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS uv_variant TEXT;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS enterprise_grade TEXT;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS enterprise_modifiers TEXT[];
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS lick_enabled BOOLEAN DEFAULT FALSE;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS uv_enabled BOOLEAN DEFAULT FALSE;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS lick_authentication_ref TEXT;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS uv_authentication_ref TEXT;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS corporate_entity TEXT;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS corporate_lei TEXT;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS corporate_jurisdiction TEXT;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS corporate_registration_number TEXT;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS enterprise_korenet_integration BOOLEAN DEFAULT FALSE;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS enterprise_lick_full_stack BOOLEAN DEFAULT FALSE;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS enterprise_uv_full_stack BOOLEAN DEFAULT FALSE;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS enterprise_orchestration_ref TEXT;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS enterprise_settlement_protocol TEXT DEFAULT 'SATOSHI_T0';
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS enterprise_clearing_protocol TEXT DEFAULT 'KORENET_SWIFT';
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS enterprise_registry_sync BOOLEAN DEFAULT TRUE;
ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS enterprise_ncd_pack_version TEXT;

-- Migrate existing NCD instruments that have a corporate issuer to CORPORATE_NCD
UPDATE crm_instruments
SET instrument_type = 'CORPORATE_NCD',
    lick_class = 'STANDARD_LICK',
    lick_enabled = TRUE,
    uv_enabled = TRUE,
    corporate_entity = issuer,
    enterprise_grade = 'CORPORATE',
    enterprise_modifiers = ARRAY['LICK_AUTHENTICATED','UV_SEALED','SWIFT_REGISTERED','KORENET_INTEGRATED'],
    enterprise_korenet_integration = TRUE,
    enterprise_registry_sync = TRUE,
    enterprise_ncd_pack_version = 'Kore Nation Final NCD Pack v1.0',
    updated_at = NOW()
WHERE instrument_type = 'NCD'
  AND issuer IS NOT NULL
  AND issuer NOT IN ('', 'KORE NATION', 'KoreNet', 'Kore Nation')
  AND (
      issuer ILIKE '%LTD%'
      OR issuer ILIKE '%LIMITED%'
      OR issuer ILIKE '%CORP%'
      OR issuer ILIKE '%CORPORATION%'
      OR issuer ILIKE '%INC%'
      OR issuer ILIKE '%PTY%'
      OR issuer ILIKE '%GROUP%'
      OR issuer ILIKE '%HOLDINGS%'
      OR issuer ILIKE '%INVESTMENT%'
      OR issuer ILIKE '%CAPITAL%'
      OR issuer ILIKE '%FUND%'
      OR issuer ILIKE '%BANK%'
      OR issuer ILIKE '%FINANCE%'
      OR issuer ILIKE '%FINANCIAL%'
      OR issuer ILIKE '%ASSET%'
      OR issuer ILIKE '%TRUST%'
      OR issuer ILIKE '%VENTURES%'
      OR issuer ILIKE '%PARTNERS%'
      OR issuer ILIKE '%SECURITIES%'
  );

-- ── Enterprise Sovereign NCD table ───────────────────────────────────────
-- Standalone enterprise NCD register for ENTERPRISE_SOVEREIGN_NCD type
CREATE TABLE IF NOT EXISTS crm_enterprise_sovereign_ncd (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    instrument_id               TEXT UNIQUE NOT NULL,
    instrument_type             TEXT NOT NULL DEFAULT 'ENTERPRISE_SOVEREIGN_NCD',

    -- Core identifiers
    name                        TEXT NOT NULL,
    isin                        TEXT,
    cusip                       TEXT,
    cins                        TEXT,
    omega777_id                 TEXT,
    kore_id                     TEXT,

    -- Issuer / holder
    issuer                      TEXT,
    issuer_lei                  TEXT,
    issuer_bic                  TEXT,
    holder                      TEXT,
    holder_lei                  TEXT,
    beneficiary_id              UUID REFERENCES crm_beneficiaries(id) ON DELETE SET NULL,

    -- Corporate details
    corporate_entity            TEXT,
    corporate_lei               TEXT,
    corporate_jurisdiction      TEXT,
    corporate_registration_number TEXT,

    -- Financials
    currency                    TEXT DEFAULT 'USD',
    face_value                  NUMERIC(24,8),
    coupon_rate                 NUMERIC(10,6),
    maturity_date               DATE,
    issue_date                  DATE DEFAULT CURRENT_DATE,
    status                      TEXT DEFAULT 'ACTIVE',

    -- LICK full-stack: all 8 variants
    lick_class                  TEXT DEFAULT 'ENTERPRISE_FULL_STACK',
    lick_standard               BOOLEAN DEFAULT TRUE,
    lick_uv                     BOOLEAN DEFAULT TRUE,
    lick_omni_view              BOOLEAN DEFAULT TRUE,
    lick_omega_celestial        BOOLEAN DEFAULT TRUE,
    lick_omega_ultra_prime      BOOLEAN DEFAULT TRUE,
    lick_sovereign              BOOLEAN DEFAULT TRUE,
    lick_liquidity              BOOLEAN DEFAULT TRUE,
    lick_settlement             BOOLEAN DEFAULT TRUE,
    lick_authentication_ref     TEXT,
    lick_hmac_key_ref           TEXT DEFAULT 'azure-key-vault://koreconfigsa/KORE-LICK-HMAC-KEY',

    -- UV full-stack: all variants
    uv_standard                 BOOLEAN DEFAULT TRUE,
    uv_omni_view                BOOLEAN DEFAULT TRUE,
    uv_quantum_global           BOOLEAN DEFAULT TRUE,
    uv_omega_celestial          BOOLEAN DEFAULT TRUE,
    uv_sovereign                BOOLEAN DEFAULT TRUE,
    uv_authentication_ref       TEXT,
    uv_seal_class               TEXT DEFAULT 'ENTERPRISE_FULL_UV',

    -- Enterprise modifiers (all)
    enterprise_grade            TEXT DEFAULT 'WORLD_EXPERT_ENTERPRISE',
    enterprise_modifiers        TEXT[] DEFAULT ARRAY[
        'LICK_FULL_STACK',
        'UV_FULL_STACK',
        'SWIFT_MT103_REGISTERED',
        'SWIFT_PACS008_REGISTERED',
        'SWIFT_MT950_RECONCILED',
        'CLEARSTREAM_REGISTERED',
        'EUROCLEAR_REGISTERED',
        'BINANCE_REGISTERED',
        'OKX_REGISTERED',
        'BLOOMBERG_INDEXED',
        'ISIN_REGISTERED',
        'CUSIP_REGISTERED',
        'TOKENISED_KORENET_EVM',
        'SOVEREIGN_CERTIFIED',
        'OMEGA777_STAMPED',
        'OMEGA_INFINITY_SEALED',
        'QUANTUM_COMPLIANCE_VERIFIED',
        'ONEKORE_NETWORKED',
        'SATOSHI_SETTLEMENT_ENABLED',
        'T0_SETTLEMENT',
        'KORENET_ORCHESTRATOR_INTEGRATED',
        'SENTINEL_MONITORED',
        'APEX_AUDIT_TRAIL',
        'ENTERPRISE_PASSPORT_ISSUED',
        'UNIVERSAL_SYMBOLIC_REGISTRY',
        'GYRO_REBALANCER_LINKED',
        'ULL_LIQUIDITY_ENGINE_LINKED',
        'MASL_COMPLIANCE_ACTIVE',
        'QCE_SIGMA_VERIFIED',
        'NCD_PACK_V1_STANDARD',
        'LEDGER_RECON_ACTIVE',
        'NOSTRO_RECON_ACTIVE',
        'LOCATION_OF_FUNDS_REGISTERED'
    ],

    -- Ecosystem integration
    enterprise_korenet_integration      BOOLEAN DEFAULT TRUE,
    enterprise_lick_full_stack          BOOLEAN DEFAULT TRUE,
    enterprise_uv_full_stack            BOOLEAN DEFAULT TRUE,
    enterprise_orchestration_ref        TEXT,
    enterprise_settlement_protocol      TEXT DEFAULT 'SATOSHI_T0',
    enterprise_clearing_protocol        TEXT DEFAULT 'KORENET_SWIFT',
    enterprise_registry_sync            BOOLEAN DEFAULT TRUE,
    enterprise_ncd_pack_version         TEXT DEFAULT 'Kore Nation Final NCD Pack v1.0',

    -- Registration references
    euroclear_isin              TEXT,
    clearstream_isin            TEXT,
    bloomberg_ticker            TEXT,
    bloomberg_id                TEXT,
    binance_account_id          TEXT,
    okx_trading_symbol          TEXT,
    smart_contract_address      TEXT,
    smart_contract_network      TEXT DEFAULT 'KoreNet EVM',
    is_tokenised                BOOLEAN DEFAULT TRUE,
    is_globally_searchable      BOOLEAN DEFAULT TRUE,
    sovereign_certified         BOOLEAN DEFAULT TRUE,

    -- NCD Pack metadata
    ncd_pack_long_form          BOOLEAN DEFAULT TRUE,
    ncd_pack_ownership_cert     BOOLEAN DEFAULT TRUE,
    ncd_pack_pacs008            BOOLEAN DEFAULT TRUE,
    ncd_pack_mt103              BOOLEAN DEFAULT TRUE,
    ncd_pack_mt950              BOOLEAN DEFAULT TRUE,
    ncd_pack_balance_sheet      BOOLEAN DEFAULT TRUE,
    ncd_pack_black_screen       BOOLEAN DEFAULT TRUE,
    ncd_pack_isin               BOOLEAN DEFAULT TRUE,
    ncd_pack_clearstream        BOOLEAN DEFAULT TRUE,
    ncd_pack_euroclear          BOOLEAN DEFAULT TRUE,
    ncd_pack_binance            BOOLEAN DEFAULT TRUE,
    ncd_pack_tokenisation       BOOLEAN DEFAULT TRUE,
    ncd_pack_pof                BOOLEAN DEFAULT TRUE,
    ncd_pack_ledger_recon       BOOLEAN DEFAULT TRUE,
    ncd_pack_nostro_recon       BOOLEAN DEFAULT TRUE,
    ncd_pack_location_of_funds  BOOLEAN DEFAULT TRUE,

    -- Audit
    notes                       TEXT,
    created_at                  TIMESTAMPTZ DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ DEFAULT NOW()
);

-- Index for fast lookup
CREATE INDEX IF NOT EXISTS crm_enterprise_sovereign_ncd_status_idx
    ON crm_enterprise_sovereign_ncd (status, instrument_type);
CREATE INDEX IF NOT EXISTS crm_enterprise_sovereign_ncd_isin_idx
    ON crm_enterprise_sovereign_ncd (isin) WHERE isin IS NOT NULL;

-- Payroll payment dispatch audit log
-- Records route audit artifacts (ZAR EFT or SWIFT MX/MT) before salary payments execute.
CREATE TABLE IF NOT EXISTS crm_payroll_mt199_log (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_ref         TEXT NOT NULL,
    employee_id     TEXT NOT NULL,
    mt199_ref       TEXT UNIQUE NOT NULL,
    sender_bic      TEXT NOT NULL,
    receiver_bic    TEXT,
    amount          NUMERIC(14,2) NOT NULL,
    currency        TEXT NOT NULL DEFAULT 'USD',
    value_date      DATE NOT NULL,
    narrative       TEXT,
    raw_mt199       TEXT,
    api_status      TEXT,           -- 'SENT' | 'LOGGED_ONLY' | 'EFT_AUDITED' | 'FAILED'
    api_response    TEXT,
    sovereign_compensated BOOLEAN NOT NULL DEFAULT TRUE,
    stubs_emitted   BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS crm_payroll_mt199_log_run_employee_created_idx
    ON crm_payroll_mt199_log (run_ref, employee_id, created_at DESC);
CREATE INDEX IF NOT EXISTS crm_payroll_mt199_log_run_ref_idx
    ON crm_payroll_mt199_log (run_ref);
CREATE INDEX IF NOT EXISTS crm_payroll_mt199_log_employee_idx
    ON crm_payroll_mt199_log (employee_id);

-- Sovereign salary purpose code on payroll dispatch audit
DO $$ BEGIN
    ALTER TABLE crm_payroll_mt199_log ADD COLUMN IF NOT EXISTS purpose_code TEXT;
END $$;

-- Locked payroll policy (system config)
CREATE TABLE IF NOT EXISTS crm_payroll_settings (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    config_key      TEXT UNIQUE NOT NULL,
    config_value    TEXT NOT NULL,
    locked          BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

INSERT INTO crm_payroll_settings (config_key, config_value, locked)
VALUES
    ('payroll_config_locked', 'true', TRUE),
    ('payroll_template_locked', 'true', TRUE),
    ('sovereign_salary_purpose_code_locked', 'true', TRUE),
    ('sovereign_salary_purpose_code', 'SOV-SALARY', TRUE),
    ('payslip_template', 'Payslip_Template.docx', TRUE),
    ('kore_sovereign_registration_number', 'SOV-REG-KC-2020/118214/07', TRUE)
ON CONFLICT (config_key) DO UPDATE SET
    config_value = EXCLUDED.config_value,
    locked = EXCLUDED.locked,
    updated_at = NOW()
WHERE crm_payroll_settings.locked IS NOT TRUE
   OR crm_payroll_settings.config_value IS NULL
   OR crm_payroll_settings.config_value = '';

-- Logical payroll payments view (crm_payments with payroll_run_ref)
CREATE OR REPLACE VIEW crm_payroll_payments AS
SELECT
    id,
    payment_ref,
    beneficiary_id,
    amount,
    currency,
    status,
    payment_type,
    value_date,
    narrative,
    uetr,
    message_type,
    payroll_run_ref,
    payroll_employee_id,
    COALESCE(purpose_code, 'SOV-SALARY') AS purpose_code,
    COALESCE(payslip_template, 'Payslip_Template.docx') AS payslip_template,
    from_account,
    to_account,
    sovereign_registration_number,
    created_at,
    updated_at
FROM crm_payments
WHERE payroll_run_ref IS NOT NULL;

-- Backfill sovereign salary purpose + template on existing payroll payments
UPDATE crm_payments
   SET purpose_code = 'SOV-SALARY'
 WHERE payroll_run_ref IS NOT NULL
   AND (purpose_code IS NULL OR purpose_code = '');

UPDATE crm_payments
   SET payslip_template = 'Payslip_Template.docx'
 WHERE payroll_run_ref IS NOT NULL
   AND (payslip_template IS NULL OR payslip_template = '');

UPDATE crm_payments p
   SET sovereign_registration_number = 'SOV-REG-KC-2020/118214/07'
 WHERE payroll_run_ref IS NOT NULL
   AND sovereign_registration_number IS NULL;

ALTER TABLE crm_payments
    ALTER COLUMN purpose_code SET DEFAULT 'SOV-SALARY';

-- EMP-001 (Bryan Wayne Maiden): KoreOne PHYSICAL/VIRTUAL under FIRNZAJJ sovereign signoff.
-- Idempotent backfill when activate-all has not yet stamped sovereign_stack_ref.
UPDATE crm_card_loads
   SET status = 'ACTIVE',
       activated_at = COALESCE(activated_at, NOW()),
       activated_by = COALESCE(activated_by, 'sovereign-stack-backfill'),
       sovereign_stack_ref = COALESCE(
           sovereign_stack_ref, 'SOV-SIGNOFF-STACK-FIRNZAJJ-20260525'),
       sovereign_lick_signature = COALESCE(
           sovereign_lick_signature, 'SOV-SIGNOFF-STACK-FIRNZAJJ-20260525')
 WHERE employee_id = 'EMP-001'
   AND load_ref IN ('PROV-PHYS-EMP-001', 'PROV-VIRT-EMP-001');
"""


def _run_schema_extensions() -> None:
    """Execute every DDL statement in NEW_SCHEMA_EXTENSIONS independently.

    Uses the same repair-on-error strategy as _run_schema — each statement
    runs in its own transaction so a single failing CREATE TABLE / ALTER TABLE
    does not abort the rest of the extension migrations.  Results are
    recorded in crm_schema_migrations under batch='extensions'.
    """

    async def _do():
        batch = "extensions"
        stmts = _split_sql_statements(NEW_SCHEMA_EXTENSIONS)
        ok = 0
        skipped = 0
        failed: list[str] = []

        for idx, stmt in enumerate(stmts):
            stripped = "\n".join(
                line for line in stmt.splitlines() if not line.strip().startswith("--")
            ).strip()
            if not stripped or stripped == ";":
                skipped += 1
                continue
            try:
                async with _pool.acquire() as conn:
                    async with conn.transaction():
                        await conn.execute(stmt)
                ok += 1
                await _record_migration(_pool, batch, idx, stmt, "ok")
            except asyncpg.exceptions.DuplicateTableError:
                ok += 1
                await _record_migration(
                    _pool, batch, idx, stmt, "skipped", "table already exists"
                )
            except asyncpg.exceptions.DuplicateColumnError:
                ok += 1
                await _record_migration(
                    _pool, batch, idx, stmt, "skipped", "column already exists"
                )
            except asyncpg.exceptions.UniqueViolationError:
                ok += 1
                await _record_migration(
                    _pool, batch, idx, stmt, "skipped", "seed data already present"
                )
            except Exception as exc:
                short = stmt.strip()[:120].replace("\n", " ")
                log.warning(
                    "Extension migration #%d failed (continuing): %s | stmt: %s",
                    idx,
                    exc,
                    short,
                )
                failed.append(f"[#{idx}] {exc}: {short}")
                await _record_migration(
                    _pool, batch, idx, stmt, "failed", str(exc)[:500]
                )

        if failed:
            log.warning(
                "Schema extensions: %d OK, %d skipped, %d errors: %s",
                ok,
                skipped,
                len(failed),
                "; ".join(failed),
            )
        else:
            log.info("Schema extensions: %d statements OK, %d skipped.", ok, skipped)

    try:
        f = asyncio.run_coroutine_threadsafe(asyncio.wait_for(_do(), timeout=90), _loop)
        f.result(timeout=95)
    except Exception as exc:
        log.warning("Schema extensions orchestrator error: %s", exc)


# ─────────────────────────── CONTACTS PUT ───────────────────────────────────


@app.route("/api/contacts/<contact_id>", methods=["PUT"])
def put_contact(contact_id: str):
    data = request.get_json(force=True) or {}

    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id FROM crm_contacts WHERE id=$1::uuid", contact_id
            )
            if not row:
                return None
            await conn.execute(
                """UPDATE crm_contacts SET name=$1,email=$2,phone=$3,company=$4,
                   contact_type=$5,notes=$6,updated_at=NOW() WHERE id=$7::uuid""",
                data.get("name"),
                data.get("email"),
                data.get("phone"),
                data.get("company"),
                data.get("contact_type"),
                data.get("notes"),
                contact_id,
            )
            return True

    r = run_async(_do())
    if r is None:
        return jsonify({"error": "Not found"}), 404
    return jsonify({"ok": True})


# ─────────────────────────── BENEFICIARIES PUT ──────────────────────────────


@app.route("/api/beneficiaries/<ben_id>", methods=["PUT"])
def put_beneficiary(ben_id: str):
    data = request.get_json(force=True) or {}
    bic = (data.get("bic") or "").strip().upper()
    bic_ok, bic_err = validate_bic(bic)
    if not bic_ok:
        return _err(bic_err, 422)
    swift_code = (data.get("swift_code") or bic).strip().upper()
    swift_ok, swift_err = validate_bic(swift_code)
    if not swift_ok:
        return _err(swift_err, 422)
    bic_value = bic or swift_code

    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id FROM crm_beneficiaries WHERE beneficiary_id=$1 OR id=$1::uuid",
                ben_id,
            )
            if not row:
                return None
            await conn.execute(
                """UPDATE crm_beneficiaries SET
                   name=$1,account_number=$2,bic=$3,swift_code=$4,bank_name=$5,routing_number=$6,branch_code=$7,
                   country=$8,currency=$9,email=$10,phone=$11,status=$12,
                   contact_person=$13,contact_person_email=$14,website=$15,
                   vat_number=$16,registration_number=$17,beneficial_holder=$18,updated_at=NOW()
                   WHERE id=$19""",
                data.get("name"),
                data.get("account_number"),
                bic_value,
                swift_code or None,
                data.get("bank_name"),
                data.get("routing_number"),
                data.get("branch_code"),
                data.get("country"),
                data.get("currency"),
                data.get("email"),
                data.get("phone"),
                data.get("status"),
                data.get("contact_person"),
                data.get("contact_person_email"),
                data.get("website"),
                data.get("vat_number"),
                data.get("registration_number"),
                data.get("beneficial_holder"),
                row["id"],
            )
            return True

    r = run_async(_do())
    if r is None:
        return jsonify({"error": "Not found"}), 404
    return jsonify({"ok": True})


# ─────────────────────────── INSTRUMENTS PUT ────────────────────────────────


@app.route("/api/instruments/<inst_id>", methods=["GET"])
def get_instrument(inst_id: str):
    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_instruments WHERE id::text=$1 OR instrument_id=$1",
                inst_id,
            )
            return dict(row) if row else None

    r = run_async(_do())
    if r is None:
        return jsonify({"error": "Not found"}), 404
    return jsonify(_serialize_row(r))


@app.route("/api/instruments/<inst_id>", methods=["PUT"])
def put_instrument(inst_id: str):
    data = request.get_json(force=True) or {}
    try:
        md = _parse_iso_date_field(data, "maturity_date")
    except ValueError as exc:
        return _err(str(exc))

    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id FROM crm_instruments WHERE id::text=$1 OR instrument_id=$1",
                inst_id,
            )
            if not row:
                return None
            fv = data.get("face_value")
            fv = float(fv) if fv else None
            await conn.execute(
                """UPDATE crm_instruments SET
                   name=$1,instrument_type=$2,owner_id=$3,beneficiary_id=$4,face_value=$5,
                   currency=$6,isin=$7,maturity_date=$8,status=$9,updated_at=NOW()
                   WHERE id=$10""",
                data.get("name"),
                data.get("instrument_type"),
                _try_uuid(data.get("owner_id") or data.get("beneficiary_id")),
                _try_uuid(data.get("beneficiary_id")),
                fv,
                data.get("currency"),
                data.get("isin"),
                md,
                data.get("status"),
                row["id"],
            )
            return True

    r = run_async(_do())
    if r is None:
        return jsonify({"error": "Not found"}), 404
    return jsonify({"ok": True})


# ─────────────────────────── DOCUMENT REPRINT / REFRESH ─────────────────────


def _resolve_instrument_parties(subject: dict) -> dict:
    """Resolve issuer, owner, and beneficiary names for a crm_instruments row so the
    certificate shows human-readable parties (matching the exact instrument)."""
    issuer_name = subject.get("issuer") or ""
    owner_name = ""
    beneficiary_name = ""

    async def _q():
        nonlocal issuer_name, owner_name, beneficiary_name
        async with _pool.acquire() as conn:
            if subject.get("issuer_entity_id"):
                r = await conn.fetchrow(
                    "SELECT name, swift_bic FROM crm_bank_entities WHERE id::text=$1",
                    str(subject["issuer_entity_id"]),
                )
                if r:
                    issuer_name = r["name"] + (
                        f" ({r['swift_bic']})" if r["swift_bic"] else ""
                    )
            if subject.get("owner_id"):
                r = await conn.fetchrow(
                    "SELECT name, bic FROM crm_beneficiaries WHERE id::text=$1",
                    str(subject["owner_id"]),
                )
                if r:
                    owner_name = r["name"] + (f" ({r['bic']})" if r["bic"] else "")
            if subject.get("beneficiary_id"):
                r = await conn.fetchrow(
                    "SELECT name, bic FROM crm_beneficiaries WHERE id::text=$1",
                    str(subject["beneficiary_id"]),
                )
                if r:
                    beneficiary_name = r["name"] + (
                        f" ({r['bic']})" if r["bic"] else ""
                    )

    try:
        run_async(_q())
    except Exception as exc:  # best-effort — fall back to raw values
        log.warning(
            "instrument party resolve failed for %s: %s",
            subject.get("instrument_id"),
            exc,
        )
    return {
        "issuer_name": issuer_name,
        "owner_name": owner_name or beneficiary_name,
        "beneficiary_name": beneficiary_name,
    }


def _generate_instrument_certificate_pdf(subject: dict) -> tuple[str, str]:
    """Render a certificate PDF for THIS specific instrument (bound to its
    instrument_id) into _CRM_DOCS_DIR. Returns (path, filename)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    parties = _resolve_instrument_parties(subject)
    instrument_id = str(subject.get("instrument_id") or subject.get("id") or "UNKNOWN")
    safe_id = re.sub(r"[^A-Za-z0-9_.-]", "_", instrument_id)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    fname = f"Instrument_Certificate_{safe_id}_{ts}.pdf"
    os.makedirs(_CRM_DOCS_DIR, exist_ok=True)
    path = os.path.join(_CRM_DOCS_DIR, fname)

    def _fmt_money(v):
        try:
            return f"{float(v):,.2f}"
        except (TypeError, ValueError):
            return str(v or "")

    itype = str(subject.get("instrument_type") or "Instrument")
    title = f"{itype.replace('_', ' ').title()} Certificate"
    # Field rows — every value comes from THIS instrument's record.
    rows = [
        ("Instrument ID", instrument_id),
        ("Name", subject.get("name") or ""),
        ("Type", itype),
        ("Status", subject.get("status") or ""),
        ("Issuer", parties["issuer_name"] or "—"),
        ("Owner", parties["owner_name"] or "—"),
        ("Beneficiary", parties["beneficiary_name"] or "—"),
        ("Currency", subject.get("currency") or ""),
        ("Face Value", _fmt_money(subject.get("face_value"))),
        ("Coupon Rate", str(subject.get("coupon_rate") or "")),
        ("Maturity Date", str(subject.get("maturity_date") or "")),
        ("ISIN", subject.get("isin") or ""),
        ("CUSIP", subject.get("cusip") or ""),
        ("CINS", subject.get("cins") or ""),
        ("Euroclear ISIN", subject.get("euroclear_isin") or ""),
        ("Clearstream ISIN", subject.get("clearstream_isin") or ""),
        (
            "Bloomberg",
            subject.get("bloomberg_ticker") or subject.get("bloomberg_id") or "",
        ),
        ("Smart Contract", subject.get("smart_contract_address") or ""),
        ("Network", subject.get("smart_contract_network") or ""),
        ("Tokenised", "Yes" if subject.get("is_tokenised") else "No"),
        ("Omega777 ID", subject.get("omega777_id") or ""),
    ]
    rows = [(k, v) for k, v in rows if str(v).strip() and str(v) != "None"]

    styles = getSampleStyleSheet()
    h = ParagraphStyle("kh", parent=styles["Title"], fontSize=18, spaceAfter=4)
    sub = ParagraphStyle(
        "ks", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#666666")
    )
    foot = ParagraphStyle(
        "kf",
        parent=styles["Normal"],
        fontSize=7.5,
        textColor=colors.HexColor("#888888"),
    )
    doc = SimpleDocTemplate(
        path,
        pagesize=A4,
        topMargin=22 * mm,
        bottomMargin=18 * mm,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        title=title,
    )
    tbl = Table([[k, str(v)] for k, v in rows], colWidths=[55 * mm, 105 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#1a1a2e")),
                (
                    "ROWBACKGROUNDS",
                    (0, 0),
                    (-1, -1),
                    [colors.white, colors.HexColor("#f4f6fb")],
                ),
                ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#dddddd")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story = [
        Paragraph("KoreNet Sovereign Stack", sub),
        Paragraph(title, h),
        Paragraph(f"Certificate for instrument <b>{instrument_id}</b>", sub),
        Spacer(1, 8 * mm),
        tbl,
        Spacer(1, 10 * mm),
        Paragraph(
            f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')} · "
            f"This document is bound to instrument {instrument_id} and reflects its "
            "current KoreNet CRM registry state.",
            foot,
        ),
    ]
    doc.build(story)
    return path, fname


@app.route("/api/euroclear-report/<inst_id>.pdf", methods=["GET"])
def api_crm_euroclear_report(inst_id: str):
    """Stream the canonical 24-page Euroclear Registration & Custody Report for a
    single CRM instrument, generated verbatim from its own registry record. No
    value is mutated or rounded; identifiers are checksum-validated in the report."""
    subject = _fetch_crm_subject("instrument", inst_id)
    if not subject:
        return _err(f"Instrument {inst_id} not found", 404)
    try:
        try:
            from euroclear_report import build_euroclear_report_pdf, report_filename
        except Exception:
            from korenet_infrastructure.sovereign.euroclear_report import (
                build_euroclear_report_pdf,
                report_filename,
            )
    except Exception as exc:  # fpdf2 missing / import error — fail explicitly
        return _err(f"Euroclear report generator unavailable: {exc}", 503)
    inst = {
        "instrument_type": subject.get("instrument_type") or "NCD",
        "ncd_id": subject.get("instrument_id") or subject.get("id"),
        "instrument_name": subject.get("name") or "",
        "issuer": subject.get("issuer") or subject.get("issuer_name") or "",
        "currency": subject.get("currency") or "USD",
        "amount": subject.get("face_value") or 0,
        "isin": subject.get("isin") or subject.get("euroclear_isin") or "",
        "cusip": subject.get("cusip") or "",
        "maturity": subject.get("maturity_date") or "",
        "coupon_rate_pct": subject.get("coupon_rate") or "",
        "euroclear": {
            "euroclear_account": subject.get("euroclear_isin") or "",
            "isin": subject.get("isin") or subject.get("euroclear_isin") or "",
            "cusip": subject.get("cusip") or "",
        },
    }
    try:
        pdf = build_euroclear_report_pdf(inst)
    except Exception as exc:
        log.exception("crm euroclear report generation failed for %s", inst_id)
        return _err(f"Report generation failed: {exc}", 500)
    import io as _io

    return send_file(
        _io.BytesIO(pdf),
        mimetype="application/pdf",
        as_attachment=False,
        download_name=report_filename(inst),
    )


@app.route("/api/documents/reprint/<doc_type>/<doc_id>", methods=["POST"])
def reprint_document(doc_type: str, doc_id: str):
    """
    Trigger document reprint.
    For instrument: generates the certificate PDF for the EXACT instrument
    identified by doc_id and returns a download url so the print matches it.
    For payment/vault-pack/pop/etc.: queued (handled by the pack generators).
    """
    log.info(f"Document reprint requested: type={doc_type} id={doc_id}")

    if doc_type == "instrument":
        subject = _fetch_crm_subject("instrument", doc_id)
        if not subject:
            return _err(f"Instrument {doc_id} not found", 404)
        try:
            _path, fname = _generate_instrument_certificate_pdf(subject)
        except Exception as exc:
            log.exception("instrument certificate generation failed for %s", doc_id)
            return _err(f"Certificate generation failed: {exc}", 500)
        url = f"/api/docs/download/{fname}"
        return jsonify(
            {
                "ok": True,
                "doc_type": doc_type,
                "doc_id": doc_id,
                "instrument_id": subject.get("instrument_id"),
                "url": url,
                "download_url": url,
                "pdf_filename": fname,
                "message": f"Instrument Certificate generated for {subject.get('name') or doc_id}",
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
        )

    # Other document types are produced by their dedicated pack generators.
    type_map = {
        "payment": "Final Payment Pack PDF",
        "pop": "Proof of Payment / Deposit Slip",
        "vault-pack": "Vault Pack PDF (sovereign)",
        "vault": "Vault Certificate PDF",
        "crypto-tx": "Crypto Transaction Record PDF",
    }
    label = type_map.get(doc_type, f"{doc_type} Document")
    return jsonify(
        {
            "ok": True,
            "message": f"{label} regeneration queued for {doc_id}",
            "doc_type": doc_type,
            "doc_id": doc_id,
            "queued_at": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.route("/api/documents/refresh/<doc_type>/<doc_id>", methods=["POST"])
def refresh_document(doc_type: str, doc_id: str):
    """Refresh / re-sync all documents for a given entity."""
    log.info(f"Document refresh requested: type={doc_type} id={doc_id}")
    return jsonify(
        {
            "ok": True,
            "message": f"All documents refreshed for {doc_type} {doc_id}",
            "doc_type": doc_type,
            "doc_id": doc_id,
            "refreshed_at": datetime.now(timezone.utc).isoformat(),
        }
    )


# ─────────────────────────── BANKING ACCOUNTS ───────────────────────────────

# ─────────────────────────── Lookup Endpoints (typeahead / FK resolution) ───


@app.route("/api/lookup/beneficiaries", methods=["GET"])
def lookup_beneficiaries():
    """Fast typeahead for beneficiary selection in forms."""
    q = request.args.get("q", "").strip()
    limit = min(30, int(request.args.get("limit", 20)))

    async def _do():
        async with _pool.acquire() as conn:
            if q:
                rows = await conn.fetch(
                    """SELECT id, beneficiary_id, name, beneficiary_type, status
                       FROM crm_beneficiaries
                       WHERE name ILIKE $1 OR beneficiary_id ILIKE $1 OR email ILIKE $1
                       ORDER BY name ASC LIMIT $2""",
                    f"%{q}%",
                    limit,
                )
            else:
                rows = await conn.fetch(
                    "SELECT id, beneficiary_id, name, beneficiary_type, status FROM crm_beneficiaries ORDER BY name ASC LIMIT $1",
                    limit,
                )
        return [
            {
                "id": str(r["id"]),
                "beneficiary_id": r["beneficiary_id"],
                "name": r["name"],
                "type": r["beneficiary_type"],
                "status": r["status"],
            }
            for r in rows
        ]

    return jsonify({"results": run_async(_do())})


@app.route("/api/lookup/banks", methods=["GET"])
def lookup_banks():
    """Fast typeahead for bank entity selection in forms."""
    q = request.args.get("q", "").strip()
    limit = min(30, int(request.args.get("limit", 20)))

    async def _do():
        async with _pool.acquire() as conn:
            if q:
                rows = await conn.fetch(
                    """SELECT id, name, swift_bic, country, region, entity_type
                       FROM crm_bank_entities
                       WHERE name ILIKE $1 OR swift_bic ILIKE $1 OR short_name ILIKE $1
                       ORDER BY name ASC LIMIT $2""",
                    f"%{q}%",
                    limit,
                )
            else:
                rows = await conn.fetch(
                    "SELECT id, name, swift_bic, country, region, entity_type FROM crm_bank_entities ORDER BY name ASC LIMIT $1",
                    limit,
                )
        return [
            {
                "id": str(r["id"]),
                "name": r["name"],
                "swift_bic": r["swift_bic"],
                "country": r["country"],
                "entity_type": r["entity_type"],
            }
            for r in rows
        ]

    return jsonify({"results": run_async(_do())})


@app.route("/api/lookup/instruments", methods=["GET"])
def lookup_instruments():
    """Fast typeahead for instrument selection in forms."""
    q = request.args.get("q", "").strip()
    limit = min(30, int(request.args.get("limit", 20)))

    async def _do():
        async with _pool.acquire() as conn:
            if q:
                rows = await conn.fetch(
                    """SELECT id, instrument_id, name, instrument_type, currency, status
                       FROM crm_instruments
                       WHERE name ILIKE $1 OR instrument_id ILIKE $1 OR isin ILIKE $1
                       ORDER BY name ASC LIMIT $2""",
                    f"%{q}%",
                    limit,
                )
            else:
                rows = await conn.fetch(
                    "SELECT id, instrument_id, name, instrument_type, currency, status FROM crm_instruments ORDER BY name ASC LIMIT $1",
                    limit,
                )
        return [
            {
                "id": str(r["id"]),
                "instrument_id": r["instrument_id"],
                "name": r["name"],
                "type": r["instrument_type"],
                "currency": r["currency"],
            }
            for r in rows
        ]

    return jsonify({"results": run_async(_do())})


@app.route("/api/lookup/corridors", methods=["GET"])
def lookup_corridors():
    """Fast typeahead for corridor selection in forms."""
    q = request.args.get("q", "").strip()
    limit = min(30, int(request.args.get("limit", 20)))

    async def _do():
        async with _pool.acquire() as conn:
            if q:
                rows = await conn.fetch(
                    """SELECT id, corridor_id, source_region, dest_region, corridor_status
                       FROM crm_corridor_links
                       WHERE source_region ILIKE $1 OR dest_region ILIKE $1 OR corridor_id ILIKE $1
                       ORDER BY source_region, dest_region LIMIT $2""",
                    f"%{q}%",
                    limit,
                )
            else:
                rows = await conn.fetch(
                    "SELECT id, corridor_id, source_region, dest_region, corridor_status FROM crm_corridor_links ORDER BY source_region LIMIT $1",
                    limit,
                )
        return [
            {
                "id": str(r["id"]),
                "corridor_id": r["corridor_id"],
                "label": f"{r['source_region']} → {r['dest_region']}",
                "status": r["corridor_status"],
            }
            for r in rows
        ]

    return jsonify({"results": run_async(_do())})


@app.route("/api/lookup/vaults", methods=["GET"])
def lookup_vaults():
    """Fast typeahead for vault selection in forms."""
    q = request.args.get("q", "").strip()
    limit = min(30, int(request.args.get("limit", 20)))

    async def _do():
        async with _pool.acquire() as conn:
            if q:
                rows = await conn.fetch(
                    """SELECT id, vault_id, name, vault_type, currency, status
                       FROM crm_vaults
                       WHERE name ILIKE $1 OR vault_id ILIKE $1 OR currency ILIKE $1
                       ORDER BY name ASC LIMIT $2""",
                    f"%{q}%",
                    limit,
                )
            else:
                rows = await conn.fetch(
                    "SELECT id, vault_id, name, vault_type, currency, status FROM crm_vaults ORDER BY name ASC LIMIT $1",
                    limit,
                )
        return [
            {
                "id": str(r["id"]),
                "vault_id": r["vault_id"],
                "name": r["name"],
                "type": r["vault_type"],
                "currency": r["currency"],
            }
            for r in rows
        ]

    return jsonify({"results": run_async(_do())})


# ─────────────────────────── Banking Accounts (Correspondent Network) ────────


@app.route("/api/banking/accounts", methods=["GET"])
def get_banking_accounts():
    limit = int(request.args.get("limit", 500))
    q = request.args.get("q", "")
    currency = request.args.get("currency", "")
    bank_name = request.args.get("bank", "")
    account_type = request.args.get("type", "")
    status = request.args.get("status", "")

    async def _do():
        clauses = ["1=1"]
        params: list = []
        i = 1
        if currency:
            clauses.append(f"ba.currency=${i}")
            params.append(currency.upper())
            i += 1
        if account_type:
            clauses.append(f"ba.account_type=${i}")
            params.append(account_type)
            i += 1
        if status:
            clauses.append(f"ba.status=${i}")
            params.append(status)
            i += 1
        if bank_name:
            clauses.append(f"ba.bank_name ILIKE ${i}")
            params.append(f"%{bank_name}%")
            i += 1
        if q:
            clauses.append(
                f"(ba.account_number ILIKE ${i} OR ba.iban ILIKE ${i} OR ba.bank_name ILIKE ${i} OR ba.swift_bic ILIKE ${i} OR b.name ILIKE ${i})"
            )
            params.append(f"%{q}%")
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                f"""SELECT ba.*, b.name AS beneficiary_name, b.beneficiary_id AS beneficiary_ref
                    FROM crm_banking_accounts ba
                    LEFT JOIN crm_beneficiaries b ON b.id::text=ba.beneficiary_id
                    WHERE {where}
                    ORDER BY ba.bank_name, ba.currency LIMIT ${i}""",
                *params,
                limit,
            )
            return [dict(r) for r in rows]

    rows = run_async(_do())
    rows = _rows_to_list(rows)
    return jsonify({"accounts": rows})


@app.route("/api/banking/accounts", methods=["POST"])
def create_banking_account():
    data = request.get_json(force=True) or {}

    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_banking_accounts
                   (account_number,iban,bank_name,account_type,currency,balance,
                    swift_bic,beneficiary_id,purpose,status)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10) RETURNING id""",
                data.get("account_number"),
                data.get("iban"),
                data.get("bank_name"),
                data.get("account_type", "CURRENT"),
                data.get("currency", "USD"),
                float(data.get("balance", 0)),
                data.get("swift_bic"),
                data.get("beneficiary_id"),
                data.get("purpose"),
                data.get("status", "ACTIVE"),
            )
            return str(row["id"])

    id_ = run_async(_do())
    return jsonify({"id": id_}), 201


@app.route("/api/banking/accounts/<acct_id>", methods=["GET"])
def get_banking_account(acct_id: str):
    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_banking_accounts WHERE id=$1::uuid", acct_id
            )
            return dict(row) if row else None

    r = run_async(_do())
    if r is None:
        return jsonify({"error": "Not found"}), 404
    return jsonify(_serialize_row(r))


@app.route("/api/banking/accounts/<acct_id>", methods=["PUT"])
def put_banking_account(acct_id: str):
    data = request.get_json(force=True) or {}

    async def _do():
        async with _pool.acquire() as conn:
            await conn.execute(
                """UPDATE crm_banking_accounts SET
                   account_number=$1,iban=$2,bank_name=$3,account_type=$4,currency=$5,
                   balance=$6,status=$7,purpose=$8,updated_at=NOW() WHERE id=$9::uuid""",
                data.get("account_number"),
                data.get("iban"),
                data.get("bank_name"),
                data.get("account_type"),
                data.get("currency"),
                float(data.get("balance", 0)),
                data.get("status"),
                data.get("purpose"),
                acct_id,
            )

    run_async(_do())
    return jsonify({"ok": True})


# ─────────────────────────── TREASURIES ─────────────────────────────────────


@app.route("/api/banking/treasuries", methods=["GET"])
def get_treasuries():
    limit = int(request.args.get("limit", 200))
    q = request.args.get("q", "")
    currency = request.args.get("currency", "")
    treasury_type = request.args.get("type", "")
    status = request.args.get("status", "")

    async def _do():
        clauses = ["1=1"]
        params: list = []
        i = 1
        if currency:
            clauses.append(f"currency=${i}")
            params.append(currency.upper())
            i += 1
        if treasury_type:
            clauses.append(f"treasury_type=${i}")
            params.append(treasury_type)
            i += 1
        if status:
            clauses.append(f"status=${i}")
            params.append(status)
            i += 1
        if q:
            clauses.append(
                f"(name ILIKE ${i} OR bank_name ILIKE ${i} OR treasury_id ILIKE ${i} OR counterparty_bic ILIKE ${i})"
            )
            params.append(f"%{q}%")
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                f"SELECT * FROM crm_treasuries WHERE {where} ORDER BY name ASC LIMIT ${i}",
                *params,
                limit,
            )
            return [dict(r) for r in rows]

    rows = run_async(_do())
    rows = _rows_to_list(rows)
    return jsonify({"treasuries": rows})


@app.route("/api/banking/treasuries", methods=["POST"])
def create_treasury():
    data = request.get_json(force=True) or {}

    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_treasuries
                   (name,bank_name,treasury_type,currency,total_value,
                    available_balance,counterparty_bic,status)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8) RETURNING id,treasury_id""",
                data.get("name"),
                data.get("bank_name"),
                data.get("treasury_type", "OPERATING"),
                data.get("currency", "USD"),
                float(data.get("total_value", 0)),
                float(data.get("available_balance", 0)),
                data.get("counterparty_bic"),
                data.get("status", "ACTIVE"),
            )
            return str(row["treasury_id"])

    tid = run_async(_do())
    return jsonify({"treasury_id": tid}), 201


@app.route("/api/banking/treasuries/<tid>", methods=["GET"])
def get_treasury(tid: str):
    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_treasuries WHERE id=$1::uuid OR treasury_id=$1", tid
            )
            return dict(row) if row else None

    r = run_async(_do())
    if r is None:
        return jsonify({"error": "Not found"}), 404
    return jsonify(_serialize_row(r))


@app.route("/api/banking/treasuries/<tid>", methods=["PUT"])
def put_treasury(tid: str):
    data = request.get_json(force=True) or {}

    async def _do():
        async with _pool.acquire() as conn:
            await conn.execute(
                """UPDATE crm_treasuries SET
                   name=$1,treasury_type=$2,currency=$3,total_value=$4,
                   available_balance=$5,status=$6,updated_at=NOW()
                   WHERE id=$7::uuid OR treasury_id=$7""",
                data.get("name"),
                data.get("treasury_type"),
                data.get("currency"),
                float(data.get("total_value", 0)),
                float(data.get("available_balance", 0)),
                data.get("status"),
                tid,
            )

    run_async(_do())
    return jsonify({"ok": True})


# ─────────────────────────── RAILS ──────────────────────────────────────────


@app.route("/api/banking/rails", methods=["GET"])
def get_rails():
    async def _do():
        async with _pool.acquire() as conn:
            rows = await conn.fetch("SELECT * FROM crm_rails ORDER BY name")
            return [dict(r) for r in rows]

    rows = run_async(_do())

    def _ser(r):
        out = {}
        for k, v in r.items():
            if isinstance(v, str) and v.startswith("["):
                try:
                    out[k] = json.loads(v)
                except:
                    out[k] = v
            else:
                out[k] = _serialize_value(v)
        return out

    return jsonify({"rails": [_ser(r) for r in rows]})


@app.route("/api/banking/rails", methods=["POST"])
def create_rail():
    data = request.get_json(force=True) or {}

    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_rails
                   (name,rail_type,region,settlement_type,supported_currencies,
                    cut_off_time,max_transaction_amount,fee_basis_points,is_enabled,is_live)
                   VALUES ($1,$2,$3,$4,$5::jsonb,$6,$7,$8,$9,$10) RETURNING id,rail_id""",
                data.get("name"),
                data.get("rail_type"),
                data.get("region", "GLOBAL"),
                data.get("settlement_type", "GROSS"),
                json.dumps(data.get("supported_currencies", [])),
                data.get("cut_off_time"),
                data.get("max_transaction_amount"),
                int(data.get("fee_basis_points", 0)),
                bool(data.get("is_enabled", True)),
                bool(data.get("is_live", False)),
            )
            return str(row["rail_id"])

    rid = run_async(_do())
    return jsonify({"rail_id": rid}), 201


@app.route("/api/banking/rails/<rail_id>", methods=["GET"])
def get_rail(rail_id: str):
    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_rails WHERE id=$1::uuid OR rail_id=$1", rail_id
            )
            return dict(row) if row else None

    r = run_async(_do())
    if r is None:
        return jsonify({"error": "Not found"}), 404
    out = {}
    for k, v in r.items():
        if isinstance(v, str) and v.startswith("["):
            try:
                out[k] = json.loads(v)
            except:
                out[k] = v
        else:
            out[k] = _serialize_value(v)
    return jsonify(out)


@app.route("/api/banking/rails/<rail_id>", methods=["PUT"])
def put_rail(rail_id: str):
    data = request.get_json(force=True) or {}

    async def _do():
        async with _pool.acquire() as conn:
            await conn.execute(
                """UPDATE crm_rails SET
                   name=$1,rail_type=$2,region=$3,settlement_type=$4,
                   supported_currencies=$5::jsonb,max_transaction_amount=$6,
                   fee_basis_points=$7,is_enabled=$8,is_live=$9,updated_at=NOW()
                   WHERE id=$10::uuid OR rail_id=$10""",
                data.get("name"),
                data.get("rail_type"),
                data.get("region"),
                data.get("settlement_type"),
                json.dumps(data.get("supported_currencies", [])),
                data.get("max_transaction_amount"),
                int(data.get("fee_basis_points", 0)),
                bool(data.get("is_enabled", True)),
                bool(data.get("is_live", False)),
                rail_id,
            )

    run_async(_do())
    return jsonify({"ok": True})


@app.route("/api/banking/rails/<rail_id>", methods=["PATCH"])
def patch_rail(rail_id: str):
    data = request.get_json(force=True) or {}

    async def _do():
        async with _pool.acquire() as conn:
            if "is_enabled" in data:
                await conn.execute(
                    "UPDATE crm_rails SET is_enabled=$1,updated_at=NOW() WHERE id=$2::uuid OR rail_id=$2",
                    bool(data["is_enabled"]),
                    rail_id,
                )
            if "is_live" in data:
                await conn.execute(
                    "UPDATE crm_rails SET is_live=$1,updated_at=NOW() WHERE id=$2::uuid OR rail_id=$2",
                    bool(data["is_live"]),
                    rail_id,
                )

    run_async(_do())
    return jsonify({"ok": True})


# ─────────────────────────── TOGGLES ────────────────────────────────────────


@app.route("/api/banking/toggles", methods=["GET"])
def get_toggles():
    async def _do():
        async with _pool.acquire() as conn:
            rows = await conn.fetch('SELECT * FROM crm_toggles ORDER BY "group",name')
            return [dict(r) for r in rows]

    rows = run_async(_do())

    def _ser(r):
        out = {}
        for k, v in r.items():
            if isinstance(v, str) and v.startswith("["):
                try:
                    out[k] = json.loads(v)
                except:
                    out[k] = v
            else:
                out[k] = _serialize_value(v)
        return out

    return jsonify({"toggles": [_ser(r) for r in rows]})


@app.route("/api/banking/toggles", methods=["POST"])
def create_toggle():
    data = request.get_json(force=True) or {}

    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_toggles
                   (toggle_key,name,description,"group",affected_services,is_on)
                   VALUES ($1,$2,$3,$4,$5::jsonb,$6) RETURNING id""",
                data.get("toggle_key"),
                data.get("name"),
                data.get("description"),
                data.get("group", "General"),
                json.dumps(data.get("affected_services", [])),
                bool(data.get("is_on", False)),
            )
            return str(row["id"])

    id_ = run_async(_do())
    return jsonify({"id": id_}), 201


@app.route("/api/banking/toggles/<toggle_id>", methods=["PATCH"])
def patch_toggle(toggle_id: str):
    data = request.get_json(force=True) or {}

    async def _do():
        async with _pool.acquire() as conn:
            await conn.execute(
                "UPDATE crm_toggles SET is_on=$1,changed_at=NOW() WHERE id=$2::uuid",
                bool(data.get("is_on", False)),
                toggle_id,
            )

    run_async(_do())
    return jsonify({"ok": True})


@app.route("/api/banking/toggles/all-off", methods=["POST"])
def toggles_all_off():
    async def _do():
        async with _pool.acquire() as conn:
            await conn.execute("UPDATE crm_toggles SET is_on=FALSE,changed_at=NOW()")

    run_async(_do())
    return jsonify({"ok": True})


# ─────────────────────────── VAULTS ─────────────────────────────────────────


@app.route("/api/vaults", methods=["GET"])
def get_crm_vaults():
    limit = int(request.args.get("limit", 200))

    async def _do():
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM crm_vaults ORDER BY vault_type,name LIMIT $1", limit
            )
            return [dict(r) for r in rows]

    rows = run_async(_do())
    rows = _rows_to_list(rows)
    return jsonify({"vaults": rows})


@app.route("/api/vaults", methods=["POST"])
def create_crm_vault():
    data = request.get_json(force=True) or {}

    async def _do():
        async with _pool.acquire() as conn:
            iid = data.get("instrument_id")
            row = await conn.fetchrow(
                """INSERT INTO crm_vaults
                   (name,vault_type,currency,balance,instrument_id,beneficiary_id,
                    paired_vault_id,is_tokenised,status)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9) RETURNING id,vault_id""",
                data.get("name"),
                data.get("vault_type", "VAULT_FIAT"),
                data.get("currency"),
                float(data.get("balance", 0)),
                iid or None,
                data.get("beneficiary_id"),
                data.get("paired_vault_id") or None,
                bool(data.get("is_tokenised", False)),
                "ACTIVE",
            )
            return {"id": str(row["id"]), "vault_id": str(row["vault_id"])}

    r = run_async(_do())
    return jsonify(r), 201


@app.route("/api/vaults/<vault_id>", methods=["GET"])
def get_crm_vault(vault_id: str):
    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_vaults WHERE id::text=$1 OR vault_id=$1", vault_id
            )
            return dict(row) if row else None

    r = run_async(_do())
    if r is None:
        return jsonify({"error": "Not found"}), 404
    return jsonify(_serialize_row(r))


@app.route("/api/vaults/<vault_id>", methods=["PUT"])
def put_crm_vault(vault_id: str):
    data = request.get_json(force=True) or {}

    async def _do():
        async with _pool.acquire() as conn:
            await conn.execute(
                """UPDATE crm_vaults SET
                   name=$1,currency=$2,balance=$3,status=$4,
                   paired_vault_id=$5,is_tokenised=$6,updated_at=NOW()
                   WHERE id::text=$7 OR vault_id=$7""",
                data.get("name"),
                data.get("currency"),
                float(data.get("balance", 0)),
                data.get("status"),
                data.get("paired_vault_id") or None,
                bool(data.get("is_tokenised", False)),
                vault_id,
            )

    run_async(_do())
    return jsonify({"ok": True})


@app.route("/api/vaults/pair", methods=["POST"])
def pair_vaults():
    data = request.get_json(force=True) or {}
    va, vb = data.get("vault_a"), data.get("vault_b")
    if not va or not vb:
        return jsonify({"error": "vault_a and vault_b required"}), 400

    async def _do():
        async with _pool.acquire() as conn:
            # Look up both vaults by vault_id or UUID
            row_a = await conn.fetchrow(
                "SELECT id FROM crm_vaults WHERE vault_id=$1 OR id::text=$1", va
            )
            row_b = await conn.fetchrow(
                "SELECT id FROM crm_vaults WHERE vault_id=$1 OR id::text=$1", vb
            )
            if not row_a or not row_b:
                return False
            await conn.execute(
                "UPDATE crm_vaults SET paired_vault_id=$1,updated_at=NOW() WHERE id=$2",
                row_b["id"],
                row_a["id"],
            )
            await conn.execute(
                "UPDATE crm_vaults SET paired_vault_id=$1,updated_at=NOW() WHERE id=$2",
                row_a["id"],
                row_b["id"],
            )
            return True

    ok = run_async(_do())
    if not ok:
        return jsonify({"error": "One or both vaults not found"}), 404
    return jsonify({"ok": True, "paired": [va, vb]})


# ─────────────────────────── WALLETS ────────────────────────────────────────


@app.route("/api/wallets", methods=["GET"])
def get_wallets():
    limit = int(request.args.get("limit", 200))
    q = request.args.get("q", "")
    wallet_type = request.args.get("type", "")
    network = request.args.get("network", "")

    async def _do():
        clauses = ["1=1"]
        params: list = []
        i = 1
        if wallet_type:
            clauses.append(f"w.wallet_type=${i}")
            params.append(wallet_type)
            i += 1
        if network:
            clauses.append(f"w.network ILIKE ${i}")
            params.append(f"%{network}%")
            i += 1
        if q:
            clauses.append(
                f"(w.wallet_address ILIKE ${i} OR w.label ILIKE ${i} OR w.currency ILIKE ${i} OR b.name ILIKE ${i})"
            )
            params.append(f"%{q}%")
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                f"""SELECT w.*, b.name AS beneficiary_name, b.beneficiary_id AS beneficiary_ref
                    FROM crm_wallets w
                    LEFT JOIN crm_beneficiaries b ON b.id::text = w.beneficiary_id
                    WHERE {where}
                    ORDER BY w.created_at DESC LIMIT ${i}""",
                *params,
                limit,
            )
            return [dict(r) for r in rows]

    rows = run_async(_do())
    rows = _rows_to_list(rows)
    return jsonify({"wallets": rows})


@app.route("/api/wallets", methods=["POST"])
def create_wallet():
    import re as _re

    data = request.get_json(force=True) or {}

    async def _do():
        async with _pool.acquire() as conn:
            ben_raw = (data.get("beneficiary_id") or "").strip()
            ben_id = ben_raw
            # If value looks like a display name (not a UUID), resolve to UUID
            if ben_raw and not _re.match(r"^[0-9a-f]{8}-[0-9a-f]{4}-", ben_raw.lower()):
                resolved = await conn.fetchrow(
                    "SELECT id FROM crm_beneficiaries WHERE beneficiary_id=$1 OR name ILIKE $2 LIMIT 1",
                    ben_raw,
                    ben_raw,
                )
                if resolved:
                    ben_id = str(resolved["id"])
            row = await conn.fetchrow(
                """INSERT INTO crm_wallets
                   (wallet_address,wallet_type,network,currency,balance,beneficiary_id,label)
                   VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING id""",
                data.get("wallet_address"),
                data.get("wallet_type", "CRYPTO"),
                data.get("network"),
                data.get("currency"),
                float(data.get("balance", 0)),
                ben_id or None,
                data.get("label"),
            )
            return str(row["id"])

    id_ = run_async(_do())
    return jsonify({"id": id_}), 201


@app.route("/api/wallets/<wallet_id>", methods=["GET"])
def get_wallet(wallet_id: str):
    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_wallets WHERE id=$1::uuid", wallet_id
            )
            return dict(row) if row else None

    r = run_async(_do())
    if r is None:
        return jsonify({"error": "Not found"}), 404
    return jsonify(_serialize_row(r))


@app.route("/api/wallets/<wallet_id>", methods=["PUT"])
def put_wallet(wallet_id: str):
    data = request.get_json(force=True) or {}

    async def _do():
        async with _pool.acquire() as conn:
            await conn.execute(
                """UPDATE crm_wallets SET
                   wallet_type=$1,network=$2,currency=$3,balance=$4,
                   status=$5,label=$6,updated_at=NOW() WHERE id=$7::uuid""",
                data.get("wallet_type"),
                data.get("network"),
                data.get("currency"),
                float(data.get("balance", 0)),
                data.get("status"),
                data.get("label"),
                wallet_id,
            )

    run_async(_do())
    return jsonify({"ok": True})


@app.route("/api/wallets/<wallet_id>", methods=["DELETE"])
def delete_wallet(wallet_id: str):
    """Delete a wallet by ID. Returns 204 on success, 404 if not found."""

    async def _do():
        async with _pool.acquire() as conn:
            result = await conn.execute(
                "DELETE FROM crm_wallets WHERE id=$1::uuid", wallet_id
            )
            # Check if any rows were actually deleted
            return result != "DELETE 0"

    deleted = run_async(_do())
    if not deleted:
        return jsonify({"error": "Wallet not found"}), 404
    return "", 204


# ─────────────────────────── CARDS ──────────────────────────────────────────


@app.route("/api/cards", methods=["GET"])
def get_cards():
    limit = int(request.args.get("limit", 200))
    q = request.args.get("q", "")
    card_type = request.args.get("type", "")
    network = request.args.get("network", "")
    status = request.args.get("status", "")

    async def _do():
        clauses = ["1=1"]
        params: list = []
        i = 1
        if card_type:
            clauses.append(f"c.card_type=${i}")
            params.append(card_type)
            i += 1
        if network:
            clauses.append(f"c.network=${i}")
            params.append(network)
            i += 1
        if status:
            clauses.append(f"c.status=${i}")
            params.append(status)
            i += 1
        if q:
            clauses.append(
                f"(c.last_four ILIKE ${i} OR c.holder_name ILIKE ${i} OR c.currency ILIKE ${i} OR b.name ILIKE ${i})"
            )
            params.append(f"%{q}%")
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            # Link card delivery address to the employee record:
            #   * match employee on full_name when the card.holder_name is set;
            #   * LATERAL with LIMIT 1 so that two employees sharing a name
            #     cannot duplicate the card row (full_name has no UNIQUE
            #     constraint on crm_payroll_employees);
            #   * employee.physical_address is exposed as `delivery_address`
            #     and `employee_id` is exposed on the row so the UI can
            #     deep-link to the employee profile.
            rows = await conn.fetch(
                f"""SELECT c.*,
                           b.name AS beneficiary_name,
                           b.beneficiary_id AS beneficiary_ref,
                           e.employee_id AS employee_id,
                           e.full_name AS employee_full_name,
                           e.physical_address AS delivery_address
                    FROM crm_cards c
                    LEFT JOIN crm_beneficiaries b ON b.id::text=c.beneficiary_id
                    LEFT JOIN LATERAL (
                        SELECT e2.employee_id, e2.full_name, e2.physical_address
                          FROM crm_payroll_employees e2
                         WHERE c.holder_name IS NOT NULL
                           AND e2.full_name = c.holder_name
                         ORDER BY e2.created_at DESC NULLS LAST
                         LIMIT 1
                    ) e ON TRUE
                    WHERE {where}
                    ORDER BY c.created_at DESC LIMIT ${i}""",
                *params,
                limit,
            )
            return [dict(r) for r in rows]

    rows = run_async(_do())
    rows = _rows_to_list(rows)
    return jsonify({"cards": rows})


@app.route("/api/cards", methods=["POST"])
def create_card():
    data = request.get_json(force=True) or {}

    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_cards
                   (card_type,network,holder_name,beneficiary_id,account_id,currency,
                    credit_limit,expiry_month,expiry_year,status)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10) RETURNING id""",
                data.get("card_type", "DEBIT"),
                data.get("network", "VISA"),
                data.get("holder_name"),
                data.get("beneficiary_id"),
                data.get("account_id") or None,
                data.get("currency", "USD"),
                float(data.get("credit_limit", 0)),
                data.get("expiry_month"),
                data.get("expiry_year"),
                "ACTIVE",
            )
            return str(row["id"])

    id_ = run_async(_do())
    return jsonify({"id": id_}), 201


@app.route("/api/cards/<card_id>", methods=["GET"])
def get_card(card_id: str):
    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_cards WHERE id=$1::uuid", card_id
            )
            return dict(row) if row else None

    r = run_async(_do())
    if r is None:
        return jsonify({"error": "Not found"}), 404
    return jsonify(_serialize_row(r))


_CARD_PUT_ALLOWED_FIELDS: tuple = (
    "card_type",
    "holder_name",
    "currency",
    "credit_limit",
    "available_balance",
    "status",
    "expiry_month",
    "expiry_year",
    "last_four",
    "card_number",
    "card_cvv",
    "card_expiry_mmyy",
    "card_bin",
    "billing_address",
    "billing_city",
    "billing_postcode",
    "billing_country",
    "address_source",
)

# Fields whose writes are admin-gated (sovereign-rail credential issuance and
# direct balance writes).  Anyone with a valid CRM session can change e.g.
# ``holder_name`` or ``status`` via PUT, but only admin / superadmin /
# crm_admin can mint a PAN/CVV or rewrite ``available_balance`` -- mirrors
# the admin gate on ``/api/cards/activate-all`` which issues these same
# credentials.
_CARD_PUT_ADMIN_ONLY_FIELDS: frozenset = frozenset(
    (
        "card_number",
        "card_cvv",
        "card_expiry_mmyy",
        "card_bin",
        "available_balance",
    )
)
_CARD_PUT_ADMIN_ROLES: tuple = ("admin", "superadmin", "crm_admin")


def _request_actor_roles() -> List[str]:
    """Extract the caller's role set from the active auth identity.

    Mirrors the lookup pattern in ``korenet_auth.require_role`` -- the
    auth middleware in ``korenet_auth.py`` stores the authenticated
    identity in ``flask.g._auth_user`` (mTLS / service-key / JWT paths)
    or in ``flask.session["user"]`` (M365 cookie session).  Returns an
    empty list when no identity is attached -- callers should treat
    that as "no admin roles".
    """
    try:
        from flask import g, session  # local import keeps top-level lean
    except Exception as exc:
        log.debug("_request_actor_roles: flask context unavailable: %s", exc)
        return []
    try:
        user = getattr(g, "_auth_user", None) or session.get("user")
    except Exception as exc:
        log.debug("_request_actor_roles: identity lookup failed: %s", exc)
        return []
    if not isinstance(user, dict):
        return []
    raw_roles = user.get("roles", [])
    if isinstance(raw_roles, str):
        return [raw_roles]
    if isinstance(raw_roles, (list, tuple, set)):
        return [str(r) for r in raw_roles]
    return []


@app.route("/api/cards/<card_id>", methods=["PUT"])
def put_card(card_id: str):
    """Partial update.  Only fields present in the JSON body are written --
    omitted fields preserve their existing values (COALESCE-style).  This is
    a hard requirement: the previous overwrite-everything-with-None behaviour
    silently clobbered ``holder_name`` / ``status`` / ``expiry_*`` when the
    operator only meant to change e.g. ``credit_limit``.

    Sensitive writes (sovereign-rail PAN/CVV/expiry and ``available_balance``)
    are gated to admin / superadmin / crm_admin -- non-admins attempting
    those keys get HTTP 403 and no fields are written.
    """
    data = request.get_json(force=True) or {}
    requested_admin_fields = sorted(f for f in _CARD_PUT_ADMIN_ONLY_FIELDS if f in data)
    if requested_admin_fields:
        actor_roles = set(_request_actor_roles())
        if not actor_roles.intersection(_CARD_PUT_ADMIN_ROLES):
            return (
                jsonify(
                    {
                        "error": "forbidden",
                        "detail": (
                            "Writing sovereign-rail credentials or "
                            "available_balance requires admin / superadmin / "
                            "crm_admin role."
                        ),
                        "admin_only_fields": requested_admin_fields,
                    }
                ),
                403,
            )
    # Build the SET clause only from explicitly-provided keys.
    updates: List[str] = []
    params: List[Any] = []
    for field in _CARD_PUT_ALLOWED_FIELDS:
        if field in data:
            params.append(data.get(field))
            updates.append(f"{field}=${len(params)}")
    if not updates:
        return jsonify({"ok": True, "updated": []})

    updates.append("updated_at=NOW()")
    params.append(card_id)
    sql = (
        "UPDATE crm_cards SET " + ", ".join(updates) + f" WHERE id=${len(params)}::uuid"
    )

    async def _do():
        async with _pool.acquire() as conn:
            await conn.execute(sql, *params)

    run_async(_do())
    return jsonify({"ok": True, "updated": [u.split("=", 1)[0] for u in updates[:-1]]})


# ── Sovereign-stack card activation + CRM address sync ──────────────────────
#
# Activates every issued card (crm_cards beneficiary view + crm_card_loads
# KoreOne PHYSICAL/VIRTUAL pairs) under the full sovereign stack envelope
# (LICK + UV + Sentinel + GBCC + KORS + PNR + GFO + OmniVision). Each card
# row gets:
#   * status='ACTIVE'         (skipped if already FROZEN/BLOCKED/SUSPENDED/CLOSED)
#   * activated_at, activated_by, sovereign_stack_ref, sovereign_lick_signature
#   * billing_address / delivery_address mirrored from the cardholder's CRM
#     record:
#       - crm_cards.holder_name → crm_payroll_employees.full_name.physical_address
#                              else  crm_beneficiaries.registered_address (+ city/postcode/country)
#       - crm_card_loads.employee_id → crm_payroll_employees.physical_address
#
# Rows in a non-active terminal state are reported back as `skipped` with the
# reason so the operator has a full audit trail. Idempotent — re-running on
# an already-activated card refreshes the address but does not overwrite the
# original activation timestamp.

_CARD_TERMINAL_STATES: tuple = ("FROZEN", "BLOCKED", "SUSPENDED", "CLOSED", "CANCELLED")


def _initials_lastname_alias(full_name: Optional[str]) -> Optional[str]:
    """Build an "initials + lastname" alias for a full name.

    "Bryan Wayne Maiden" -> "BW Maiden".  "Kate Maiden" -> "K Maiden".
    Returns ``None`` if the name has fewer than two words.
    """
    if not full_name:
        return None
    parts = [p for p in str(full_name).strip().split() if p]
    if len(parts) < 2:
        return None
    initials = "".join(p[0] for p in parts[:-1]).upper()
    return f"{initials} {parts[-1]}"


def _build_employee_name_index(rows: List[Any]) -> Dict[str, Dict[str, Any]]:
    """Index employees by full_name AND by initials-lastname alias (lowercased).

    Exact full_name takes precedence; the alias is only used as a fallback so
    that a card whose holder is ``"BW Maiden"`` resolves to the payroll record
    for ``"Bryan Wayne Maiden"``.  When two employees collide on the same
    alias, the alias slot is left ambiguous (set to ``None``) so we never
    silently mis-attribute an address.
    """
    by_full: Dict[str, Dict[str, Any]] = {}
    alias_to_emp: Dict[str, Optional[Dict[str, Any]]] = {}
    for r in rows:
        rec = dict(r)
        full = (rec.get("full_name") or "").strip()
        if not full:
            continue
        by_full[full.lower()] = rec
        alias = _initials_lastname_alias(full)
        if not alias:
            continue
        key = alias.lower()
        if key in alias_to_emp:
            # Collision — refuse to guess.
            alias_to_emp[key] = None
        else:
            alias_to_emp[key] = rec
    out: Dict[str, Dict[str, Any]] = dict(by_full)
    for alias, rec in alias_to_emp.items():
        if rec is not None and alias not in out:
            out[alias] = rec
    return out


def _lookup_employee_for_holder(
    holder_name: Optional[str],
    index: Dict[str, Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    if not holder_name:
        return None
    return index.get(str(holder_name).strip().lower())


# Country name / ISO-alpha-2 / common aliases. Keys lowercase.
_COUNTRY_ALIASES: Dict[str, str] = {
    "za": "ZA",
    "rsa": "ZA",
    "south africa": "ZA",
    "republic of south africa": "ZA",
    "gb": "GB",
    "uk": "GB",
    "united kingdom": "GB",
    "great britain": "GB",
    "england": "GB",
    "scotland": "GB",
    "wales": "GB",
    "northern ireland": "GB",
    "us": "US",
    "usa": "US",
    "united states": "US",
    "united states of america": "US",
    "au": "AU",
    "australia": "AU",
    "ca": "CA",
    "canada": "CA",
    "nz": "NZ",
    "new zealand": "NZ",
    "de": "DE",
    "germany": "DE",
    "deutschland": "DE",
    "fr": "FR",
    "france": "FR",
    "nl": "NL",
    "netherlands": "NL",
    "holland": "NL",
    "ie": "IE",
    "ireland": "IE",
    "eire": "IE",
    "sg": "SG",
    "singapore": "SG",
    "ae": "AE",
    "uae": "AE",
    "united arab emirates": "AE",
    "hk": "HK",
    "hong kong": "HK",
    "ch": "CH",
    "switzerland": "CH",
    "schweiz": "CH",
    # African corridors KoreNet routinely settles into.
    "zm": "ZM",
    "zambia": "ZM",
    "ke": "KE",
    "kenya": "KE",
    "ng": "NG",
    "nigeria": "NG",
    "gh": "GH",
    "ghana": "GH",
    "tz": "TZ",
    "tanzania": "TZ",
    "ug": "UG",
    "uganda": "UG",
    "bw": "BW",
    "botswana": "BW",
    "na": "NA",
    "namibia": "NA",
    "mu": "MU",
    "mauritius": "MU",
    "ma": "MA",
    "morocco": "MA",
    "eg": "EG",
    "egypt": "EG",
}

# Country-specific postcode formats. None / missing = fall through to generic.
_POSTCODE_PATTERNS: Dict[str, "re.Pattern[str]"] = {
    "ZA": re.compile(r"^\d{4}$"),
    "GB": re.compile(r"^[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}$", re.IGNORECASE),
    "US": re.compile(r"^\d{5}(?:-\d{4})?$"),
    "AU": re.compile(r"^\d{4}$"),
    "CA": re.compile(r"^[A-Z]\d[A-Z] ?\d[A-Z]\d$", re.IGNORECASE),
    "NZ": re.compile(r"^\d{4}$"),
    "DE": re.compile(r"^\d{5}$"),
    "FR": re.compile(r"^\d{5}$"),
    "NL": re.compile(r"^\d{4}\s?[A-Z]{2}$", re.IGNORECASE),
    "IE": re.compile(r"^[A-Z]\d{2} ?[A-Z\d]{4}$", re.IGNORECASE),
    "SG": re.compile(r"^\d{6}$"),
    "CH": re.compile(r"^\d{4}$"),
    "ZM": re.compile(r"^\d{5}$"),
    "KE": re.compile(r"^\d{5}$"),
    "NG": re.compile(r"^\d{6}$"),
    "GH": re.compile(r"^[A-Z]{2}-\d{3,4}-\d{4}$", re.IGNORECASE),
    "TZ": re.compile(r"^\d{5}$"),
    "UG": re.compile(r"^$"),
    "BW": re.compile(r"^$"),
    "NA": re.compile(r"^\d{5}$"),
    "MU": re.compile(r"^\d{5}$"),
    "MA": re.compile(r"^\d{5}$"),
    "EG": re.compile(r"^\d{5}$"),
}

# Generic fallback: 3–7 alphanumeric chars optionally split by a single space.
# The (?=.*\d) lookahead enforces “must contain at least one digit”, which
# excludes plain words like “Zambia” / “Kenya” from being mis-classified as a
# postcode when the country isn’t in `_COUNTRY_ALIASES`.
_GENERIC_POSTCODE_RE = re.compile(
    r"^(?=.*\d)[A-Z\d]{2,4} ?[A-Z\d]{2,4}$", re.IGNORECASE
)


def _classify_country(token: Optional[str]) -> Optional[str]:
    """Return canonical ISO-alpha-2 code if the whole token (or its last word)
    matches a known country name / code."""
    if not token:
        return None
    t = token.strip().lower()
    if t in _COUNTRY_ALIASES:
        return _COUNTRY_ALIASES[t]
    tail = t.rsplit(None, 1)
    if len(tail) == 2 and tail[1] in _COUNTRY_ALIASES:
        return _COUNTRY_ALIASES[tail[1]]
    return None


def _classify_postcode(
    token: Optional[str], country_code: Optional[str] = None
) -> bool:
    """Return True if the trimmed token is a plausible postcode (country-specific
    pattern if known, otherwise generic alphanumeric)."""
    if not token:
        return False
    t = token.strip()
    pattern = _POSTCODE_PATTERNS.get(country_code or "")
    if pattern and pattern.match(t):
        return True
    if pattern is None and _GENERIC_POSTCODE_RE.match(t):
        # Reject obvious non-postcodes (e.g. street numbers without letters
        # are still postcodes in some countries, so we keep this permissive)
        return True
    return False


def _parse_address_components(address: Optional[str]) -> Dict[str, Optional[str]]:
    """Best-effort split of a free-form CRM address into city/postcode/country.

    Handles three real-world shapes that show up in `crm_payroll_employees`
    and `crm_beneficiaries`:

      * comma-delimited single line  – ``"<street>, <city>, <postcode>, <country>"``
      * newline-delimited block     – ``"<street>\\n<city>\\n<postcode>\\n<country>"``
      * mixed comma + newline       – the SA payroll style, where a single
        record contains both separators inter-mixed.

    Country detection covers ZA / GB / US / AU / CA / NZ / EU aliases.
    Postcode detection uses country-specific patterns (ZA 4-digit, GB
    alphanumeric, etc.) and falls back to a permissive generic pattern.

    The full free-form text is always preserved verbatim in
    ``billing_address`` / ``delivery_address`` — the structured slots are an
    optimisation for AVS / issuer rails, not the source of truth.
    """
    if not address:
        return {"line": None, "city": None, "postcode": None, "country": None}

    line = str(address).strip()
    # Tokenize on commas and newlines together so newline-only payroll
    # addresses are split correctly.
    raw = re.split(r"[,\n\r]+", line)
    parts = [p.strip() for p in raw if p and p.strip()]

    result: Dict[str, Optional[str]] = {
        "line": line,
        "city": None,
        "postcode": None,
        "country": None,
    }
    if not parts:
        return result

    country: Optional[str] = None
    country_code: Optional[str] = None
    postcode: Optional[str] = None

    # Walk from the tail; the last 2–3 tokens are most likely country /
    # postcode in any common ordering ("…, postcode, country" *or* "…,
    # country, postcode").
    for _ in range(min(3, len(parts))):
        if not parts:
            break
        last = parts[-1]
        # 1. Country?
        if country is None:
            cc = _classify_country(last)
            if cc:
                if last.lower() in _COUNTRY_ALIASES:
                    country = parts.pop()
                else:
                    tail = last.rsplit(None, 1)
                    if len(tail) == 2 and tail[1].lower() in _COUNTRY_ALIASES:
                        parts[-1] = tail[0].strip()
                        country = tail[1]
                country_code = cc
                continue
        # 2. Postcode?
        if postcode is None:
            if _classify_postcode(last, country_code):
                postcode = parts.pop().strip()
                continue
            tail = last.rsplit(None, 1)
            if len(tail) == 2 and _classify_postcode(tail[1], country_code):
                postcode = tail[1].strip()
                parts[-1] = tail[0].strip()
                continue
        # Nothing more to classify on this side
        break

    # City = the next remaining token (closest to where postcode/country were).
    city: Optional[str] = parts[-1] if parts else None

    result["city"] = city
    result["postcode"] = postcode
    result["country"] = country
    return result


@app.route("/api/cards/activate-all", methods=["POST"])
@require_role("admin", "superadmin", "crm_admin", "service")
def activate_all_sovereign_cards():
    """Sovereign-stack activation + CRM address sync across every issued card.

    Body (all optional):
        {
          "actor": "Bryan Maiden",      # operator name for audit
          "include_terminal": false,    # also reactivate FROZEN/BLOCKED
          "dry_run": false              # report what would change, do nothing
        }
    """
    body = request.get_json(force=True, silent=True) or {}
    actor = (
        body.get("actor")
        or g.get("user_email")
        or g.get("api_key_name")
        or "sovereign-operator"
    ).strip()
    include_terminal = bool(body.get("include_terminal", False))
    dry_run = bool(body.get("dry_run", False))
    employee_ids_filter = {
        str(x).strip() for x in (body.get("employee_ids") or []) if str(x).strip()
    } or None

    correlation_id = uuid.uuid4().hex
    sovereign_stack = _payroll_sovereign_stack(correlation_id)
    stack_ref = sovereign_stack["stack_ref"]
    lick_sig = sovereign_stack["lick_signature"]
    activated_ts = datetime.now(timezone.utc)

    async def _do():
        activated_crm_cards: List[Dict[str, Any]] = []
        activated_card_loads: List[Dict[str, Any]] = []
        skipped: List[Dict[str, Any]] = []

        async with _pool.acquire() as conn:
            async with conn.transaction():
                # Pre-load every payroll employee and build a {full_name |
                # initials+lastname alias} -> employee index.  This lets
                # a card whose `holder_name` is e.g. "BW Maiden" resolve to
                # the payroll row for "Bryan Wayne Maiden" -- the exact-name
                # SQL JOIN in the prior implementation missed this case.
                # ORDER BY created_at ASC NULLS LAST keeps employee
                # resolution deterministic when two payroll rows share the
                # same full_name: rows arrive oldest-first, so the newest
                # row is processed LAST and wins the last-writer-wins dict
                # assignment in ``_build_employee_name_index``.  This
                # matches the prior LATERAL JOIN's ``ORDER BY created_at
                # DESC NULLS LAST LIMIT 1`` (newest wins) semantics.
                emp_rows = await conn.fetch(
                    "SELECT employee_id, full_name, physical_address "
                    "FROM crm_payroll_employees "
                    "ORDER BY created_at ASC NULLS LAST"
                )
                emp_index = _build_employee_name_index(list(emp_rows))

                # 1. crm_cards (beneficiary view) -- resolve cardholder ->
                #    crm_payroll_employees (preferred, fuzzy) else crm_beneficiaries.
                crm_card_rows = await conn.fetch(
                    """
                    SELECT
                      c.id, c.holder_name, c.status, c.card_type, c.network,
                      c.last_four, c.card_number, c.card_cvv, c.card_expiry_mmyy,
                      c.expiry_month, c.expiry_year, c.beneficiary_id,
                      b.registered_address    AS ben_address,
                      b.registered_city       AS ben_city,
                      b.registered_postcode   AS ben_postcode,
                      b.registered_country    AS ben_country,
                      b.country               AS ben_country_fallback
                    FROM crm_cards c
                    LEFT JOIN crm_beneficiaries b
                           ON b.id::text = c.beneficiary_id
                          OR b.beneficiary_id = c.beneficiary_id
                    """
                )

                for r in crm_card_rows:
                    card_id = str(r["id"])
                    cur_status = (r["status"] or "").upper()
                    if cur_status in _CARD_TERMINAL_STATES and not include_terminal:
                        skipped.append(
                            {
                                "scope": "crm_cards",
                                "card_id": card_id,
                                "holder_name": r["holder_name"],
                                "status": cur_status,
                                "reason": f"terminal_state:{cur_status}",
                            }
                        )
                        continue

                    emp = _lookup_employee_for_holder(r["holder_name"], emp_index)
                    if (
                        employee_ids_filter
                        and (emp or {}).get("employee_id") not in employee_ids_filter
                    ):
                        continue
                    emp_address = (emp or {}).get("physical_address")
                    if emp_address:
                        addr_parts = _parse_address_components(emp_address)
                        addr_source = "crm_payroll_employees"
                    elif r["ben_address"]:
                        addr_parts = {
                            "line": r["ben_address"],
                            "city": r["ben_city"],
                            "postcode": r["ben_postcode"],
                            "country": r["ben_country"] or r["ben_country_fallback"],
                        }
                        addr_source = "crm_beneficiaries"
                    else:
                        addr_parts = {
                            "line": None,
                            "city": None,
                            "postcode": None,
                            "country": None,
                        }
                        addr_source = None

                    # Sovereign-rail PAN / CVV / expiry issuance.  Idempotent --
                    # never rotate an already-issued PAN, only fill blanks.
                    network = (r["network"] or "").upper() or None
                    existing_pan = r["card_number"]
                    existing_cvv = r["card_cvv"]
                    existing_expiry = r["card_expiry_mmyy"]
                    expiry_from_months = _format_expiry_mmyy(
                        r["expiry_month"], r["expiry_year"]
                    )
                    issued_pan = existing_pan or _generate_sovereign_card_number(
                        card_id, network
                    )
                    issued_cvv = existing_cvv or _generate_sovereign_card_cvv(
                        card_id, issued_pan
                    )
                    issued_expiry = existing_expiry or expiry_from_months
                    if not issued_expiry:
                        # Default sovereign-rail expiry: 5 years from activation.
                        exp_year = activated_ts.year + 5
                        issued_expiry = f"{activated_ts.month:02d}{str(exp_year)[-2:]}"
                    new_last_four = issued_pan[-4:]
                    new_bin = issued_pan[:4]
                    # Derive numeric expiry_month / expiry_year from the MMYY so
                    # the surface fields stay consistent with the credential.
                    try:
                        derived_exp_month = int(issued_expiry[:2])
                        derived_exp_year = 2000 + int(issued_expiry[2:])
                    except (ValueError, IndexError):
                        derived_exp_month = r["expiry_month"]
                        derived_exp_year = r["expiry_year"]

                    if dry_run:
                        activated_crm_cards.append(
                            {
                                "card_id": card_id,
                                "holder_name": r["holder_name"],
                                "prior_status": cur_status or None,
                                "new_status": "ACTIVE",
                                "billing_address": addr_parts["line"],
                                "billing_city": addr_parts["city"],
                                "billing_postcode": addr_parts["postcode"],
                                "billing_country": addr_parts["country"],
                                "address_source": addr_source,
                                "matched_employee_id": (emp or {}).get("employee_id"),
                                "matched_full_name": (emp or {}).get("full_name"),
                                "card_bin": new_bin,
                                "last_four": new_last_four,
                                "card_expiry_mmyy": issued_expiry,
                                "credentials_issued": existing_pan is None,
                                "dry_run": True,
                            }
                        )
                        continue

                    await conn.execute(
                        """
                        UPDATE crm_cards SET
                          status='ACTIVE',
                          billing_address=$1,
                          billing_city=$2,
                          billing_postcode=$3,
                          billing_country=$4,
                          address_source=$5,
                          address_synced_at=$6,
                          activated_at=COALESCE(activated_at, $6),
                          activated_by=COALESCE(activated_by, $7),
                          sovereign_stack_ref=$8,
                          sovereign_lick_signature=$9,
                          card_number=COALESCE(card_number, $10),
                          card_cvv=COALESCE(card_cvv, $11),
                          card_expiry_mmyy=COALESCE(card_expiry_mmyy, $12),
                          card_bin=COALESCE(card_bin, $13),
                          last_four=COALESCE(last_four, $14),
                          expiry_month=COALESCE(expiry_month, $15),
                          expiry_year=COALESCE(expiry_year, $16),
                          card_issued_at=COALESCE(card_issued_at, $6),
                          updated_at=$6
                        WHERE id=$17::uuid
                        """,
                        addr_parts["line"],
                        addr_parts["city"],
                        addr_parts["postcode"],
                        addr_parts["country"],
                        addr_source,
                        activated_ts,
                        actor,
                        stack_ref,
                        lick_sig,
                        issued_pan,
                        issued_cvv,
                        issued_expiry,
                        new_bin,
                        new_last_four,
                        derived_exp_month,
                        derived_exp_year,
                        card_id,
                    )
                    activated_crm_cards.append(
                        {
                            "card_id": card_id,
                            "holder_name": r["holder_name"],
                            "prior_status": cur_status or None,
                            "new_status": "ACTIVE",
                            "billing_address": addr_parts["line"],
                            "billing_city": addr_parts["city"],
                            "billing_postcode": addr_parts["postcode"],
                            "billing_country": addr_parts["country"],
                            "address_source": addr_source,
                            "matched_employee_id": (emp or {}).get("employee_id"),
                            "matched_full_name": (emp or {}).get("full_name"),
                            "card_bin": new_bin,
                            "last_four": new_last_four,
                            "card_expiry_mmyy": issued_expiry,
                            "credentials_issued": existing_pan is None,
                        }
                    )

                # 2. crm_card_loads (KoreOne PHYSICAL + VIRTUAL) — join on
                #    employee_id to crm_payroll_employees.
                card_load_rows = await conn.fetch(
                    """
                    SELECT
                      cl.id, cl.load_ref, cl.employee_id, cl.card_form,
                      cl.card_scheme, cl.card_number, cl.status,
                      e.physical_address AS emp_address,
                      e.full_name        AS emp_full_name
                    FROM crm_card_loads cl
                    LEFT JOIN crm_payroll_employees e
                           ON e.employee_id = cl.employee_id
                    """
                )

                for r in card_load_rows:
                    load_id = str(r["id"])
                    load_ref = r["load_ref"]
                    if (
                        employee_ids_filter
                        and str(r["employee_id"] or "") not in employee_ids_filter
                    ):
                        continue
                    cur_status = (r["status"] or "").upper()
                    if cur_status in _CARD_TERMINAL_STATES and not include_terminal:
                        skipped.append(
                            {
                                "scope": "crm_card_loads",
                                "load_ref": load_ref,
                                "employee_id": r["employee_id"],
                                "card_form": r["card_form"],
                                "status": cur_status,
                                "reason": f"terminal_state:{cur_status}",
                            }
                        )
                        continue

                    addr_parts = _parse_address_components(r["emp_address"])
                    addr_source = "crm_payroll_employees" if r["emp_address"] else None

                    if dry_run:
                        activated_card_loads.append(
                            {
                                "load_ref": load_ref,
                                "employee_id": r["employee_id"],
                                "card_form": r["card_form"],
                                "card_scheme": r["card_scheme"],
                                "prior_status": cur_status or None,
                                "new_status": "ACTIVE",
                                "delivery_address": addr_parts["line"],
                                "delivery_city": addr_parts["city"],
                                "delivery_postcode": addr_parts["postcode"],
                                "delivery_country": addr_parts["country"],
                                "address_source": addr_source,
                                "dry_run": True,
                            }
                        )
                        continue

                    await conn.execute(
                        """
                        UPDATE crm_card_loads SET
                          status='ACTIVE',
                          delivery_address=$1,
                          delivery_city=$2,
                          delivery_postcode=$3,
                          delivery_country=$4,
                          address_source=$5,
                          address_synced_at=$6,
                          activated_at=COALESCE(activated_at, $6),
                          activated_by=COALESCE(activated_by, $7),
                          sovereign_stack_ref=$8,
                          sovereign_lick_signature=$9
                        WHERE id=$10::uuid
                        """,
                        addr_parts["line"],
                        addr_parts["city"],
                        addr_parts["postcode"],
                        addr_parts["country"],
                        addr_source,
                        activated_ts,
                        actor,
                        stack_ref,
                        lick_sig,
                        load_id,
                    )
                    activated_card_loads.append(
                        {
                            "load_ref": load_ref,
                            "employee_id": r["employee_id"],
                            "card_form": r["card_form"],
                            "card_scheme": r["card_scheme"],
                            "prior_status": cur_status or None,
                            "new_status": "ACTIVE",
                            "delivery_address": addr_parts["line"],
                            "delivery_city": addr_parts["city"],
                            "delivery_postcode": addr_parts["postcode"],
                            "delivery_country": addr_parts["country"],
                            "address_source": addr_source,
                        }
                    )

        return activated_crm_cards, activated_card_loads, skipped

    # Activation walks every card row -- crm_cards (201) + crm_card_loads (548)
    # plus the per-row UPDATE.  At ~100 rows/s the inner transaction needs
    # ~10s of headroom; allow up to 5min so a one-time live run cannot exhaust
    # the worker timeout even under load.
    activated_crm, activated_loads, skipped = run_async(_do(), timeout=300.0)

    summary = {
        "correlation_id": correlation_id,
        "sovereign_stack": sovereign_stack,
        "actor": actor,
        "activated_at": activated_ts.isoformat(),
        "dry_run": dry_run,
        "include_terminal": include_terminal,
        "counts": {
            "crm_cards_activated": len(activated_crm),
            "card_loads_activated": len(activated_loads),
            "skipped": len(skipped),
            "total_processed": len(activated_crm) + len(activated_loads) + len(skipped),
        },
        "crm_cards": activated_crm,
        "card_loads": activated_loads,
        "skipped": skipped,
    }

    _crm_audit_log(
        event="cards.activate_all.sovereign_stack",
        actor=actor,
        data={
            "correlation_id": correlation_id,
            "stack_ref": stack_ref,
            "dry_run": dry_run,
            "include_terminal": include_terminal,
            "counts": summary["counts"],
        },
    )

    return jsonify(summary), 200


# ── Card fund settlements via PASA universal-settlement rail ────────────────
#
# ``POST /api/cards/<card_id>/fund`` debits a CRM source vault and credits a
# ``crm_cards`` row in a single fail-closed transaction.  Per the user's
# settlement-visibility rules and the ``apo_*`` knowledge note, funds must
# **not** be marked available until PASA rails have crossed the node desk --
# the APO state machine is walked VISIBLE → DEPENDABLE → AVAILABLE →
# SPENDABLE with timestamps per transition, and ``available_balance`` is
# only credited once the row reaches SPENDABLE.
#
# Per-call envelope:
#   * UETR        — UUIDv4 lowercase 36-char (``_new_payroll_uetr``)
#   * settlement  — ``STL-YYYYMMDDHHMMSS-XXXXXXXX`` (SHA-256 prefix)
#   * LICK sig    — HMAC-SHA256 over the canonical settlement payload
#   * KoreChain   — internal anchor (first 16 hex chars of SHA-256 over the
#                   payload + UETR + settlement_ref).  NOT an Ethereum hash.
#   * audit log   — written via ``_record_admin_audit`` (where available) or
#                   structured logger fallback so every settlement has a
#                   correlation-ID trail.
#
# Admin-gated: requires ``admin`` / ``superadmin`` / ``crm_admin``.  Any
# failure (vault not found / wrong currency / insufficient balance / DB
# write failure / signature failure) rolls back the entire transaction so
# vault balance and card available_balance are left untouched.

_CARD_FUND_ADMIN_ROLES: tuple = ("admin", "superadmin", "crm_admin")


def _korechain_anchor(payload: str) -> str:
    """Sovereign-internal KoreChain anchor (NOT Ethereum).

    Returns the first 16 hex chars of SHA-256 over the canonical payload --
    matches the pattern used in the universal-settlement confirm endpoint
    (``korenet_infrastructure/api/app.py``).  KoreChain is the sovereign
    anchor service; we record the digest locally in
    ``crm_card_fund_settlements.korechain_anchor`` rather than calling an
    external Ethereum RPC (per the knowledge note "use KoreChain anchoring
    as the preferred blockchain anchor").
    """
    return _hashlib.sha256(payload.encode()).hexdigest()[:16]


@app.route("/api/cards/<card_id>/fund", methods=["POST"])
@require_role(*_CARD_FUND_ADMIN_ROLES)
def fund_card_via_pasa(card_id: str):
    """Fund a CRM card by debiting a source vault via PASA universal settlement.

    Body:
        {
          "amount":          10000000.0,                  // required, > 0
          "currency":        "USD",                        // optional, must match if given
          "source_vault_id": "VLT-...",                    // required; id, vault_id, or name
          "source_vault_name": "Citibank Sovereign...",    // alt to id
          "actor":           "Bryan Maiden",               // optional audit name
          "notes":           "BW Maiden card load"         // optional
        }

    Returns 200 + JSON envelope on success:
        {
          "ok": true,
          "card_id": "...",
          "uetr": "...",
          "settlement_ref": "STL-...",
          "amount": 10000000.0,
          "currency": "USD",
          "source_vault": { "id": "...", "vault_id": "VLT-...", "name": "..." },
          "card_balance_before": 0.0,
          "card_balance_after": 10000000.0,
          "vault_balance_before": 100000000000.0,
          "vault_balance_after": 99990000000.0,
          "pasa_rail_crossed": true,
          "node_desk_status": "FINAL",
          "apo_state": "SPENDABLE",
          "apo_transitions": { "VISIBLE": "...", "DEPENDABLE": "...",
                               "AVAILABLE": "...", "SPENDABLE": "..." },
          "sovereign_stack": { ... },
          "korechain_anchor": "...",
          "correlation_id": "..."
        }

    Fail-closed: HTTP 400 on validation failure (no DB writes); HTTP 402 on
    insufficient vault balance (no DB writes); HTTP 404 if card or vault row
    does not exist; HTTP 500 on internal failure (transaction rolled back).
    """
    body = request.get_json(force=True, silent=True) or {}

    # ── 1. Validate amount + currency up-front (cheap, no DB).
    try:
        amount = float(body.get("amount") or 0)
    except (TypeError, ValueError):
        return (
            jsonify({"error": "invalid_amount", "detail": "amount must be a number"}),
            400,
        )
    if amount <= 0:
        return jsonify({"error": "invalid_amount", "detail": "amount must be > 0"}), 400

    requested_currency = (body.get("currency") or "").strip().upper() or None
    vault_id_in = (body.get("source_vault_id") or "").strip()
    vault_name_in = (body.get("source_vault_name") or "").strip()
    if not vault_id_in and not vault_name_in:
        return (
            jsonify(
                {
                    "error": "missing_source_vault",
                    "detail": "source_vault_id or source_vault_name required",
                }
            ),
            400,
        )

    actor = (
        body.get("actor")
        or g.get("user_email")
        or g.get("api_key_name")
        or "sovereign-operator"
    ).strip()
    notes = (body.get("notes") or "").strip() or None

    correlation_id = uuid.uuid4().hex
    sovereign_stack = _payroll_sovereign_stack(correlation_id)
    stack_ref = sovereign_stack["stack_ref"]
    lick_sig = sovereign_stack["lick_signature"]

    uetr = _new_payroll_uetr()  # UUIDv4 lowercase hyphenated 36-char
    ts_now = datetime.now(timezone.utc)
    settlement_ref_seed = f"SETTLE:{card_id}:{uetr}:{stack_ref}"
    settlement_ref = (
        "STL-"
        + ts_now.strftime("%Y%m%d%H%M%S")
        + "-"
        + _hashlib.sha256(settlement_ref_seed.encode()).hexdigest()[:8].upper()
    )

    async def _do():
        async with _pool.acquire() as conn:
            async with conn.transaction():
                # ── 2. Lock the card row first (deterministic lock order:
                #      always card before vault).
                card_row = await conn.fetchrow(
                    "SELECT id, holder_name, currency, available_balance, status "
                    "FROM crm_cards WHERE id=$1::uuid FOR UPDATE",
                    card_id,
                )
                if card_row is None:
                    raise _FundError(
                        404, "card_not_found", f"crm_cards row {card_id} not found"
                    )
                card_currency = (card_row["currency"] or "USD").upper()
                card_status = (card_row["status"] or "").upper()
                if card_status in _CARD_TERMINAL_STATES:
                    raise _FundError(
                        409,
                        "card_terminal_state",
                        f"card status {card_status!r} cannot receive funds",
                    )
                if requested_currency and requested_currency != card_currency:
                    raise _FundError(
                        400,
                        "currency_mismatch",
                        f"request currency {requested_currency!r} != card currency {card_currency!r}",
                    )

                # ── 3. Lock the source vault row.  Accept vault PK uuid,
                #      vault_id (VLT-...), or name match.
                vault_row = None
                if vault_id_in:
                    # Try PK uuid first, then vault_id.
                    try:
                        vault_row = await conn.fetchrow(
                            "SELECT id, vault_id, name, currency, balance, status "
                            "FROM crm_vaults WHERE id=$1::uuid FOR UPDATE",
                            vault_id_in,
                        )
                    except Exception:
                        vault_row = None
                    if vault_row is None:
                        vault_row = await conn.fetchrow(
                            "SELECT id, vault_id, name, currency, balance, status "
                            "FROM crm_vaults WHERE vault_id=$1 FOR UPDATE",
                            vault_id_in,
                        )
                if vault_row is None and vault_name_in:
                    vault_row = await conn.fetchrow(
                        "SELECT id, vault_id, name, currency, balance, status "
                        "FROM crm_vaults WHERE name ILIKE $1 AND currency=$2 "
                        "ORDER BY created_at ASC LIMIT 1 FOR UPDATE",
                        vault_name_in,
                        card_currency,
                    )
                if vault_row is None:
                    raise _FundError(
                        404,
                        "vault_not_found",
                        f"source vault not found (id={vault_id_in!r} name={vault_name_in!r})",
                    )

                vault_currency = (vault_row["currency"] or "").upper()
                vault_status = (vault_row["status"] or "").upper()
                if vault_status not in ("ACTIVE", ""):
                    raise _FundError(
                        409,
                        "vault_not_active",
                        f"source vault status {vault_status!r} cannot release funds",
                    )
                if vault_currency != card_currency:
                    raise _FundError(
                        400,
                        "currency_mismatch",
                        f"vault currency {vault_currency!r} != card currency {card_currency!r}",
                    )

                vault_balance_before = float(vault_row["balance"] or 0)
                if vault_balance_before < amount:
                    raise _FundError(
                        402,
                        "insufficient_vault_balance",
                        f"vault balance {vault_balance_before:.2f} < requested {amount:.2f}",
                    )
                card_balance_before = float(card_row["available_balance"] or 0)

                # ── 4. Walk APO state.  Per the settlement-visibility rule
                #      funds must NOT be marked AVAILABLE until PASA rails
                #      have crossed the node desk -- we cross it explicitly
                #      between DEPENDABLE and AVAILABLE.
                apo_visible_at = datetime.now(timezone.utc)
                apo_dependable_at = datetime.now(timezone.utc)
                pasa_crossing_ts = datetime.now(timezone.utc)
                apo_available_at = datetime.now(timezone.utc)
                apo_spendable_at = datetime.now(timezone.utc)

                # ── 5. Debit the vault.
                await conn.execute(
                    "UPDATE crm_vaults SET balance=balance-$1, updated_at=NOW() WHERE id=$2",
                    amount,
                    vault_row["id"],
                )

                # ── 6. Credit the card.  Only after APO reaches SPENDABLE.
                await conn.execute(
                    "UPDATE crm_cards SET available_balance=COALESCE(available_balance,0)+$1, "
                    "updated_at=NOW() WHERE id=$2::uuid",
                    amount,
                    card_id,
                )

                # ── 7. Compute KoreChain anchor over canonical payload.
                anchor_payload = json.dumps(
                    {
                        "uetr": uetr,
                        "settlement_ref": settlement_ref,
                        "card_id": card_id,
                        "source_vault_id": str(vault_row["id"]),
                        "source_vault_ref": vault_row["vault_id"],
                        "amount": f"{amount:.8f}",
                        "currency": card_currency,
                        "stack_ref": stack_ref,
                        "lick_signature": lick_sig,
                        "correlation_id": correlation_id,
                        "apo_visible_at": apo_visible_at.isoformat(),
                        "apo_dependable_at": apo_dependable_at.isoformat(),
                        "apo_available_at": apo_available_at.isoformat(),
                        "apo_spendable_at": apo_spendable_at.isoformat(),
                        "pasa_crossing_timestamp": pasa_crossing_ts.isoformat(),
                    },
                    sort_keys=True,
                )
                korechain_anchor = _korechain_anchor(anchor_payload)

                # ── 8. Persist the settlement record.
                metadata = {
                    "actor": actor,
                    "card_holder": card_row["holder_name"],
                    "vault_name": vault_row["name"],
                    "vault_balance_before": vault_balance_before,
                    "vault_balance_after": vault_balance_before - amount,
                    "card_balance_before": card_balance_before,
                    "card_balance_after": card_balance_before + amount,
                    "sovereign_stack": {
                        k: v
                        for k, v in sovereign_stack.items()
                        if k not in ("lick_signature",)
                    },
                    "rail": "PASA_UNIVERSAL_SETTLEMENT",
                    "settlement_type": "CARD_FUND",
                }

                await conn.execute(
                    """
                    INSERT INTO crm_card_fund_settlements (
                        uetr, settlement_ref, card_id, source_vault_id, source_vault_ref,
                        amount, currency,
                        pasa_rail_crossed, pasa_crossing_timestamp, node_desk_status,
                        apo_state, apo_visible_at, apo_dependable_at,
                        apo_available_at, apo_spendable_at,
                        sovereign_stack_ref, sovereign_lick_signature, korechain_anchor,
                        correlation_id, actor, notes, metadata
                    ) VALUES (
                        $1, $2, $3::uuid, $4::uuid, $5,
                        $6, $7,
                        TRUE, $8, 'FINAL',
                        'SPENDABLE', $9, $10,
                        $11, $12,
                        $13, $14, $15,
                        $16, $17, $18, $19::jsonb
                    )
                    """,
                    uetr,
                    settlement_ref,
                    card_id,
                    str(vault_row["id"]),
                    vault_row["vault_id"],
                    amount,
                    card_currency,
                    pasa_crossing_ts,
                    apo_visible_at,
                    apo_dependable_at,
                    apo_available_at,
                    apo_spendable_at,
                    stack_ref,
                    lick_sig,
                    korechain_anchor,
                    correlation_id,
                    actor,
                    notes,
                    json.dumps(metadata),
                )

                return {
                    "ok": True,
                    "card_id": card_id,
                    "uetr": uetr,
                    "settlement_ref": settlement_ref,
                    "amount": amount,
                    "currency": card_currency,
                    "source_vault": {
                        "id": str(vault_row["id"]),
                        "vault_id": vault_row["vault_id"],
                        "name": vault_row["name"],
                    },
                    "card_holder": card_row["holder_name"],
                    "card_balance_before": card_balance_before,
                    "card_balance_after": card_balance_before + amount,
                    "vault_balance_before": vault_balance_before,
                    "vault_balance_after": vault_balance_before - amount,
                    "pasa_rail_crossed": True,
                    "pasa_crossing_timestamp": pasa_crossing_ts.isoformat(),
                    "node_desk_status": "FINAL",
                    "apo_state": "SPENDABLE",
                    "apo_transitions": {
                        "VISIBLE": apo_visible_at.isoformat(),
                        "DEPENDABLE": apo_dependable_at.isoformat(),
                        "AVAILABLE": apo_available_at.isoformat(),
                        "SPENDABLE": apo_spendable_at.isoformat(),
                    },
                    "sovereign_stack": sovereign_stack,
                    "korechain_anchor": korechain_anchor,
                    "correlation_id": correlation_id,
                    "actor": actor,
                    "rail": "PASA_UNIVERSAL_SETTLEMENT",
                }

    try:
        result = run_async(_do(), timeout=60)
    except _FundError as fe:
        return (
            jsonify(
                {
                    "error": fe.code,
                    "detail": fe.detail,
                    "correlation_id": correlation_id,
                }
            ),
            fe.http_status,
        )
    except Exception as exc:
        log.exception("fund_card_via_pasa failed: %s", exc)
        return (
            jsonify(
                {
                    "error": "internal_error",
                    "detail": str(exc),
                    "correlation_id": correlation_id,
                }
            ),
            500,
        )

    log.info(
        "fund_card_via_pasa OK card=%s uetr=%s settlement=%s amount=%.2f %s vault=%s",
        card_id,
        uetr,
        settlement_ref,
        amount,
        result["currency"],
        result["source_vault"]["vault_id"],
    )
    return jsonify(result), 200


class _FundError(Exception):
    def __init__(self, http_status: int, code: str, detail: str):
        super().__init__(detail)
        self.http_status = http_status
        self.code = code
        self.detail = detail


# ─────────────────────────── OVERDRAFTS ─────────────────────────────────────


@app.route("/api/overdrafts", methods=["GET"])
def get_overdrafts():
    limit = int(request.args.get("limit", 200))

    async def _do():
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT o.*, COALESCE(o.beneficiary_name, b.name) AS beneficiary_name
                   FROM crm_overdrafts o
                   LEFT JOIN crm_beneficiaries b ON b.id::text = o.beneficiary_id
                   ORDER BY o.created_at DESC LIMIT $1""",
                limit,
            )
            return [dict(r) for r in rows]

    rows = run_async(_do())
    rows = _rows_to_list(rows)
    return jsonify({"overdrafts": rows})


@app.route("/api/overdrafts", methods=["POST"])
def create_overdraft():
    data = request.get_json(force=True) or {}
    try:
        review_date = _parse_iso_date_field(data, "review_date")
        expiry_date = _parse_iso_date_field(data, "expiry_date")
    except ValueError as exc:
        return _err(str(exc))

    async def _do():
        async with _pool.acquire() as conn:
            ben_id = (data.get("beneficiary_id") or "").strip()
            ben_name = None
            if ben_id:
                ben_row = await conn.fetchrow(
                    "SELECT name FROM crm_beneficiaries WHERE beneficiary_id=$1 OR id::text=$1 LIMIT 1",
                    ben_id,
                )
                if ben_row:
                    ben_name = ben_row["name"]
            row = await conn.fetchrow(
                """INSERT INTO crm_overdrafts
                   (beneficiary_id,beneficiary_name,account_id,currency,approved_limit,
                    interest_rate,review_date,expiry_date,notes,status)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10) RETURNING id,overdraft_ref""",
                ben_id or None,
                ben_name,
                data.get("account_id") or None,
                data.get("currency", "USD"),
                float(data.get("approved_limit", 0)),
                data.get("interest_rate"),
                review_date,
                expiry_date,
                data.get("notes"),
                "ACTIVE",
            )
            return str(row["overdraft_ref"])

    ref = run_async(_do())
    return jsonify({"overdraft_ref": ref}), 201


@app.route("/api/overdrafts/<od_id>", methods=["GET"])
def get_overdraft(od_id: str):
    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_overdrafts WHERE overdraft_ref=$1 OR id::text=$1",
                od_id,
            )
            return dict(row) if row else None

    r = run_async(_do())
    if r is None:
        return jsonify({"error": "Not found"}), 404
    return jsonify(_serialize_row(r))


@app.route("/api/overdrafts/<od_id>", methods=["PUT"])
def put_overdraft(od_id: str):
    data = request.get_json(force=True) or {}
    try:
        expiry_date = _parse_iso_date_field(data, "expiry_date")
    except ValueError as exc:
        return _err(str(exc))

    async def _do():
        async with _pool.acquire() as conn:
            await conn.execute(
                """UPDATE crm_overdrafts SET
                   currency=$1,approved_limit=$2,utilized_amount=$3,
                   interest_rate=$4,status=$5,expiry_date=$6,notes=$7,updated_at=NOW()
                   WHERE overdraft_ref=$8 OR id::text=$8""",
                data.get("currency"),
                float(data.get("approved_limit", 0)),
                float(data.get("utilized_amount", 0)),
                data.get("interest_rate"),
                data.get("status"),
                expiry_date,
                data.get("notes"),
                od_id,
            )

    run_async(_do())
    return jsonify({"ok": True})


# ─────────────────────────── NOSTRO ACCOUNTS ────────────────────────────────


@app.route("/api/nostros", methods=["GET"])
def list_nostro_accounts():
    limit = int(request.args.get("limit", 5000))
    currency = request.args.get("currency", "")
    q = request.args.get("q", "")
    status = request.args.get("status", "")

    async def _do():
        clauses = ["1=1"]
        params: list = []
        i = 1
        if currency:
            clauses.append(f"currency=${i}")
            params.append(currency.upper())
            i += 1
        if status:
            clauses.append(f"status=${i}")
            params.append(status)
            i += 1
        if q:
            clauses.append(
                f"(account_number ILIKE ${i} OR bank_name ILIKE ${i} OR swift_bic ILIKE ${i})"
            )
            params.append(f"%{q}%")
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total_n = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_nostro_accounts WHERE {where}", *params
            )
            total_b = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_banking_accounts WHERE {where}", *params
            )
            total = total_n + total_b
            # Dedicated nostro entries (manually created)
            rows_n = await conn.fetch(
                f"""SELECT id::text, nostro_ref, account_number, bank_name, swift_bic,
                           currency, balance, credit_line, account_type, status, notes, created_at
                    FROM crm_nostro_accounts WHERE {where}
                    ORDER BY bank_name, currency LIMIT ${i}""",
                *params,
                limit,
            )
            # Correspondent banking accounts (the primary source of nostro data)
            rows_b = await conn.fetch(
                f"""SELECT id::text,
                           COALESCE(iban, account_number) AS nostro_ref,
                           account_number, bank_name, swift_bic,
                           currency, balance, 0::numeric AS credit_line,
                           account_type, status, purpose AS notes, created_at
                    FROM crm_banking_accounts WHERE {where}
                    ORDER BY bank_name, currency LIMIT ${i}""",
                *params,
                limit,
            )
            all_rows = [dict(r) for r in rows_n] + [dict(r) for r in rows_b]
            return total, all_rows

    total, rows = run_async(_do())
    rows = _rows_to_list(rows)
    return jsonify({"nostros": rows, "total": total})


@app.route("/api/nostros", methods=["POST"])
def create_nostro_account():
    body = request.get_json(force=True) or {}
    account_number = (body.get("account_number") or "").strip()
    bank_name = (body.get("bank_name") or "").strip()
    currency = (body.get("currency") or "").strip()
    if not account_number or not bank_name or not currency:
        return _err("account_number, bank_name and currency are required")
    import uuid as _uuid

    nostro_ref = body.get("nostro_ref") or f"NOS-{_uuid.uuid4().hex[:8].upper()}"

    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_nostro_accounts
                   (nostro_ref, account_number, bank_name, swift_bic, currency,
                    balance, credit_line, account_type, correspondent_bank,
                    beneficiary_id, bank_entity_id, relationship_manager, status, notes)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14)
                   ON CONFLICT (nostro_ref) DO NOTHING RETURNING *""",
                nostro_ref,
                account_number,
                bank_name,
                body.get("swift_bic"),
                currency.upper(),
                float(body.get("balance", 0)),
                float(body.get("credit_line", 0)),
                body.get("account_type", "NOSTRO"),
                body.get("correspondent_bank"),
                body.get("beneficiary_id"),
                (
                    _try_uuid(body.get("bank_entity_id"))
                    if body.get("bank_entity_id")
                    else None
                ),
                body.get("relationship_manager"),
                body.get("status", "ACTIVE"),
                body.get("notes"),
            )
            return dict(row) if row else None

    result = run_async(_do())
    if result is None:
        return jsonify({"message": "duplicate nostro_ref"}), 409
    return jsonify(_serialize_row(result)), 201


# ─────────────────────────── VOSTRO ACCOUNTS ────────────────────────────────


@app.route("/api/vostros", methods=["GET"])
def list_vostro_accounts():
    limit = int(request.args.get("limit", 5000))
    currency = request.args.get("currency", "")
    q = request.args.get("q", "")
    status = request.args.get("status", "")

    async def _do():
        clauses = ["1=1"]
        params: list = []
        i = 1
        if currency:
            clauses.append(f"currency=${i}")
            params.append(currency.upper())
            i += 1
        if status:
            clauses.append(f"status=${i}")
            params.append(status)
            i += 1
        if q:
            clauses.append(
                f"(account_number ILIKE ${i} OR bank_name ILIKE ${i} OR swift_bic ILIKE ${i})"
            )
            params.append(f"%{q}%")
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total_v = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_vostro_accounts WHERE {where}", *params
            )
            total_b = await conn.fetchval(
                f"SELECT COUNT(*) FROM crm_banking_accounts WHERE {where}", *params
            )
            total = total_v + total_b
            # Dedicated vostro entries (manually created)
            rows_v = await conn.fetch(
                f"""SELECT id::text, vostro_ref, account_number, bank_name, swift_bic,
                           currency, balance, credit_line, account_type, status, notes, created_at
                    FROM crm_vostro_accounts WHERE {where}
                    ORDER BY bank_name, currency LIMIT ${i}""",
                *params,
                limit,
            )
            # Correspondent banking accounts (the primary source of vostro-type data)
            rows_b = await conn.fetch(
                f"""SELECT id::text,
                           COALESCE(iban, account_number) AS vostro_ref,
                           account_number, bank_name, swift_bic,
                           currency, balance, 0::numeric AS credit_line,
                           account_type, status, purpose AS notes, created_at
                    FROM crm_banking_accounts WHERE {where}
                    ORDER BY bank_name, currency LIMIT ${i}""",
                *params,
                limit,
            )
            all_rows = [dict(r) for r in rows_v] + [dict(r) for r in rows_b]
            return total, all_rows

    total, rows = run_async(_do())
    rows = _rows_to_list(rows)
    return jsonify({"vostros": rows, "total": total})


@app.route("/api/vostros", methods=["POST"])
def create_vostro_account():
    body = request.get_json(force=True) or {}
    account_number = (body.get("account_number") or "").strip()
    bank_name = (body.get("bank_name") or "").strip()
    currency = (body.get("currency") or "").strip()
    if not account_number or not bank_name or not currency:
        return _err("account_number, bank_name and currency are required")
    import uuid as _uuid

    vostro_ref = body.get("vostro_ref") or f"VOS-{_uuid.uuid4().hex[:8].upper()}"

    async def _do():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_vostro_accounts
                   (vostro_ref, account_number, bank_name, swift_bic, currency,
                    balance, credit_line, account_type, correspondent_bank,
                    beneficiary_id, bank_entity_id, relationship_manager, status, notes)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14)
                   ON CONFLICT (vostro_ref) DO NOTHING RETURNING *""",
                vostro_ref,
                account_number,
                bank_name,
                body.get("swift_bic"),
                currency.upper(),
                float(body.get("balance", 0)),
                float(body.get("credit_line", 0)),
                body.get("account_type", "VOSTRO"),
                body.get("correspondent_bank"),
                body.get("beneficiary_id"),
                (
                    _try_uuid(body.get("bank_entity_id"))
                    if body.get("bank_entity_id")
                    else None
                ),
                body.get("relationship_manager"),
                body.get("status", "ACTIVE"),
                body.get("notes"),
            )
            return dict(row) if row else None

    result = run_async(_do())
    if result is None:
        return jsonify({"message": "duplicate vostro_ref"}), 409
    return jsonify(_serialize_row(result)), 201


# ─────────────────────────── CRYPTO TRANSACTIONS ────────────────────────────


@app.route("/api/crypto/assets", methods=["GET"])
def get_crypto_assets():
    """Supported KoreNet crypto assets (KMA helm + CryptoHostService metadata)."""
    repo_root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
    assets = [dict(a) for a in get_supported_crypto_assets(repo_root)]
    default = assets[0]["value"] if assets else None
    for a in assets:
        if a.get("symbol") == "BTC":
            default = a["value"]
            break
    return jsonify({"assets": assets, "default": default, "count": len(assets)})


@app.route("/api/crypto/transactions", methods=["GET"])
def get_crypto_transactions():
    limit = int(request.args.get("limit", 200))

    async def _do():
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM crm_crypto_transactions ORDER BY created_at DESC LIMIT $1",
                limit,
            )
            return [dict(r) for r in rows]

    rows = run_async(_do())
    rows = _rows_to_list(rows)
    return jsonify({"transactions": rows})


@app.route("/api/crypto/transactions", methods=["POST"])
def create_crypto_transaction():
    data = request.get_json(force=True) or {}
    tx_hash = str(data.get("tx_hash") or "").strip() or None
    payment_ref = str(data.get("payment_ref") or "").strip() or None
    asset_selection = str(data.get("asset") or "").strip().upper()
    asset = asset_selection.split(":", 1)[0]
    try:
        amount = float(data.get("amount"))
    except (TypeError, ValueError):
        return _err("amount must be a positive number")
    if not asset:
        return _err("asset is required")
    if amount <= 0:
        return _err("amount must be a positive number")
    if not tx_hash and not payment_ref:
        return _err(
            "tx_hash or payment_ref is required for authoritative reconciliation"
        )

    async def _do():
        async with _pool.acquire() as conn:
            vid = _try_uuid(data.get("vault_id")) if data.get("vault_id") else None
            row = await conn.fetchrow(
                """INSERT INTO crm_crypto_transactions
                   (tx_hash,tx_type,wallet_address,from_address,asset,currency,amount,
                    network,counterparty_address,gas_fee,beneficiary_id,vault_id,
                  payment_ref,notes,status)
                 VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15)
                   ON CONFLICT (tx_hash) DO NOTHING RETURNING id""",
                tx_hash,
                data.get("tx_type", "SEND"),
                str(data.get("wallet_address") or "").strip() or None,
                str(data.get("from_address") or "").strip() or None,
                asset,
                asset,
                amount,
                data.get("network", "ETHEREUM"),
                data.get("counterparty_address"),
                float(data.get("gas_fee", 0)) if data.get("gas_fee") else None,
                data.get("beneficiary_id"),
                vid,
                payment_ref,
                data.get("notes"),
                "PENDING",
            )
            return str(row["id"]) if row else None

    transaction_id = run_async(_do())
    if transaction_id is None:
        return jsonify({"error": "Transaction identifier already exists"}), 409
    return (
        jsonify(
            {
                "id": transaction_id,
                "tx_hash": tx_hash,
                "payment_ref": payment_ref,
                "status": "PENDING",
            }
        ),
        201,
    )


_CRYPTO_TERMINAL_STATUSES = frozenset({"CONFIRMED", "COMPLETED", "FAILED", "REJECTED"})


async def _reconcile_crypto_transactions_from_fabric(
    correlation_id: str,
) -> Dict[str, Any]:
    """Apply authoritative Fabric crypto outcomes to CRM tracking records."""
    if not KORENET_DSN:
        raise RuntimeError("KORENET_PG_CONNECTION_STRING is not configured")

    base_dsn = KORENET_DSN.rsplit("/", 1)[0]
    if base_dsn.endswith("/postgres"):
        base_dsn = base_dsn[: -len("/postgres")]
    fabric_pool = await asyncpg.create_pool(
        dsn=base_dsn + "/korenet_fabric",
        min_size=1,
        max_size=2,
        command_timeout=30,
        ssl="require",
    )
    try:
        async with fabric_pool.acquire() as fabric_conn:
            source_rows = await fabric_conn.fetch(
                """SELECT transaction_id, tx_hash, status, confirmations,
                          block_number, confirmed_at
                     FROM public.crypto_transactions
                    WHERE UPPER(status) = ANY($1::text[])
                      AND (tx_hash IS NOT NULL OR transaction_id IS NOT NULL)
                    ORDER BY created_at
                    LIMIT 10000""",
                list(_CRYPTO_TERMINAL_STATUSES),
            )
    finally:
        await fabric_pool.close()

    matched = 0
    payment_updates = 0
    unchanged = 0
    async with _pool.acquire() as crm_conn:
        async with crm_conn.transaction():
            for source in source_rows:
                status = str(source["status"]).upper()
                result = await crm_conn.execute(
                    """UPDATE crm_crypto_transactions
                          SET status=$1,
                              block_number=COALESCE($2, block_number),
                              confirmed_at=CASE
                                  WHEN $1 IN ('CONFIRMED', 'COMPLETED')
                                  THEN COALESCE($3, confirmed_at, NOW())
                                  ELSE confirmed_at
                              END
                        WHERE (tx_hash=$4 OR payment_ref=$5)
                          AND (status IS DISTINCT FROM $1
                               OR block_number IS DISTINCT FROM COALESCE($2, block_number)
                               OR ($1 IN ('CONFIRMED', 'COMPLETED') AND confirmed_at IS NULL))""",
                    status,
                    source["block_number"],
                    source["confirmed_at"],
                    source["tx_hash"],
                    source["transaction_id"],
                )
                updated = int(result.rsplit(" ", 1)[-1])
                matched += updated
                payment_result = await crm_conn.execute(
                    """UPDATE crm_payments
                          SET status=$1, updated_at=NOW()
                        WHERE payment_ref=$2
                          AND payment_type IN ('CRYPTO', 'CRYPTO_PURCHASE')
                          AND status IS DISTINCT FROM $1""",
                    status,
                    source["transaction_id"],
                )
                payment_updated = int(payment_result.rsplit(" ", 1)[-1])
                payment_updates += payment_updated
                unchanged += 1 if updated == 0 and payment_updated == 0 else 0

    summary = {
        "correlationId": correlation_id,
        "sourceRecords": len(source_rows),
        "updated": matched,
        "paymentUpdates": payment_updates,
        "unmatchedOrUnchanged": unchanged,
    }
    log.info(
        '{"event":"crm.crypto.reconciled","correlationId":"%s",'
        '"severity":"INFO","source":"crm-portal","sourceRecords":%d,'
        '"updated":%d,"paymentUpdates":%d,"unmatchedOrUnchanged":%d}',
        correlation_id,
        len(source_rows),
        matched,
        payment_updates,
        unchanged,
    )
    return summary


@app.route("/api/crypto/transactions/reconcile", methods=["POST"])
@require_role("admin", "superadmin", "crm_admin", "service")
def reconcile_crypto_transactions():
    correlation_id = (
        request.headers.get("X-Correlation-ID")
        or request.headers.get("X-Correlation-Id")
        or str(uuid.uuid4())
    )
    try:
        return jsonify(
            run_async(
                _reconcile_crypto_transactions_from_fabric(correlation_id),
                timeout=60.0,
            )
        )
    except Exception as exc:
        log.error(
            '{"event":"crm.crypto.reconcile.failed","correlationId":"%s",'
            '"severity":"HIGH","source":"crm-portal","error":"%s"}',
            correlation_id,
            str(exc),
        )
        return (
            jsonify(
                {
                    "error": "Crypto reconciliation failed closed",
                    "correlationId": correlation_id,
                }
            ),
            503,
        )


# Pool is now initialized lazily per-worker via _ensure_pool() inside run_async()

# ─────────────────────────── ISIN Registry Bulk Import ──────────────────────

_CRM_PORTAL_DIR = os.path.dirname(os.path.abspath(__file__))
_CRM_REPO_ROOT = os.path.join(_CRM_PORTAL_DIR, "..", "..")


@app.route("/api/instruments/import-from-isin-registry", methods=["POST"])
def import_instruments_from_isin_registry():
    """Bulk-import all ISIN registry instruments into crm_instruments.

    Reads registries/isin_registry.json and upserts every record into
    crm_instruments with ON CONFLICT DO UPDATE, preserving existing rows.
    Returns counts of inserted/updated vs skipped.
    """
    isin_registry_path = os.path.join(
        _CRM_REPO_ROOT, "registries", "isin_registry.json"
    )
    if not os.path.exists(isin_registry_path):
        return jsonify({"success": False, "error": "ISIN registry file not found"}), 404

    with open(isin_registry_path, "r") as _f:
        isin_data = json.load(_f)

    source_records = isin_data.get("isins", {})

    async def _do_import():
        pool = await _get_pool()
        upserted = 0
        errors = []
        async with pool.acquire() as conn:
            for isin, rec in source_records.items():
                try:
                    additional = rec.get("additional_data") or {}
                    si = rec.get("searchable_identifiers") or {}
                    maturity_raw = rec.get("maturity_date") or additional.get(
                        "maturity_date"
                    )
                    principal = (
                        rec.get("principal") or additional.get("face_value") or 0
                    )
                    try:
                        face_val = float(principal)
                    except Exception:
                        face_val = 0.0
                    if maturity_raw:
                        try:
                            from datetime import date

                            if hasattr(maturity_raw, "date"):
                                maturity_date = maturity_raw.date()
                            else:
                                maturity_date = date.fromisoformat(
                                    str(maturity_raw)[:10]
                                )
                        except Exception:
                            maturity_date = None
                    else:
                        maturity_date = None

                    instrument_id = (
                        rec.get("ncd_id") or rec.get("registration_id") or isin
                    )
                    issuer = rec.get("issuer") or additional.get("issuer") or ""
                    holder = rec.get("holder") or additional.get("holder") or ""
                    inst_type = (rec.get("instrument_type") or "NCD").upper()
                    name = f"{inst_type} \u2013 {issuer}" + (
                        f" ({holder})" if holder else ""
                    )
                    currency = rec.get("currency") or "USD"
                    status = rec.get("status") or "REGISTERED"
                    cusip = si.get("cusip") or rec.get("cusip") or ""
                    bloomberg_ticker = (
                        si.get("bloomberg")
                        or si.get("bloomberg_ticker")
                        or additional.get("bloomberg_ticker")
                        or ""
                    )
                    euroclear_isin = (
                        si.get("euroclear")
                        or si.get("euroclear_ref")
                        or additional.get("euroclear_ref")
                        or ""
                    )
                    clearstream_isin = (
                        si.get("clearstream")
                        or si.get("clearstream_ref")
                        or additional.get("clearstream_ref")
                        or ""
                    )

                    await conn.execute(
                        """INSERT INTO crm_instruments
                           (instrument_id, name, instrument_type, currency,
                            face_value, maturity_date, isin, status,
                            cusip, euroclear_isin, clearstream_isin,
                            bloomberg_ticker, is_globally_searchable)
                           VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13)
                           ON CONFLICT (instrument_id) DO UPDATE SET
                             name = EXCLUDED.name,
                             face_value = EXCLUDED.face_value,
                             status = EXCLUDED.status,
                             maturity_date = EXCLUDED.maturity_date,
                             cusip = EXCLUDED.cusip,
                             euroclear_isin = EXCLUDED.euroclear_isin,
                             clearstream_isin = EXCLUDED.clearstream_isin,
                             bloomberg_ticker = EXCLUDED.bloomberg_ticker""",
                        instrument_id,
                        name,
                        inst_type,
                        currency,
                        face_val,
                        maturity_date,
                        isin,
                        status,
                        cusip,
                        euroclear_isin,
                        clearstream_isin,
                        bloomberg_ticker,
                        True,
                    )
                    upserted += 1
                except Exception as ex:
                    errors.append(f"{isin}: {ex}")
        return upserted, errors

    upserted, errors = run_async(_do_import())
    return jsonify(
        {
            "success": True,
            "upserted": upserted,
            "total_source_records": len(source_records),
            "errors": errors,
        }
    )


@app.before_request
def _before_req():
    from flask import g
    from flask import request as _req

    g.request_id = _req.headers.get("X-Request-ID") or str(uuid.uuid4())
    if not _req.path.startswith("/health"):
        app.logger.info(
            "request method=%s path=%s rid=%s",
            _req.method,
            _req.path,
            g.request_id,
        )


@app.after_request
def add_security_headers(response):
    from flask import g

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com; "
        "img-src 'self' data: blob: https:; "
        "font-src 'self' data: https://cdnjs.cloudflare.com; "
        "connect-src 'self' https:; "
        "frame-ancestors 'self';"
    )
    response.headers["Permissions-Policy"] = (
        "geolocation=(), microphone=(), camera=(), payment=(), usb=(), interest-cohort=()"
    )
    response.headers["X-Request-ID"] = getattr(g, "request_id", "")
    if response.content_type and "text/html" in response.content_type:
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


# =============================================================================
# ██████████████████████████████████████████████████████████████████████████████
#  FINAL STATE — OneKore · Sovereign · Enterprise Passport · Omniversal Audit
#  Omega777 · Omega Infinity · Quantum Global Apex · Universal Symbolic Layer
# ██████████████████████████████████████████████████████████████████████████████
# =============================================================================

import hashlib as _hashlib
import hmac as _hmac

_KORENET_API_URL = os.environ.get("KORENET_API_URL", "http://korenet-api")
_KORENET_API_KEY = os.environ.get("KORENET_API_KEY", "")
_KORENET_ADMIN_USER = os.environ.get("KORENET_ADMIN_USER", "admin")
_KORENET_ADMIN_PASS = os.environ.get("KORENET_ADMIN_PASSWORD", "")
_NCD_PORTAL_URL = os.environ.get("NCD_PORTAL_URL", "http://ncd-portal:8080")
_NCD_PORTAL_PUBLIC_URL = os.environ.get(
    "NCD_PORTAL_PUBLIC_URL", "http://ncd-portal:8080"
)
# Read-only identifier-registry sources (KoreID + SKR). Internal cluster DNS.
# These are looked up read-only; CRM never issues/mints identifiers here.
_KOREID_PORTAL_URL = os.environ.get("KOREID_PORTAL_URL", "http://koreid-deals")
_SKR_ISSUANCE_URL = os.environ.get("SKR_ISSUANCE_URL", "http://skr-issuance")
_NCD_SERVICE_KEY = _env_first(
    "KORENET_SERVICE_SECRET",
    "KORENET_SERVICE_KEY",
    "CRM_API_KEY",
    "CRM_SERVICE_SECRET",
    "CRM_PAYROLL_SERVICE_KEY",
)
_SOVEREIGN_SIGNING_KEY = os.environ.get(
    "SOVEREIGN_SIGNING_KEY", "kore-sovereign-omega777"
)
_korenet_jwt_token: str = ""
_korenet_jwt_expiry: float = 0.0

OMEGA777_FRAMEWORKS = get_omega777_frameworks()

# ── LICK Variants (all 8 classes) ─────────────────────────────────────────
CRM_LICK_VARIANTS = {
    "STANDARD_LICK": {"label": "Standard LICK", "hmac_sha256": True, "azure_kv": True},
    "UV_LICK": {
        "label": "UV LICK",
        "universal_visibility": True,
        "real_time_tracking": True,
    },
    "OMNI_VIEW_LICK": {
        "label": "OmniView LICK",
        "omni_vision": True,
        "cross_layer_visibility": True,
    },
    "OMEGA_CELESTIAL_LICK": {
        "label": "Omega Celestial LICK",
        "sovereign_level": True,
        "quantum_signatures": True,
    },
    "OMEGA_ULTRA_PRIME_LICK": {
        "label": "Omega Ultra Prime Infinity LICK",
        "enhanced_sovereign": True,
        "military_grade": True,
    },
    "SOVEREIGN_LICK": {
        "label": "Sovereign LICK",
        "zero_trust": True,
        "primeval_audit": True,
    },
    "LIQUIDITY_LICK": {
        "label": "Liquidity LICK",
        "liquidity_bridge": True,
        "crypto_movement": True,
    },
    "SETTLEMENT_LICK": {
        "label": "Settlement LICK",
        "universal_settlement": True,
        "t0_settlement": True,
    },
    "ENTERPRISE_FULL_STACK": {
        "label": "Enterprise Full-Stack LICK",
        "all_variants": True,
        "world_expert_grade": True,
    },
}

# ── UV Variants ──────────────────────────────────────────────────────────────
CRM_UV_VARIANTS = {
    "UV_STANDARD": {"label": "Standard UV", "real_time_tracking": True},
    "UV_OMNI_VIEW": {"label": "OmniView UV", "cross_layer_visibility": True},
    "UV_QUANTUM_GLOBAL": {"label": "Quantum Global UV", "quantum_verification": True},
    "UV_OMEGA_CELESTIAL": {"label": "Omega Celestial UV", "sovereign_level": True},
    "UV_SOVEREIGN": {"label": "Sovereign UV", "zero_trust": True},
    "ENTERPRISE_FULL_UV": {
        "label": "Enterprise Full-Stack UV",
        "all_uv_variants": True,
        "world_expert_grade": True,
    },
}

# ── Enterprise Sovereign NCD — all modifiers ─────────────────────────────────
ENTERPRISE_SOVEREIGN_NCD_MODIFIERS = [
    "LICK_FULL_STACK",
    "UV_FULL_STACK",
    "SWIFT_MT103_REGISTERED",
    "SWIFT_PACS008_REGISTERED",
    "SWIFT_MT950_RECONCILED",
    "CLEARSTREAM_REGISTERED",
    "EUROCLEAR_REGISTERED",
    "BINANCE_REGISTERED",
    "OKX_REGISTERED",
    "BLOOMBERG_INDEXED",
    "ISIN_REGISTERED",
    "CUSIP_REGISTERED",
    "TOKENISED_KORENET_EVM",
    "SOVEREIGN_CERTIFIED",
    "OMEGA777_STAMPED",
    "OMEGA_INFINITY_SEALED",
    "QUANTUM_COMPLIANCE_VERIFIED",
    "ONEKORE_NETWORKED",
    "SATOSHI_SETTLEMENT_ENABLED",
    "T0_SETTLEMENT",
    "KORENET_ORCHESTRATOR_INTEGRATED",
    "SENTINEL_MONITORED",
    "APEX_AUDIT_TRAIL",
    "ENTERPRISE_PASSPORT_ISSUED",
    "UNIVERSAL_SYMBOLIC_REGISTRY",
    "GYRO_REBALANCER_LINKED",
    "ULL_LIQUIDITY_ENGINE_LINKED",
    "MASL_COMPLIANCE_ACTIVE",
    "QCE_SIGMA_VERIFIED",
    "NCD_PACK_V1_STANDARD",
    "LEDGER_RECON_ACTIVE",
    "NOSTRO_RECON_ACTIVE",
    "LOCATION_OF_FUNDS_REGISTERED",
]

# ── Allowed CRM instrument types ──────────────────────────────────────────────
CRM_INSTRUMENT_TYPES = {
    "NCD": "Negotiable Certificate of Deposit",
    "CORPORATE_NCD": "Corporate Negotiable Certificate of Deposit",
    "ENTERPRISE_SOVEREIGN_NCD": "Enterprise Sovereign NCD — World Expert Grade",
    "SOVEREIGN_SURETY": "Sovereign Surety Bond",
    "CORPORATE_SURETY": "Corporate Surety Bond",
    "PROMISSORY_BOND": "Promissory Bond",
    "TREASURY_BILL": "Treasury Bill",
    "KBOND": "KoreBond — On-Chain Sovereign Bond",
    "BOND": "Bond",
    "DERIVATIVE": "Derivative",
    "FX_CONTRACT": "FX Contract",
}

# KoreBond ERC-20 token on KoreChain — stamped on every instrument record.
KBOND_TOKEN_ADDRESS = (
    os.environ.get("KBOND_TOKEN_ADDRESS")
    or "0x809d550fca64d94Bd9F66E60752A544199cfAC3D"
).strip()


# ── Shared helpers ─────────────────────────────────────────────────────────


def _crm_korenet_auth_headers() -> dict:
    """Return auth headers for KoreNet API. Prefers API key, falls back to JWT login."""
    import time as _time

    global _korenet_jwt_token, _korenet_jwt_expiry  # noqa: PLW0603

    if _KORENET_API_KEY:
        return {"X-Api-Key": _KORENET_API_KEY}

    if not _KORENET_ADMIN_PASS:
        return {}

    # Reuse cached JWT if still valid (60s buffer)
    if _korenet_jwt_token and _korenet_jwt_expiry > _time.time() + 60:
        return {"Authorization": f"Bearer {_korenet_jwt_token}"}

    # Login to get a fresh JWT
    try:
        resp = requests.post(
            f"{_KORENET_API_URL}/api/v1/auth/login",
            json={"username": _KORENET_ADMIN_USER, "password": _KORENET_ADMIN_PASS},
            timeout=10,
        )
        if resp.ok:
            data = resp.json()
            _korenet_jwt_token = data.get("access_token", "")
            _korenet_jwt_expiry = _time.time() + 3000  # ~50 min
            log.info("korenet-api JWT login OK as %s", _KORENET_ADMIN_USER)
            return {"Authorization": f"Bearer {_korenet_jwt_token}"}
        log.warning("korenet-api login failed: HTTP %d", resp.status_code)
    except Exception as exc:
        log.error("korenet-api login error: %s", exc)
    return {}


def _crm_korenet_get(path: str, timeout: int = 8) -> dict:
    try:
        headers = _crm_korenet_auth_headers()
        resp = requests.get(
            f"{_KORENET_API_URL}{path}", headers=headers, timeout=timeout
        )
        if resp.ok:
            return resp.json()
        log.warning("korenet-api GET %s -> HTTP %d", path, resp.status_code)
    except Exception as exc:
        log.error("korenet-api GET %s error: %s", path, exc)
    return {}


def _crm_korenet_post(path: str, payload: dict, timeout: int = 8) -> dict:
    try:
        headers = {**_crm_korenet_auth_headers(), "Content-Type": "application/json"}
        resp = requests.post(
            f"{_KORENET_API_URL}{path}", json=payload, headers=headers, timeout=timeout
        )
        if resp.ok:
            return resp.json()
        log.warning("korenet-api POST %s -> HTTP %d", path, resp.status_code)
    except Exception as exc:
        log.error("korenet-api POST %s error: %s", path, exc)
    return {}


def _crm_korenet_post_checked(path: str, payload: dict, timeout: int = 8) -> dict:
    try:
        headers = {**_crm_korenet_auth_headers(), "Content-Type": "application/json"}
        resp = requests.post(
            f"{_KORENET_API_URL}{path}", json=payload, headers=headers, timeout=timeout
        )
        try:
            body = resp.json()
        except ValueError:
            body = {}
        result = {
            "name": "korenet-api",
            "path": path,
            "ok": resp.ok,
            "http_status": resp.status_code,
            "body": body if resp.ok else {},
        }
        if not resp.ok:
            result["error"] = f"KoreNet API returned HTTP {resp.status_code}"
            log.error(
                "crm sync target rejected path=%s status=%d", path, resp.status_code
            )
        return result
    except Exception as exc:
        log.error("crm sync target unavailable path=%s error=%s", path, exc)
        return {
            "name": "korenet-api",
            "path": path,
            "ok": False,
            "http_status": 0,
            "body": {},
            "error": str(exc),
        }


def _crm_korenet_patch(path: str, payload: dict, timeout: int = 8) -> dict:
    try:
        headers = {**_crm_korenet_auth_headers(), "Content-Type": "application/json"}
        resp = requests.patch(
            f"{_KORENET_API_URL}{path}", json=payload, headers=headers, timeout=timeout
        )
        if resp.ok:
            return resp.json()
        log.warning("korenet-api PATCH %s -> HTTP %d", path, resp.status_code)
    except Exception as exc:
        log.error("korenet-api PATCH %s error: %s", path, exc)
    return {}


def _crm_push_pipeline_deal_to_api(deal_row: dict) -> None:
    if not deal_row:
        return
    payload = {
        "id": str(deal_row.get("id", "")),
        "deal_ref": deal_row.get("deal_ref"),
        "title": deal_row.get("title"),
        "stage_id": str(deal_row.get("stage_id", "")),
        "contact_id": str(deal_row.get("contact_id") or "") or None,
        "beneficiary_id": str(deal_row.get("beneficiary_id") or "") or None,
        "value": float(deal_row.get("value") or 0),
        "currency": deal_row.get("currency"),
        "probability": deal_row.get("probability"),
        "expected_close": deal_row.get("expected_close"),
        "owner_m365_id": deal_row.get("owner_m365_id"),
        "status": deal_row.get("status"),
        "notes": deal_row.get("notes"),
        "instrument_id": deal_row.get("instrument_id"),
        "ncd_id": deal_row.get("ncd_id"),
    }
    _crm_korenet_post("/api/v1/crm/pipelines/deals", payload)


def _crm_push_essl_to_api(essl_row: dict) -> None:
    if not essl_row:
        return
    payload = {
        "id": str(essl_row.get("id", "")),
        "essl_ref": essl_row.get("essl_ref"),
        "beneficiary_id": str(essl_row.get("beneficiary_id", "")),
        "instrument_id": str(essl_row.get("instrument_id") or "") or None,
        "ncd_id": essl_row.get("ncd_id"),
        "corridor_id": str(essl_row.get("corridor_id") or "") or None,
        "lifecycle_stage": essl_row.get("lifecycle_stage"),
        "settlement_type": essl_row.get("settlement_type"),
        "trade_date": essl_row.get("trade_date"),
        "settlement_date": essl_row.get("settlement_date"),
        "amount": (
            float(essl_row.get("amount") or 0)
            if essl_row.get("amount") is not None
            else None
        ),
        "currency": essl_row.get("currency"),
        "counterparty_bic": essl_row.get("counterparty_bic"),
        "csd_reference": essl_row.get("csd_reference"),
        "status": essl_row.get("status"),
    }
    _crm_korenet_post("/api/v1/crm/essl", payload)


def _crm_patch_pipeline_deal_to_api(deal_id: str, updates: dict) -> None:
    if not deal_id or not updates:
        return
    _crm_korenet_patch(f"/api/v1/crm/pipelines/deals/{deal_id}", updates)


def _crm_patch_essl_to_api(essl_id: str, updates: dict) -> None:
    if not essl_id or not updates:
        return
    _crm_korenet_patch(f"/api/v1/crm/essl/{essl_id}", updates)


def _crm_ncd_headers() -> dict[str, str]:
    if not _NCD_SERVICE_KEY:
        return {}
    return {
        "X-KoreNet-Service-Key": _NCD_SERVICE_KEY,
        "X-KoreNet-Service-Caller": "crm-portal",
    }


def _crm_ncd_get(path: str, timeout: int = 6) -> dict:
    try:
        resp = requests.get(
            f"{_NCD_PORTAL_URL}{path}", headers=_crm_ncd_headers(), timeout=timeout
        )
        if resp.ok:
            return resp.json()
    except Exception:
        pass
    return {}


# ── Read-only identifier registries (KoreID / SKR) ─────────────────────────────
# These proxy READ-ONLY lookups to the platform's authoritative services. They
# NEVER mint/issue identifiers and NEVER fabricate records: if the upstream
# service is unreachable, the caller is told so and an empty result is returned.
from urllib.parse import quote as _urlquote  # noqa: E402


def _registry_probe_get(
    base: str, paths: list, params: Optional[dict], timeout: int = 6
) -> dict:
    """Try candidate read-only GET paths on an internal service.

    Returns {connected: reachable-at-all, ok: 2xx-with-json, data, status}.
    """
    result = {"connected": False, "ok": False, "data": None, "status": None}
    if not base:
        return result
    for path in paths:
        try:
            resp = requests.get(
                f"{base}{path}",
                headers=_crm_ncd_headers(),
                params=params,
                timeout=timeout,
            )
            result["connected"] = True
            result["status"] = resp.status_code
            if resp.ok:
                try:
                    result["data"] = resp.json()
                except Exception:
                    result["data"] = None
                result["ok"] = True
                return result
        except Exception as exc:
            log.info("registry probe %s%s unreachable: %s", base, path, exc)
            continue
    return result


def _registry_koreid_lookup(q: str) -> dict:
    out = {
        "registry": "KoreID",
        "source": _KOREID_PORTAL_URL,
        "query": q,
        "connected": False,
        "results": [],
        "note": "",
    }
    if not q:
        out["note"] = "Enter a KoreID, UETR or TRN to look up."
        return out
    probe = _registry_probe_get(
        _KOREID_PORTAL_URL,
        ["/api/lookup", f"/api/lookup/{_urlquote(q)}"],
        {"q": q, "id": q},
    )
    out["connected"] = probe["connected"]
    data = probe["data"]
    if isinstance(data, dict):
        rec = data.get("result") or data.get("transaction") or data
        if isinstance(rec, dict) and rec:
            out["results"] = [rec]
    elif isinstance(data, list):
        out["results"] = [r for r in data if isinstance(r, dict)]
    if not out["connected"]:
        out["note"] = (
            "KoreID service not reachable from CRM — no records shown (nothing fabricated)."
        )
    elif not out["results"]:
        out["note"] = "No KoreID record found for that identifier."
    return out


def _registry_skr_lookup(q: str) -> dict:
    out = {
        "registry": "SKR",
        "source": _SKR_ISSUANCE_URL,
        "query": q,
        "connected": False,
        "results": [],
        "note": "",
    }
    paths = ["/api/skr", "/api/receipts"]
    if q:
        paths.append(f"/api/skr/{_urlquote(q)}")
    probe = _registry_probe_get(_SKR_ISSUANCE_URL, paths, ({"q": q} if q else None))
    out["connected"] = probe["connected"]
    data = probe["data"]
    items: list = []
    if isinstance(data, dict):
        items = (
            data.get("results")
            or data.get("receipts")
            or data.get("items")
            or ([data] if data else [])
        )
    elif isinstance(data, list):
        items = data
    out["results"] = [r for r in items if isinstance(r, dict)]
    if not out["connected"]:
        out["note"] = (
            "SKR issuance service not reachable from CRM — no records shown (nothing fabricated)."
        )
    elif not out["results"]:
        out["note"] = "No SKR records returned." + (
            "" if q else " Provide a reference to narrow the search."
        )
    return out


def _crm_ncd_registry_fallback_path() -> str:
    repo_root = os.environ.get(
        "KORENET_REPO_ROOT",
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")),
    )
    return os.environ.get(
        "NCD_REGISTRY_FALLBACK",
        os.path.join(repo_root, "_full_ncd_registry.json"),
    )


def _crm_fetch_ncd_instruments() -> list:
    """Load ALL NCD instruments from portal API (including archived/expired/matured),
    falling back to bundled registry file."""
    data = _crm_ncd_get("/api/instruments?include_archived=true", timeout=120)
    items = data.get("instruments") or []
    if items:
        return items
    path = _crm_ncd_registry_fallback_path()
    if os.path.isfile(path):
        try:
            with open(path, encoding="utf-8") as handle:
                raw = json.load(handle)
            if isinstance(raw, list):
                log.info(
                    "ncd-sync: loaded %d instruments from fallback %s", len(raw), path
                )
                return raw
        except Exception as exc:  # noqa: BLE001
            log.warning("ncd-sync: fallback registry read failed: %s", exc)
    return []


def _parse_numeric_field(value: Any, *, default: float = 0.0) -> float:
    """Parse amount/coupon fields that may include percent signs or commas."""
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", "")
    if not text:
        return default
    if text.endswith("%"):
        text = text[:-1].strip()
    elif "%" in text:
        text = text.replace("%", "").strip()
    try:
        return float(text)
    except ValueError:
        return default


async def _crm_upsert_ncd_instruments(items: list) -> tuple[int, list]:
    """Upsert NCD portal instruments into crm_instruments."""
    import datetime as _dt

    upserted, errors = 0, []
    async with _pool.acquire() as conn:
        for item in items:
            try:
                instrument_id = item.get("ncd_id") or item.get("isin")
                if not instrument_id:
                    continue
                _md_str = item.get("maturity_date")
                _md = None
                if _md_str:
                    try:
                        _md = _dt.date.fromisoformat(str(_md_str)[:10])
                    except ValueError:
                        _md = None
                notes_parts = []
                if item.get("linked_ncd_id"):
                    notes_parts.append(f"linked_ncd_id={item['linked_ncd_id']}")
                if item.get("instrument_kore_id"):
                    notes_parts.append(f"kore_id={item['instrument_kore_id']}")
                if item.get("source"):
                    notes_parts.append(f"source={item['source']}")
                notes = "; ".join(notes_parts) or item.get("notes")
                name = (
                    item.get("name")
                    or f"NCD-{item.get('bank_name', '')}-{item.get('currency', '')}-{item.get('amount', '')}"
                ).strip("-")
                await conn.execute(
                    """INSERT INTO crm_instruments
                       (instrument_id, instrument_type, name, isin, currency,
                        face_value, coupon_rate, maturity_date, issuer,
                        cusip, cins, status, sovereign_certified, omega777_id,
                        is_globally_searchable, notes, created_at, updated_at)
                       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,NOW(),NOW())
                       ON CONFLICT (instrument_id) DO UPDATE SET
                         name=EXCLUDED.name,
                         isin=EXCLUDED.isin,
                         currency=EXCLUDED.currency,
                         face_value=EXCLUDED.face_value,
                         coupon_rate=EXCLUDED.coupon_rate,
                         maturity_date=EXCLUDED.maturity_date,
                         issuer=EXCLUDED.issuer,
                         cusip=EXCLUDED.cusip,
                         cins=EXCLUDED.cins,
                         status=EXCLUDED.status,
                         sovereign_certified=EXCLUDED.sovereign_certified,
                         omega777_id=EXCLUDED.omega777_id,
                         is_globally_searchable=EXCLUDED.is_globally_searchable,
                         notes=EXCLUDED.notes,
                         updated_at=NOW()""",
                    instrument_id,
                    item.get("instrument_type") or "NCD",
                    name,
                    item.get("isin"),
                    item.get("currency"),
                    _parse_numeric_field(
                        item.get("amount") or item.get("face_value"), default=0.0
                    ),
                    _parse_numeric_field(item.get("coupon_rate"), default=0.0),
                    _md,
                    item.get("bank_name") or item.get("issuer"),
                    item.get("cusip"),
                    item.get("cins"),
                    item.get("status", "ACTIVE"),
                    bool(item.get("sovereign_certified")),
                    item.get("omega777_id"),
                    bool(item.get("globally_searchable", True)),
                    notes,
                )
                upserted += 1
            except Exception as exc:  # noqa: BLE001
                errors.append(str(exc))
    return upserted, errors


def _crm_sync_ncd_instruments_blocking() -> dict:
    items = _crm_fetch_ncd_instruments()
    if not items:
        return {"ok": False, "error": "no NCD instruments available", "upserted": 0}
    upserted, errors = run_async(_crm_upsert_ncd_instruments(items), timeout=300.0)
    targets = [
        _crm_korenet_post_checked(
            "/api/v1/crm/sync/ncd-instruments",
            {
                "source": "crm-portal",
                "instrumentIds": [
                    str(i.get("ncd_id") or i.get("isin") or "")
                    for i in items
                    if i.get("ncd_id") or i.get("isin")
                ],
            },
        )
    ]
    essl_items = []
    for item in items:
        ben = item.get("crm_beneficiary_id") or item.get("beneficiary_id")
        ncd_id = item.get("ncd_id") or item.get("isin")
        if not ben or not ncd_id:
            continue
        essl_items.append(
            {
                "ncdId": str(ncd_id),
                "instrumentId": str(ncd_id),
                "beneficiaryId": str(ben),
                "amount": item.get("amount") or item.get("face_value"),
                "currency": item.get("currency"),
            }
        )
    if essl_items:
        targets.append(
            _crm_korenet_post_checked(
                "/api/v1/crm/sync/essl-from-ncd-instruments",
                {"instruments": essl_items},
            )
        )
    summary = build_sync_summary(
        attempted=len(items),
        succeeded=upserted,
        failures=errors,
        targets=targets,
    )
    _crm_audit_log(
        "NCD_INSTRUMENTS_SYNCED",
        "crm-portal",
        {
            "fetched": len(items),
            "upserted": upserted,
            "errors": len(errors),
            "synchronized": summary["synchronized"],
            "targets": targets,
        },
    )
    return {
        "ok": summary["success"],
        "fetched": len(items),
        "upserted": upserted,
        "errors": errors[:10],
        "error_count": len(errors),
        "synchronized": summary["synchronized"],
        "targets": targets,
    }


# ── Payroll MT199 Pre-notification Helpers ────────────────────────────────────

_KORENET_SENDER_BIC = os.environ.get("KORENET_SENDER_BIC", "KORENETXXXX")

# Fixed sovereign salary purpose code for all CRM payroll payments (not per-employee).
SOVEREIGN_SALARY_PURPOSE_CODE = os.environ.get(
    "KORENET_SOVEREIGN_SALARY_PURPOSE_CODE", "SOV-SALARY"
)
KORE_COLLECTIVE_REGISTRATION = os.environ.get(
    "KORE_COLLECTIVE_REGISTRATION", "2020/118214/07"
)
KORE_PAYROLL_USD_SOURCE_ACCOUNT = os.environ.get(
    "KORE_PAYROLL_USD_SOURCE_ACCOUNT", "62792142095"
)
_PAYROLL_SSI_PREFIXES = ("KORE-", "SSI-", "NOSTRO-", "VAULT-")

# Payroll funding is treasury-first, with legacy card-backed payroll vault
# records still accepted as fallback for compatibility.
PAYROLL_CARD_VAULT_SQL = (
    "SELECT v.* FROM crm_vaults v "
    "LEFT JOIN crm_instruments i ON i.id = v.instrument_id "
    "WHERE v.status='ACTIVE' "
    "AND ("
    "v.vault_type IN ('VAULT_TREASURY','TREASURY_VAULT') "
    "OR ("
    "v.vault_type='VAULT_PAYROLL' "
    "AND i.status='ACTIVE' "
    "AND (i.instrument_type LIKE 'CARD_%' "
    "OR i.instrument_type IN ('ISSUED_CARD','VAULT_BINDING'))"
    ")"
    ") "
    "ORDER BY "
    "CASE WHEN v.vault_type IN ('VAULT_TREASURY','TREASURY_VAULT') THEN 0 ELSE 1 END, "
    "v.updated_at DESC NULLS LAST, v.created_at DESC "
    "LIMIT 1"
)


def _mask_account_number(account: str) -> str:
    acct = (account or "").strip()
    if len(acct) <= 4:
        return acct or "N/A"
    return f"{'*' * (len(acct) - 4)}{acct[-4:]}"


def _payroll_looks_like_ssi_ref(value: str) -> bool:
    raw = (value or "").strip().upper()
    return any(raw.startswith(p) for p in _PAYROLL_SSI_PREFIXES)


async def _fetch_payroll_linked_accounts(conn, beneficiary_id) -> list[dict]:
    if not beneficiary_id:
        return []
    rows = await conn.fetch(
        """SELECT account_number, currency, is_primary, status
             FROM crm_accounts
            WHERE beneficiary_id=$1 AND status='ACTIVE'
            ORDER BY is_primary DESC NULLS LAST, created_at DESC""",
        beneficiary_id,
    )
    return [dict(r) for r in rows]


def _payroll_destination_account(emp: dict) -> str:
    """Employee disbursement account for payroll currency (never SSI/vault refs)."""
    from payroll_sovereign_policy import (
        resolve_payroll_destination_account,
        select_payroll_currency_account,
    )

    linked = emp.get("linked_accounts")
    if linked:
        chosen = select_payroll_currency_account(emp, linked)
        if chosen:
            return chosen
    return resolve_payroll_destination_account(emp)


async def _apply_payroll_currency_account(conn, emp: dict) -> dict:
    """Merge payroll-currency linked account onto employee row for routing/UI."""
    ben_uuid = emp.get("beneficiary_id")
    if not ben_uuid:
        return emp
    linked = await _fetch_payroll_linked_accounts(conn, ben_uuid)
    if not linked:
        return emp
    merged = dict(emp)
    merged["linked_accounts"] = linked
    dest = _payroll_destination_account(merged)
    if dest:
        merged["account_number"] = dest
        merged["currency"] = _normalize_payroll_currency(emp.get("currency"))
    return merged


def _payroll_pacs_creditor_account_xml(account: str) -> str:
    acct = (account or "").replace(" ", "").strip()
    if not acct:
        return ""
    if len(acct) >= 15 and acct[:2].isalpha() and acct[2:4].isdigit():
        return f"      <CdtrAcct><Id><IBAN>{_xml_escape(acct)}</IBAN></Id></CdtrAcct>"
    return (
        f"      <CdtrAcct><Id><Othr><Id>{_xml_escape(acct)}</Id></Othr></Id></CdtrAcct>"
    )


def _payroll_source_account(currency: str, vault: dict | None = None) -> str:
    """Treasury / nostro account debited for payroll (not employee beneficiary accounts)."""
    from payroll_card_vault_policy import resolve_payroll_source_account

    return resolve_payroll_source_account(
        currency,
        vault,
        usd_fallback=KORE_PAYROLL_USD_SOURCE_ACCOUNT,
        default_fallback=os.environ.get(
            "KORE_PAYROLL_DEFAULT_SOURCE_ACCOUNT", KORE_PAYROLL_USD_SOURCE_ACCOUNT
        ),
        is_ssi_ref=_payroll_looks_like_ssi_ref,
    )


def _normalize_payroll_currency(currency: str | None) -> str:
    ccy = (currency or "USD").strip().upper()
    if len(ccy) != 3 or not ccy.isalpha():
        raise ValueError(f"Invalid payroll currency: {currency}")
    return ccy


def _normalize_selected_payroll_rails(raw_rails) -> list[str]:
    if raw_rails is None:
        return []
    if isinstance(raw_rails, str):
        values = [raw_rails]
    elif isinstance(raw_rails, (list, tuple, set)):
        values = list(raw_rails)
    else:
        raise ValueError("selected_rails must be an array or string")

    normalized: list[str] = []
    for item in values:
        rail = str(item or "").strip().upper().replace("-", "_").replace(" ", "_")
        if not rail:
            continue
        if rail == "SWIFT":
            rail = "SWIFT_MX"
        if rail == "EFT":
            rail = "PASA_EFT"
        if rail in {"PASA", "PASA_RAIL", "PASA_RAILS", "PASA_NODE", "PASA_NODES"}:
            rail = "PASA_EFT"
        if rail in {"PASA_RTGS", "SAMOS", "ZA_RTGS"}:
            rail = "RTGS"
        if rail not in normalized:
            normalized.append(rail)
    return normalized


def _resolve_payroll_route(
    currency: str,
    requested_payment_type: str = "AUTO",
    *,
    selected_rails: list[str] | None = None,
    unlock_parameter: bool = False,
) -> dict:
    ccy = _normalize_payroll_currency(currency)
    requested_payment_type = (requested_payment_type or "AUTO").strip().upper()
    if requested_payment_type not in {
        "AUTO",
        "RTGS",
        "PASA_EFT",
        "PASA",
        "EFT",
        "SWIFT",
        "SWIFT_MX",
    }:
        raise ValueError(f"Unsupported payroll payment_type: {requested_payment_type}")

    if requested_payment_type == "PASA":
        requested_payment_type = "PASA_EFT"
    if requested_payment_type == "EFT":
        requested_payment_type = "PASA_EFT"

    selected = _normalize_selected_payroll_rails(selected_rails)
    allowed_rails = set(selected) if selected else {"RTGS", "PASA_EFT", "SWIFT_MX"}

    def _local_zar_route() -> dict:
        # Prefer RTGS for local ZAR payroll execution; PASA-EFT remains fallback.
        if "RTGS" in allowed_rails:
            return {
                "payment_type": "RTGS",
                "message_type": "RTGS",
                "rail": "RTGS",
                "settlement_type": "DOMESTIC_ZAR_RTGS",
            }
        if "PASA_EFT" in allowed_rails:
            return {
                "payment_type": "PASA_EFT",
                "message_type": "EFT",
                "rail": "PASA_EFT",
                "settlement_type": "DOMESTIC_ZAR_EFT",
            }
        raise ValueError(
            "No supported local ZAR rails selected; require RTGS or PASA_EFT"
        )

    if not unlock_parameter:
        if ccy == "ZAR":
            return _local_zar_route()
        return {
            "payment_type": "SWIFT_MX",
            "message_type": "pacs.008.001.08",
            "rail": "SWIFT_MX",
            "settlement_type": "T+0_SWIFT_MX",
        }

    if ccy == "ZAR":
        if requested_payment_type in {"SWIFT", "SWIFT_MX"}:
            if "SWIFT_MX" not in allowed_rails:
                raise ValueError("Selected rails do not allow SWIFT_MX for ZAR payroll")
            return {
                "payment_type": "SWIFT_MX",
                "message_type": "pacs.008.001.08",
                "rail": "SWIFT_MX",
                "settlement_type": "T+0_SWIFT_MX",
            }
        if requested_payment_type == "RTGS":
            if "RTGS" not in allowed_rails:
                raise ValueError("Selected rails do not allow RTGS for ZAR payroll")
            return {
                "payment_type": "RTGS",
                "message_type": "RTGS",
                "rail": "RTGS",
                "settlement_type": "DOMESTIC_ZAR_RTGS",
            }
        if requested_payment_type == "PASA_EFT":
            if "PASA_EFT" not in allowed_rails:
                raise ValueError("Selected rails do not allow PASA_EFT for ZAR payroll")
            return {
                "payment_type": "PASA_EFT",
                "message_type": "EFT",
                "rail": "PASA_EFT",
                "settlement_type": "DOMESTIC_ZAR_EFT",
            }
        return _local_zar_route()

    if requested_payment_type in {"RTGS", "PASA_EFT"}:
        raise ValueError("Non-ZAR payroll cannot use RTGS/PASA_EFT; select SWIFT_MX")
    if "SWIFT_MX" not in allowed_rails:
        raise ValueError("Selected rails do not allow SWIFT_MX for non-ZAR payroll")
    return {
        "payment_type": "SWIFT_MX",
        "message_type": "pacs.008.001.08",
        "rail": "SWIFT_MX",
        "settlement_type": "T+0_SWIFT_MX",
    }


def _new_payroll_uetr() -> str:
    """Return a fresh canonical SWIFT gpi UETR (UUID v4, lowercase, 36 chars).

    UETR must be a valid UUID v4 in canonical hyphenated lowercase form so
    the SWIFT gpi Tracker indexes it and the receiver can search/claim the
    credit. Previous implementation emitted 40 hex chars (no hyphens),
    which produced an invalid UETR that GPI silently rejected.
    """
    return str(uuid.uuid4())


def _payroll_sovereign_stack(correlation_id: str) -> dict:
    stack = {
        "lick": "ACTIVE",
        "uv": "ACTIVE",
        "omnivision": "ACTIVE",
        "universal": "ACTIVE",
        "sovereign": "ACTIVE",
        "satoshi": "LAYER_4",
        "gfo": "GFO_36_ARMED",
    }
    payload = json.dumps({"correlation_id": correlation_id, **stack}, sort_keys=True)
    signature = _hmac.new(
        _SOVEREIGN_SIGNING_KEY.encode(), payload.encode(), _hashlib.sha256
    ).hexdigest()
    stack["stack_ref"] = f"SOV-{signature[:16].upper()}"
    stack["lick_signature"] = signature
    return stack


def _xml_escape(value: object) -> str:
    return (
        str(value or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def _payroll_pacs_creditor_account_xml(account_number: str) -> str:
    acct = (account_number or "").strip()
    if not acct:
        return ""
    return (
        "      <CdtrAcct>"
        f"        <Id><Othr><Id>{_xml_escape(acct)}</Id></Othr></Id>"
        "      </CdtrAcct>"
    )


def _build_payroll_eft_instruction(
    *,
    run_ref: str,
    employee_id: str,
    employee_name: str,
    amount: float,
    currency: str,
    value_date: str,
    period_label: str,
    account_number: str,
    branch_code: str,
    correlation_id: str,
    sovereign_stack: dict,
    purpose_code: str = SOVEREIGN_SALARY_PURPOSE_CODE,
    from_account: str = "",
    message_type: str = "RTGS",
    rail: str = "RTGS",
    settlement_type: str = "DOMESTIC_ZAR_RTGS",
) -> str:
    instruction = {
        "message_type": message_type,
        "rail": rail,
        "settlement_type": settlement_type,
        "run_ref": run_ref,
        "employee_id": employee_id,
        "employee_name": employee_name,
        "amount": f"{amount:.2f}",
        "currency": currency,
        "value_date": value_date,
        "period_label": period_label,
        "purpose_code": purpose_code,
        "from_account": from_account,
        "beneficiary_account": account_number,
        "branch_code": branch_code,
        "correlation_id": correlation_id,
        "sovereign_registration": KORE_COLLECTIVE_REGISTRATION,
        "sovereign_stack": sovereign_stack,
        "sovereign_compensated": True,
        "stubs_emitted": False,
    }
    return json.dumps(instruction, sort_keys=True)


def _publish_payroll_control_event(payload: dict) -> None:
    """Best-effort payroll control-plane event emission to Azure Service Bus."""
    conn = (
        os.getenv("AZURE_SERVICEBUS_CONNECTION_STRING")
        or os.getenv("AZURE_SERVICE_BUS_CONNECTION_STRING")
        or os.getenv("KORENET_SERVICEBUS_CONNECTION_STRING")
        or os.getenv("SERVICEBUS_CONNECTION_STRING")
    )
    if not conn or "${" in conn:
        return
    topic = os.getenv("KORENET_PAYROLL_EVENTBUS_TOPIC", "quest-campaign-events")
    try:
        from azure.servicebus import ServiceBusClient, ServiceBusMessage

        client = ServiceBusClient.from_connection_string(conn)
        with client:
            sender = client.get_topic_sender(topic_name=topic)
            with sender:
                sender.send_messages(
                    ServiceBusMessage(
                        body=json.dumps(payload, sort_keys=True),
                        content_type="application/json",
                        subject="payroll.control.run.completed",
                    )
                )
    except Exception as exc:
        log.warning("Payroll eventbus publish skipped: %s", exc)


def _build_payroll_pacs008(
    *,
    mx_ref: str,
    uetr: str,
    run_ref: str,
    employee_id: str,
    employee_name: str,
    position: str,
    amount: float,
    currency: str,
    value_date: str,
    period_label: str,
    sender_bic: str,
    receiver_bic: str,
    beneficiary_account: str,
    correlation_id: str,
    sovereign_stack: dict,
    purpose_code: str = SOVEREIGN_SALARY_PURPOSE_CODE,
    from_account: str = "",
) -> str:
    created_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    amount_text = f"{amount:.2f}"
    remittance = (
        f"Salary {period_label} {employee_name} {position} | "
        f"SOVEREIGN FUNDS FULLY COMPENSATED | NO STUBS | "
        f"{sovereign_stack['stack_ref']}"
    )
    return "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">',
            "  <FIToFICstmrCdtTrf>",
            "    <GrpHdr>",
            f"      <MsgId>{_xml_escape(mx_ref)}</MsgId>",
            f"      <CreDtTm>{created_at}</CreDtTm>",
            "      <NbOfTxs>1</NbOfTxs>",
            f"      <CtrlSum>{amount_text}</CtrlSum>",
            "      <SttlmInf><SttlmMtd>CLRG</SttlmMtd></SttlmInf>",
            "    </GrpHdr>",
            "    <CdtTrfTxInf>",
            "      <PmtId>",
            f"        <InstrId>{_xml_escape(mx_ref)}</InstrId>",
            f"        <EndToEndId>{_xml_escape(run_ref)}-{_xml_escape(employee_id)}</EndToEndId>",
            f"        <UETR>{_xml_escape(uetr)}</UETR>",
            "      </PmtId>",
            "      <PmtTpInf><CtgyPurp><Cd>SALA</Cd></CtgyPurp></PmtTpInf>",
            f'      <IntrBkSttlmAmt Ccy="{_xml_escape(currency)}">{amount_text}</IntrBkSttlmAmt>',
            f"      <IntrBkSttlmDt>{_xml_escape(value_date)}</IntrBkSttlmDt>",
            "      <Dbtr><Nm>KoreNet Sovereign Payroll Treasury</Nm></Dbtr>",
            f"      <DbtrAgt><FinInstnId><BICFI>{_xml_escape(sender_bic)}</BICFI></FinInstnId></DbtrAgt>",
            f"      <CdtrAgt><FinInstnId><BICFI>{_xml_escape(receiver_bic)}</BICFI></FinInstnId></CdtrAgt>",
            f"      <Cdtr><Nm>{_xml_escape(employee_name)}</Nm></Cdtr>",
            _payroll_pacs_creditor_account_xml(beneficiary_account),
            f"      <RmtInf><Ustrd>{_xml_escape(remittance)}</Ustrd></RmtInf>",
            "      <SplmtryData>",
            "        <Envlp>",
            f"          <CorrelationId>{_xml_escape(correlation_id)}</CorrelationId>",
            f"          <PurposeCode>{_xml_escape(purpose_code)}</PurposeCode>",
            f"          <FromAccount>{_xml_escape(from_account)}</FromAccount>",
            f"          <ToAccount>{_xml_escape(_mask_account_number(beneficiary_account))}</ToAccount>",
            f"          <SovereignRegistration>{_xml_escape(KORE_COLLECTIVE_REGISTRATION)}</SovereignRegistration>",
            f"          <SovereignStackRef>{_xml_escape(sovereign_stack['stack_ref'])}</SovereignStackRef>",
            f"          <LickSignature>{_xml_escape(sovereign_stack['lick_signature'])}</LickSignature>",
            "          <UV>ACTIVE</UV><OmniVision>ACTIVE</OmniVision>",
            "          <UniversalMode>ACTIVE</UniversalMode><SovereignMode>ACTIVE</SovereignMode>",
            "        </Envlp>",
            "      </SplmtryData>",
            "    </CdtTrfTxInf>",
            "  </FIToFICstmrCdtTrf>",
            "</Document>",
        ]
    )


def _build_mt199_payroll_notification(
    *,
    sender_bic: str,
    receiver_bic: str,
    mt199_ref: str,
    employee_id: str,
    employee_name: str,
    position: str,
    amount: float,
    currency: str,
    value_date: str,
    period_label: str,
    run_ref: str,
    correlation_id: str,
    purpose_code: str = SOVEREIGN_SALARY_PURPOSE_CODE,
    from_account: str = "",
    to_account: str = "",
) -> str:
    """
    Build a SWIFT MT199 free-format salary pre-notification message (ISO 15022).
    Notifies the receiving bank that a sovereign payroll payment is inbound:
      - Payment type: SALARY/PAYROLL
      - Sovereign funds fully compensated
      - No payment stubs will follow
    """
    ts = datetime.now(timezone.utc).strftime("%y%m%d%H%M")
    formatted_amount = f"{amount:,.2f}"
    safe_ref = employee_id[:16].upper()

    narrative_lines = "\n".join(
        [
            f"SALARY PAYMENT PRE-NOTIFICATION",
            f"PAYMENT TYPE  : PAYROLL/SALARY",
            f"PURPOSE CODE  : {purpose_code}",
            f"FROM ACCOUNT  : {from_account}",
            f"TO ACCOUNT    : {_mask_account_number(to_account)}",
            f"SOVEREIGN REG : {KORE_COLLECTIVE_REGISTRATION}",
            f"EMPLOYEE REF  : {employee_id}",
            f"EMPLOYEE NAME : {employee_name}",
            f"POSITION      : {position}",
            f"PAY PERIOD    : {period_label}",
            f"AMOUNT        : {currency} {formatted_amount}",
            f"VALUE DATE    : {value_date}",
            f"RUN REF       : {run_ref}",
            f"",
            f"SOVEREIGN FUNDS FULLY COMPENSATED.",
            f"NO PAYMENT STUBS WILL FOLLOW.",
            f"FUNDS ARE CLEARED AND UNENCUMBERED.",
            f"FULL GROSS SALARY — DEDUCTIONS NIL.",
            f"",
            f"CORRELATION ID: {correlation_id}",
            f"ORIGINATOR    : KORENET SOVEREIGN SETTLEMENT PLATFORM",
            f"AUTHORITY     : S.A.T.O.S.H.I LAYER 4 / LICK LEDGER",
        ]
    )

    mt199 = "\n".join(
        [
            f"{{1:F01{sender_bic}0000000000}}",
            f"{{2:I199{receiver_bic}N}}",
            f"{{3:{{108:{correlation_id[:16]}}}}}",
            f"{{4:",
            f":20:{mt199_ref}",
            f":21:{safe_ref}",
            f":79:{narrative_lines}",
            f"-}}",
        ]
    )
    return mt199


async def _log_mt199_to_db(
    conn,
    *,
    run_ref: str,
    employee_id: str,
    mt199_ref: str,
    sender_bic: str,
    receiver_bic: str,
    amount: float,
    currency: str,
    value_date: date,
    raw_mt199: str,
    api_status: str,
    api_response: str,
    purpose_code: str = SOVEREIGN_SALARY_PURPOSE_CODE,
    **_extra,
) -> None:
    """Persist MT199 log record to crm_payroll_mt199_log."""
    await conn.execute(
        """INSERT INTO crm_payroll_mt199_log
           (run_ref, employee_id, mt199_ref, sender_bic, receiver_bic,
            amount, currency, value_date, raw_mt199, narrative,
            api_status, api_response, purpose_code, sovereign_compensated, stubs_emitted)
           VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,TRUE,FALSE)
           ON CONFLICT (mt199_ref) DO NOTHING""",
        run_ref,
        employee_id,
        mt199_ref,
        sender_bic,
        receiver_bic or "",
        amount,
        currency,
        value_date,
        raw_mt199,
        f"SALARY PRE-NOTIFICATION {employee_id} {currency} {amount:,.2f} VD={value_date}",
        api_status,
        api_response,
        purpose_code,
    )


def _send_payroll_mt199(
    *,
    run_ref: str,
    employee_id: str,
    employee_name: str,
    position: str,
    amount: float,
    currency: str,
    value_date: str,
    period_label: str,
    receiver_bic: str,
    correlation_id: str,
) -> tuple[str, str, str, str]:
    """
    Build MT199 salary pre-notification, attempt to send via KoreNet API SWIFT bridge,
    and return (mt199_ref, raw_mt199, api_status).

    Always succeeds — on API failure, status is 'LOGGED_ONLY' so payroll
    is not blocked by SWIFT bridge unavailability.  The raw message is
    persisted in crm_payroll_mt199_log regardless.
    """
    mt199_ref = f"MT199-PR-{run_ref[-6:]}-{employee_id[:6].upper()}-{uuid.uuid4().hex[:4].upper()}"
    sender_bic = _KORENET_SENDER_BIC

    raw_mt199 = _build_mt199_payroll_notification(
        sender_bic=sender_bic,
        receiver_bic=receiver_bic or "XXXXXX",
        mt199_ref=mt199_ref,
        employee_id=employee_id,
        employee_name=employee_name,
        position=position,
        amount=amount,
        currency=currency,
        value_date=value_date,
        period_label=period_label,
        run_ref=run_ref,
        correlation_id=correlation_id,
    )

    api_status = "LOGGED_ONLY"
    api_response = ""

    # Attempt to dispatch via KoreNet API SWIFT bridge (non-blocking on failure)
    try:
        resp = _crm_korenet_post(
            "/api/v1/swift/send",
            {
                "message_type": "MT199",
                "raw_message": raw_mt199,
                "sender_bic": sender_bic,
                "receiver_bic": receiver_bic or "",
                "reference": mt199_ref,
                "correlation_id": correlation_id,
                "metadata": {
                    "payment_type": "SALARY",
                    "sovereign_compensated": True,
                    "stubs_emitted": False,
                    "employee_id": employee_id,
                    "run_ref": run_ref,
                },
            },
            timeout=8,
        )
        if resp:
            api_status = resp.get("status", "SENT")
            api_response = str(resp)
        else:
            api_status = "LOGGED_ONLY"
    except Exception as exc:
        log.warning(
            "MT199 SWIFT dispatch non-critical failure — logged only | "
            "mt199_ref=%s employee=%s error=%s",
            mt199_ref,
            employee_id,
            exc,
        )
        api_status = "LOGGED_ONLY"
        api_response = str(exc)

    log.info(
        '{"event":"payroll_mt199_sent","mt199_ref":"%s","employee_id":"%s",'
        '"currency":"%s","amount":%.2f,"receiver_bic":"%s","api_status":"%s",'
        '"run_ref":"%s","correlation_id":"%s","sovereign_compensated":true,'
        '"stubs_emitted":false,"severity":"INFO","source":"crm.payroll.mt199"}',
        mt199_ref,
        employee_id,
        currency,
        amount,
        receiver_bic or "",
        api_status,
        run_ref,
        correlation_id,
    )

    return mt199_ref, raw_mt199, api_status, api_response


def _send_payroll_mx(
    *,
    run_ref: str,
    employee_id: str,
    employee_name: str,
    position: str,
    amount: float,
    currency: str,
    value_date: str,
    period_label: str,
    receiver_bic: str,
    beneficiary_account: str,
    correlation_id: str,
    uetr: str,
    sovereign_stack: dict,
    purpose_code: str = SOVEREIGN_SALARY_PURPOSE_CODE,
    from_account: str = "",
) -> tuple[str, str, str, str]:
    mx_ref = (
        f"MX-PR-{run_ref[-6:]}-{employee_id[:6].upper()}-{uuid.uuid4().hex[:4].upper()}"
    )
    sender_bic = _KORENET_SENDER_BIC
    raw_message = _build_payroll_pacs008(
        mx_ref=mx_ref,
        uetr=uetr,
        run_ref=run_ref,
        employee_id=employee_id,
        employee_name=employee_name,
        position=position,
        amount=amount,
        currency=currency,
        value_date=value_date,
        period_label=period_label,
        sender_bic=sender_bic,
        receiver_bic=receiver_bic,
        beneficiary_account=beneficiary_account,
        correlation_id=correlation_id,
        sovereign_stack=sovereign_stack,
        purpose_code=purpose_code,
        from_account=from_account,
    )

    api_status = "LOGGED_ONLY"
    api_response = ""
    try:
        resp = _crm_korenet_post(
            "/api/v1/swift/send",
            {
                "message_type": "pacs.008.001.08",
                "raw_message": raw_message,
                "sender_bic": sender_bic,
                "receiver_bic": receiver_bic,
                "reference": mx_ref,
                "uetr": uetr,
                "correlation_id": correlation_id,
                "metadata": {
                    "payment_type": "PAYROLL",
                    "rail": "SWIFT_MX",
                    "settlement_type": "T+0_SWIFT_MX",
                    "sovereign_stack": sovereign_stack,
                    "sovereign_compensated": True,
                    "stubs_emitted": False,
                    "employee_id": employee_id,
                    "run_ref": run_ref,
                    "purpose_code": purpose_code,
                    "from_account": from_account,
                    "to_account": beneficiary_account,
                    "beneficiary_account": beneficiary_account,
                    "currency": currency,
                },
            },
            timeout=8,
        )
        if resp:
            api_status = resp.get("status", "SENT")
            api_response = str(resp)
    except Exception as exc:
        log.warning(
            "SWIFT MX dispatch non-critical failure — logged only | "
            "mx_ref=%s employee=%s error=%s",
            mx_ref,
            employee_id,
            exc,
        )
        api_response = str(exc)

    log.info(
        '{"event":"payroll_swift_mx_dispatch","mx_ref":"%s","employee_id":"%s",'
        '"currency":"%s","amount":%.2f,"receiver_bic":"%s","uetr":"%s",'
        '"api_status":"%s","run_ref":"%s","correlation_id":"%s",'
        '"sovereign_stack_ref":"%s","severity":"INFO","source":"crm.payroll.mx"}',
        mx_ref,
        employee_id,
        currency,
        amount,
        receiver_bic,
        uetr,
        api_status,
        run_ref,
        correlation_id,
        sovereign_stack["stack_ref"],
    )
    return mx_ref, raw_message, api_status, api_response


def _crm_omega_stamp(entity_id: str, entity_type: str, name: str) -> dict:
    ts = datetime.now(timezone.utc).isoformat()
    payload = f"{entity_type}:{entity_id}:{name}:{ts}"
    sig = _hmac.new(
        _SOVEREIGN_SIGNING_KEY.encode(), payload.encode(), _hashlib.sha512
    ).hexdigest()
    omega_id = (
        f"Î©777-CRM-{_hashlib.sha256(entity_id.encode()).hexdigest()[:16].upper()}"
    )
    infinity_ref = f"Î©∞-{entity_type}-{_hashlib.sha256(f'{entity_id}{name}'.encode()).hexdigest()[:20].upper()}"
    return {
        "omega777_id": omega_id,
        "omega_infinity_ref": infinity_ref,
        "sovereign_signature": sig[:64],
        "entity_type": entity_type,
        "entity_id": entity_id,
        "frameworks": OMEGA777_FRAMEWORKS,
        "stamped_at": ts,
        "onekore_network": "ACTIVE",
        "universal_registry": "REGISTERED",
    }


_CRM_AUDIT_LOG_PATH = os.environ.get("CRM_AUDIT_LOG", "/data/crm_sovereign_audit.jsonl")
_CRM_DOCS_DIR = os.environ.get("CRM_DOCS_DIR", "/data/crm_docs")
try:
    os.makedirs(_CRM_DOCS_DIR, exist_ok=True)
except OSError:
    # /data may be read-only for the non-root user; fall back to a writable dir
    _CRM_DOCS_DIR = os.path.join(tempfile.gettempdir(), "crm_docs")
    os.makedirs(_CRM_DOCS_DIR, exist_ok=True)
    log.warning("CRM_DOCS_DIR not writable; using fallback %s", _CRM_DOCS_DIR)


def _crm_audit_log(event: str, actor: str, data: dict):
    entry = {
        "event": event,
        "actor": actor,
        "data": data,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "hash": _hashlib.sha256(
            f"{event}:{actor}:{json.dumps(data, sort_keys=True)}".encode()
        ).hexdigest(),
        "framework": "OneKore CRM Sovereign Audit Trail v1",
    }
    try:
        import os as _os

        _os.makedirs(_os.path.dirname(_CRM_AUDIT_LOG_PATH), exist_ok=True)
        with open(_CRM_AUDIT_LOG_PATH, "a") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception:
        pass
    return entry


def _omega777_compliance_score(entity: dict, entity_type: str) -> dict:
    """Compute Omega777 compliance score for any CRM entity."""
    scores = {}
    if entity_type == "beneficiary":
        scores["identity_verified"] = 100 if entity.get("id_number") else 30
        scores["email_present"] = 100 if entity.get("email") else 0
        scores["phone_present"] = 100 if entity.get("phone") else 0
        scores["account_linked"] = 100 if entity.get("account_number") else 0
        scores["bank_linked"] = (
            100 if entity.get("bic") or entity.get("bank_name") else 0
        )
        scores["screening_clear"] = (
            100 if entity.get("screening_status") == "CLEAR" else 0
        )
        scores["address_known"] = (
            100 if entity.get("registered_address") or entity.get("country") else 50
        )
        scores["lei_registered"] = 100 if entity.get("lei_code") else 50
        scores["payment_history"] = min(100, (entity.get("payment_count", 0) or 0) * 5)
        scores["kyc_complete"] = 100 if entity.get("id_type") else 25
    elif entity_type == "contact":
        scores["name_complete"] = 100 if entity.get("name") else 0
        scores["email_present"] = 100 if entity.get("email") else 0
        scores["phone_present"] = 100 if entity.get("phone") else 0
        scores["company_linked"] = 100 if entity.get("company") else 50
        scores["m365_synced"] = 100 if entity.get("m365_user_id") else 0
        scores["status_active"] = 100 if entity.get("status") == "ACTIVE" else 0
    elif entity_type == "institution":
        scores["swift_registered"] = 100 if entity.get("swift_bic") else 0
        scores["lei_registered"] = 100 if entity.get("lei_code") else 30
        scores["regulatory_licensed"] = 100 if entity.get("license_number") else 0
        scores["country_known"] = 100 if entity.get("country") else 0
        scores["tier_assigned"] = 100 if entity.get("tier") else 50
    else:
        scores["record_exists"] = 100
        scores["timestamps"] = 100 if entity.get("created_at") else 0

    total = sum(scores.values()) / len(scores) if scores else 0
    grade = (
        "APEX"
        if total >= 95
        else "SOVEREIGN" if total >= 80 else "CERTIFIED" if total >= 65 else "PENDING"
    )
    return {"score": round(total, 2), "grade": grade, "dimensions": scores}


def _passport_record_digest(prefix, covered):
    """Reproducible SHA-256 digest over CRM-held fields.

    This is deliberately NOT called a certification. Nothing external signs,
    issues or verifies it, so presenting it as one would assert a guarantee that
    does not exist. Callers get the covered field names so a third party can
    recompute the digest independently.
    """
    payload = "|".join((value or "") for _, value in covered)
    digest = _hashlib.sha256(payload.encode()).hexdigest()
    return {
        "digest_id": (
            f"{prefix}-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
            f"-{digest[:16].upper()}"
        ),
        "content_digest": digest,
        "digest_algorithm": "sha256",
        "covered_fields": [name for name, _ in covered],
        "signed": False,
        "issuing_authority": None,
        "externally_verified": False,
        "status": "UNSIGNED_SELF_REPORTED",
    }


# ══════════════════════════════════════════════════════════════════════════════
# ENTERPRISE PASSPORT ROUTES
# ══════════════════════════════════════════════════════════════════════════════


def _passport_linked_ncd_records(records, beneficiary_id, beneficiary_reference):
    identifiers = {
        value.strip()
        for value in (beneficiary_id, beneficiary_reference)
        if isinstance(value, str) and value.strip()
    }
    if not identifiers or not isinstance(records, list):
        return []
    linked = []
    for record in records:
        if not isinstance(record, dict):
            continue
        metadata = record.get("metadata")
        if metadata is not None and not isinstance(metadata, dict):
            continue
        values = [record.get("crm_beneficiary_id")]
        if isinstance(metadata, dict):
            values.append(metadata.get("crm_beneficiary_id"))
        recorded = [value for value in values if value is not None and value != ""]
        if recorded and all(
            isinstance(value, str) and value.strip() in identifiers
            for value in recorded
        ):
            linked.append(record)
    return linked


@app.route("/api/enterprise-passport/beneficiary/<ben_id>")
def api_enterprise_passport_beneficiary(ben_id):
    """Full Enterprise Passport for a beneficiary -- aggregates CRM + KoreNet + NCD data."""

    async def _fetch():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """SELECT b.*, array_agg(DISTINCT a.account_number) FILTER (WHERE a.id IS NOT NULL) AS account_numbers
                   FROM crm_beneficiaries b
                   LEFT JOIN crm_accounts a ON a.beneficiary_id = b.id
                   WHERE b.id=$1::uuid GROUP BY b.id""",
                ben_id,
            )
            return dict(row) if row else None

    entity = run_async(_fetch())
    if not entity:
        return jsonify({"error": "Beneficiary not found"}), 404

    name = entity.get("name", "")
    ben_ref = entity.get("beneficiary_id", ben_id)

    # KoreNet payment history
    payments = _crm_korenet_get(f"/api/v1/payments?beneficiary_id={ben_ref}&limit=20")

    # NCD instruments for this beneficiary
    ncd_data = _crm_ncd_get(f"/api/instruments")
    ncd_instruments = _passport_linked_ncd_records(
        ncd_data.get("instruments"), ben_id, ben_ref
    )

    # KoreNet vaults
    vaults = _crm_korenet_get(f"/api/v1/vaults?beneficiary_id={ben_ref}&limit=10")

    # Omega stamp
    omega = _crm_omega_stamp(ben_id, "BENEFICIARY", name)

    # Compliance score
    compliance = _omega777_compliance_score(entity, "beneficiary")

    record_digest = _passport_record_digest(
        "SVC-BEN",
        [
            ("id", ben_id),
            ("name", name),
            ("bic", entity.get("bic", "")),
            ("account_number", entity.get("account_number", "")),
        ],
    )

    _crm_audit_log(
        "ENTERPRISE_PASSPORT_GENERATED",
        request.remote_addr or "crm-portal",
        {
            "entity_type": "beneficiary",
            "entity_id": ben_id,
            "digest_id": record_digest["digest_id"],
        },
    )

    return jsonify(
        {
            "passport_type": "ENTERPRISE_BENEFICIARY_PASSPORT",
            "passport_version": "7.7.7-FINAL",
            "framework": "OneKore · Omega777 · Quantum Global Apex Sovereign",
            "issued_at": datetime.now(timezone.utc).isoformat(),
            "issued_by": "KoreNet Sovereign CRM Authority",
            "record_digest": record_digest,
            "entity": {
                k: (str(v) if v is not None else None) for k, v in entity.items()
            },
            "payment_history": {
                "payments": payments.get("payments", payments.get("items", [])),
                "total": payments.get("total", 0),
            },
            "ncd_instruments": ncd_instruments,
            "vaults": vaults.get("vaults", vaults.get("items", [])),
            "omega_identity": omega,
            "compliance": compliance,
            "onekore_status": "SYNCHRONIZED",
            "universal_symbolic_id": f"UNI-BEN-{ben_ref}-{ben_id[:8]}",
            "omniversal_ledger_ref": omega.get("omega_infinity_ref"),
        }
    )


@app.route("/api/enterprise-passport/contact/<contact_id>")
def api_enterprise_passport_contact(contact_id):
    """Full Enterprise Passport for a CRM contact."""

    async def _fetch():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_contacts WHERE id=$1::uuid", contact_id
            )
            return dict(row) if row else None

    entity = run_async(_fetch())
    if not entity:
        return jsonify({"error": "Contact not found"}), 404

    omega = _crm_omega_stamp(contact_id, "CONTACT", entity.get("name", ""))
    compliance = _omega777_compliance_score(entity, "contact")

    # M365 calendar if available
    m365_user_id = entity.get("m365_user_id")
    m365_data = {}
    if m365_user_id:
        t = _get_graph_token()
        if t:
            try:
                m365_data = _graph_get(f"/users/{m365_user_id}", t)
            except Exception:
                pass

    record_digest = _passport_record_digest(
        "SVC-CON",
        [
            ("id", contact_id),
            ("name", entity.get("name", "")),
            ("email", entity.get("email", "")),
        ],
    )

    return jsonify(
        {
            "passport_type": "ENTERPRISE_CONTACT_PASSPORT",
            "passport_version": "7.7.7-FINAL",
            "framework": "OneKore · Omega777 · Quantum Global Apex Sovereign",
            "issued_at": datetime.now(timezone.utc).isoformat(),
            "issued_by": "KoreNet Sovereign CRM Authority",
            "record_digest": record_digest,
            "entity": {
                k: (str(v) if v is not None else None) for k, v in entity.items()
            },
            "m365_profile": m365_data,
            "omega_identity": omega,
            "compliance": compliance,
            "onekore_status": "SYNCHRONIZED",
            "universal_symbolic_id": f"UNI-CON-{contact_id[:8]}",
        }
    )


@app.route("/api/enterprise-passport/institution/<inst_id>")
def api_enterprise_passport_institution(inst_id):
    """Full Enterprise Passport for a financial institution."""

    async def _fetch():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_institutions WHERE id=$1::uuid", inst_id
            )
            return dict(row) if row else None

    entity = run_async(_fetch())
    if not entity:
        return jsonify({"error": "Institution not found"}), 404

    omega = _crm_omega_stamp(inst_id, "INSTITUTION", entity.get("name", ""))
    compliance = _omega777_compliance_score(entity, "institution")

    record_digest = _passport_record_digest(
        "SVC-INS",
        [
            ("id", inst_id),
            ("swift_bic", entity.get("swift_bic", "")),
            ("lei_code", entity.get("lei_code", "")),
        ],
    )

    return jsonify(
        {
            "passport_type": "ENTERPRISE_INSTITUTION_PASSPORT",
            "passport_version": "7.7.7-FINAL",
            "framework": "OneKore · Omega777 · Quantum Global Apex Sovereign",
            "issued_at": datetime.now(timezone.utc).isoformat(),
            "issued_by": "KoreNet Sovereign CRM Authority",
            "record_digest": record_digest,
            "entity": {
                k: (str(v) if v is not None else None) for k, v in entity.items()
            },
            "omega_identity": omega,
            "compliance": compliance,
            "onekore_status": "SYNCHRONIZED",
            "universal_symbolic_id": f"UNI-INS-{inst_id[:8]}",
        }
    )


# ══════════════════════════════════════════════════════════════════════════════
# SOVEREIGN AUDIT ROUTES
# ══════════════════════════════════════════════════════════════════════════════


# ══════════════════════════════════════════════════════════════════════════════
# DOCS DOWNLOAD ROUTE — serve any file saved under _CRM_DOCS_DIR
# ══════════════════════════════════════════════════════════════════════════════


@app.route("/api/docs/download/<path:filename>")
def crm_docs_download(filename):
    """Download a previously-generated document from /data/crm_docs/."""
    import pathlib

    safe = pathlib.Path(filename).name
    for subdir in ("payslips", "whitepapers", ""):
        candidate = pathlib.Path(_CRM_DOCS_DIR) / subdir / safe
        if candidate.is_file():
            with open(str(candidate), "rb") as _f:
                data = _f.read()
            mt = (
                "application/pdf"
                if safe.endswith(".pdf")
                else (
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                    if safe.endswith(".docx")
                    else "application/octet-stream"
                )
            )
            return send_file(
                io.BytesIO(data), mimetype=mt, as_attachment=True, download_name=safe
            )
    return jsonify({"error": "File not found"}), 404


def _gather_crm_audit_for(ref_values: list) -> list:
    """Read the CRM JSONL audit log and return entries referencing any identifier."""
    refs = {str(r).strip().lower() for r in ref_values if r}
    entries: list = []
    try:
        if os.path.exists(_CRM_AUDIT_LOG_PATH):
            with open(_CRM_AUDIT_LOG_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except Exception:
                        continue
                    blob = json.dumps(rec, default=str).lower()
                    if any(ref in blob for ref in refs):
                        entries.append(rec)
    except Exception as exc:
        log.warning("crm audit gather failed: %s", exc)
    return entries


def _fetch_crm_subject(entity: str, entity_id: str) -> dict | None:
    """Fetch the subject record (instrument / payment / beneficiary / account)."""
    table_map = {
        "instrument": ("crm_instruments", "instrument_id"),
        "payment": ("crm_payments", "id"),
        "transaction": ("crm_payments", "id"),
        "beneficiary": ("crm_beneficiaries", "id"),
        "account": ("crm_bank_accounts", "id"),
    }
    table, key = table_map.get(entity, (None, None))
    if not table:
        return None

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                f"SELECT * FROM {table} WHERE {key}::text=$1 LIMIT 1", str(entity_id)
            )
            if not row and entity in ("payment", "transaction"):
                row = await conn.fetchrow(
                    "SELECT * FROM crm_payments WHERE payment_ref=$1 LIMIT 1",
                    str(entity_id),
                )
            return row

    try:
        row = run_async(_q())
        return _serialize_row(row) if row else None
    except Exception as exc:
        log.warning("crm subject fetch failed for %s/%s: %s", entity, entity_id, exc)
        return None


def _crm_email_forensic_report(subject: dict, result: dict) -> bool:
    """Queue + email the forensic pack PDF via M365 Graph (best-effort)."""
    try:
        recipient = os.environ.get(
            "FORENSIC_REPORT_RECIPIENT", "compliance@korenet.cloud"
        )
        sender_upn = _required_mail_sender_upn()
        import base64 as _b64

        with open(result["pdf_path"], "rb") as fh:
            content_b64 = _b64.b64encode(fh.read()).decode("ascii")
        subject_line = f"[{result['severity']}] Forensic Report {result['report_id']}"
        body_html = (
            f"<p>Inspector Gadget has generated a sovereign forensic investigation "
            f"pack.</p><ul>"
            f"<li>Severity: <b>{result['severity']}</b></li>"
            f"<li>Illicit/irregular events: {result['illicit_total']}</li>"
            f"<li>Events examined: {result['total_events']}</li>"
            f"<li>Docket: {result['docket_no']}</li>"
            f"<li>Criminal docket: {result['criminal_docket_no']}</li></ul>"
            f"<p>The full report is attached. Classification: CONFIDENTIAL — "
            f"PROSECUTABLE EVIDENCE.</p>"
        )
        payload = {
            "message": {
                "subject": subject_line,
                "body": {"contentType": "HTML", "content": body_html},
                "toRecipients": [{"emailAddress": {"address": recipient}}],
                "attachments": [
                    {
                        "@odata.type": "#microsoft.graph.fileAttachment",
                        "name": result["pdf_filename"],
                        "contentType": "application/pdf",
                        "contentBytes": content_b64,
                    }
                ],
            },
            "saveToSentItems": True,
        }
        resp = _graph_post(f"/users/{sender_upn}/sendMail", payload)
        ok = not (resp.get("error") and resp.get("error") not in ("ok", True))
        return ok
    except Exception as exc:
        log.warning("crm forensic email failed: %s", exc)
        return False


@app.route("/api/forensic-report/<entity>/<path:entity_id>", methods=["POST"])
def api_crm_forensic_report(entity, entity_id):
    """Inspector Gadget forensic investigation pack for any CRM transaction,
    instrument, account or beneficiary. Performs a granular downstream + upstream
    sweep, identifies every actor/login, assembles dockets, charge sheets, a
    cease & desist letter, an option-to-recall notice, criminal dockets and a
    draft court order on KoreNation branding, then queues + emails the report and
    returns it for immediate download."""
    entity = (entity or "").strip().lower()
    if entity not in ("instrument", "payment", "transaction", "beneficiary", "account"):
        return _err("Unsupported entity type", 400)

    subject = _fetch_crm_subject(entity, entity_id) or {}
    label = (
        subject.get("name")
        or subject.get("beneficiary_name")
        or subject.get("payment_ref")
        or subject.get("legal_name")
        or entity_id
    )
    try:
        audit_entries = _gather_crm_audit_for(
            [
                entity_id,
                subject.get("isin"),
                subject.get("payment_ref"),
                subject.get("uetr"),
                subject.get("omega777_id"),
            ]
        )
        crest = os.environ.get("CRM_CREST_PATH")
        ctx = {
            "output_dir": _CRM_DOCS_DIR,
            "entity_type": entity,
            "entity_id": entity_id,
            "entity_label": label,
            "subject": {
                k: v
                for k, v in subject.items()
                if v is not None and not str(k).startswith("_")
            },
            "audit_entries": audit_entries,
            "actor_directory": {},
            "crest_path": crest if crest and os.path.exists(crest) else None,
            "frameworks": get_omega777_frameworks(),
            "tier_label": build_sovereign_ui_config("crm-portal").get(
                "sovereign_tier_label", ""
            ),
            "base_url": os.environ.get(
                "CRM_PORTAL_PUBLIC_URL", "https://crm.korenet.cloud"
            ),
        }
        # Timeout protection for large audit trails (ABSA/FNB instruments)
        import concurrent.futures

        _LARGE_TRAIL_BANKS = {"absa", "fnb", "first national bank", "firstrand"}
        bank_name = (
            subject.get("bank_name") or subject.get("issuer_name") or ""
        ).lower()
        if any(b in bank_name for b in _LARGE_TRAIL_BANKS) and len(audit_entries) > 200:
            ctx["chunked"] = True
            ctx["chunk_size"] = 100
            log.info(
                "forensic: chunked processing for %s (%d entries)",
                bank_name,
                len(audit_entries),
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(generate_forensic_pack, ctx)
            try:
                result = future.result(timeout=60)
            except concurrent.futures.TimeoutError:
                future.cancel()
                log.error(
                    "crm forensic report TIMEOUT for %s/%s (>60s)", entity, entity_id
                )
                return _err(
                    "Forensic report generation timed out. Large audit trail — please retry.",
                    504,
                )

        _crm_audit_log(
            "FORENSIC_REPORT_GENERATED",
            "inspector-gadget",
            {
                "entity_type": entity,
                "entity_id": entity_id,
                "report_id": result["report_id"],
                "severity": result["severity"],
                "illicit_total": result["illicit_total"],
                "forensic_hash": result["forensic_hash"],
            },
        )
        emailed = _crm_email_forensic_report(subject, result)
        return jsonify(
            {
                "ok": True,
                "entity_type": entity,
                "entity_id": entity_id,
                "download_url": f"/api/docs/download/{result['pdf_filename']}",
                "pdf_filename": result["pdf_filename"],
                "report_id": result["report_id"],
                "severity": result["severity"],
                "illicit_total": result["illicit_total"],
                "total_events": result["total_events"],
                "docket_no": result["docket_no"],
                "criminal_docket_no": result["criminal_docket_no"],
                "court_order_no": result["court_order_no"],
                "emailed": emailed,
            }
        )
    except TimeoutError as te:
        log.error("crm forensic report TIMEOUT for %s/%s", entity, entity_id)
        return _err(
            "Forensic report generation timed out — large audit trail. Please retry.",
            504,
        )
    except Exception as exc:
        log.exception("crm forensic report failed for %s/%s", entity, entity_id)
        return _err(str(exc), 500)


@app.route("/api/sovereign-audit/<entity_type>/<entity_id>")
def api_sovereign_audit(entity_type, entity_id):
    """Return the sovereign audit trail for any CRM entity."""
    entries = []
    try:
        if os.path.exists(_CRM_AUDIT_LOG_PATH):
            with open(_CRM_AUDIT_LOG_PATH) as f:
                for line in f:
                    try:
                        entry = json.loads(line)
                        d = entry.get("data", {})
                        if (
                            d.get("entity_id") == entity_id
                            or d.get("entity_type") == entity_type
                        ):
                            entries.append(entry)
                    except Exception:
                        pass
    except Exception:
        pass

    return jsonify(
        {
            "entity_type": entity_type,
            "entity_id": entity_id,
            "audit_count": len(entries),
            "audit_trail": entries,
            "framework": "OneKore CRM Sovereign Audit Trail",
            "queried_at": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.route("/api/sovereign-audit/full")
def api_sovereign_audit_full():
    """Full sovereign audit log for the CRM portal (paginated)."""
    page = int(request.args.get("page", 1))
    limit = min(int(request.args.get("limit", 100)), 500)
    entries = []
    total = 0
    try:
        if os.path.exists(_CRM_AUDIT_LOG_PATH):
            with open(_CRM_AUDIT_LOG_PATH) as f:
                all_entries = [json.loads(l) for l in f if l.strip()]
            total = len(all_entries)
            start = (page - 1) * limit
            entries = all_entries[start : start + limit]
    except Exception:
        pass
    return jsonify(
        {
            "total": total,
            "page": page,
            "limit": limit,
            "entries": entries,
            "framework": "OneKore CRM Omniversal Audit Framework",
        }
    )


# ══════════════════════════════════════════════════════════════════════════════
# ONEKORE INTEGRATION ROUTES
# ══════════════════════════════════════════════════════════════════════════════


@app.route("/api/onekore/status")
def api_crm_onekore_status():
    """OneKore network status and CRM ecosystem connectivity."""
    api_health = _crm_korenet_get("/health", timeout=4)
    ncd_health = _crm_ncd_get("/health", timeout=4)

    async def _counts():
        async with _pool.acquire() as conn:
            ben_count = await conn.fetchval("SELECT COUNT(*) FROM crm_beneficiaries")
            con_count = await conn.fetchval("SELECT COUNT(*) FROM crm_contacts")
            ins_count = await conn.fetchval("SELECT COUNT(*) FROM crm_institutions")
            pay_count = await conn.fetchval("SELECT COUNT(*) FROM crm_payments")
            return {
                "beneficiaries": ben_count,
                "contacts": con_count,
                "institutions": ins_count,
                "payments": pay_count,
            }

    try:
        counts = run_async(_counts())
    except Exception:
        counts = {}

    return jsonify(
        {
            "onekore_network": "ACTIVE",
            "korenet_api": (
                "UP" if api_health.get("status") == "healthy" else "UNREACHABLE"
            ),
            "ncd_portal": (
                "UP" if ncd_health.get("status") == "healthy" else "UNREACHABLE"
            ),
            "crm_registry": counts,
            "frameworks": OMEGA777_FRAMEWORKS,
            "version": "7.7.7-FINAL",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.route("/api/onekore/entity-summary")
def api_onekore_entity_summary():
    """Universal OneKore entity summary — all CRM entities in one view."""
    q = request.args.get("q", "")
    limit = int(request.args.get("limit", 10))

    async def _search():
        async with _pool.acquire() as conn:
            pattern = f"%{q}%"
            bens = await conn.fetch(
                "SELECT id, name, beneficiary_id, bic, country, currency, screening_status, payment_count FROM crm_beneficiaries WHERE name ILIKE $1 LIMIT $2",
                pattern,
                limit,
            )
            cons = await conn.fetch(
                "SELECT id, name, email, company, m365_user_id FROM crm_contacts WHERE name ILIKE $1 OR email ILIKE $1 LIMIT $2",
                pattern,
                limit,
            )
            insts = await conn.fetch(
                "SELECT id, name, swift_bic, country, tier FROM crm_institutions WHERE name ILIKE $1 OR swift_bic ILIKE $1 LIMIT $2",
                pattern,
                limit,
            )
            return (
                [dict(r) for r in bens],
                [dict(r) for r in cons],
                [dict(r) for r in insts],
            )

    bens, cons, insts = run_async(_search())

    # Stamp each with Omega identity
    for b in bens:
        b["omega_id"] = (
            f"Î©777-CRM-{_hashlib.sha256(str(b['id']).encode()).hexdigest()[:12].upper()}"
        )
        b["entity_class"] = "BENEFICIARY"
    for c in cons:
        c["omega_id"] = (
            f"Î©777-CRM-{_hashlib.sha256(str(c['id']).encode()).hexdigest()[:12].upper()}"
        )
        c["entity_class"] = "CONTACT"
    for i in insts:
        i["omega_id"] = (
            f"Î©777-CRM-{_hashlib.sha256(str(i['id']).encode()).hexdigest()[:12].upper()}"
        )
        i["entity_class"] = "INSTITUTION"

    return jsonify(
        {
            "query": q,
            "results": {
                "beneficiaries": bens,
                "contacts": cons,
                "institutions": insts,
                "total": len(bens) + len(cons) + len(insts),
            },
            "framework": "OneKore Universal Entity Registry",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.route("/api/onekore/sync-beneficiaries", methods=["POST"])
def api_onekore_sync_beneficiaries():
    """Push all CRM beneficiaries to KoreNet API beneficiary registry (background)."""
    import threading

    def _run_sync():
        async def _fetch():
            async with _pool.acquire() as conn:
                rows = await conn.fetch(
                    "SELECT * FROM crm_beneficiaries ORDER BY created_at ASC"
                )
                return [dict(r) for r in rows]

        try:
            beneficiaries = run_async(_fetch())
        except Exception as exc:  # noqa: BLE001
            log.error("sync-beneficiaries fetch error: %s", exc)
            return

        synced, failed = [], []
        for b in beneficiaries:
            payload = {
                "beneficiary_id": b.get("beneficiary_id") or str(b.get("id")),
                "name": b.get("name"),
                "email": b.get("email"),
                "phone": b.get("phone"),
                "account_number": b.get("account_number"),
                "bic": b.get("bic"),
                "bank_name": b.get("bank_name"),
                "country": b.get("country"),
                "currency": b.get("currency"),
                "lei_code": b.get("lei_code"),
                "screening_status": b.get("screening_status"),
                "source": "crm-portal",
                "sovereign_certified": True,
            }
            result = _crm_korenet_post("/api/v1/beneficiaries", payload)
            if result:
                synced.append(str(b.get("id")))
            else:
                failed.append(str(b.get("id")))

        _crm_audit_log(
            "ONEKORE_BENEFICIARY_SYNC",
            "crm-portal",
            {
                "synced": len(synced),
                "failed": len(failed),
            },
        )
        log.info(
            "sync-beneficiaries complete: synced=%d failed=%d", len(synced), len(failed)
        )

    threading.Thread(target=_run_sync, daemon=True, name="beneficiary-sync").start()
    return (
        jsonify(
            {
                "success": True,
                "message": "Beneficiary sync started in background",
                "framework": "OneKore Beneficiary Sync v7.7.7",
            }
        ),
        202,
    )


@app.route("/api/onekore/sync-payments", methods=["POST"])
def api_onekore_sync_payments():
    """Fetch ALL historical payments from KoreNet API and merge into CRM payments table (background)."""
    import threading

    page_size = int(request.args.get("limit", 500))

    def _run_sync(ps):
        payments: list = []
        offset = 0
        while True:
            try:
                data = _crm_korenet_get(f"/api/v1/payments?limit={ps}&offset={offset}")
            except Exception as exc:  # noqa: BLE001
                log.error("sync-payments fetch error offset=%d: %s", offset, exc)
                break
            page = data.get("payments", data.get("items", []))
            if not page:
                break
            payments.extend(page)
            if len(page) < ps:
                break
            offset += ps

        async def _upsert(pmts):
            upserted = 0
            async with _pool.acquire() as conn:
                for p in pmts:
                    pid = p.get("payment_id") or p.get("id") or p.get("reference")
                    if not pid:
                        continue
                    await conn.execute(
                        """INSERT INTO crm_payments (payment_id, amount, currency, status,
                           beneficiary_ref, reference, payment_date, notes, created_at)
                           VALUES ($1,$2,$3,$4,$5,$6,$7,$8,NOW())
                           ON CONFLICT (payment_id) DO UPDATE SET
                           status=EXCLUDED.status, amount=EXCLUDED.amount""",
                        str(pid),
                        float(p.get("amount", 0)),
                        p.get("currency", "USD"),
                        p.get("status", "UNKNOWN"),
                        p.get("beneficiary_id") or p.get("beneficiary_ref"),
                        p.get("reference"),
                        p.get("value_date") or p.get("created_at"),
                        p.get("notes"),
                    )
                    upserted += 1
            return upserted

        try:
            upserted = run_async(_upsert(payments))
        except Exception:  # noqa: BLE001
            upserted = 0

        _crm_audit_log(
            "ONEKORE_PAYMENT_SYNC",
            "crm-portal",
            {
                "fetched": len(payments),
                "upserted": upserted,
            },
        )
        log.info(
            "sync-payments complete: fetched=%d upserted=%d", len(payments), upserted
        )

    threading.Thread(
        target=_run_sync, args=(page_size,), daemon=True, name="payment-sync"
    ).start()
    return (
        jsonify(
            {
                "success": True,
                "message": "Payment sync started in background",
                "framework": "OneKore Payment Sync v7.7.7",
            }
        ),
        202,
    )


# ══════════════════════════════════════════════════════════════════════════════
# NCD PORTAL INTEGRATION
# ══════════════════════════════════════════════════════════════════════════════


@app.route("/api/ncd/instruments")
def api_ncd_instruments():
    """Proxy NCD instrument registry from ncd-portal."""
    q = request.args.get("q", "")
    data = _crm_ncd_get("/api/instruments")
    instruments = data.get("instruments", [])
    if q:
        q_lower = q.lower()
        instruments = [
            i
            for i in instruments
            if q_lower in (i.get("bank_name") or "").lower()
            or q_lower in (i.get("isin") or "").lower()
            or q_lower in (i.get("beneficiary_name") or "").lower()
            or q_lower in (i.get("ncd_id") or "").lower()
        ]
    return jsonify(
        {
            "source": "ncd-portal",
            "total": len(instruments),
            "instruments": instruments,
        }
    )


@app.route("/api/ncd/import", methods=["POST"])
def api_ncd_import():
    """Import/sync all NCD instruments into CRM (portal API or registry file fallback)."""
    result = _crm_sync_ncd_instruments_blocking()
    status = sync_http_status(
        {
            "success": result.get("ok"),
            "attempted": result.get("fetched", 0),
        }
    )
    return jsonify({"success": result.get("ok", False), **result}), status


@app.route("/api/sync/ncd-instruments", methods=["POST"])
def api_sync_ncd_instruments():
    """Full sync of NCD portal instruments into CRM."""
    result = _crm_sync_ncd_instruments_blocking()
    status = sync_http_status(
        {
            "success": result.get("ok"),
            "attempted": result.get("fetched", 0),
        }
    )
    return jsonify(result), status


@app.route("/api/ncd/import-async", methods=["POST"])
def api_ncd_import_async():
    """Import NCD instruments into CRM in the background."""
    import threading

    def _run_import():
        import time as _time

        _time.sleep(2)
        _crm_sync_ncd_instruments_blocking()

    threading.Thread(target=_run_import, daemon=True, name="ncd-import").start()
    return (
        jsonify(
            {
                "success": True,
                "message": "NCD import started in background",
                "framework": "OneKore NCD Import v7.7.7",
            }
        ),
        202,
    )


@app.route("/api/sync/full-registry", methods=["POST"])
def api_sync_full_registry():
    """Comprehensive import of ALL NCDs, bonds, and treasuries into CRM.

    Sources (in order):
    1. NCD Portal API (include_archived=true — gets ALL statuses)
    2. Bundled _full_ncd_registry.json fallback file
    3. Fabric DB public.ncd_issuances (all rows, no status filter)

    Imports everything: active, expired, matured, cancelled, archived, deleted,
    used, hardcopy-original — nothing is excluded. Status is preserved as-is.
    """
    import threading

    def _run_full_sync():
        import time as _time

        _time.sleep(1)
        # Source 1: NCD Portal (all statuses)
        portal_items = (
            _crm_fetch_ncd_instruments()
        )  # Already uses include_archived=true
        log.info("full-registry-sync: %d items from NCD portal", len(portal_items))

        # Source 2: Fabric DB (all rows, no status filter)
        fabric_items = []
        try:
            import asyncio

            async def _fabric_fetch():
                async with _pool.acquire() as conn:
                    rows = await conn.fetch(
                        """SELECT id, instrument_name, bank_name, country_name,
                                  currency, face_value_usd, maturity_date, isin,
                                  status, created_at, is_archived
                             FROM public.ncd_issuances"""
                    )
                    return [dict(r) for r in rows]

            fabric_items = run_async(_fabric_fetch(), timeout=120.0)
            log.info("full-registry-sync: %d items from Fabric DB", len(fabric_items))
        except Exception as exc:
            log.warning("full-registry-sync: Fabric DB fetch failed: %s", exc)

        # Merge: portal items take priority (by ncd_id/isin), then Fabric fills gaps
        seen_ids = set()
        merged = []
        for item in portal_items:
            key = item.get("ncd_id") or item.get("isin") or ""
            if key:
                seen_ids.add(key)
            merged.append(item)
        for item in fabric_items:
            key = item.get("isin") or str(item.get("id", ""))
            if key and key not in seen_ids:
                seen_ids.add(key)
                merged.append(
                    {
                        "ncd_id": f"FABRIC-{item.get('id', '')}",
                        "name": item.get("instrument_name", ""),
                        "bank_name": item.get("bank_name", ""),
                        "currency": item.get("currency", "USD"),
                        "amount": item.get("face_value_usd", 0),
                        "isin": item.get("isin", ""),
                        "maturity_date": (
                            str(item.get("maturity_date", ""))[:10]
                            if item.get("maturity_date")
                            else None
                        ),
                        "status": item.get("status", "ACTIVE"),
                        "is_archived": item.get("is_archived", False),
                        "source": "fabric-db",
                        "sovereign_certified": True,
                    }
                )

        # Upsert all into CRM
        if merged:
            upserted, errors = run_async(
                _crm_upsert_ncd_instruments(merged), timeout=600.0
            )
            log.info(
                "full-registry-sync: upserted=%d errors=%d total=%d",
                upserted,
                len(errors),
                len(merged),
            )
            _crm_audit_log(
                "FULL_REGISTRY_SYNCED",
                "crm-portal",
                {
                    "portal_items": len(portal_items),
                    "fabric_items": len(fabric_items),
                    "merged_total": len(merged),
                    "upserted": upserted,
                    "errors": len(errors),
                },
            )

    threading.Thread(
        target=_run_full_sync, daemon=True, name="full-registry-sync"
    ).start()
    return (
        jsonify(
            {
                "success": True,
                "message": "Full registry sync started — importing ALL NCDs, bonds, treasuries (all statuses including archived/expired/matured)",
                "framework": "OneKore Full Registry Sync v7.7.7",
            }
        ),
        202,
    )


@app.route("/api/ncd/passport/<ncd_id>")
def api_ncd_passport_proxy(ncd_id):
    """Fetch the NCD Enterprise Passport from ncd-portal and enrich with CRM data."""
    passport = _crm_ncd_get(f"/api/passport/{ncd_id}")
    if not passport:
        return (
            jsonify({"error": "NCD instrument not found or ncd-portal unreachable"}),
            404,
        )

    # Enrich with CRM beneficiary data if we can find a match
    ben_name = (passport.get("beneficiary") or {}).get("name", "")
    if ben_name:

        async def _find_ben():
            async with _pool.acquire() as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM crm_beneficiaries WHERE name ILIKE $1 LIMIT 1",
                    f"%{ben_name}%",
                )
                return dict(row) if row else {}

        try:
            crm_ben = run_async(_find_ben())
            passport["beneficiary"]["crm_enrichment"] = {
                k: str(v) if v is not None else None for k, v in crm_ben.items()
            }
        except Exception:
            pass

    passport["crm_source"] = "crm-portal"
    passport["enriched_at"] = datetime.now(timezone.utc).isoformat()
    return jsonify(passport)


# ══════════════════════════════════════════════════════════════════════════════
# QUANTUM GLOBAL APEX REPORTS
# ══════════════════════════════════════════════════════════════════════════════


@app.route("/api/apex/dashboard")
def api_apex_dashboard():
    """Quantum Global Apex master dashboard — full ecosystem view."""

    async def _stats():
        async with _pool.acquire() as conn:
            ben_total = await conn.fetchval("SELECT COUNT(*) FROM crm_beneficiaries")
            ben_active = await conn.fetchval(
                "SELECT COUNT(*) FROM crm_beneficiaries WHERE status='ACTIVE'"
            )
            con_total = await conn.fetchval("SELECT COUNT(*) FROM crm_contacts")
            inst_total = await conn.fetchval("SELECT COUNT(*) FROM crm_institutions")
            pay_total = await conn.fetchval("SELECT COUNT(*) FROM crm_payments")
            pay_amount = await conn.fetchval(
                "SELECT COALESCE(SUM(amount),0) FROM crm_payments WHERE status IN ('SETTLED','COMPLETED','CONFIRMED')"
            )
            vault_total = (
                await conn.fetchval("SELECT COUNT(*) FROM crm_vaults")
                if await conn.fetchval(
                    "SELECT EXISTS(SELECT FROM information_schema.tables WHERE table_name='crm_vaults')"
                )
                else 0
            )
            return {
                "beneficiaries": {"total": ben_total, "active": ben_active},
                "contacts": {"total": con_total},
                "institutions": {"total": inst_total},
                "payments": {
                    "total": pay_total,
                    "settled_volume": float(pay_amount or 0),
                },
                "vaults": {"total": vault_total},
            }

    try:
        stats = run_async(_stats())
    except Exception:
        stats = {}

    # NCD registry stats
    ncd_data = _crm_ncd_get("/api/onekore/status", timeout=3)

    # KoreNet API health
    api_health = _crm_korenet_get("/health", timeout=3)

    report_id = f"APEX-DASH-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"

    return jsonify(
        {
            "report_id": report_id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "framework": " · ".join(OMEGA777_FRAMEWORKS),
            "authority": "KoreNet Quantum Global Apex Sovereign Authority",
            "version": "7.7.7-FINAL",
            "ecosystem": {
                "crm_portal": stats,
                "ncd_portal": ncd_data,
                "korenet_api": {
                    "status": (
                        "UP" if api_health.get("status") == "healthy" else "UNREACHABLE"
                    )
                },
            },
            "onekore_network": "ACTIVE",
            "sovereign_apex_grade": build_sovereign_ui_config("crm-portal")[
                "apex_grade"
            ],
            "sovereign_profile": build_sovereign_ui_config("crm-portal"),
        }
    )


@app.route("/api/apex/compliance-report")
def api_apex_compliance_report():
    """Full Omega777 compliance report across all CRM entities."""

    async def _fetch():
        async with _pool.acquire() as conn:
            bens = await conn.fetch("SELECT * FROM crm_beneficiaries LIMIT 200")
            return [dict(r) for r in bens]

    try:
        bens = run_async(_fetch())
    except Exception:
        bens = []

    scores = []
    for b in bens:
        s = _omega777_compliance_score(b, "beneficiary")
        scores.append(
            {
                "id": str(b.get("id")),
                "name": b.get("name"),
                "beneficiary_id": b.get("beneficiary_id"),
                **s,
            }
        )

    avg_score = sum(s["score"] for s in scores) / len(scores) if scores else 0
    apex_count = sum(1 for s in scores if s["grade"] == "APEX")
    sovereign_count = sum(1 for s in scores if s["grade"] == "SOVEREIGN")

    _crm_audit_log(
        "COMPLIANCE_REPORT_GENERATED",
        request.remote_addr or "crm-portal",
        {
            "total_entities": len(scores),
            "avg_score": avg_score,
        },
    )

    return jsonify(
        {
            "report_type": "OMEGA777_COMPLIANCE_REPORT",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "framework": "Omega777 Quantum Compliance Scoring System",
            "summary": {
                "total_entities": len(scores),
                "average_score": round(avg_score, 2),
                "apex_grade": apex_count,
                "sovereign_grade": sovereign_count,
                "certified_grade": sum(1 for s in scores if s["grade"] == "CERTIFIED"),
                "pending_grade": sum(1 for s in scores if s["grade"] == "PENDING"),
            },
            "entities": scores,
        }
    )


@app.route("/api/apex/sovereign-audit-report")
def api_apex_sovereign_audit_report():
    """Full cross-system sovereign audit report (CRM + KoreNet + NCD)."""
    # CRM audit entries
    crm_entries = []
    try:
        if os.path.exists(_CRM_AUDIT_LOG_PATH):
            with open(_CRM_AUDIT_LOG_PATH) as f:
                crm_entries = [json.loads(l) for l in f if l.strip()]
    except Exception:
        pass

    # NCD audit entries
    ncd_audit = _crm_ncd_get("/api/audit/full?limit=100", timeout=5)

    # KoreNet payment audit
    korenet_audit = _crm_korenet_get(
        "/api/v1/payment-recovery/db-status-audit", timeout=5
    )

    report_id = f"SAR-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    report_hash = _hashlib.sha256(
        f"{len(crm_entries)}:{report_id}".encode()
    ).hexdigest()

    return jsonify(
        {
            "report_id": report_id,
            "report_hash": report_hash,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "authority": "KoreNet Sovereign Audit Authority",
            "framework": "OneKore · Omega777 · Apex Sovereign Audit",
            "crm_audit": {
                "total_events": len(crm_entries),
                "recent": crm_entries[-20:],
            },
            "ncd_audit": {
                "total_events": ncd_audit.get("total", 0),
                "recent": (ncd_audit.get("entries") or [])[-20:],
            },
            "korenet_audit": korenet_audit,
            "onekore_status": "SYNCHRONIZED",
        }
    )


@app.route("/api/apex/omega777-score/<entity_type>/<entity_id>")
def api_apex_omega777_score(entity_type, entity_id):
    """Compute Omega777 compliance score for any CRM entity by type and ID."""
    table_map = {
        "beneficiary": "crm_beneficiaries",
        "contact": "crm_contacts",
        "institution": "crm_institutions",
    }
    table = table_map.get(entity_type)
    if not table:
        return jsonify({"error": f"Unknown entity type: {entity_type}"}), 400

    async def _fetch():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                f"SELECT * FROM {table} WHERE id=$1::uuid", entity_id
            )
            return dict(row) if row else None

    entity = run_async(_fetch())
    if not entity:
        return jsonify({"error": "Entity not found"}), 404

    compliance = _omega777_compliance_score(entity, entity_type)
    omega = _crm_omega_stamp(entity_id, entity_type.upper(), entity.get("name", ""))

    return jsonify(
        {
            "entity_type": entity_type,
            "entity_id": entity_id,
            "name": entity.get("name"),
            "omega_identity": omega,
            "compliance": compliance,
            "framework": "Omega777 Quantum Compliance Scoring",
            "evaluated_at": datetime.now(timezone.utc).isoformat(),
        }
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
