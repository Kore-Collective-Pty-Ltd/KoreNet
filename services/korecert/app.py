"""korecert — KoreNet Certification & Verification service.

A thin, fail-closed HTTP surface over ``certification_engine.CertificationEngine``
(services/shared). It issues signed internal certificates, exposes a public
verification endpoint (``GET /certificate/{id}``) that makes the credential's
``verifiable`` claim genuinely true, renders a human-readable certificate view,
and supports revocation.

It asserts nothing external: a credential is ``VERIFIED`` only when it was issued
through this service, its signature still matches, and it has not been revoked.

Every authoritative action emits a structured event to stdout
(NO_EVENT_NO_ACTION); production wiring forwards these to Azure Service Bus.
Doctrine violations return an explicit error (NO_SILENT_FAILURES).
"""

from __future__ import annotations

import html
import json
import logging
import os
import sys
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "shared")
)

from certification_engine import (  # noqa: E402
    CertificateExists,
    CertificationEngine,
    CertificationError,
    IssuanceError,
)

VERSION = "1.0.0"
SERVICE = "korecert"

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)


def _emit(event: Dict[str, Any]) -> None:
    _log.info(json.dumps(event))


# ------------------------------------------------------------- Service Bus (opt)
_SB_FQDN = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
_SB_TOPIC = os.getenv("KORECERT_EVENT_TOPIC", "korenet-certification-events").strip()
_sb_sender = None


def _init_bus() -> None:
    global _sb_sender
    if not _SB_FQDN:
        return
    try:
        from azure.identity import DefaultAzureCredential
        from azure.servicebus import ServiceBusClient

        client = ServiceBusClient(_SB_FQDN, DefaultAzureCredential())
        _sb_sender = client.get_topic_sender(topic_name=_SB_TOPIC)
    except Exception as exc:  # bus is optional; never block startup
        _emit(
            {
                "korenet_event": {
                    "eventType": "korecert.bus.unavailable",
                    "reason": str(exc),
                },
                "service": SERVICE,
            }
        )


def _event_sink(event: Dict[str, Any]) -> None:
    _emit(event)
    if _sb_sender is not None:
        try:
            from azure.servicebus import ServiceBusMessage

            _sb_sender.send_messages(ServiceBusMessage(json.dumps(event)))
        except Exception as exc:  # do not lose the audit event silently
            _emit(
                {
                    "korenet_event": {
                        "eventType": "korecert.bus.publish_failed",
                        "reason": str(exc),
                    },
                    "service": SERVICE,
                }
            )


_engine = CertificationEngine(event_sink=_event_sink)

app = FastAPI(title="KoreNet Certification & Verification", version=VERSION)


# --------------------------------------------------------------------- schemas
class IssueRequest(BaseModel):
    recipient: Dict[str, Any] = Field(..., description="name + koreId required")
    issuer: Dict[str, Any] = Field(..., description="company required")
    certification: Dict[str, Any] = Field(..., description="title + level required")
    financialMetadata: Optional[Dict[str, Any]] = None
    requestedBy: str = Field(..., description="issuing operator / agent identity")
    certificateId: Optional[str] = None
    correlationId: Optional[str] = None


class RevokeRequest(BaseModel):
    reason: str
    requestedBy: str


# ----------------------------------------------------------------------- health
@app.get("/health")
def health() -> Dict[str, Any]:
    return {"service": SERVICE, "version": VERSION, "status": "ok"}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    # Fail-closed readiness: without a signing key the service cannot issue
    # verifiable credentials, so it is NOT ready.
    if not _engine.can_sign:
        raise HTTPException(
            status_code=503,
            detail="no signing key configured (KORECERT_SIGNING_KEY) — not ready",
        )
    return {"service": SERVICE, "ready": True}


# ------------------------------------------------------------------------ issue
@app.post("/api/v1/certificates/issue")
def issue_certificate(req: IssueRequest) -> Dict[str, Any]:
    try:
        return _engine.issue(
            recipient=req.recipient,
            issuer=req.issuer,
            certification=req.certification,
            financial_metadata=req.financialMetadata,
            requested_by=req.requestedBy,
            certificate_id=req.certificateId,
            correlation_id=req.correlationId,
        )
    except CertificateExists as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except IssuanceError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except CertificationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ----------------------------------------------------------------------- verify
