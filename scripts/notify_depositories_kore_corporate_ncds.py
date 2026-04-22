#!/usr/bin/env python3
"""Multi-channel depository registration notice for Kore corporate NCDs.

Delivers an ISIN-registration notice for each of the four Kore corporate NCDs
(KYA7A49F6703 / US1E83F97EB9 / GB85D31A0714 / USE6E5C02445) to **both**
Clearstream Banking S.A. (CEDELULLXXX) and Euroclear Bank SA/NV (MGTCBEBEECL)
over three parallel channels:

1. **SWIFT MT199** free-format message via ``POST /api/v1/swift/mt199`` with
   LICK HMAC authentication, so the depository receives the notice on the
   same rail they use to send operational traffic.
2. **Email** to the depository's published CSD-services mailbox via the
   Microsoft Graph API from ``acbops@korenet.cloud``, CCing Kore treasury,
   ops, compliance and audit.
3. **Internal event bus** publication via ``POST /api/v1/eventbus/publish``
   so Sentinel, KORS and downstream reconciliation services see the notice
   and start their SLA timers.

Every artefact (MT199 text, email HTML, event payload, API responses) is
persisted under ``depository_notifications_<timestamp>/`` with a master
manifest and LICK signatures. Any channel that is unreachable (missing
Azure service principal, missing LICK key, API 5xx) is recorded in the
manifest and does not fail the run — the canonical payload is still
written to disk for operator replay.

Usage
-----
    KORE_LICK_HMAC_KEY=... KORENET_PROD_TOKEN=... \\
    Azure_Service_Principal='{"tenantId":"...","clientId":"...","clientSecret":"..."}' \\
    python3 scripts/notify_depositories_kore_corporate_ncds.py

Environment
-----------
Required for live delivery (the script still produces disk artefacts if any
of these are absent):

- ``KORE_LICK_HMAC_KEY`` -- LICK HMAC secret (base64 or raw).
- ``KORENET_PROD_TOKEN`` -- JWT bearer for ``/api/v1/swift/mt199``.
- ``Azure_Service_Principal`` -- JSON with ``tenantId``/``clientId``/``clientSecret``
  for Microsoft Graph.

Optional:

- ``KORENET_API_URL`` (default ``https://api.korenet.cloud/api/v1``)
- ``CLEARSTREAM_NOTICE_TO`` / ``EUROCLEAR_NOTICE_TO`` -- override recipient
  lists (comma separated).
- ``KORE_NOTICE_CC`` -- override the Kore internal CC list (comma separated).
- ``NCD_MANIFEST`` -- path to the Kore corporate NCD manifest to read the
  NCDs from (default: newest ``kore_corporate_ncds_*/master_manifest.json``).
"""
from __future__ import annotations

import base64
import glob
import hashlib
import hmac
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import requests
except ImportError:  # pragma: no cover -- environment setup problem
    print("requests library not installed; run `pip install requests`", file=sys.stderr)
    sys.exit(1)

REPO_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_ROOT = REPO_ROOT / (
    "depository_notifications_" + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
)
OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(OUTPUT_ROOT / "notify_depositories.log"),
    ],
)
logger = logging.getLogger("kore.depository.notify")

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
KORE_SENDER_BIC = os.getenv("KORE_SENDER_BIC", "KORENETVXXX")
KORE_SENDER_NAME = "Kore Collective Pty Ltd"
KORE_SENDER_ADDRESS = (
    "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa"
)
KORE_SENDER_REGISTRATION = "2020/118214/07"
FROM_EMAIL = os.getenv("KORE_OPS_FROM_EMAIL", "acbops@korenet.cloud")

DEFAULT_KORE_CC = [
    "treasury@korenet.cloud",
    "ops@korenet.cloud",
    "compliance@korenet.cloud",
    "audit@korenet.cloud",
    "bryan@korecollective.co.za",
]

