#!/usr/bin/env python3
"""Multi-channel Bloomberg new-security-setup notice for Kore corporate NCDs.

Kore corporate NCDs registered at Clearstream and Euroclear are not yet
discoverable via Bloomberg Terminal because Bloomberg's New Security Setup
(NSS) pipeline is separate from CSD registration -- Bloomberg ingests new
private ISINs through its data-operations mailbox and via OpenFIGI / B-PIPE,
not through the depositories' feeds. This script publishes the four Kore
corporate NCDs (KYA7A49F6703 / US1E83F97EB9 / GB85D31A0714 / USE6E5C02445)
to Bloomberg over the channels that actually reach BBG Terminal search:

1. **OpenFIGI mapping API** (``https://api.openfigi.com/v3/mapping``). Queries
   Bloomberg's public symbology for each ISIN. If the ISIN is already in
   OpenFIGI the response carries the assigned FIGI/BBGID/ticker and the
   instrument is searchable in Bloomberg right now. If not, the response is
   recorded as evidence that NSS must create the security -- which is what
   the email channel below requests.
2. **Email** via Microsoft Graph from ``acbops@korenet.cloud`` to Bloomberg's
   published data-operations mailboxes (``newsecurity@bloomberg.net``,
   ``sdes@bloomberg.net``, ``data@bloomberg.net``, ``isin@bloomberg.net``,
   ``fi@bloomberg.net``) with full instrument metadata, CCing Kore treasury,
   ops, compliance and audit.
3. **SWIFT MT199** free-format to Bloomberg Finance L.P. (BIC ``BLMXUS33``)
   via ``POST /api/v1/swift/mt199`` with LICK HMAC authentication. Included
   for audit symmetry with the depository notice flow -- Bloomberg is not a
   settlement counterparty, so the MT199 is primarily a LICK-signed record
   on the KoreNet rail rather than a routing instruction.
4. **Internal event bus** via ``POST /api/v1/eventbus/publish`` so Sentinel,
   KORS and downstream reconciliation services see the submission and start
   their Bloomberg-visibility SLA timers.

Every artefact is persisted under ``bloomberg_notifications_<timestamp>/``
with a master manifest and LICK signatures. Any channel that is unreachable
(missing Azure service principal, missing LICK key, OpenFIGI 4xx/5xx, API
ingress 403) is recorded in the manifest and does not fail the run -- the
canonical payload is still written to disk for operator replay.

Usage
-----
    KORE_LICK_HMAC_KEY=... KORENET_PROD_TOKEN=... \\
    Azure_Service_Principal='{"tenantId":"...","clientId":"...","clientSecret":"..."}' \\
    OPENFIGI_APIKEY=...   # optional, bumps rate limit \\
    python3 Scripts/notify_bloomberg_kore_corporate_ncds.py

Environment
-----------
Required for live delivery (the script still produces disk artefacts if any
of these are absent):

- ``KORE_LICK_HMAC_KEY`` -- LICK HMAC secret (base64 or raw).
- ``KORENET_PROD_TOKEN`` -- JWT bearer for ``/api/v1/swift/mt199``.
- ``Azure_Service_Principal`` -- JSON with ``tenantId``/``clientId``/``clientSecret``
  for Microsoft Graph.

Optional:

- ``OPENFIGI_APIKEY`` -- Bloomberg OpenFIGI API key. Without it the
  OpenFIGI request still goes through but on the public 25-request/minute
  rate limit.
- ``KORENET_API_URL`` (default ``https://api.korenet.cloud/api/v1``)
- ``BLOOMBERG_NOTICE_TO`` -- override Bloomberg recipient list (comma separated).
- ``KORE_NOTICE_CC`` -- override the Kore internal CC list (comma separated).
- ``NCD_MANIFEST`` -- path to the Kore corporate NCD manifest to read the
  NCDs from (default: newest ``kore_corporate_ncds_*/master_manifest.json``).
"""

from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import requests
except ImportError:  # pragma: no cover -- environment setup problem
    print("requests library not installed; run `pip install requests`", file=sys.stderr)
    sys.exit(1)

# Shared LICK / Graph / manifest helpers used by every Kore ops notifier.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kore_notice_lib import (  # noqa: E402
    API_BASE_URL,
    DEFAULT_KORE_CC,
    FROM_EMAIL,
    KORE_SENDER_ADDRESS,
    KORE_SENDER_BIC,
    KORE_SENDER_NAME,
    KORE_SENDER_REGISTRATION,
    bic_attribution,
    bic_may_originate_fin,
    graph_access_token,
    lick_sign,
    load_lick_key,
    load_ncds_from_manifest,
    send_graph_email,
    split_env_list,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_ROOT = REPO_ROOT / (
    "bloomberg_notifications_" + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
)
OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(OUTPUT_ROOT / "notify_bloomberg.log"),
    ],
)
logger = logging.getLogger("kore.bloomberg.notify")

