"""FastAPI surface for the Inward Confirmation Ingestor.

Endpoints
---------
GET  /health, /readyz                           liveness / readiness

Confirmations & status reports (correlate on UETR)::

    POST /api/v1/inward/mt900      SWIFT Confirmation of Debit
    POST /api/v1/inward/mt910      SWIFT Confirmation of Credit
    POST /api/v1/inward/mt199      free-format customer message (gpi advice)
    POST /api/v1/inward/mt299      free-format treasury message
    POST /api/v1/inward/camt054    debit/credit notification
    POST /api/v1/inward/pacs002    FI-to-FI payment status report
    POST /api/v1/inward/pain002    customer payment status report
    POST /api/v1/inward/camt029    resolution of investigation
    POST /api/v1/inward/camt056    cancellation request

Account statements (multi-entry; no per-message UETR)::

    POST /api/v1/inward/mt940      customer statement
    POST /api/v1/inward/mt942      interim transaction report
    POST /api/v1/inward/mt950      bank-to-bank statement
    POST /api/v1/inward/camt052    bank-to-customer account report
    POST /api/v1/inward/camt053    bank-to-customer statement

SWIFT network system messages (correlate by MIR/MUR)::

    POST /api/v1/inward/mt012      delivery notification
    POST /api/v1/inward/mt019      abort notification (NAK â€” NOT delivered)

Reads::

    POST /api/v1/inward/gpi/poll                    pull the gpi Tracker for a UETR
    GET  /api/v1/evidence?uetr=                     PCR EVIDENCE_SOURCE_URL contract
    GET  /api/v1/evidence/statements?account=       captured statements for an account
    GET  /api/v1/evidence/system-ack?reference=     network ack for a MIR/MUR

Every ingest endpoint authenticates the RAW body via HMAC (fail-closed). The
evidence endpoints return only what was actually captured, or 404. Nothing is
ever fabricated.
"""

from __future__ import annotations

import contextlib
import logging
import time
from typing import AsyncIterator, Optional
from uuid import uuid4

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import __version__
from .config import Settings, load_settings
from .events import emit_error
from .gpi_tracker import GpiTrackerClient
from .models import AckSource
from .parsers import ParseError
from .provenance import ProvenanceError
from .scoped_evidence import authorize, signed_context
from .security import SecurityError, verify_webhook_signature
from .service import capture_gpi, capture_message, capture_statement, capture_system_ack
from .store import EvidenceConflictError, SqlServerStore, build_store

logger = logging.getLogger("ici.app")

_settings = load_settings()
_store = build_store(_settings)
_tracker = GpiTrackerClient(_settings)


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield


app = FastAPI(
    title="Inward Confirmation Ingestor", version=__version__, lifespan=lifespan
)


def get_settings() -> Settings:
    return _settings


def _cid(provided: Optional[str]) -> str:
    return (provided or "").strip() or str(uuid4())


@app.get("/health")
async def health() -> JSONResponse:
    return JSONResponse(
        {"status": "healthy", "service": "inward-confirmation-ingestor"}
    )


@app.get("/readyz")
async def readyz() -> JSONResponse:
    return JSONResponse(
        {
            "ready": True,
            "persistence": _settings.persistence_enabled,
            "gpiConfigured": _settings.gpi_configured,
            "authEnforced": _settings.webhook_auth_enforce,
        }
    )


async def _authenticate(request: Request, settings: Settings) -> bytes:
    raw = await request.body()
    verify_webhook_signature(settings, raw, request.headers.get("X-Kore-Signature"))
    return raw


async def _ingest_raw(
    request: Request, settings: Settings, source: AckSource
) -> JSONResponse:
    cid = _cid(request.headers.get("X-Correlation-Id"))
    try:
        raw = await _authenticate(request, settings)
    except SecurityError as exc:
        return JSONResponse({"error": str(exc), "correlationId": cid}, status_code=401)
    explicit_uetr = request.query_params.get("uetr")
    try:
        result = capture_message(
            settings,
            _store,
            source=source,
            raw=raw.decode("utf-8", errors="replace"),
            correlation_id=cid,
            explicit_uetr=explicit_uetr,
        )
    except EvidenceConflictError as exc:
        return JSONResponse({"error": str(exc), "correlationId": cid}, status_code=409)
    except ParseError as exc:
        return JSONResponse({"error": str(exc), "correlationId": cid}, status_code=422)
    return JSONResponse({"correlationId": cid, **result.to_dict()}, status_code=201)