@app.get("/certificate/{certificate_id}")
def verify_certificate(certificate_id: str) -> Dict[str, Any]:
    """Public verification endpoint — the backing of ``verifiable: true``."""
    result = _engine.verify(certificate_id)
    if result["status"] == "NOT_FOUND":
        raise HTTPException(status_code=404, detail=result)
    return result


@app.get("/api/v1/certificates/{certificate_id}")
def get_certificate(certificate_id: str) -> Dict[str, Any]:
    record = _engine.get(certificate_id)
    if record is None:
        raise HTTPException(status_code=404, detail="certificate not found")
    return record


# ----------------------------------------------------------------------- revoke
@app.post("/api/v1/certificates/{certificate_id}/revoke")
def revoke_certificate(certificate_id: str, req: RevokeRequest) -> Dict[str, Any]:
    try:
        return _engine.revoke(
            certificate_id, reason=req.reason, requested_by=req.requestedBy
        )
    except CertificationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ------------------------------------------------------------------- render view
@app.get("/certificate/{certificate_id}/view", response_class=HTMLResponse)
def render_certificate(certificate_id: str) -> HTMLResponse:
    result = _engine.verify(certificate_id)
    if result["status"] == "NOT_FOUND":
        raise HTTPException(status_code=404, detail="certificate not found")
    return HTMLResponse(_render_html(result))


def _render_html(v: Dict[str, Any]) -> str:
    def esc(x: Any) -> str:
        return html.escape(str(x))

    status = v.get("status", "")
    verified = status == "VERIFIED"
    badge_color = (
        "#0a6b2b" if verified else ("#b8860b" if status == "REVOKED" else "#8b0000")
    )
    cert = v.get("certification", {})
    recip = v.get("recipient", {})
    iss = v.get("issuer", {})
    ver = v.get("verification", {})
    url = esc(ver.get("verificationUrl", ""))
    sig = esc(ver.get("signature", ""))[:32]
    rows = [
        ("Recipient", recip.get("name", "")),
        ("KoreID", recip.get("koreId", "")),
        ("Certification", cert.get("title", "")),
        ("Level", cert.get("level", "")),
        ("Issued", cert.get("issuedDate", v.get("issuedAtUtc", ""))),
        ("Issuer", f"{iss.get('company', '')} — {iss.get('department', '')}"),
        ("Certificate ID", v.get("certificateId", "")),
        ("Signature (HMAC-SHA256)", sig + "…"),
    ]
    body = "".join(
        f"<tr><td class='l'>{esc(k)}</td><td class='v'>{esc(val)}</td></tr>"
        for k, val in rows
    )
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>KoreNet Certificate {esc(v.get('certificateId',''))}</title>
<style>
body{{font-family:Helvetica,Arial,sans-serif;background:#f4f6fb;margin:0;padding:40px}}
.card{{max-width:720px;margin:0 auto;background:#fff;border:1px solid #dde3ee;
border-radius:12px;overflow:hidden;box-shadow:0 6px 24px rgba(20,40,90,.08)}}
.hd{{background:#0f2c8c;color:#fff;padding:22px 28px}}
.hd h1{{margin:0;font-size:20px}} .hd p{{margin:4px 0 0;color:#c9d4ff;font-size:13px}}
.badge{{display:inline-block;padding:5px 12px;border-radius:20px;color:#fff;
font-weight:bold;font-size:13px;background:{badge_color}}}
table{{width:100%;border-collapse:collapse}} td{{padding:10px 28px;border-bottom:1px solid #eef1f7;font-size:14px}}
td.l{{color:#516089;font-weight:bold;width:38%}} td.v{{color:#111}}
.ft{{padding:16px 28px;font-size:12px;color:#8a93ab}}
a{{color:#0f2c8c}}
</style></head><body>
<div class="card">
  <div class="hd"><h1>KoreNet — Certificate of Certification</h1>
  <p>Enterprise Compliance &amp; Systems Architecture</p></div>
  <div style="padding:16px 28px"><span class="badge">{esc(status)}</span></div>
  <table>{body}</table>
  <div class="ft">Verify at <a href="{url}">{url}</a> · This certificate attests
  issuance by KoreNet and current validity only; it makes no external
  accreditation claim.</div>
</div></body></html>"""


@app.on_event("startup")
def _on_startup() -> None:
    _init_bus()
    _emit(
        {
            "korenet_event": {
                "eventType": "korecert.started",
                "canSign": _engine.can_sign,
                "version": VERSION,
            },
            "service": SERVICE,
        }
    )