DEFAULT_CLEARSTREAM_TO = [
    "csd-services@clearstream.com",
    "issuance-cbl@clearstream.com",
    "info@clearstream.com",
]
DEFAULT_EUROCLEAR_TO = [
    "csdservices@euroclear.com",
    "client.service@euroclear.com",
    "info@euroclear.com",
]


def _split_env_list(name: str, default: List[str]) -> List[str]:
    raw = os.getenv(name)
    if not raw:
        return list(default)
    return [x.strip() for x in raw.split(",") if x.strip()]


DEPOSITORIES: List[Dict[str, Any]] = [
    {
        "code": "CEDELULLXXX",
        "name": "Clearstream Banking S.A.",
        "short": "CLEARSTREAM",
        "jurisdiction": "Luxembourg",
        "address": "42 Avenue JF Kennedy, L-1855 Luxembourg, Grand Duchy of Luxembourg",
        "to_emails": _split_env_list("CLEARSTREAM_NOTICE_TO", DEFAULT_CLEARSTREAM_TO),
    },
    {
        "code": "MGTCBEBEECL",
        "name": "Euroclear Bank SA/NV",
        "short": "EUROCLEAR",
        "jurisdiction": "Belgium",
        "address": "1 Boulevard du Roi Albert II, B-1210 Brussels, Belgium",
        "to_emails": _split_env_list("EUROCLEAR_NOTICE_TO", DEFAULT_EUROCLEAR_TO),
    },
]

KORE_CC = _split_env_list("KORE_NOTICE_CC", DEFAULT_KORE_CC)


# ---------------------------------------------------------------------------
# LICK signing helpers
# ---------------------------------------------------------------------------


def _lick_key_bytes() -> Optional[bytes]:
    secret = (
        os.getenv("KORE_LICK_HMAC_KEY")
        or os.getenv("LICK_HMAC_KEY")
        or os.getenv("LICK_SECRET")
    )
    if not secret:
        return None
    try:
        return base64.b64decode(secret, validate=True)
    except Exception:
        return secret.encode("utf-8")


def _pascal_to_camel(key: str) -> str:
    if not key:
        return key
    return key[0].lower() + key[1:]


# Keys whose dict values contain *data* (person names, free-form labels,
# narrative text keyed by slot) rather than API field names. When _camelize
# encounters one of these keys, its value is carried through verbatim --
# otherwise recursion would lower-case the first letter of each person name
# in AuthorizedOfficers (e.g. "Bryan Wayne Maiden" -> "bryan Wayne Maiden"),
# corrupting the data that SwiftMessageService persists into MetadataJson
# and the audit log. The server-side MT199Request model expects
# AuthorizedOfficers as Dictionary<string, string> (SwiftModels.cs:19), so
# this preserves both the camelCase API contract and the string data.
_OPAQUE_VALUE_KEYS = frozenset({"AuthorizedOfficers", "authorizedOfficers"})


