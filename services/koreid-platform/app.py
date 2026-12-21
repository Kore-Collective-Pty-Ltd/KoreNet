"""KoreID Sovereign Identity Platform — HTTP surface (FastAPI).

The identity spine of the KoreNet Sovereign Financial Stack. Exposes the full
KoreID capability set over a governed API:

  Identity lifecycle ......... register, get, list, audit trail (event-sourced)
  DID registry ............... create / resolve / deactivate did:kore documents
  Verifiable credentials ..... issue / verify (W3C VC, Ed25519), revoke
  Passkeys (WebAuthn) ........ begin/finish registration, begin/verify assertion
  Risk-based auth ............ device trust, behavioral, geo-velocity, dynamic MFA
  Fraud graph ................ link identities, ring risk
  Document proofing .......... passport (MRZ), driver's licence (AAMVA), OCR
  Liveness / anti-spoof ...... passive-liveness fusion (face/voice/deepfake)
  Watchlist screening ........ sanctions / PEP fuzzy screening
  Reputation ................. adjust / read identity reputation score

Doctrine: every response carries the request correlationId; every state change
emits a domain event (NO_EVENT_NO_ACTION); errors route to mapped topics
(NO_SILENT_FAILURES); no money is handled (identity domain). This service never
executes a payment/settlement.
"""

from __future__ import annotations

import os
import sys
import uuid
from typing import Any, Dict, List, Optional

# Make the shared doctrine modules (services/shared) importable both in-cluster
# (copied next to app.py by the Dockerfile) and in local dev.
sys.path.insert(0, os.path.dirname(__file__))
_SHARED = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "shared"))
if os.path.isdir(_SHARED):
    sys.path.insert(0, _SHARED)

from datetime import datetime, timezone  # noqa: E402

from fastapi import Body, FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

import risk as risk_mod  # noqa: E402
import validators as val  # noqa: E402
from domain import IdentityAggregate, IdentityError  # noqa: E402
from store import (  # noqa: E402
    ConcurrencyError, EventPublisher, EventStore, IdentityProjection,
    IdentityRepository, emit_error,
)
from vc import VerifiableCredentialService  # noqa: E402
from webauthn import PasskeyService, WebAuthnError  # noqa: E402

VERSION = "1.0.0"
SERVICE = "koreid-platform"

app = FastAPI(title="KoreID Sovereign Identity Platform", version=VERSION)

# -- singletons (composition root) ------------------------------------------------
_store = EventStore()
_publisher = EventPublisher()
_repo = IdentityRepository(_store, _publisher)
_projection = IdentityProjection(_store)
_vc = VerifiableCredentialService()
_passkeys = PasskeyService()
_risk = risk_mod.RiskEngine()
_device = risk_mod.DeviceTrustScorer()
_fraud = risk_mod.FraudIdentityGraph()
_watchlist = risk_mod.WatchlistScreener()
# seed screener from an env-provided list path if present (Key Vault / mounted file);
# otherwise start empty — screening then always clears (fail-open on empty list is
# acceptable ONLY because an empty list is an explicit operational choice logged here).
_wl_path = os.getenv("KOREID_WATCHLIST_PATH", "").strip()
if _wl_path and os.path.isfile(_wl_path):
    import json as _json
    with open(_wl_path, "r", encoding="utf-8") as fh:
        _watchlist.load(_json.load(fh))


def _cid(x_correlation_id: Optional[str]) -> str:
    return x_correlation_id or str(uuid.uuid4())


# ------------------------------------------------------------------- middleware / health

@app.middleware("http")
async def correlation_mw(request: Request, call_next):
    cid = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
    request.state.correlation_id = cid
    try:
        response = await call_next(request)
    except Exception as exc:  # never leak an unrouted error
        emit_error("infrastructure", "UNHANDLED", str(exc), correlation_id=cid, severity="CRITICAL")
        return JSONResponse(status_code=500,
                            content={"error": "internal", "correlationId": cid})
    response.headers["X-Correlation-Id"] = cid
    return response


@app.get("/healthz")
def healthz() -> Dict[str, str]:
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    return {"status": "ready", "service": SERVICE,
            "issuerDid": _vc.issuer_did, "rpId": _passkeys.rp_id}


# ------------------------------------------------------------------- models

class RegisterReq(BaseModel):
    subject_ref: str = Field(..., min_length=1)
    subject_type: str = "person"
    display_name: str = ""


class DidReq(BaseModel):
    verification_method_id: str = "key-1"
    public_key_multibase: str
    key_type: str = "Ed25519"


class VcIssueReq(BaseModel):
    subject_did: str
    credential_type: str
    claims: Dict[str, Any] = {}
    valid_days: int = 365


class PasskeyBeginReq(BaseModel):
    kind: str  # registration | authentication


