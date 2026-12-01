"""KoreOne Chip — HTTP surface (FastAPI).

Full multi-application secure-element control plane. Provision a chip, add
GlobalPlatform Security Domains, install & personalize the six applet types
(payment / medical_aid / kore_id / passport / biometric / esim), manage the chip
and applet lifecycle, bind HSM-resident payment keys, attest the container with an
HSM signature, gate BIO-eSIM enablement on an enrolled biometric, and emit a
GlobalPlatform personalization script for the chip bureau.

DOCTRINE:
  * No raw PII / clear PAN / raw biometrics ever cross this API — callers tokenize
    and hash at the boundary (``/api/v1/util/tokenize`` and ``/api/v1/util/hash``).
  * Attestation signing is HSM-first (digest-in / sig-out); the key never leaves
    the HSM. Fail-closed when ``KORECHIP_REQUIRE_HSM=true``.
  * Chip TERMINATION is irreversible and therefore propose-only: it returns a gated
    runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) rather than executing.
  * Every mutation is an event on the ``chip_events`` stream, published to Service
    Bus and logged as a canonical envelope with a correlationId.
"""

from __future__ import annotations

import os
import sys
import uuid
import asyncio
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(__file__))

# Canonical payment-truth controls (services/shared), optional import: chip
# lifecycle transitions that touch payment credentials (HSM key binding,
# irreversible termination) are internal outcomes — each is preceded by a
# durable InternalOutcomeDecision. This service NEVER holds settlement
# evidence: payment-adjacent responses carry canonicalEvidenceClass=None.
_shared_dir = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "shared")
)
if _shared_dir not in sys.path:
    sys.path.insert(0, _shared_dir)
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - shared not shipped in image
    _tw = None

from fastapi import Body, FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from apdu import ApduError, build_personalization_script  # noqa: E402
from chip_domain import Chip, ChipError  # noqa: E402
from chip_store import EventPublisher, EventStore, Repository, emit_error  # noqa: E402
from hashing import HashError, canonical_json, pii_hash, sha256_hex, tokenization_key_mode, tokenize  # noqa: E402
from hsm import ChipHsmSigner, HsmError, PaymentKeyCustodian  # noqa: E402

VERSION = "1.0.0"
SERVICE = "koreone-chip"
TERMINATE_RUNBOOK = "RB-CHIP-TERMINATE-001"

@asynccontextmanager
async def lifespan(application: FastAPI):
    stop = asyncio.Event()

    async def replay():
        while not stop.is_set():
            try:
                await asyncio.to_thread(_chips.flush)
            except Exception as exc:
                emit_error("infrastructure", "SYNC_REPLAY_FAILED", type(exc).__name__,
                           correlation_id=str(uuid.uuid4()))
            try:
                await asyncio.wait_for(stop.wait(), timeout=5)
            except asyncio.TimeoutError:
                continue

    worker = asyncio.create_task(replay())
    try:
        yield
    finally:
        stop.set()
        await worker
        _publisher.close()


app = FastAPI(title="KoreOne Chip", version=VERSION, lifespan=lifespan)

_store = EventStore()
_publisher = EventPublisher()
_chips = Repository(_store, _publisher, Chip.rehydrate)
_signer = ChipHsmSigner()
_custodian = PaymentKeyCustodian()