OPENFIGI_MAPPING_URL = "https://api.openfigi.com/v3/mapping"

DEFAULT_BLOOMBERG_TO = [
    "newsecurity@bloomberg.net",
    "sdes@bloomberg.net",
    "data@bloomberg.net",
    "isin@bloomberg.net",
    "fi@bloomberg.net",
]

BLOOMBERG = {
    "code": "BLMXUS33",
    "name": "Bloomberg Finance L.P.",
    "short": "BLOOMBERG",
    "jurisdiction": "United States",
    "address": "731 Lexington Avenue, New York, NY 10022, United States",
    "to_emails": split_env_list("BLOOMBERG_NOTICE_TO", DEFAULT_BLOOMBERG_TO),
}

KORE_CC = split_env_list("KORE_NOTICE_CC", DEFAULT_KORE_CC)


# ---------------------------------------------------------------------------
# Notice payload builders
# ---------------------------------------------------------------------------


def _mt199_narrative(ncd: Dict[str, Any]) -> List[str]:
    issuer = ncd.get("issuer") or {}
    holder = ncd.get("holder") or {}
    principal = ncd.get("principal") or {}
    dates = ncd.get("dates") or {}
    clearstream = ncd.get("clearstream") or {}
    amount = principal.get("amount") or 0
    currency = principal.get("currency") or "USD"
    return [
        f"TO: {BLOOMBERG['name']}",
        f"SWIFT: {BLOOMBERG['code']}",
        f"ADDRESS: {BLOOMBERG['address']}",
        "",
        f"FROM: {KORE_SENDER_NAME}",
        f"REGISTRATION: {KORE_SENDER_REGISTRATION}",
        f"ADDRESS: {KORE_SENDER_ADDRESS}",
        f"SWIFT: {bic_attribution()}",
        "",
        "SUBJECT: NEW SECURITY SETUP REQUEST -- NEGOTIABLE CERTIFICATE OF DEPOSIT",
        "",
        f"ISIN: {ncd.get('isin')}",
        f"CORELEDGER ISIN: {ncd.get('coreledger_isin') or 'N/A'}",
        f"NCD ID: {ncd.get('ncd_id') or 'N/A'}",
        f"ISSUER: {issuer.get('legal_name') or issuer.get('company_name') or ''}",
        f"ISSUER LEI: {issuer.get('lei') or 'N/A'}",
        f"ISSUER SWIFT: {issuer.get('swift_bic') or 'N/A'}",
        f"COUNTRY: {issuer.get('country') or (ncd.get('isin') or '')[:2]}",
        f"HOLDER: {holder.get('name') or KORE_SENDER_NAME}",
        "",
        f"PRINCIPAL: {currency} {float(amount):,.2f}",
        f"ISSUE DATE: {str(dates.get('issue_date') or '')[:10]}",
        f"MATURITY DATE: {str(dates.get('maturity_date') or '')[:10]}",
        "INSTRUMENT TYPE: NEGOTIABLE CERTIFICATE OF DEPOSIT",
        "INTEREST: ZERO-COUPON",
        "CALL PROVISIONS: IMMEDIATELY CALLABLE",
        "",
        f"DEPOSIT REFERENCE: {clearstream.get('deposit_reference') or 'N/A'}",
        f"CSD REFERENCE: {clearstream.get('csd_reference') or 'N/A'}",
        f"PARTICIPANT ID: {clearstream.get('participant_id') or 'N/A'}",
        f"BLOCKCHAIN ANCHOR: {ncd.get('blockchain_anchor') or 'N/A'}",
        "",
        "PLEASE ADD THE ABOVE ISIN TO BLOOMBERG NEW SECURITY SETUP (NSS)",
        "AND ASSIGN A FIGI/BBGID SO IT IS SEARCHABLE VIA BLOOMBERG TERMINAL",
        "AND THE OPENFIGI MAPPING API.",
        "",
        "/ACK/REQUEST ACKNOWLEDGMENT",
    ]