def _camelize(obj: Any, _parent_key: Optional[str] = None) -> Any:
    if isinstance(obj, dict):
        if _parent_key in _OPAQUE_VALUE_KEYS:
            # Preserve both keys (person names) and values verbatim.
            return dict(obj)
        return {_pascal_to_camel(k): _camelize(v, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_camelize(item, _parent_key) for item in obj]
    return obj


def _canonicalize(payload: Any) -> str:
    camel = _camelize(payload)
    return json.dumps(camel, separators=(",", ":"), ensure_ascii=False, sort_keys=False)


def _lick_sign(payload: Any) -> Tuple[str, str, str]:
    """Return ``(canonical, timestamp, signature_hex)`` for the payload."""
    canonical = _canonicalize(payload)
    timestamp = str(int(datetime.now(timezone.utc).timestamp()))
    key = _lick_key_bytes()
    if key is None:
        return canonical, timestamp, ""
    sig = hmac.new(key, f"{canonical}\n{timestamp}".encode("utf-8"), hashlib.sha256)
    return canonical, timestamp, sig.hexdigest()


# ---------------------------------------------------------------------------
# Microsoft Graph (email) helpers
# ---------------------------------------------------------------------------


def _graph_access_token() -> Optional[str]:
    sp_raw = os.getenv("Azure_Service_Principal")
    if not sp_raw:
        return None
    try:
        sp = json.loads(sp_raw)
    except json.JSONDecodeError:
        logger.warning(
            "Azure_Service_Principal is not valid JSON; email channel disabled"
        )
        return None
    tenant = sp.get("tenantId") or os.getenv("AZURE_TENANT_ID")
    client_id = sp.get("clientId") or os.getenv("AZURE_CLIENT_ID")
    client_secret = sp.get("clientSecret") or os.getenv("AZURE_CLIENT_SECRET")
    if not (tenant and client_id and client_secret):
        logger.warning("Azure_Service_Principal missing fields; email channel disabled")
        return None
    resp = requests.post(
        f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token",
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "https://graph.microsoft.com/.default",
            "grant_type": "client_credentials",
        },
        timeout=30,
    )
    if resp.status_code != 200:
        logger.warning(
            "Graph token request failed: %s %s", resp.status_code, resp.text[:200]
        )
        return None
    return resp.json().get("access_token")


def _send_graph_email(
    token: str, *, subject: str, body_html: str, to: List[str], cc: List[str]
) -> Dict[str, Any]:
    message = {
        "message": {
            "subject": subject,
            "body": {"contentType": "HTML", "content": body_html},
            "toRecipients": [{"emailAddress": {"address": a}} for a in to],
            "ccRecipients": [{"emailAddress": {"address": a}} for a in cc],
            "from": {"emailAddress": {"address": FROM_EMAIL}},
        },
        "saveToSentItems": True,
    }
    resp = requests.post(
        f"https://graph.microsoft.com/v1.0/users/{FROM_EMAIL}/sendMail",
        json=message,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        timeout=60,
    )
    return {
        "status_code": resp.status_code,
        "response": (resp.text[:500] if resp.text else ""),
    }


# ---------------------------------------------------------------------------
# Notice payload builders
# ---------------------------------------------------------------------------


def _load_ncds_from_manifest() -> List[Dict[str, Any]]:
    override = os.getenv("NCD_MANIFEST")
    candidates: List[Path]
    if override:
        candidates = [Path(override)]
    else:
        candidates = sorted(
            REPO_ROOT.glob("kore_corporate_ncds_*/master_manifest.json"),
            reverse=True,
        )
    if not candidates:
        raise FileNotFoundError(
            "No kore_corporate_ncds_*/master_manifest.json found; "
            "set NCD_MANIFEST or run issue_kore_corporate_ncds_500m_2_5b.py first."
        )
    manifest_path = candidates[0]
    logger.info("Loading NCDs from %s", manifest_path)
    manifest = json.loads(manifest_path.read_text())
    records: List[Dict[str, Any]] = []
    for entry in manifest.get("ncds") or []:
        record_path = entry.get("json_file")
        if record_path and Path(record_path).exists():
            records.append(json.loads(Path(record_path).read_text()))
        else:
            records.append(entry)
    return records


def _mt199_narrative(ncd: Dict[str, Any], depository: Dict[str, Any]) -> List[str]:
    issuer = ncd.get("issuer") or {}
    holder = ncd.get("holder") or {}
    principal = ncd.get("principal") or {}
    dates = ncd.get("dates") or {}
    clearstream = ncd.get("clearstream") or {}
    amount = principal.get("amount") or 0
    currency = principal.get("currency") or "USD"
    return [
        f"TO: {depository['name']}",
        f"SWIFT: {depository['code']}",
        f"ADDRESS: {depository['address']}",
        "",
        f"FROM: {KORE_SENDER_NAME}",
        f"REGISTRATION: {KORE_SENDER_REGISTRATION}",
        f"ADDRESS: {KORE_SENDER_ADDRESS}",
        f"SWIFT: {KORE_SENDER_BIC}",
        "",
        "SUBJECT: ISIN REGISTRATION NOTICE -- NEGOTIABLE CERTIFICATE OF DEPOSIT",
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
        f"PLEASE REGISTER THE ABOVE ISIN IN {depository['short']} AND CONFIRM",
        "THAT IT IS RESOLVABLE VIA YOUR SECURITIES LOOKUP SERVICES.",
        "",
        "/ACK/REQUEST ACKNOWLEDGMENT",
    ]


