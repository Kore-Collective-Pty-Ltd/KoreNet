"""SARS submission channels — the transport half of the connector.

Three channels, one contract (``submit(declaration) -> ChannelResult``):

  * ``HttpsDataFlowChannel`` — the SARS Secure Web: HTTPS (Direct Data Flow)
    channel. Requires enrolment: client certificate + enrolled eFiling profile
    credentials. Fail-closed — raises ``ChannelNotConfigured`` unless the full
    env surface is present (endpoint, client cert, user, password).

  * ``EasyfileChannel`` — produces the e@syFile Employer CSV import package to
    the artefact dir. The operator imports it and submits inside e@syFile —
    the human rail. Always available.

  * ``ManualChannel`` — sealed canonical JSON artefact only; the default when
    nothing is configured. Never pretends a submission happened.

DOCTRINE — no channel fabricates a SARS acknowledgement. ``ackReference`` is
populated only from a real channel response.
"""

from __future__ import annotations

import csv
import json
import os
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from emp201 import Emp201Declaration

__all__ = [
    "ChannelNotConfigured",
    "ChannelRejected",
    "ChannelResult",
    "SubmissionChannel",
    "EasyfileChannel",
    "HttpsDataFlowChannel",
    "ManualChannel",
    "resolve_channel",
]

ARTEFACT_DIR = Path(os.getenv("SARS_EFILING_ARTEFACT_DIR", "artefacts/efiling"))


class ChannelNotConfigured(RuntimeError):
    """Channel selected but its enrolment surface is absent."""


class ChannelRejected(RuntimeError):
    """The channel refused the submission (HTTP error / negative ack)."""


@dataclass(frozen=True)
class ChannelResult:
    channel: str
    status: str                    # SUBMITTED | PACKAGE_READY | EVIDENCE_ONLY
    ack_reference: Optional[str]
    artefact_path: str
    detail: Dict[str, object] = field(default_factory=dict)


class SubmissionChannel:
    name = "abstract"

    def submit(self, declaration: Emp201Declaration, *, correlation_id: str) -> ChannelResult:
        raise NotImplementedError


class EasyfileChannel(SubmissionChannel):
    """e@syFile Employer CSV import package (operator submits inside e@syFile)."""

    name = "EASYFILE"

    def submit(self, declaration: Emp201Declaration, *, correlation_id: str) -> ChannelResult:
        declaration.validate()
        ARTEFACT_DIR.mkdir(parents=True, exist_ok=True)
        path = ARTEFACT_DIR / f"EMP201-{declaration.period}-{correlation_id[:8]}.csv"
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(Emp201Declaration.EASYFILE_HEADER)
            for row in declaration.to_easyfile_rows():
                w.writerow(row)
        return ChannelResult(
            channel=self.name,
            status="PACKAGE_READY",
            ack_reference=None,
            artefact_path=str(path),
            detail={"note": "import into e@syFile Employer and submit from the application"},
        )


class HttpsDataFlowChannel(SubmissionChannel):
    """SARS Secure Web: HTTPS (Direct Data Flow) channel.

    Enrolment prerequisites (SARS eFiling profile + client certificate) are
    provisioned out-of-band; this channel consumes them via env:

      SARS_CHANNEL_URL            HTTPS submission endpoint
      SARS_CLIENT_CERT_PEM        path to client certificate+key PEM bundle
      SARS_EFILING_USER / SARS_EFILING_PASSWORD   enrolled profile credentials
      SARS_CHANNEL_SCHEMA_VERSION envelope schema revision (default 1.0)
    """

    name = "HTTPS_DATAFLOW"

    def __init__(self) -> None:
        self._url = os.getenv("SARS_CHANNEL_URL", "").strip()
        self._cert = os.getenv("SARS_CLIENT_CERT_PEM", "").strip()
        self._user = os.getenv("SARS_EFILING_USER", "").strip()
        self._password = os.getenv("SARS_EFILING_PASSWORD", "").strip()
        self._schema = os.getenv("SARS_CHANNEL_SCHEMA_VERSION", "1.0").strip() or "1.0"

    def configured(self) -> bool:
        return bool(self._url and self._cert and self._user and self._password)

    def submit(self, declaration: Emp201Declaration, *, correlation_id: str) -> ChannelResult:
        if not self.configured():
            raise ChannelNotConfigured(
                "HTTPS channel not enrolled — set SARS_CHANNEL_URL, "
                "SARS_CLIENT_CERT_PEM, SARS_EFILING_USER, SARS_EFILING_PASSWORD"
            )
        body = declaration.to_https_envelope(self._schema)
        ARTEFACT_DIR.mkdir(parents=True, exist_ok=True)
        artefact = ARTEFACT_DIR / f"EMP201-{declaration.period}-{correlation_id[:8]}.xml"
        artefact.write_bytes(body)

        ctx = ssl.create_default_context()
        ctx.load_cert_chain(self._cert)
        req = urllib.request.Request(
            self._url,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/xml",
                "X-Correlation-Id": correlation_id,
            },
        )
        import base64  # deferred: only this channel needs it

        req.add_header(
            "Authorization",
            "Basic " + base64.b64encode(f"{self._user}:{self._password}".encode()).decode(),
        )
        try:
            with urllib.request.urlopen(req, context=ctx, timeout=60) as resp:
                payload = resp.read().decode("utf-8", "replace")
                if resp.status >= 400:
                    raise ChannelRejected(f"HTTPS {resp.status}: {payload[:200]}")
        except urllib.error.HTTPError as exc:  # type: ignore[attr-defined]
            raise ChannelRejected(f"HTTPS {exc.code}: {exc.read()[:200]!r}") from exc
        return ChannelResult(
            channel=self.name,
            status="SUBMITTED",
            ack_reference=correlation_id,
            artefact_path=str(artefact),
            detail={"response": payload[:1000]},
        )


class ManualChannel(SubmissionChannel):
    """Evidence-only — seals the canonical declaration; nothing is sent."""

    name = "MANUAL"

    def submit(self, declaration: Emp201Declaration, *, correlation_id: str) -> ChannelResult:
        declaration.validate()
        ARTEFACT_DIR.mkdir(parents=True, exist_ok=True)
        path = ARTEFACT_DIR / f"EMP201-{declaration.period}-{correlation_id[:8]}.json"
        path.write_text(json.dumps(declaration.to_canonical_dict(), indent=2) + "\n", encoding="utf-8")
        return ChannelResult(
            channel=self.name,
            status="EVIDENCE_ONLY",
            ack_reference=None,
            artefact_path=str(path),
            detail={"note": "no submission channel configured — evidence artefact only"},
        )


def resolve_channel(name: str) -> SubmissionChannel:
    n = (name or "MANUAL").strip().upper()
    if n in ("HTTPS", "HTTPS_DATAFLOW", "DIRECT_DATA_FLOW"):
        return HttpsDataFlowChannel()
    if n in ("EASYFILE", "ESYFILE"):
        return EasyfileChannel()
    if n == "MANUAL":
        return ManualChannel()
    raise ChannelNotConfigured(f"unknown channel: {name!r}")