def _email_html(ncd: Dict[str, Any]) -> str:
    issuer = ncd.get("issuer") or {}
    holder = ncd.get("holder") or {}
    principal = ncd.get("principal") or {}
    dates = ncd.get("dates") or {}
    clearstream = ncd.get("clearstream") or {}
    amount = principal.get("amount") or 0
    currency = principal.get("currency") or "USD"

    def _row(label: str, value: Any) -> str:
        return (
            f"<tr><td style='padding:4px 8px;border:1px solid #ddd;"
            f"background:#f4f6f8;'><b>{label}</b></td>"
            f"<td style='padding:4px 8px;border:1px solid #ddd;'>"
            f"{'' if value is None else value}</td></tr>"
        )

    rows = "".join(
        [
            _row("ISIN", ncd.get("isin")),
            _row("CoreLedger ISIN", ncd.get("coreledger_isin")),
            _row("NCD ID", ncd.get("ncd_id")),
            _row(
                "Issuer",
                issuer.get("legal_name") or issuer.get("company_name"),
            ),
            _row("Issuer LEI", issuer.get("lei")),
            _row("Issuer SWIFT", issuer.get("swift_bic")),
            _row("Country", issuer.get("country") or (ncd.get("isin") or "")[:2]),
            _row("Holder", holder.get("name") or KORE_SENDER_NAME),
            _row("Principal", f"{currency} {float(amount):,.2f}"),
            _row("Issue Date", str(dates.get("issue_date") or "")[:10]),
            _row("Maturity Date", str(dates.get("maturity_date") or "")[:10]),
            _row("Instrument Type", "Negotiable Certificate of Deposit (zero-coupon)"),
            _row("Call Provisions", "Immediately callable"),
            _row(
                "Clearstream Deposit Ref",
                clearstream.get("deposit_reference"),
            ),
            _row("Clearstream CSD Ref", clearstream.get("csd_reference")),
            _row("Clearstream Participant", clearstream.get("participant_id")),
            _row("Blockchain Anchor", ncd.get("blockchain_anchor")),
        ]
    )
    return f"""<html><body style='font-family:Segoe UI,Arial,sans-serif;color:#222;'>
<h2 style='color:#0b3d91;margin:0 0 8px;'>Bloomberg New Security Setup Request -- Negotiable Certificate of Deposit</h2>
<p>To: Bloomberg Finance L.P. Data Operations (SWIFT {BLOOMBERG['code']})<br/>
From: {KORE_SENDER_NAME} (Reg {KORE_SENDER_REGISTRATION}); BIC {bic_attribution()}</p>
<p>Please set up the ISIN below in Bloomberg New Security Setup (NSS) and
assign a FIGI / BBGID so the instrument is searchable via Bloomberg
Terminal, the OpenFIGI mapping API and Bloomberg Data License / B-PIPE
feeds. The instrument is already registered at Clearstream Banking S.A.
(CEDELULLXXX) and Euroclear Bank SA/NV (MGTCBEBEECL); this request
completes the information-vendor leg.</p>
<table style='border-collapse:collapse;font-size:13px;'>{rows}</table>
<p style='margin-top:12px;font-size:12px;color:#555;'>
This notice is LICK-signed and audit-anchored under the KoreNet ecosystem
(Sentinel / GBCC / KORS). A parallel OpenFIGI mapping request has been
submitted for the same ISIN. Please respond to {FROM_EMAIL} or reply-all
to confirm receipt and NSS status.
</p>
</body></html>"""


# ---------------------------------------------------------------------------
# Channel senders
# ---------------------------------------------------------------------------