def _email_html(ncd: Dict[str, Any], depository: Dict[str, Any]) -> str:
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
            _row("Deposit Reference", clearstream.get("deposit_reference")),
            _row("CSD Reference", clearstream.get("csd_reference")),
            _row("Participant ID", clearstream.get("participant_id")),
            _row("Blockchain Anchor", ncd.get("blockchain_anchor")),
        ]
    )
    return f"""<html><body style='font-family:Segoe UI,Arial,sans-serif;color:#222;'>
<h2 style='color:#0b3d91;margin:0 0 8px;'>ISIN Registration Notice -- Negotiable Certificate of Deposit</h2>
<p>To: {depository['name']} (SWIFT {depository['code']})<br/>
From: {KORE_SENDER_NAME} (Reg {KORE_SENDER_REGISTRATION}, SWIFT {KORE_SENDER_BIC})</p>
<p>Please register the ISIN below in {depository['short']} and confirm it is
resolvable via your securities lookup services. A formal MT199 has been
dispatched alongside this notice and an internal KoreNet event-bus entry has
been recorded for SLA tracking.</p>
<table style='border-collapse:collapse;font-size:13px;'>{rows}</table>
<p style='margin-top:12px;font-size:12px;color:#555;'>
This notice is LICK-signed and audit-anchored under the KoreNet ecosystem
(Sentinel / GBCC / KORS). Please respond to {FROM_EMAIL} or reply-all to
confirm receipt and registration status.
</p>
</body></html>"""


# ---------------------------------------------------------------------------
# Channel senders
# ---------------------------------------------------------------------------


