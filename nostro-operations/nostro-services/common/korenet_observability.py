"""KoreNet event-law observability for nostro-clearance services.

Enforces the repo's MACHINE LAW contract for these workers:

- FAIL-CLOSED: missing config degrades to logged alerts, never silent skips.
- VISIBLE: every decision and error emits a structured event.
- AUDITABLE: events carry correlationId / causationId / timestampUtc / eventType.
- REVOKABLE: gated financial actions only execute when EXECUTION_MODE=armed
  and an ARM_ENVELOPE (issued by the governed runbook path) is present.

Transport: Azure Service Bus topic (EVENTBUS_TOPIC) for EventBus events,
Teams incoming webhook for operator alerts, per-agent HMAC-SHA256 (LICK)
headers on outbound API calls.
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone

import requests

logger = logging.getLogger("korenet-observability")

SERVICEBUS_CONNECTION_STRING = os.getenv("SERVICEBUS_CONNECTION_STRING")
EVENTBUS_TOPIC = os.getenv("EVENTBUS_TOPIC", "korenet-events")
TEAMS_WEBHOOK_URL = os.getenv("TEAMS_WEBHOOK_URL")
REGION = os.getenv("REGION", "ZA")
SOURCE = os.getenv("COMPONENT_NAME", "nostro-clearance")
LICK_HMAC_KEY = os.getenv("LICK_HMAC_KEY")

# KoreNet API (korenet-api / nostro-management) JWT contract:
# HS256, issuer korenet.cloud, audience api.korenet.cloud. Workers mint
# short-lived service tokens from the shared signing key in korenet-secrets.
KORENET_JWT_SECRET = os.getenv("KORENET_JWT_SECRET") or os.getenv("JWT_SECRET")
KORENET_JWT_ISSUER = os.getenv("KORENET_JWT_ISSUER", "korenet.cloud")
KORENET_JWT_AUDIENCE = os.getenv("KORENET_JWT_AUDIENCE", "api.korenet.cloud")
KORENET_JWT_TTL_SECONDS = int(os.getenv("KORENET_JWT_TTL_SECONDS", "900"))


class DependencyError(Exception):
    """A required upstream dependency failed (non-2xx, timeout, malformed).

    Raised so callers fail the cycle closed and emit a dependency event —
    never silently substitute empty data for a failed API call.
    """


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def mint_service_jwt(subject=None, ttl_seconds=None) -> str:
    """Mint a short-lived HS256 service JWT for the KoreNet API.

    Fails closed (raises DependencyError) when the signing key is absent —
    authenticated API calls cannot proceed without it.
    """
    if not KORENET_JWT_SECRET:
        raise DependencyError("KORENET_JWT_SECRET/JWT_SECRET not configured")
    now = int(time.time())
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64url(
        json.dumps(
            {
                "iss": KORENET_JWT_ISSUER,
                "aud": KORENET_JWT_AUDIENCE,
                "sub": subject or f"agent:{SOURCE}@korenet.cloud",
                "name": f"{SOURCE} worker",
                "role": "superadmin",
                "iat": now,
                "exp": now + (ttl_seconds or KORENET_JWT_TTL_SECONDS),
            }
        ).encode()
    )
    signature = _b64url(
        hmac.new(
            KORENET_JWT_SECRET.encode(),
            f"{header}.{payload}".encode(),
            hashlib.sha256,
        ).digest()
    )
    return f"{header}.{payload}.{signature}"


def api_request(
    method, base_url, path, correlation_id=None, json_body=None, params=None, timeout=30
):
    """Authenticated, LICK-signed, correlation-tagged call to the KoreNet API.

    Returns the parsed JSON body on 2xx. Raises DependencyError on any
    non-2xx, network error, or malformed response — callers must treat the
    dependency as unavailable rather than assuming empty data.
    """
    url = f"{base_url.rstrip('/')}/{path.lstrip('/')}"
    headers = {
        "Authorization": f"Bearer {mint_service_jwt()}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if correlation_id:
        headers["X-Correlation-Id"] = correlation_id
    headers.update(
        lick_sign_headers(json.dumps(json_body) if json_body is not None else "")
    )
    try:
        resp = requests.request(
            method.upper(),
            url,
            headers=headers,
            json=json_body,
            params=params,
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise DependencyError(f"{method} {url} failed: {exc}") from exc
    if not (200 <= resp.status_code < 300):
        raise DependencyError(
            f"{method} {url} returned HTTP {resp.status_code}: " f"{resp.text[:300]}"
        )
    try:
        return resp.json()
    except ValueError as exc:
        raise DependencyError(f"{method} {url} returned non-JSON response") from exc


def _lick_key_bytes() -> bytes:
    """Key bytes for LICK HMAC — base64-decode when valid, else UTF-8.

    Matches korenet_infrastructure.middleware.auth_middleware._get_lick_key_bytes.
    """
    if not LICK_HMAC_KEY:
        return b""
    try:
        return base64.b64decode(LICK_HMAC_KEY, validate=True)
    except Exception:
        return LICK_HMAC_KEY.encode("utf-8")


def lick_inbound_headers(body: str = "") -> dict:
    """Inbound LICK auth headers (x-lick-sig / x-lick-ts / x-lick-variant).

    This is the contract enforced by infra-fastapi AuthMiddleware and the
    C# ValidateLickSignatureAttribute — HMAC-SHA256 over
    ``canonical_json(body) + "\\n" + unix_timestamp``, hex digest. It grants
    the caller the ops permission set (incl. payment:create) on LICK-gated
    routes. Distinct from the fleet X-Kore-LICK-* outbound convention.

    ``body`` must be the exact JSON string that will be sent as the request
    body — the verifier re-canonicalizes it.
    """
    key = _lick_key_bytes()
    if not key:
        return {}
    if body:
        try:
            canonical = json.dumps(
                json.loads(body),
                separators=(",", ":"),
                ensure_ascii=False,
                default=str,
            )
        except (ValueError, TypeError):
            canonical = body.strip()
    else:
        canonical = ""
    ts = str(int(time.time()))
    sig = hmac.new(
        key, f"{canonical}\n{ts}".encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return {
        "x-lick-sig": sig,
        "x-lick-ts": ts,
        "x-lick-variant": "LICK-SOVEREIGN",
    }


def raw_request(
    method,
    url,
    json_body=None,
    headers=None,
    timeout=30,
    lick=False,
    correlation_id=None,
):
    """Unauthenticated-by-default request for non-KoreNet.API services.

    ``lick=True`` attaches inbound LICK headers (infra-fastapi / C#
    ValidateLickSignatureAttribute contract). Returns (status_code, parsed
    body-or-text) without raising — callers decide what is a failure.
    """
    hdrs = {"Content-Type": "application/json", "Accept": "application/json"}
    if correlation_id:
        hdrs["X-Correlation-Id"] = correlation_id
    if headers:
        hdrs.update(headers)
    body_str = None
    if json_body is not None:
        body_str = json.dumps(json_body, separators=(",", ":"))
    if lick:
        hdrs.update(lick_inbound_headers(body_str or ""))
    try:
        resp = requests.request(
            method.upper(),
            url,
            headers=hdrs,
            data=body_str,
            timeout=timeout,
        )
    except requests.RequestException as exc:
        return 0, str(exc)
    try:
        return resp.status_code, resp.json()
    except ValueError:
        return resp.status_code, resp.text


# propose  -> gated actions emit proposal events + Teams approval cards only
# armed    -> gated actions execute, but only if ARM_ENVELOPE is present
EXECUTION_MODE = os.getenv("EXECUTION_MODE", "propose").strip().lower()
ARM_ENVELOPE = os.getenv("ARM_ENVELOPE", "")

_SEVERITY_COLOURS = {
    "info": "0076D7",
    "warning": "FFA500",
    "error": "D70000",
    "critical": "8B0000",
    "approval": "9B59B6",
}


def new_correlation_id() -> str:
    return str(uuid.uuid4())


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_event(event_type, payload, correlation_id=None, causation_id=None):
    """Build the mandatory KoreNet event envelope."""
    return {
        "eventType": event_type,
        "correlationId": correlation_id or new_correlation_id(),
        "causationId": causation_id or "",
        "timestampUtc": utcnow(),
        "source": SOURCE,
        "region": REGION,
        "payload": payload,
    }


def _publish_servicebus(event) -> bool:
    """Publish an event to the EventBus topic. Returns False on any failure."""
    if not SERVICEBUS_CONNECTION_STRING:
        return False
    try:
        from azure.servicebus import ServiceBusClient, ServiceBusMessage

        # The correlation ID identifies a whole reconciliation cycle, not a
        # single event. The domain topic declares duplicate detection, so using
        # the correlation ID as MessageId can suppress later events in that cycle.
        # Hash the exact serialized envelope: distinct events get distinct IDs,
        # and resending the same immutable envelope keeps its deduplication ID.
        body = json.dumps(event, default=str)
        message_id = hashlib.sha256(body.encode("utf-8")).hexdigest()
        with ServiceBusClient.from_connection_string(
            SERVICEBUS_CONNECTION_STRING
        ) as client:
            with client.get_topic_sender(EVENTBUS_TOPIC) as sender:
                sender.send_messages(
                    ServiceBusMessage(
                        body,
                        content_type="application/json",
                        message_id=message_id,
                        correlation_id=event["correlationId"],
                        subject=event["eventType"],
                    )
                )
        return True
    except Exception as exc:  # never raise out of the observability path
        logger.error("EventBus publish failed: %s", exc)
        return False


def send_teams_alert(title, payload, severity="warning") -> bool:
    """Post an alert to the Teams webhookbot endpoint.

    The webhookbot contract is {"text": "..."} (or adaptive attachments) —
    MessageCard payloads are rejected with 400.
    """
    body = json.dumps(payload, indent=2, default=str)
    text = (
        f"**[{SOURCE}] {title}**\n\n"
        f"region={REGION} severity={severity}\n\n```\n{body[:3500]}\n```"
    )
    if not TEAMS_WEBHOOK_URL:
        logger.warning("TEAMS_WEBHOOK_URL not configured; alert logged only")
        logger.warning("TEAMS_ALERT %s %s", title, body)
        return False
    try:
        resp = requests.post(TEAMS_WEBHOOK_URL, json={"text": text}, timeout=10)
        if resp.status_code not in (200, 201, 202, 204):
            logger.error("Teams webhook returned %s", resp.status_code)
            return False
        return True
    except Exception as exc:
        logger.error("Teams alert failed: %s", exc)
        return False


def emit_event(
    event_type, payload, correlation_id=None, causation_id=None, teams_severity=None
):
    """Emit a KoreNet event: log always, EventBus first, Teams on alert.

    Returns the event envelope so callers can reuse its correlationId as a
    causationId for downstream events.
    """
    event = build_event(event_type, payload, correlation_id, causation_id)
    logger.info("EVENT %s", json.dumps(event, default=str))
    delivered = _publish_servicebus(event)
    if not delivered:
        # EventBus unreachable is itself an incident — surface it.
        send_teams_alert(
            f"EventBus delivery failed for {event_type}",
            {"event": event, "topic": EVENTBUS_TOPIC},
            severity="error",
        )
    if teams_severity:
        send_teams_alert(event_type, payload, severity=teams_severity)
    return event


def report_error(event_type, exc, correlation_id=None, **context):
    """Route an error through EventBus + Teams per error law."""
    payload = {"error": str(exc), "errorType": type(exc).__name__}
    payload.update(context)
    return emit_event(
        event_type,
        payload,
        correlation_id=correlation_id,
        teams_severity="error",
    )


def lick_sign_headers(body=""):
    """Per-agent LICK signature headers for outbound calls.

    Missing key -> empty dict (caller decides whether to fail closed;
    gated actions MUST fail closed on missing key).
    """
    if not LICK_HMAC_KEY:
        return {}
    ts = str(int(time.time()))
    nonce = str(uuid.uuid4())
    mac = hmac.new(
        LICK_HMAC_KEY.encode(),
        f"{ts}.{nonce}.{body}".encode(),
        hashlib.sha256,
    ).hexdigest()
    return {
        "X-Kore-LICK-Signature": mac,
        "X-Kore-LICK-Timestamp": ts,
        "X-Kore-LICK-Nonce": nonce,
    }


def lick_ready() -> bool:
    return bool(LICK_HMAC_KEY)


def arm_fingerprint() -> str:
    """Short fingerprint of the arming artefact for audit events."""
    if not ARM_ENVELOPE:
        return ""
    return hashlib.sha256(ARM_ENVELOPE.encode()).hexdigest()[:12]


def emit_arm_attestation(extra=None):
    """Emit an armed-mode attestation at service start.

    When EXECUTION_MODE=armed this is the auditable record that gated
    actions are live under a specific ARM_ENVELOPE fingerprint.
    """
    payload = {
        "execution_mode": EXECUTION_MODE,
        "arm_fingerprint": arm_fingerprint(),
        "armed": EXECUTION_MODE == "armed" and bool(ARM_ENVELOPE),
    }
    if extra:
        payload.update(extra)
    return emit_event(
        "nostro.execution.posture",
        payload,
        teams_severity="warning" if payload["armed"] else "info",
    )


def gated_execution_permitted(action_name):
    """Decide whether a gated financial action may execute.

    Gated actions: force_settle, swift resend, fx auto-release — money
    movement, ledger mutation and bank-side instructions per AGENTS.md.
    Default posture is fail-closed proposal mode.
    """
    if EXECUTION_MODE == "armed":
        if ARM_ENVELOPE:
            return True, f"armed via runbook envelope ({ARM_ENVELOPE[:8]}…)"
        return (
            False,
            "EXECUTION_MODE=armed but ARM_ENVELOPE missing - fail closed",
        )
    return (
        False,
        f"EXECUTION_MODE={EXECUTION_MODE}: {action_name} emitted as proposal",
    )


def propose_gated_action(action_name, payload, correlation_id=None):
    """Emit a gated-action proposal for operator approval instead of executing."""
    event = emit_event(
        "nostro.gated.proposed",
        {"action": action_name, **payload},
        correlation_id=correlation_id,
        teams_severity="approval",
    )
    return event
