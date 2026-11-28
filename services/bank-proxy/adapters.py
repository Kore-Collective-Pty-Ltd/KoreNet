"""Adapter registry — the absorption boundary.

One adapter per external integration. An adapter exists ONLY when a real
channel has been provisioned: credentials issued by the institution or its
sponsor, an endpoint registered, a contract test evidencing the far end
responds. Absent that, there is no adapter — and the proxy refuses honestly
rather than synthesizing anything.

Adapter contract:
  * status()          — honest channel posture, never claims unverified connectivity
  * submit(payload)   — carry an already-authorised instruction to the channel
  * ingest_evidence() — record externally-sourced evidence with declared origin

Provenance discipline: an adapter may return provenance=EXTERNAL_ATTESTED only
when a real round-trip with the institution produced the response. Anything
generated locally is INTERNAL_OBSERVATION. Adapters never upgrade provenance.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class ChannelAdapter:
    """Base adapter. Never fabricates. Refusals are explicit and structured."""

    channel_kind = "abstract"

    def __init__(self, bic: str) -> None:
        self.bic = bic.upper()

    def status(self) -> Dict[str, Any]:
        raise NotImplementedError

    async def submit(self, payload: Dict[str, Any], correlation_id: str) -> Dict[str, Any]:
        raise NotImplementedError

    async def ingest_evidence(self, payload: Dict[str, Any], correlation_id: str) -> Dict[str, Any]:
        raise NotImplementedError


class DserverIsoAdapter(ChannelAdapter):
    """ISO 20022 / SWIFT channel via the dserver distribution endpoint.

    The endpoint is only as real as its reachability. This adapter verifies
    transport before carrying anything and reports the truth either way.
    Credentials come from Key Vault-projected env (never inline):
      DSERVER_ENDPOINT            — e.g. https://dserver.internal/api/payments
      DSERVER_CLIENT_CERT_SECRET  — KV secret name for the mTLS client cert
    """

    channel_kind = "dserver-iso20022"

    def __init__(self, bic: str) -> None:
        super().__init__(bic)
        self.endpoint = os.environ.get("DSERVER_ENDPOINT", "")
        self.cert_secret = os.environ.get("DSERVER_CLIENT_CERT_SECRET", "")

    def _unmet(self) -> list:
        unmet = []
        if not self.endpoint:
            unmet.append("DSERVER_ENDPOINT configured")
        if not self.cert_secret:
            unmet.append("DSERVER_CLIENT_CERT_SECRET projected from Key Vault")
        return unmet

    def status(self) -> Dict[str, Any]:
        unmet = self._unmet()
        return {
            "bic": self.bic,
            "channel": self.channel_kind,
            "status": "CHANNEL_NOT_PROVISIONED" if unmet else "CONFIGURED_UNVERIFIED",
            "endpoint_configured": bool(self.endpoint),
            "provenance": "INTERNAL_OBSERVATION",
            "note": "CONFIG_UNVERIFIED means config present but no live round-trip has evidenced the far end",
            "unmetRequirements": unmet,
            "at": _utcnow(),
        }

    async def submit(self, payload: Dict[str, Any], correlation_id: str) -> Dict[str, Any]:
        unmet = self._unmet()
        if unmet:
            return {
                "outcome": "REFUSED",
                "reason": "channel not provisioned — nothing was carried anywhere",
                "unmetRequirements": unmet,
                "provenance": "INTERNAL_OBSERVATION",
                "fabricated": False,
            }
        # Live carry is implemented when the endpoint verifiably answers.
        # Until then: refuse honestly. NEVER return a fabricated acceptance.
        return {
            "outcome": "REFUSED",
            "reason": "endpoint configured but live carry not yet evidenced — refusing rather than simulating",
            "provenance": "INTERNAL_OBSERVATION",
            "fabricated": False,
        }

    async def ingest_evidence(self, payload: Dict[str, Any], correlation_id: str) -> Dict[str, Any]:
        return {
            "outcome": "EVIDENCE_RECORDED",
            "provenance": payload.get("declaredOrigin", "UNDECLARED"),
            "note": "evidence recorded with declared origin only — no provenance upgrade",
            "fabricated": False,
        }


class StatementExportAdapter(ChannelAdapter):
    """Account-holder statement export channel — needs zero bank cooperation.

    The account holder exports statements from their own internet banking
    (CSV/PDF/camt.053) and the export is submitted as evidence. The provenance
    is exactly what it is: a bank-generated document obtained by the account
    holder. It never claims more than that.
    """

    channel_kind = "statement-export"

    def status(self) -> Dict[str, Any]:
        return {
            "bic": self.bic,
            "channel": self.channel_kind,
            "status": "AVAILABLE",
            "provenance": "BANK_DOCUMENT_HOLDER_OBTAINED",
            "note": "manual export ingestion — evidence strength is the bank-generated document itself",
            "at": _utcnow(),
        }

    async def submit(self, payload: Dict[str, Any], correlation_id: str) -> Dict[str, Any]:
        return {
            "outcome": "REFUSED",
            "reason": "statement-export is a read-only evidence channel — it cannot carry payment instructions",
            "provenance": "INTERNAL_OBSERVATION",
            "fabricated": False,
        }

    async def ingest_evidence(self, payload: Dict[str, Any], correlation_id: str) -> Dict[str, Any]:
        content = payload.get("content", "")
        fmt = payload.get("format", "")
        if not content or fmt not in ("csv", "camt053", "pdf-text", "ofx", "mt940"):
            return {
                "outcome": "REFUSED",
                "reason": "evidence payload incomplete",
                "unmetRequirements": ["content", "format in csv/camt053/pdf-text/ofx/mt940"],
                "provenance": "INTERNAL_OBSERVATION",
                "fabricated": False,
            }
        return {
            "outcome": "EVIDENCE_RECORDED",
            "channel": self.channel_kind,
            "provenance": "BANK_DOCUMENT_HOLDER_OBTAINED",
            "evidenceFormat": fmt,
            "evidenceBytes": len(content),
            "note": "parse + reconciliation matching is performed downstream by the recon pipeline",
            "fabricated": False,
        }


class AdapterRegistry:
    """Resolution of institution → adapter. Absence of an adapter is first-class truth."""

    def __init__(self) -> None:
        # Channel bindings: which adapter kind serves which institution.
        # An entry here is a declaration of intent, NOT evidence of connectivity —
        # each adapter reports its own honest provisioning state.
        self._bindings: Dict[str, str] = {}
        raw = os.environ.get("PROXY_CHANNEL_BINDINGS", "")
        if raw:
            try:
                self._bindings = {k.upper(): v for k, v in json.loads(raw).items()}
            except json.JSONDecodeError:
                pass

    def resolve(self, bic: str) -> Optional[ChannelAdapter]:
        bic = bic.upper()
        kind = self._bindings.get(bic)
        if kind is None:
            return None
        if kind == "dserver-iso20022":
            return DserverIsoAdapter(bic)
        if kind == "statement-export":
            return StatementExportAdapter(bic)
        return None

    def registered_channels(self) -> Dict[str, str]:
        return dict(self._bindings)