@app.post("/api/v1/institutional-evidence/{bank}/{message_type}")
async def capture_institutional_evidence(
    bank: str,
    message_type: str,
    request: Request,
    settings: Settings = Depends(get_settings),
) -> JSONResponse:
    raw = await request.body()
    try:
        source = AckSource(message_type)
        authorize(
            settings,
            "capture",
            bank,
            signed_context(settings.tenant_id, "capture", bank, source.value, raw),
            request.headers.get("X-Kore-Institution-Signature"),
        )
    except (SecurityError, ValueError):
        return JSONResponse(
            {"error": "Institutional evidence authorization failed"}, status_code=401
        )
    if not isinstance(_store, SqlServerStore):
        return JSONResponse(
            {"error": "Durable evidence storage unavailable"}, status_code=503
        )
    try:
        result = capture_message(
            settings,
            _store,
            source=source,
            raw=raw.decode("utf-8"),
            correlation_id="",
            reporting_bank=bank,
        )
    except EvidenceConflictError:
        return JSONResponse({"error": "Conflicting evidence replay"}, status_code=409)
    except (ParseError, UnicodeError):
        return JSONResponse({"error": "Invalid confirmation"}, status_code=422)
    return JSONResponse({"captured": True, "isNew": result.is_new}, status_code=201)


