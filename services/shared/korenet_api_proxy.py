"""Proxy dashboard POST APIs to live KoreNet.API."""
from __future__ import annotations
import base64, hashlib, hmac, json, os, time, uuid
from typing import Any, Dict, Optional
import requests
from flask import Response, jsonify

def api_root() -> str:
    base = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
    if base.endswith("/api/v1"):
        return base[: -len("/api/v1")]
    return base

def api_v1(path: str) -> str:
    path = path if path.startswith("/") else f"/{path}"
    if path.startswith("/api/"):
        return f"{api_root()}{path}"
    return f"{api_root()}/api/v1{path}"

# ── LICK request signing ──────────────────────────────────────────────────────
# Mirrors the KoreNet.API verifier (KoreNet.API/Program.cs +
# Common.Fabric/Security/LickKeyService.cs + LickHmac.cs):
#   x-lick-sig = HMAC-SHA256(keyBytes, canonical(body) + "\n" + ts) as lowercase hex
#   keyBytes  = Convert.FromBase64String(secret), UTF-8 bytes on failure
#   ts        = the literal header value sent (ms epoch string here)
#   canonical = compact JSON re-serialisation of the body, "" for empty bodies

def _lick_key_bytes() -> Optional[bytes]:
    for name in ("LICK__HmacKey", "UNIVERSAL_LICK_HMAC_KEY", "KORE_LICK_HMAC_KEY", "LICK_HMAC_KEY"):
        raw = os.environ.get(name, "").strip()
        if not raw:
            continue
        try:
            return base64.b64decode(raw, validate=True)
        except Exception:
            return raw.encode("utf-8")
    return None

def _lick_canonical(body: Optional[Any]) -> str:
    if body is None:
        return ""
    text = body if isinstance(body, str) else json.dumps(body, separators=(",", ":"))
    if not text.strip():
        return ""
    try:
        return json.dumps(json.loads(text), separators=(",", ":"))
    except Exception:
        return text.strip()

def lick_headers(body: Optional[Any] = None) -> Dict[str, str]:
    key = _lick_key_bytes()
    if key is None:
        return {}
    ts = str(int(time.time() * 1000))
    canonical = _lick_canonical(body)
    sig = hmac.new(key, (canonical + "\n" + ts).encode("utf-8"), hashlib.sha256).hexdigest()
    headers = {"x-lick-ts": ts, "x-lick-sig": sig}
    signer = os.environ.get("LICK__SIGNER", "").strip() or os.environ.get("SERVICE_NAME", "").strip()
    if signer:
        headers["x-lick-signer"] = signer
    return headers

def service_headers(body: Optional[Any] = None) -> Dict[str, str]:
    headers = {"Content-Type": "application/json", "Accept": "application/json",
               "X-Correlation-Id": os.environ.get("CORRELATION_ID") or uuid.uuid4().hex}
    for env_name in ("KORENET_SERVICE_SECRET", "KORENET_SERVICE_KEY", "X-KoreNet-Service-Key"):
        value = os.environ.get(env_name, "").strip()
        if value:
            headers["X-KoreNet-Service-Key"] = value
            break
    bearer = os.environ.get("KORENET_BEARER_TOKEN", "").strip()
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    headers.update(lick_headers(body))
    return headers

def proxy_json(method: str, api_path: str, body: Optional[Dict[str, Any]] = None, *, timeout: int = 60):
    url = api_v1(api_path)
    try:
        response = requests.request(method.upper(), url, json=body, headers=service_headers(body), timeout=timeout)
    except requests.RequestException as exc:
        return jsonify({"success": False, "error": "UPSTREAM_UNAVAILABLE", "detail": str(exc), "upstream": url}), 503
    return Response(response.content, status=response.status_code, content_type=response.headers.get("Content-Type", "application/json"))

def vault_transfer_payload(data: Dict[str, Any]) -> Dict[str, Any]:
    return {"fromVaultId": data.get("fromVaultId") or data.get("source") or data.get("from"),
            "toVaultId": data.get("toVaultId") or data.get("destination") or data.get("to"),
            "amount": data.get("amount"), "currency": data.get("currency", "ZAR"),
            "reference": data.get("reference") or data.get("transactionId"), "signers": data.get("signers") or []}

def payment_initiate_payload(data: Dict[str, Any]) -> Dict[str, Any]:
    return {"amount": data.get("amount"), "currency": data.get("currency", "USD"), "rail": data.get("rail", "SWIFT"),
            "beneficiaryAccount": data.get("beneficiaryAccount") or data.get("destination"),
            "sourceVaultId": data.get("sourceVaultId") or data.get("source"), "reference": data.get("reference")}


# ── FastAPI async proxy helpers ───────────────────────────────────────────────

_PROXY_DISABLED = os.environ.get("KORENET_API_PROXY_DISABLED", "").strip().lower() in (
    "1", "true", "yes", "on",
)


def raise_proxy_disabled() -> None:
    """Raise RuntimeError if the outbound proxy is explicitly disabled."""
    if _PROXY_DISABLED:
        raise RuntimeError(
            "KORENET_API_PROXY_DISABLED is set — outbound proxy to KoreNet.API is disabled"
        )


async def proxy_to_korenet_api(
    method: str,
    path: str,
    body: Optional[Dict[str, Any]] = None,
    *,
    timeout: int = 60,
) -> Any:
    """
    Async proxy a request to the live KoreNet.API endpoint.

    Compatible with FastAPI routes.  Returns the upstream JSON as a dict on
    success.  Raises ``RuntimeError`` when the proxy is disabled or the
    upstream is unreachable.
    """
    raise_proxy_disabled()
    import httpx  # optional dep — only required when proxy is actually used

    url = api_v1(path)
    headers = service_headers(body)
    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            resp = await client.request(method.upper(), url, json=body, headers=headers)
        except httpx.RequestError as exc:
            raise RuntimeError(f"Upstream KoreNet.API unreachable: {exc}") from exc
    if not resp.is_success:
        raise RuntimeError(
            f"Upstream KoreNet.API returned {resp.status_code} for {method.upper()} {url}"
        )
    return resp.json()