# Durable internal-outcome decisions (KOREONE_CHIP_DECISION_LOG_PATH;
# in-memory only when unset/unavailable). Internal opinions — never
# settlement evidence.
_DECISIONS = (
    _tw.DecisionRecorder(
        SERVICE,
        log_path=os.environ.get("KOREONE_CHIP_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:koreone-chip",
    )
    if _tw is not None
    else None
)


def _record_decision(
    scope: str,
    decision: str,
    rule_id: str,
    evidence_ref: str,
    next_action: str,
) -> None:
    """Audit-only decision record; never blocks the domain transition."""
    if _DECISIONS is None:
        return
    try:
        _DECISIONS.record(
            scope=scope,
            decision=decision,
            rule_id=rule_id,
            evidence_ref=evidence_ref,
            next_authorised_action=next_action,
        )
    except Exception:  # noqa: BLE001 - audit must not break the API
        pass


def _cid(x: Optional[str]) -> str:
    return x or str(uuid.uuid4())


def _gate(runbook_id: str, note: str) -> Dict[str, Any]:
    return {"runbookId": runbook_id,
            "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {runbook_id}", "note": note}


def _chip_or_404(chip_id: str) -> Chip:
    chip = _chips.load(chip_id)
    if chip is None:
        raise HTTPException(status_code=404, detail=f"chip {chip_id} not found")
    return chip


@app.middleware("http")
async def correlation_mw(request: Request, call_next):
    cid = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
    try:
        response = await call_next(request)
    except HTTPException:
        raise
    except Exception as exc:  # pragma: no cover - defensive
        emit_error("infrastructure", "UNHANDLED", str(exc), correlation_id=cid, severity="CRITICAL")
        return JSONResponse(status_code=500, content={"error": "internal", "correlationId": cid})
    response.headers["X-Correlation-Id"] = cid
    return response


@app.get("/healthz")
def healthz() -> Dict[str, str]:
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    if os.getenv("KORECHIP_REQUIRE_SYNC", "false") == "true" and (
        not _publisher.configured or not _store._sql_dsn
    ):
        emit_error("infrastructure", "SYNC_NOT_CONFIGURED", "Durable chip synchronization is not configured",
                   correlation_id="readiness")
        raise HTTPException(status_code=503, detail="Durable chip synchronization is not configured")
    if os.getenv("KORECHIP_REQUIRE_SYNC", "false") == "true" and any(
        _store.pending(topic, limit=1) for topic in _publisher.topics
    ):
        raise HTTPException(status_code=503, detail="Chip synchronization deliveries are pending")
    return {"status": "ready", "service": SERVICE, "executionMode": "propose-only",
            "attestationMode": _signer.mode, "attestationAlgorithm": _signer.algorithm,
            "tokenizationMode": tokenization_key_mode(), "runbooks": [TERMINATE_RUNBOOK],
            "syncTransport": "SERVICE_BUS" if _publisher.configured else "UNCONFIGURED"}


# ================================================================= models

class ProvisionReq(BaseModel):
    eid: str
    kore_id: str
    serial_number: str = ""
    manufacturer: str = ""
    hardware_profile: str = "JAVACARD_3_1"
    identity_hash: str = ""
    chip_id: Optional[str] = None


class SecurityDomainReq(BaseModel):
    sd_id: str
    aid: str
    role: str
    key_reference: str = ""


class AppletReq(BaseModel):
    applet_type: str
    aid: str
    security_domain: str
    data: Dict[str, Any]
    auth: Optional[Dict[str, Any]] = None


class PersonalizeReq(BaseModel):
    data: Dict[str, Any]


class ReasonReq(BaseModel):
    reason: str = ""


class HsmKeyReq(BaseModel):
    keys: List[Dict[str, Any]] = Field(default_factory=list)


class PaymentKeyRefReq(BaseModel):
    card_id: str
    purposes: List[str] = Field(default_factory=lambda: [
        "emv-issuer-master", "card-authentication", "secure-messaging-enc",
        "secure-messaging-mac", "pin-encryption"])


class EsimReq(BaseModel):
    iccid_token: str


class AttestReq(BaseModel):
    lick_anchor: str = ""
    certificate_chain_ref: str = ""


class VerifyReq(BaseModel):
    signature: Optional[str] = None
    algorithm: Optional[str] = None


class TokenizeReq(BaseModel):
    value: str
    domain: str


class HashReq(BaseModel):
    parts: List[str] = Field(default_factory=list)


# ================================================================= chip lifecycle

@app.post("/api/v1/chips")
def provision_chip(req: ProvisionReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    try:
        chip, evt = Chip.provision(
            eid=req.eid, kore_id=req.kore_id, serial_number=req.serial_number,
            manufacturer=req.manufacturer, hardware_profile=req.hardware_profile,
            identity_hash=req.identity_hash, aggregate_id=req.chip_id, correlation_id=cid)
        _chips.save_new(chip.aggregate_id, [evt])
        return {"correlationId": cid, "chip": chip.snapshot()}
    except ChipError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/v1/chips")
def list_chips():
    return {"chips": _chips.all_ids(), "count": len(_chips.all_ids())}


@app.get("/api/v1/chips/{chip_id}")
def get_chip(chip_id: str):
    return _chip_or_404(chip_id).snapshot()


@app.get("/api/v1/chips/{chip_id}/audit")
def chip_audit(chip_id: str):
    _chip_or_404(chip_id)
    return {"chipId": chip_id, "events": _chips.audit_trail(chip_id)}


@app.get("/api/v1/chips/{chip_id}/sync")
def chip_sync(chip_id: str):
    _chip_or_404(chip_id)
    return {"chipId": chip_id, **_chips.sync_status(chip_id)}


def _apply(chip_id: str, cid: str, mutate) -> Dict[str, Any]:
    chip = _chip_or_404(chip_id)
    try:
        v = chip.version
        evt = mutate(chip)
        _chips.append(chip.aggregate_id, [evt], v)
        return {"correlationId": cid, "chip": chip.snapshot()}
    except ChipError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except (HashError, HsmError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/chips/{chip_id}/security-domains")
def add_security_domain(chip_id: str, req: SecurityDomainReq,
                        x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    return _apply(chip_id, cid, lambda c: c.add_security_domain(
        sd_id=req.sd_id, aid=req.aid, role=req.role, key_reference=req.key_reference,
        correlation_id=cid))


@app.post("/api/v1/chips/{chip_id}/applets")
def install_applet(chip_id: str, req: AppletReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    return _apply(chip_id, cid, lambda c: c.install_applet(
        applet_type=req.applet_type, aid=req.aid, security_domain=req.security_domain,
        data=req.data, auth=req.auth, correlation_id=cid))


@app.post("/api/v1/chips/{chip_id}/applets/{aid}/personalize")
def personalize_applet(chip_id: str, aid: str, req: PersonalizeReq,
                       x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    return _apply(chip_id, cid, lambda c: c.personalize_applet(
        aid=aid.upper(), data=req.data, correlation_id=cid))


@app.post("/api/v1/chips/{chip_id}/applets/{aid}/block")
def block_applet(chip_id: str, aid: str, req: ReasonReq = Body(default=ReasonReq()),
                 x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    return _apply(chip_id, cid, lambda c: c.block_applet(
        aid=aid.upper(), reason=req.reason, correlation_id=cid))


@app.post("/api/v1/chips/{chip_id}/applets/{aid}/unblock")
def unblock_applet(chip_id: str, aid: str, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    return _apply(chip_id, cid, lambda c: c.unblock_applet(aid=aid.upper(), correlation_id=cid))


# ================================================================= payment HSM keys

@app.post("/api/v1/chips/{chip_id}/applets/{aid}/payment/hsm-keys")
def bind_payment_keys(chip_id: str, aid: str, req: HsmKeyReq,
                      x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    snap = _apply(chip_id, cid, lambda c: c.bind_payment_keys(
        aid=aid.upper(), hsm={"keys": req.keys}, correlation_id=cid))
    _record_decision(
        scope=f"koreone-chip:chip:{chip_id}",
        decision="accept_for_purpose",
        rule_id="chip.bind-payment-keys",
        evidence_ref=f"applet:{aid.upper()}",
        next_action="payment credential binding only — no value movement",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "HSM key binding is credential configuration — not settlement "
        "evidence"
    )
    return snap


@app.post("/api/v1/util/payment-key-references")
def payment_key_references(req: PaymentKeyRefReq, x_correlation_id: Optional[str] = Header(None)):
    """Derive HSM key REFERENCES (never key material) for a payment card, ready to
    bind via ``/applets/{aid}/payment/hsm-keys``."""
    cid = _cid(x_correlation_id)
    try:
        refs = [_custodian.key_reference(p, card_id=req.card_id).to_dict() for p in req.purposes]
        return {"correlationId": cid, "cardId": req.card_id, "keys": refs}
    except HsmError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ================================================================= access control & lifecycle

@app.post("/api/v1/chips/{chip_id}/access-control")
def set_access_control(chip_id: str, policy: Dict[str, Any] = Body(...),
                       x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    return _apply(chip_id, cid, lambda c: c.set_access_control(policy=policy, correlation_id=cid))


@app.post("/api/v1/chips/{chip_id}/activate")
def activate_chip(chip_id: str, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    return _apply(chip_id, cid, lambda c: c.activate(correlation_id=cid))


@app.post("/api/v1/chips/{chip_id}/suspend")
def suspend_chip(chip_id: str, req: ReasonReq = Body(default=ReasonReq()),
                 x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    return _apply(chip_id, cid, lambda c: c.suspend(reason=req.reason, correlation_id=cid))


@app.post("/api/v1/chips/{chip_id}/resume")
def resume_chip(chip_id: str, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    return _apply(chip_id, cid, lambda c: c.resume(correlation_id=cid))


@app.post("/api/v1/chips/{chip_id}/revoke")
def revoke_chip(chip_id: str, req: ReasonReq = Body(default=ReasonReq()),
                x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    return _apply(chip_id, cid, lambda c: c.revoke(reason=req.reason, correlation_id=cid))


@app.post("/api/v1/chips/{chip_id}/terminate")
def propose_terminate(chip_id: str, req: ReasonReq = Body(default=ReasonReq()),
                      confirmation_phrase: Optional[str] = Body(None, embed=True),
                      x_correlation_id: Optional[str] = Header(None)):
    """Chip termination is irreversible -> propose-only. Without the exact
    confirmation phrase this returns a gated runbook proposal and does NOT
    terminate. With the phrase it records the terminate event."""
    cid = _cid(x_correlation_id)
    chip = _chip_or_404(chip_id)
    expected = f"CONFIRM RUNBOOK EXECUTION: {TERMINATE_RUNBOOK}"
    if confirmation_phrase != expected:
        _record_decision(
            scope=f"koreone-chip:chip:{chip_id}",
            decision="accept_for_purpose",
            rule_id="chip.propose-terminate",
            evidence_ref=TERMINATE_RUNBOOK,
            next_action="awaiting exact confirmation phrase before irreversible terminate",
        )
        return {"correlationId": cid, "status": "proposed",
                "canonicalEvidenceClass": None,
                "truthNote": "internal proposal only — no settlement evidence class is asserted",
                "gate": _gate(TERMINATE_RUNBOOK,
                              "Terminating a chip destroys all applet credentials and is "
                              "irreversible. Re-POST with confirmationPhrase to proceed."),
                "chip": chip.snapshot()}
    snap = _apply(chip_id, cid, lambda c: c.terminate(
        reason=req.reason, runbook_id=TERMINATE_RUNBOOK, correlation_id=cid))
    _record_decision(
        scope=f"koreone-chip:chip:{chip_id}",
        decision="accept_for_purpose",
        rule_id="chip.terminate",
        evidence_ref=TERMINATE_RUNBOOK,
        next_action="chip terminated — credentials destroyed; no value movement",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "chip termination is irreversible credential destruction — not "
        "settlement evidence"
    )
    return snap


# ================================================================= eSIM (BIO-gated)

@app.post("/api/v1/chips/{chip_id}/applets/{aid}/esim/enable")
def enable_esim(chip_id: str, aid: str, req: EsimReq,
                x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    return _apply(chip_id, cid, lambda c: c.enable_esim(
        aid=aid.upper(), iccid_token=req.iccid_token, correlation_id=cid))


@app.post("/api/v1/chips/{chip_id}/applets/{aid}/esim/disable")
def disable_esim(chip_id: str, aid: str, req: EsimReq,
                 x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    return _apply(chip_id, cid, lambda c: c.disable_esim(
        aid=aid.upper(), iccid_token=req.iccid_token, correlation_id=cid))


# ================================================================= attestation (HSM)

@app.post("/api/v1/chips/{chip_id}/attest")
def attest_chip(chip_id: str, req: AttestReq = Body(default=AttestReq()),
                x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    chip = _chip_or_404(chip_id)
    try:
        payload = canonical_json(chip.canonical_payload())
        result = _signer.sign(payload)
        v = chip.version
        evt = chip.attest(
            lick_anchor=req.lick_anchor, algorithm=result.algorithm, signature=result.signature,
            payload_hash=result.payload_hash, mode=result.mode,
            certificate_chain_ref=req.certificate_chain_ref, correlation_id=cid)
        _chips.append(chip.aggregate_id, [evt], v)
        return {"correlationId": cid, "attestation": chip.attestation, "chip": chip.snapshot()}
    except HsmError as e:
        emit_error("vault", "ATTEST_SIGN_FAILED", str(e), correlation_id=cid, severity="HIGH")
        raise HTTPException(status_code=503, detail=f"attestation signing unavailable: {e}")
    except ChipError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/chips/{chip_id}/verify")
def verify_chip(chip_id: str, req: VerifyReq = Body(default=VerifyReq()),
                x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    chip = _chip_or_404(chip_id)
    att = chip.attestation
    signature = req.signature or (att or {}).get("signature")
    algorithm = req.algorithm or (att or {}).get("algorithm")
    if not signature:
        raise HTTPException(status_code=400, detail="no attestation on chip and none supplied")
    payload = canonical_json(chip.canonical_payload())
    ok = _signer.verify(payload, signature, algorithm=algorithm)
    return {"correlationId": cid, "chipId": chip_id, "valid": ok,
            "payloadHash": sha256_hex(payload), "algorithm": algorithm}


# ================================================================= chip bureau

@app.get("/api/v1/chips/{chip_id}/personalization-script")
def personalization_script(chip_id: str):
    chip = _chip_or_404(chip_id)
    try:
        return build_personalization_script(chip.snapshot())
    except ApduError as e:
        raise HTTPException(status_code=409, detail=str(e))


# ================================================================= boundary utilities

@app.post("/api/v1/util/tokenize")
def util_tokenize(req: TokenizeReq):
    """Convert a raw sensitive identifier into an irreversible token at the boundary
    so raw values never need to be sent to the chip endpoints."""
    try:
        return {"token": tokenize(req.value, domain=req.domain), "domain": req.domain,
                "mode": tokenization_key_mode()}
    except HashError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/util/hash")
def util_hash(req: HashReq):
    """SHA-256 a tuple of PII parts (name/dob/national-id/allergies/contact) into a
    digest for on-chip storage. Raw parts are discarded immediately."""
    try:
        return {"hash": pii_hash(*req.parts)}
    except HashError as e:
        raise HTTPException(status_code=400, detail=str(e))