def _send_mt199(
    ncd: Dict[str, Any], depository: Dict[str, Any], jwt: Optional[str]
) -> Dict[str, Any]:
    narrative = _mt199_narrative(ncd, depository)
    message_id = (
        f"MT199-KORE-{depository['short']}-{ncd.get('isin')}"
        f"-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    )
    related_ref = ncd.get("ncd_id") or ncd.get("coreledger_isin") or ncd.get("isin")
    payload = {
        "MessageId": message_id,
        "RelatedReference": related_ref,
        "Narrative": narrative,
        "SenderBic": KORE_SENDER_BIC,
        "ReceiverBic": depository["code"],
        # Dict form matches the server-side MT199Request model
        # (SwiftModels.cs:19 -- Dictionary<string, string> AuthorizedOfficers)
        # and every other MT199 script in the repo. _camelize() treats this
        # key as opaque (see _OPAQUE_VALUE_KEYS) so the person names are not
        # rewritten into "bryan Wayne Maiden" / "general Benjii" / ... by
        # the first-character lower-case pass.
        "AuthorizedOfficers": {
            "Bryan Wayne Maiden": "Governor",
            "General Benjii": "Chief Operations Officer",
            "Kore Society": "Sovereign DAO Cooperative",
        },
        "DigitalStamp": "",
    }

    canonical, timestamp, signature = _lick_sign(payload)
    artefact_dir = OUTPUT_ROOT / depository["short"] / ncd["isin"]
    artefact_dir.mkdir(parents=True, exist_ok=True)
    (artefact_dir / "mt199.txt").write_text("\n".join(narrative) + "\n")
    (artefact_dir / "mt199_request.json").write_text(
        json.dumps(payload, indent=2) + "\n"
    )
    (artefact_dir / "mt199_canonical.json").write_text(canonical + "\n")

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


def _send_email(
    ncd: Dict[str, Any], depository: Dict[str, Any], graph_token: Optional[str]
) -> Dict[str, Any]:
    body_html = _email_html(ncd, depository)
    subject = (
        f"[KORE-CORP-NCD] ISIN Registration Notice -- {ncd.get('isin')} "
        f"({(ncd.get('issuer') or {}).get('legal_name') or ''})"
    )
    artefact_dir = OUTPUT_ROOT / depository["short"] / ncd["isin"]
    artefact_dir.mkdir(parents=True, exist_ok=True)
    (artefact_dir / "email.html").write_text(body_html)
    (artefact_dir / "email_meta.json").write_text(
        json.dumps(
            {
                "from": FROM_EMAIL,
                "to": depository["to_emails"],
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
        result = _send_graph_email(
            graph_token,
            subject=subject,
            body_html=body_html,
            to=depository["to_emails"],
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


def _publish_event(
    ncd: Dict[str, Any], depository: Dict[str, Any], mt199_result: Dict[str, Any]
) -> Dict[str, Any]:
    issuer = ncd.get("issuer") or {}
    principal = ncd.get("principal") or {}
    clearstream = ncd.get("clearstream") or {}
    event = {
        "EventType": "ncd.depository.registration_notice",
        "Source": "kore-corporate-ncd-orchestrator",
        "Severity": "INFO",
        "Timestamp": datetime.now(timezone.utc).isoformat(),
        "CorrelationId": mt199_result.get("message_id"),
        "Payload": {
            "Depository": {
                "Code": depository["code"],
                "Name": depository["name"],
                "Short": depository["short"],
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
        },
    }
    canonical, timestamp, signature = _lick_sign(event)
    artefact_dir = OUTPUT_ROOT / depository["short"] / ncd["isin"]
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
    logger.info("KORE DEPOSITORY NOTIFICATION ORCHESTRATOR")
    logger.info("Output: %s", OUTPUT_ROOT)
    logger.info("=" * 80)

    ncds = _load_ncds_from_manifest()
    logger.info("Loaded %d NCDs", len(ncds))

    jwt = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    graph_token = _graph_access_token()
    if not _lick_key_bytes():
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

    run_id = f"KORE-DEP-NOTICE-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    results: List[Dict[str, Any]] = []
    for depository in DEPOSITORIES:
        logger.info("-- Depository: %s (%s)", depository["name"], depository["code"])
        for ncd in ncds:
            isin = ncd.get("isin")
            if not isin:
                continue
            logger.info(
                "   ISIN %s (%s)", isin, (ncd.get("issuer") or {}).get("legal_name")
            )
            mt199_result = _send_mt199(ncd, depository, jwt)
            email_result = _send_email(ncd, depository, graph_token)
            event_result = _publish_event(ncd, depository, mt199_result)
            results.append(
                {
                    "depository": depository["code"],
                    "isin": isin,
                    "issuer": (ncd.get("issuer") or {}).get("legal_name"),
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
        "sender": {
            "name": KORE_SENDER_NAME,
            "registration": KORE_SENDER_REGISTRATION,
            "swift_bic": KORE_SENDER_BIC,
            "from_email": FROM_EMAIL,
        },
        "depositories": DEPOSITORIES,
        "kore_cc": KORE_CC,
        "ncd_count": len(ncds),
        "isins": [n.get("isin") for n in ncds],
        "results": results,
        "summary": {
            "mt199_delivered": sum(1 for r in results if r["mt199"].get("delivered")),
            "email_delivered": sum(1 for r in results if r["email"].get("delivered")),
            "event_delivered": sum(1 for r in results if r["event"].get("delivered")),
            "total_channels": len(results) * 3,
        },
    }
    (OUTPUT_ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    logger.info("=" * 80)
    logger.info(
        "DELIVERY SUMMARY -- MT199: %d/%d  email: %d/%d  event-bus: %d/%d",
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