def _send_mt199(ncd: Dict[str, Any], jwt: Optional[str]) -> Dict[str, Any]:
    narrative = _mt199_narrative(ncd)
    message_id = (
        f"MT199-KORE-{BLOOMBERG['short']}-{ncd.get('isin')}"
        f"-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    )
    related_ref = ncd.get("ncd_id") or ncd.get("coreledger_isin") or ncd.get("isin")
    payload = {
        "MessageId": message_id,
        "RelatedReference": related_ref,
        "Narrative": narrative,
        "SenderBic": KORE_SENDER_BIC,
        "ReceiverBic": BLOOMBERG["code"],
        # Dict form matches the server-side MT199Request model
        # (SwiftModels.cs:19 -- Dictionary<string, string> AuthorizedOfficers).
        # camelize() from kore_notice_lib treats this key as opaque
        # (see OPAQUE_VALUE_KEYS) so person names are not rewritten by the
        # first-character lower-case pass.
        "AuthorizedOfficers": {
            "Bryan Wayne Maiden": "Governor",
            "General Benjii": "Chief Operations Officer",
            "Kore Society": "Sovereign DAO Cooperative",
        },
        "DigitalStamp": "",
    }

    canonical, timestamp, signature = lick_sign(payload)
    artefact_dir = OUTPUT_ROOT / BLOOMBERG["short"] / ncd["isin"]
    artefact_dir.mkdir(parents=True, exist_ok=True)
    (artefact_dir / "mt199.txt").write_text("\n".join(narrative) + "\n")
    (artefact_dir / "mt199_request.json").write_text(
        json.dumps(payload, indent=2) + "\n"
    )
    (artefact_dir / "mt199_canonical.json").write_text(canonical + "\n")

    if not bic_may_originate_fin():
        # Registered but not FIN-connected: the artefact stays on disk for
        # operator replay, but nothing goes onto a rail we are not on.
        return {
            "channel": "mt199",
            "delivered": False,
            "reason": "sender_bic_not_fin_connected",
            "message_id": message_id,
            "artefact_dir": str(artefact_dir),
        }

    if not signature:
        return {
            "channel": "mt199",
            "delivered": False,
            "reason": "missing_lick_hmac_key",
            "message_id": message_id,
            "artefact_dir": str(artefact_dir),
        }

    headers = {
        "Content-Type": "application/json",
        "x-lick-sig": signature,
        "x-lick-ts": timestamp,
    }
    if jwt:
        headers["Authorization"] = f"Bearer {jwt}"

    try:
        resp = requests.post(
            f"{API_BASE_URL}/swift/mt199",
            data=canonical,
            headers=headers,
            timeout=60,
        )
        (artefact_dir / "mt199_response.json").write_text(
            json.dumps(
                {"status_code": resp.status_code, "body": resp.text[:4000]},
                indent=2,
            )
            + "\n"
        )
        return {
            "channel": "mt199",
            "delivered": resp.status_code in (200, 201, 202),
            "status_code": resp.status_code,
            "message_id": message_id,
            "artefact_dir": str(artefact_dir),
        }
    except Exception as exc:
        return {
            "channel": "mt199",
            "delivered": False,
            "reason": "api_unreachable",
            "error": str(exc),
            "message_id": message_id,
            "artefact_dir": str(artefact_dir),
        }


def _send_email(ncd: Dict[str, Any], graph_token: Optional[str]) -> Dict[str, Any]:
    body_html = _email_html(ncd)
    subject = (
        f"[KORE-CORP-NCD] Bloomberg NSS Request -- {ncd.get('isin')} "
        f"({(ncd.get('issuer') or {}).get('legal_name') or ''})"
    )
    artefact_dir = OUTPUT_ROOT / BLOOMBERG["short"] / ncd["isin"]
    artefact_dir.mkdir(parents=True, exist_ok=True)
    (artefact_dir / "email.html").write_text(body_html)
    (artefact_dir / "email_meta.json").write_text(
        json.dumps(
            {
                "from": FROM_EMAIL,
                "to": BLOOMBERG["to_emails"],
                "cc": KORE_CC,
                "subject": subject,
            },
            indent=2,
        )
        + "\n"
    )
    if not graph_token:
        return {
            "channel": "email",
            "delivered": False,
            "reason": "missing_azure_service_principal",
            "artefact_dir": str(artefact_dir),
        }

    try:
        result = send_graph_email(
            graph_token,
            subject=subject,
            body_html=body_html,
            to=BLOOMBERG["to_emails"],
            cc=KORE_CC,
        )
        (artefact_dir / "email_response.json").write_text(
            json.dumps(result, indent=2) + "\n"
        )
        return {
            "channel": "email",
            "delivered": result["status_code"] in (200, 202),
            "status_code": result["status_code"],
            "artefact_dir": str(artefact_dir),
        }
    except Exception as exc:
        return {
            "channel": "email",
            "delivered": False,
            "reason": "graph_unreachable",
            "error": str(exc),
            "artefact_dir": str(artefact_dir),
        }


def _query_openfigi(ncd: Dict[str, Any]) -> Dict[str, Any]:
    isin = ncd.get("isin")
    artefact_dir = OUTPUT_ROOT / BLOOMBERG["short"] / isin
    artefact_dir.mkdir(parents=True, exist_ok=True)

    body = [{"idType": "ID_ISIN", "idValue": isin}]
    (artefact_dir / "figi_request.json").write_text(json.dumps(body, indent=2) + "\n")

    headers = {"Content-Type": "application/json"}
    api_key = os.getenv("OPENFIGI_APIKEY")
    if api_key:
        headers["X-OPENFIGI-APIKEY"] = api_key

    try:
        resp = requests.post(
            OPENFIGI_MAPPING_URL, json=body, headers=headers, timeout=30
        )
        text = resp.text
        parsed: Any
        try:
            parsed = resp.json()
        except ValueError:
            parsed = None
        (artefact_dir / "figi_response.json").write_text(
            json.dumps(
                {
                    "status_code": resp.status_code,
                    "body": parsed if parsed is not None else text[:4000],
                },
                indent=2,
            )
            + "\n"
        )

        figi_data: List[Dict[str, Any]] = []
        warning: Optional[str] = None
        if isinstance(parsed, list) and parsed:
            first = parsed[0]
            if isinstance(first, dict):
                if "data" in first and isinstance(first["data"], list):
                    figi_data = first["data"]
                elif "warning" in first:
                    warning = first.get("warning")
                elif "error" in first:
                    warning = first.get("error")

        return {
            "channel": "openfigi",
            "delivered": resp.status_code == 200,
            "searchable": bool(figi_data),
            "warning": warning,
            "status_code": resp.status_code,
            "figi_count": len(figi_data),
            "figi_data": figi_data,
            "artefact_dir": str(artefact_dir),
        }
    except Exception as exc:
        return {
            "channel": "openfigi",
            "delivered": False,
            "searchable": False,
            "reason": "openfigi_unreachable",
            "error": str(exc),
            "artefact_dir": str(artefact_dir),
        }


def _publish_event(
    ncd: Dict[str, Any],
    mt199_result: Dict[str, Any],
    figi_result: Dict[str, Any],
) -> Dict[str, Any]:
    issuer = ncd.get("issuer") or {}
    principal = ncd.get("principal") or {}
    clearstream = ncd.get("clearstream") or {}
    event = {
        "EventType": "ncd.bloomberg.new_security_setup",
        "Source": "kore-corporate-ncd-orchestrator",
        "Severity": "INFO",
        "Timestamp": datetime.now(timezone.utc).isoformat(),
        "CorrelationId": mt199_result.get("message_id"),
        "Payload": {
            "Vendor": {
                "Code": BLOOMBERG["code"],
                "Name": BLOOMBERG["name"],
                "Short": BLOOMBERG["short"],
            },
            "Isin": ncd.get("isin"),
            "CoreledgerIsin": ncd.get("coreledger_isin"),
            "NcdId": ncd.get("ncd_id"),
            "Issuer": {
                "LegalName": issuer.get("legal_name"),
                "Lei": issuer.get("lei"),
                "Swift": issuer.get("swift_bic"),
                "Country": issuer.get("country") or (ncd.get("isin") or "")[:2],
            },
            "Principal": {
                "Amount": float(principal.get("amount") or 0),
                "Currency": principal.get("currency") or "USD",
            },
            "Clearstream": {
                "DepositReference": clearstream.get("deposit_reference"),
                "CsdReference": clearstream.get("csd_reference"),
                "ParticipantId": clearstream.get("participant_id"),
                "Status": clearstream.get("status"),
            },
            "BlockchainAnchor": ncd.get("blockchain_anchor"),
            "Mt199": {
                "Delivered": mt199_result.get("delivered"),
                "StatusCode": mt199_result.get("status_code"),
                "MessageId": mt199_result.get("message_id"),
            },
            "OpenFigi": {
                "Delivered": figi_result.get("delivered"),
                "Searchable": figi_result.get("searchable"),
                "StatusCode": figi_result.get("status_code"),
                "FigiCount": figi_result.get("figi_count"),
            },
        },
    }
    canonical, timestamp, signature = lick_sign(event)
    artefact_dir = OUTPUT_ROOT / BLOOMBERG["short"] / ncd["isin"]
    artefact_dir.mkdir(parents=True, exist_ok=True)
    (artefact_dir / "event.json").write_text(canonical + "\n")

    if not signature:
        return {
            "channel": "eventbus",
            "delivered": False,
            "reason": "missing_lick_hmac_key",
            "artefact_dir": str(artefact_dir),
        }

    headers = {
        "Content-Type": "application/json",
        "x-lick-sig": signature,
        "x-lick-ts": timestamp,
    }
    try:
        resp = requests.post(
            f"{API_BASE_URL}/eventbus/publish",
            data=canonical,
            headers=headers,
            timeout=30,
        )
        (artefact_dir / "event_response.json").write_text(
            json.dumps(
                {"status_code": resp.status_code, "body": resp.text[:2000]},
                indent=2,
            )
            + "\n"
        )
        return {
            "channel": "eventbus",
            "delivered": resp.status_code in (200, 201, 202),
            "status_code": resp.status_code,
            "artefact_dir": str(artefact_dir),
        }
    except Exception as exc:
        return {
            "channel": "eventbus",
            "delivered": False,
            "reason": "api_unreachable",
            "error": str(exc),
            "artefact_dir": str(artefact_dir),
        }


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def main() -> int:
    logger.info("=" * 80)
    logger.info("KORE BLOOMBERG NSS NOTIFICATION ORCHESTRATOR")
    logger.info("Output: %s", OUTPUT_ROOT)
    logger.info("=" * 80)

    ncds = load_ncds_from_manifest(REPO_ROOT, logger)
    logger.info("Loaded %d NCDs", len(ncds))

    jwt = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    graph_token = graph_access_token(logger)
    if not load_lick_key():
        logger.warning(
            "KORE_LICK_HMAC_KEY not set -- MT199/event-bus channels will be written "
            "to disk only (no live transmission)."
        )
    if not jwt:
        logger.warning(
            "KORENET_PROD_TOKEN not set -- MT199 requests will rely on LICK auth only."
        )
    if not graph_token:
        logger.warning(
            "Microsoft Graph token unavailable -- email channel will be written to "
            "disk only (no live transmission)."
        )
    if not os.getenv("OPENFIGI_APIKEY"):
        logger.info(
            "OPENFIGI_APIKEY not set -- using the public OpenFIGI rate limit "
            "(25 req/min)."
        )

    run_id = (
        f"KORE-BBG-NSS-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        f"-{uuid.uuid4().hex[:6].upper()}"
    )
    results: List[Dict[str, Any]] = []
    logger.info("-- Vendor: %s (%s)", BLOOMBERG["name"], BLOOMBERG["code"])
    for ncd in ncds:
        isin = ncd.get("isin")
        if not isin:
            continue
        logger.info(
            "   ISIN %s (%s)", isin, (ncd.get("issuer") or {}).get("legal_name")
        )
        figi_result = _query_openfigi(ncd)
        mt199_result = _send_mt199(ncd, jwt)
        email_result = _send_email(ncd, graph_token)
        event_result = _publish_event(ncd, mt199_result, figi_result)
        results.append(
            {
                "vendor": BLOOMBERG["code"],
                "isin": isin,
                "issuer": (ncd.get("issuer") or {}).get("legal_name"),
                "openfigi": figi_result,
                "mt199": mt199_result,
                "email": email_result,
                "event": event_result,
            }
        )

    manifest = {
        "run_id": run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "output_dir": str(OUTPUT_ROOT),
        "api_base_url": API_BASE_URL,
        "openfigi_url": OPENFIGI_MAPPING_URL,
        "sender": {
            "name": KORE_SENDER_NAME,
            "registration": KORE_SENDER_REGISTRATION,
            "swift_bic": KORE_SENDER_BIC,
            "from_email": FROM_EMAIL,
        },
        "vendor": BLOOMBERG,
        "kore_cc": KORE_CC,
        "ncd_count": len(ncds),
        "isins": [n.get("isin") for n in ncds],
        "results": results,
        "summary": {
            "openfigi_delivered": sum(
                1 for r in results if r["openfigi"].get("delivered")
            ),
            "openfigi_already_searchable": sum(
                1 for r in results if r["openfigi"].get("searchable")
            ),
            "mt199_delivered": sum(1 for r in results if r["mt199"].get("delivered")),
            "email_delivered": sum(1 for r in results if r["email"].get("delivered")),
            "event_delivered": sum(1 for r in results if r["event"].get("delivered")),
            "total_channels": len(results) * 4,
        },
    }
    (OUTPUT_ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    logger.info("=" * 80)
    logger.info(
        "DELIVERY SUMMARY -- OpenFIGI: %d/%d (searchable: %d)  MT199: %d/%d  "
        "email: %d/%d  event-bus: %d/%d",
        manifest["summary"]["openfigi_delivered"],
        len(results),
        manifest["summary"]["openfigi_already_searchable"],
        manifest["summary"]["mt199_delivered"],
        len(results),
        manifest["summary"]["email_delivered"],
        len(results),
        manifest["summary"]["event_delivered"],
        len(results),
    )
    logger.info("Manifest: %s", OUTPUT_ROOT / "manifest.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