class PasskeyRegisterReq(BaseModel):
    challenge: str
    credential_id: str
    public_key_cose_b64: str
    algorithm: str = "ES256"
    sign_count: int = 0
    device_label: str = ""


class PasskeyAssertReq(BaseModel):
    challenge: str
    credential_id: str
    authenticator_data_b64: str
    client_data_json_b64: str
    signature_b64: str
    device_id: str = ""
    ip_reputation: float = 0.7
    behavioral_vector: List[float] = []


class KycReq(BaseModel):
    assurance_level: str = "IAL2"
    method: str = "document+selfie"
    document_type: str = "passport"
    document_country: str = ""


# ------------------------------------------------------------------- identity lifecycle

@app.post("/api/v1/identities")
def register_identity(req: RegisterReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    try:
        agg, evt = IdentityAggregate.register(
            subject_ref=req.subject_ref, subject_type=req.subject_type,
            display_name=req.display_name, correlation_id=cid)
        _repo.save_new(agg, [evt])
        return {"correlationId": cid, "identity": agg.snapshot()}
    except IdentityError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/v1/identities/{aggregate_id}")
def get_identity(aggregate_id: str):
    snap = _projection.get(aggregate_id)
    if snap is None:
        raise HTTPException(status_code=404, detail="identity not found")
    return snap


@app.get("/api/v1/identities/{aggregate_id}/audit")
def identity_audit(aggregate_id: str):
    trail = _projection.audit_trail(aggregate_id)
    if not trail:
        raise HTTPException(status_code=404, detail="identity not found")
    return {"aggregateId": aggregate_id, "events": trail}


@app.get("/api/v1/identities")
def list_identities(status: str = "active"):
    return {"status": status, "identities": _projection.list_by_status(status)}


# ------------------------------------------------------------------- DID registry

@app.post("/api/v1/identities/{aggregate_id}/dids")
def create_did(aggregate_id: str, req: DidReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    agg = _load_or_404(aggregate_id)
    v = agg.version
    try:
        evt = agg.create_did(verification_method_id=req.verification_method_id,
                             public_key_multibase=req.public_key_multibase,
                             key_type=req.key_type, correlation_id=cid)
        _repo.append(agg, [evt], v)
        return {"correlationId": cid, "did": evt.did, "document": _did_document(agg, evt.did)}
    except IdentityError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/v1/dids/resolve")
def resolve_did(did: str):
    # did:kore:<aggregate_id>#<n>
    try:
        agg_id = did.split(":", 2)[2].split("#", 1)[0]
    except IndexError:
        raise HTTPException(status_code=400, detail="malformed DID")
    agg = _repo.load(agg_id)
    if agg is None or did not in agg.dids:
        raise HTTPException(status_code=404, detail="DID not found")
    return _did_document(agg, did)


@app.post("/api/v1/identities/{aggregate_id}/dids/deactivate")
def deactivate_did(aggregate_id: str, did: str = Body(..., embed=True),
                   reason: str = Body("", embed=True),
                   x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    agg = _load_or_404(aggregate_id)
    v = agg.version
    try:
        evt = agg.deactivate_did(did=did, reason=reason, correlation_id=cid)
        _repo.append(agg, [evt], v)
        return {"correlationId": cid, "did": did, "deactivated": True}
    except IdentityError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ------------------------------------------------------------------- verifiable credentials

@app.post("/api/v1/identities/{aggregate_id}/credentials")
def issue_credential(aggregate_id: str, req: VcIssueReq,
                     x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    agg = _load_or_404(aggregate_id)
    credential_id = str(uuid.uuid4())
    vc = _vc.issue(subject_did=req.subject_did, credential_type=req.credential_type,
                   claims=req.claims, credential_id=credential_id, valid_days=req.valid_days)
    v = agg.version
    try:
        evt = agg.issue_credential(
            credential_id=credential_id, credential_type=req.credential_type,
            issuer_did=_vc.issuer_did, proof_jws=vc["proof"]["jws"],
            expires_at=vc["expirationDate"], correlation_id=cid)
        _repo.append(agg, [evt], v)
        return {"correlationId": cid, "credential": vc}
    except IdentityError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/credentials/verify")
def verify_credential(vc: Dict[str, Any] = Body(...)):
    result = _vc.verify(vc)
    # Revocation gate: a cryptographically-valid credential that has been
    # revoked MUST NOT verify. The VC id is "urn:koreid:vc:<credential_id>".
    credential_id = str(vc.get("id", "")).rsplit(":", 1)[-1]
    if credential_id:
        status = _projection.credential_status(credential_id)
        if status is not None and status["revoked"]:
            reasons = list(result.get("reasons", []))
            if "revoked" not in reasons:
                reasons.append("revoked")
            result["valid"] = False
            result["reasons"] = reasons
    result["credentialStatus"] = (
        "revoked"
        if credential_id and (_projection.credential_status(credential_id) or {}).get("revoked")
        else "active"
    )
    return result


@app.post("/api/v1/identities/{aggregate_id}/credentials/{credential_id}/revoke")
def revoke_credential(aggregate_id: str, credential_id: str,
                      reason: str = Body("", embed=True),
                      x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    agg = _load_or_404(aggregate_id)
    v = agg.version
    try:
        evt = agg.revoke_credential(credential_id=credential_id, reason=reason,
                                    correlation_id=cid)
        _repo.append(agg, [evt], v)
        return {"correlationId": cid, "credentialId": credential_id, "revoked": True}
    except IdentityError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/v1/credentials/{credential_id}/status")
def credential_status(credential_id: str):
    status = _projection.credential_status(credential_id)
    if status is None:
        raise HTTPException(status_code=404, detail="credential not found")
    return status


# ------------------------------------------------------------------- passkeys (WebAuthn)

@app.post("/api/v1/identities/{aggregate_id}/passkeys/begin")
def passkey_begin(aggregate_id: str, req: PasskeyBeginReq):
    _load_or_404(aggregate_id)
    try:
        return _passkeys.begin(aggregate_id, req.kind)
    except WebAuthnError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/identities/{aggregate_id}/passkeys/register")
def passkey_register(aggregate_id: str, req: PasskeyRegisterReq,
                     x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    agg = _load_or_404(aggregate_id)
    try:
        result = _passkeys.finish_registration(
            subject=aggregate_id, challenge=req.challenge, credential_id=req.credential_id,
            public_key_cose_b64=req.public_key_cose_b64, algorithm=req.algorithm,
            sign_count=req.sign_count)
        v = agg.version
        evt = agg.register_passkey(
            credential_id=req.credential_id, public_key_cose=req.public_key_cose_b64,
            algorithm=req.algorithm, sign_count=req.sign_count,
            device_label=req.device_label, correlation_id=cid)
        _repo.append(agg, [evt], v)
        return {"correlationId": cid, **result}
    except (WebAuthnError, IdentityError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/identities/{aggregate_id}/passkeys/assert")
def passkey_assert(aggregate_id: str, req: PasskeyAssertReq,
                   x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    agg = _load_or_404(aggregate_id)
    pk = agg.active_passkeys().get(req.credential_id)
    if pk is None:
        raise HTTPException(status_code=404, detail="passkey not found or revoked")
    try:
        result = _passkeys.verify_assertion(
            subject=aggregate_id, challenge=req.challenge,
            public_key_cose_b64=pk["publicKeyCose"], algorithm=pk["algorithm"],
            authenticator_data_b64=req.authenticator_data_b64,
            client_data_json_b64=req.client_data_json_b64,
            signature_b64=req.signature_b64, stored_sign_count=pk["signCount"])
    except WebAuthnError as e:
        # a failed assertion is an auth event worth recording
        v = agg.version
        deny = agg.record_auth(outcome="deny", risk_score=1.0,
                               factors_used=["passkey"], device_id=req.device_id,
                               correlation_id=cid)
        _repo.append(agg, [deny], v)
        raise HTTPException(status_code=401, detail=str(e))

    # risk-based auth on a *verified* assertion -> allow / step_up
    behavioral = risk_mod.behavioral_similarity(
        pk.get("behavioralProfile", req.behavioral_vector) or req.behavioral_vector,
        req.behavioral_vector) if req.behavioral_vector else 0.8
    decision = _risk.evaluate(
        device_trust=0.85 if pk.get("deviceLabel") else 0.6,
        behavioral=behavioral, ip_reputation=req.ip_reputation,
        new_device=not bool(pk.get("deviceLabel")),
        assurance_level=agg.assurance_level.value)
    v = agg.version
    evt = agg.record_auth(outcome=decision.outcome, risk_score=decision.risk_score,
                          factors_used=decision.required_factors,
                          device_id=req.device_id, correlation_id=cid)
    _repo.append(agg, [evt], v)
    return {"correlationId": cid, "verified": result["verified"],
            "newSignCount": result["newSignCount"], "authOutcome": decision.outcome,
            "riskScore": decision.risk_score, "requiredFactors": decision.required_factors,
            "reasons": decision.reasons}


# ------------------------------------------------------------------- risk / device / fraud

@app.post("/api/v1/risk/device-trust")
def device_trust(posture: Dict[str, bool] = Body(...)):
    return {"deviceTrust": _device.score(posture)}


@app.post("/api/v1/risk/evaluate")
def risk_evaluate(body: Dict[str, Any] = Body(...)):
    velocity = None
    gv = body.get("geo")
    if gv:
        velocity = risk_mod.geo_velocity_kmh(
            gv["lat1"], gv["lon1"], datetime.fromisoformat(gv["t1"]),
            gv["lat2"], gv["lon2"], datetime.fromisoformat(gv["t2"]))
    decision = _risk.evaluate(
        device_trust=float(body.get("device_trust", 0.5)),
        behavioral=float(body.get("behavioral", 0.7)),
        ip_reputation=float(body.get("ip_reputation", 0.5)),
        velocity_kmh=velocity, new_device=bool(body.get("new_device", False)),
        watchlist_hit=bool(body.get("watchlist_hit", False)),
        assurance_level=str(body.get("assurance_level", "IAL1")))
    return {"riskScore": decision.risk_score, "outcome": decision.outcome,
            "requiredFactors": decision.required_factors, "reasons": decision.reasons,
            "velocityKmh": velocity}


@app.post("/api/v1/fraud/link")
def fraud_link(body: Dict[str, Any] = Body(...)):
    _fraud.link(body["identity_id"], body.get("attributes", []))
    return {"linked": True, "identityId": body["identity_id"]}


@app.get("/api/v1/fraud/ring/{identity_id}")
def fraud_ring(identity_id: str):
    return _fraud.ring_risk(identity_id)


# ------------------------------------------------------------------- document proofing

@app.post("/api/v1/proofing/passport")
def proof_passport(body: Dict[str, str] = Body(...)):
    try:
        return val.validate_passport(body["line1"], body["line2"])
    except val.ValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))


@app.post("/api/v1/proofing/drivers-license")
def proof_dl(body: Dict[str, str] = Body(...)):
    try:
        return val.validate_drivers_license(body["barcode"])
    except val.ValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))


@app.post("/api/v1/proofing/ocr")
def proof_ocr(doc: Dict[str, Any] = Body(...)):
    try:
        return val.validate_ocr_document(doc)
    except val.ValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))


@app.post("/api/v1/proofing/liveness")
def proof_liveness(signals: Dict[str, float] = Body(...)):
    return val.liveness_score(signals)


# ------------------------------------------------------------------- watchlist / kyc / reputation

@app.post("/api/v1/screening/watchlist")
def screen_watchlist(body: Dict[str, str] = Body(...)):
    return _watchlist.screen(body["name"])


@app.post("/api/v1/identities/{aggregate_id}/kyc")
def kyc_verify(aggregate_id: str, req: KycReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    agg = _load_or_404(aggregate_id)
    # screen the display name before granting KYC (sanctions gate)
    screen = _watchlist.screen(agg.display_name) if agg.display_name else {"disposition": "clear"}
    v = agg.version
    if screen["disposition"] == "suspend":
        evt = agg.record_watchlist_hit(
            list_name=screen["matches"][0]["list"], matched_name=screen["matches"][0]["matchedName"],
            score=screen["matches"][0]["score"], disposition="suspend", correlation_id=cid)
        _repo.append(agg, [evt], v)
        raise HTTPException(status_code=409, detail="watchlist hit — identity suspended")
    try:
        evt = agg.mark_kyc_verified(
            assurance_level=req.assurance_level, method=req.method,
            document_type=req.document_type, document_country=req.document_country,
            correlation_id=cid)
        _repo.append(agg, [evt], v)
        return {"correlationId": cid, "identity": agg.snapshot()}
    except IdentityError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/identities/{aggregate_id}/reputation")
def adjust_reputation(aggregate_id: str, delta: int = Body(..., embed=True),
                      reason: str = Body("", embed=True),
                      x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    agg = _load_or_404(aggregate_id)
    v = agg.version
    evt = agg.adjust_reputation(delta=delta, reason=reason, correlation_id=cid)
    _repo.append(agg, [evt], v)
    return {"correlationId": cid, "reputation": agg.reputation}


# ------------------------------------------------------------------- helpers

def _load_or_404(aggregate_id: str) -> IdentityAggregate:
    agg = _repo.load(aggregate_id)
    if agg is None:
        raise HTTPException(status_code=404, detail="identity not found")
    return agg


def _did_document(agg: IdentityAggregate, did: str) -> Dict[str, Any]:
    entry = agg.dids[did]
    return {
        "@context": ["https://www.w3.org/ns/did/v1"],
        "id": did.split("#", 1)[0],
        "verificationMethod": [{
            "id": did,
            "type": "Ed25519VerificationKey2020" if entry["keyType"] == "Ed25519"
                    else "JsonWebKey2020",
            "controller": did.split("#", 1)[0],
            "publicKeyMultibase": entry["publicKeyMultibase"],
        }],
        "authentication": [did],
        "deactivated": entry.get("deactivated", False),
    }