@app.get("/api/v1/institutional-evidence/{bank}")
async def read_institutional_evidence(
    bank: str,
    request: Request,
    after: int = 0,
    limit: int = 100,
    settings: Settings = Depends(get_settings),
) -> JSONResponse:
    if not 0 <= after < 2**63 or not 1 <= limit <= 100:
        return JSONResponse(
            {"error": "Invalid evidence cursor or limit"}, status_code=422
        )
    issued = request.headers.get("X-Kore-Issued-At", "")
    if (
        len(issued) != 10
        or not issued.isascii()
        or not issued.isdecimal()
        or abs(time.time() - int(issued)) > 60
    ):
        return JSONResponse(
            {"error": "Institutional evidence authorization failed"}, status_code=401
        )
    try:
        authorize(
            settings,
            "read",
            bank,
            signed_context(
                settings.tenant_id, "read", bank, f"{after}/{limit}/{issued}"
            ),
            request.headers.get("X-Kore-Institution-Signature"),
        )
    except SecurityError:
        return JSONResponse(
            {"error": "Institutional evidence authorization failed"}, status_code=401
        )
    if not isinstance(_store, SqlServerStore):
        return JSONResponse(
            {"error": "Durable evidence storage unavailable"}, status_code=503
        )
    events = _store.read_confirmation_events(bank, after, limit)
    return JSONResponse(
        {"events": events, "nextCursor": events[-1]["sequence"] if events else after},
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/v1/inward/mt910")
async def ingest_mt910(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    return await _ingest_raw(request, settings, AckSource.MT910)


@app.post("/api/v1/inward/mt900")
async def ingest_mt900(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    return await _ingest_raw(request, settings, AckSource.MT900)


@app.post("/api/v1/inward/mt199")
async def ingest_mt199(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    return await _ingest_raw(request, settings, AckSource.MT199)


@app.post("/api/v1/inward/mt299")
async def ingest_mt299(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    return await _ingest_raw(request, settings, AckSource.MT299)


@app.post("/api/v1/inward/camt054")
async def ingest_camt054(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    return await _ingest_raw(request, settings, AckSource.CAMT_054)


@app.post("/api/v1/inward/pacs002")
async def ingest_pacs002(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    return await _ingest_raw(request, settings, AckSource.PACS_002)


@app.post("/api/v1/inward/pain002")
async def ingest_pain002(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    return await _ingest_raw(request, settings, AckSource.PAIN_002)


@app.post("/api/v1/inward/camt029")
async def ingest_camt029(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    return await _ingest_raw(request, settings, AckSource.CAMT_029)


@app.post("/api/v1/inward/camt056")
async def ingest_camt056(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    return await _ingest_raw(request, settings, AckSource.CAMT_056)


# --- account statements (multi-entry; no per-message UETR) -------------------


async def _ingest_statement(
    request: Request, settings: Settings, source: AckSource
) -> JSONResponse:
    cid = _cid(request.headers.get("X-Correlation-Id"))
    try:
        raw = await _authenticate(request, settings)
    except SecurityError as exc:
        return JSONResponse({"error": str(exc), "correlationId": cid}, status_code=401)
    try:
        result = capture_statement(
            settings,
            _store,
            source=source,
            raw=raw.decode("utf-8", errors="replace"),
            correlation_id=cid,
        )
    except EvidenceConflictError as exc:
        return JSONResponse({"error": str(exc), "correlationId": cid}, status_code=409)
    except (ParseError, ProvenanceError) as exc:
        return JSONResponse({"error": str(exc), "correlationId": cid}, status_code=422)
    return JSONResponse({"correlationId": cid, **result.to_dict()}, status_code=201)


@app.post("/api/v1/inward/mt940")
async def ingest_mt940(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    return await _ingest_statement(request, settings, AckSource.MT940)


@app.post("/api/v1/inward/mt942")
async def ingest_mt942(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    return await _ingest_statement(request, settings, AckSource.MT942)


@app.post("/api/v1/inward/mt950")
async def ingest_mt950(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    return await _ingest_statement(request, settings, AckSource.MT950)


@app.post("/api/v1/inward/camt053")
async def ingest_camt053(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    return await _ingest_statement(request, settings, AckSource.CAMT_053)


@app.post("/api/v1/inward/camt052")
async def ingest_camt052(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    return await _ingest_statement(request, settings, AckSource.CAMT_052)


@app.post("/api/v1/inward/bank-api/statement")
async def ingest_bank_api_statement(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    """Collected from a bank's own API - not a message the bank delivered."""
    return await _ingest_statement(request, settings, AckSource.BANK_API)


# --- SWIFT network system messages (correlate by MIR/MUR) -------------------


async def _ingest_system_ack(
    request: Request, settings: Settings, source: AckSource
) -> JSONResponse:
    cid = _cid(request.headers.get("X-Correlation-Id"))
    try:
        raw = await _authenticate(request, settings)
    except SecurityError as exc:
        return JSONResponse({"error": str(exc), "correlationId": cid}, status_code=401)
    try:
        result = capture_system_ack(
            settings,
            _store,
            source=source,
            raw=raw.decode("utf-8", errors="replace"),
            correlation_id=cid,
        )
    except EvidenceConflictError as exc:
        return JSONResponse({"error": str(exc), "correlationId": cid}, status_code=409)
    except ParseError as exc:
        return JSONResponse({"error": str(exc), "correlationId": cid}, status_code=422)
    return JSONResponse({"correlationId": cid, **result.to_dict()}, status_code=201)


@app.post("/api/v1/inward/mt012")
async def ingest_mt012(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    return await _ingest_system_ack(request, settings, AckSource.MT012)


@app.post("/api/v1/inward/mt019")
async def ingest_mt019(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    return await _ingest_system_ack(request, settings, AckSource.MT019)


class GpiPollRequest(BaseModel):
    uetr: str = Field(..., min_length=8)
    correlationId: Optional[str] = None


@app.post("/api/v1/inward/gpi/poll")
async def gpi_poll(
    body: GpiPollRequest, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    cid = _cid(body.correlationId)
    try:
        result = capture_gpi(
            settings, _store, _tracker, uetr=body.uetr, correlation_id=cid
        )
    except Exception as exc:  # pragma: no cover - infra dependent
        emit_error(
            settings,
            code="GPI_POLL_FAILED",
            message=f"gpi poll failed for {body.uetr}: {exc}",
            correlation_id=cid,
            category="infrastructure",
        )
        return JSONResponse(
            {"error": "gpi poll failed", "correlationId": cid}, status_code=502
        )
    if result is None:
        return JSONResponse(
            {
                "correlationId": cid,
                "uetr": body.uetr.lower(),
                "captured": False,
                "reason": "no confirmed gpi transaction (fail-closed)",
            },
            status_code=404,
        )
    return JSONResponse({"correlationId": cid, "captured": True, **result.to_dict()})


@app.get("/api/v1/evidence")
async def get_evidence(
    uetr: str = "", settings: Settings = Depends(get_settings)
) -> JSONResponse:
    """PCR EVIDENCE_SOURCE_URL contract: return captured evidence for a UETR."""
    cid = str(uuid4())
    key = (uetr or "").strip().lower()
    if not key:
        return JSONResponse(
            {"error": "uetr is required", "correlationId": cid}, status_code=400
        )
    conf = _store.get(key)
    if conf is None:
        return JSONResponse(
            {"uetr": key, "found": False, "correlationId": cid}, status_code=404
        )
    return JSONResponse(conf.evidence_dict())


@app.get("/api/v1/evidence/statements")
async def get_statements(
    account: str = "", limit: int = 50, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    """Return captured statements for an account, most recent first."""
    cid = str(uuid4())
    key = (account or "").strip()
    if not key:
        return JSONResponse(
            {"error": "account is required", "correlationId": cid}, status_code=400
        )
    limit = max(1, min(int(limit), 500))
    statements = _store.get_statements(key, limit=limit)
    if not statements:
        return JSONResponse(
            {"account": key, "found": False, "correlationId": cid}, status_code=404
        )
    return JSONResponse(
        {
            "account": key,
            "found": True,
            "count": len(statements),
            "statements": [s.to_dict() for s in statements],
        }
    )


@app.get("/api/v1/evidence/system-ack")
async def get_system_ack(
    reference: str = "", settings: Settings = Depends(get_settings)
) -> JSONResponse:
    """Return the network ack for an original message reference (MIR or MUR)."""
    cid = str(uuid4())
    key = (reference or "").strip()
    if not key:
        return JSONResponse(
            {"error": "reference is required", "correlationId": cid}, status_code=400
        )
    ack = _store.get_system_ack(key)
    if ack is None:
        return JSONResponse(
            {"reference": key, "found": False, "correlationId": cid}, status_code=404
        )
    return JSONResponse({"reference": key, "found": True, **ack.to_dict()})
