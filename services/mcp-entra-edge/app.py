"""KoreNet MCP Entra edge — the governed ChatGPT entry point.

ChatGPT (or any MCP client) completes OAuth against login.microsoftonline.com;
the resulting Bearer JWT is verified here (signature via Entra JWKS, issuer,
audience, tenant, expiry). Each JSON-RPC message is then checked against the
ChatGPT tool policy (chatgpt-tool-policy.v1.yaml, see chatgpt_policy.py)
before it is forwarded to the sovereign MCP gateway with the gateway credential
attached server-side. tools/list responses are filtered to the tools ChatGPT
may use. The gateway token never leaves the cluster.

Fail-closed: if the policy cannot be loaded, /mcp answers 503 and nothing is
forwarded. Every policy decision is logged as a structured audit event with a
correlationId, which is also passed upstream.
"""

import asyncio
import json
import logging
import os
from pathlib import Path
from uuid import UUID

import chatgpt_policy
import delegated_workiq
import httpx
import jwt
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from jwt import PyJWKClient

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("mcp-entra-edge")

TENANT_ID = os.environ["ENTRA_TENANT_ID"]
CLIENT_ID = os.environ["ENTRA_CLIENT_ID"]  # app registration (client) id
# ChatGPT always sends resource=<connector URL> (RFC 8707); that URL is
# registered as an Application ID URI on the app reg, so the access-token
# audience is the connector URL itself. api:// audiences retained for
# non-ChatGPT callers.
CONNECTOR_RESOURCE = "https://mcp-sovereign-entra.korenet.cloud/mcp"
CONNECTOR_SCOPE = f"{CONNECTOR_RESOURCE}/user_impersonation"
RESOURCE_METADATA = (
    "https://mcp-sovereign-entra.korenet.cloud/.well-known/oauth-protected-resource/mcp"
)
ACCEPTED_AUDIENCES = {
    CLIENT_ID,
    f"api://{CLIENT_ID}",
    "api://korenet-production",
    CONNECTOR_RESOURCE,
}
UPSTREAM = os.environ.get("MCP_UPSTREAM", "https://mcp-sovereign.korenet.cloud/mcp")
UPSTREAM_TOKEN = os.environ["MCP_UPSTREAM_TOKEN"]
ISSUER = f"https://login.microsoftonline.com/{TENANT_ID}/v2.0"
REQUIRED_SCOPE = "user_impersonation"
JWKS_URL = f"https://login.microsoftonline.com/{TENANT_ID}/discovery/v2.0/keys"
POLICY_PATH = Path(
    os.environ.get(
        "CHATGPT_TOOL_POLICY_PATH",
        Path(__file__).resolve().parent / "chatgpt-tool-policy.v1.yaml",
    )
)

try:
    POLICY = chatgpt_policy.load_policy(POLICY_PATH)
    POLICY_ERROR = None
except chatgpt_policy.PolicyError as exc:
    POLICY = None
    POLICY_ERROR = str(exc)
    log.critical("ChatGPT tool policy unavailable, /mcp fails closed: %s", exc)

jwks = PyJWKClient(JWKS_URL, cache_keys=True, lifespan=3600)
app = FastAPI(title="korenet-mcp-entra-edge")


def _json(status: int, body: dict) -> Response:
    return Response(json.dumps(body), status_code=status, media_type="application/json")


def oauth_challenge(corr_id: str, invalid: bool = False) -> Response:
    # RFC 9728 discovery pointer. Never reveal token details or credentials.
    challenge = (
        f'Bearer resource_metadata="{RESOURCE_METADATA}", scope="{CONNECTOR_SCOPE}"'
    )
    if invalid:
        challenge += ', error="invalid_token"'
    return Response(
        json.dumps(
            {
                "error": "invalid token" if invalid else "missing bearer token",
                "correlationId": corr_id,
            }
        ),
        status_code=401,
        media_type="application/json",
        headers={
            "WWW-Authenticate": challenge,
            "Cache-Control": "no-store",
            "X-Correlation-Id": corr_id,
        },
    )


def audit(event: str, corr_id: str, **fields) -> None:
    log.info(
        json.dumps(
            {
                "event": event,
                "source": "mcp-entra-edge",
                "correlationId": corr_id,
                **fields,
            },
            separators=(",", ":"),
        )
    )


async def send_infrastructure_event(namespace: str, event: dict) -> None:
    # Only the pod identity may publish. Never forward a caller or gateway token.
    from azure.identity.aio import WorkloadIdentityCredential

    async with WorkloadIdentityCredential() as credential:
        token = await credential.get_token("https://servicebus.azure.net/.default")
    async with httpx.AsyncClient(timeout=3, follow_redirects=False) as client:
        response = await client.post(
            f"https://{namespace}/korenet-infrastructure-errors/messages",
            headers={"Authorization": f"Bearer {token.token}"},
            json=event,
        )
        response.raise_for_status()


async def report_transport_failure(corr_id: str, state: str) -> None:
    namespace = os.environ.get("SERVICE_BUS_NAMESPACE_FQDN")
    if namespace != "korenet-sbus-alias.servicebus.windows.net":
        audit("chatgpt.error_route.unconfigured", corr_id)
        return
    event = {
        "source": "mcp-entra-edge",
        "correlationId": corr_id,
        "severity": "HIGH",
        "error": {"category": "infrastructure", "code": state},
        "outcome": "UNKNOWN",
    }
    try:
        await asyncio.wait_for(send_infrastructure_event(namespace, event), timeout=5)
    except Exception as exc:
        # Preserve the original response even if the telemetry service is down.
        audit("chatgpt.error_route.failed", corr_id, errorClass=type(exc).__name__)
    else:
        audit("chatgpt.error_route.published", corr_id)


@app.get("/health")
def health():
    return {
        "ok": True,
        "upstream": UPSTREAM.split("/")[2],
        "policyLoaded": POLICY is not None,
        "policyVersion": POLICY.version if POLICY else None,
    }


@app.get("/readyz")
def readyz():
    if POLICY is None:
        return _json(503, {"status": "not ready", "reason": POLICY_ERROR})
    if os.environ.get("ENTRA_OBO_CLIENT_SECRET_FILE") and not obo_secret():
        return _json(
            503, {"status": "not ready", "reason": "OBO credential unavailable"}
        )
    return {"status": "ready", "policyVersion": POLICY.version}


@app.get("/.well-known/oauth-protected-resource")
@app.get("/.well-known/oauth-protected-resource/mcp")
def protected_resource():
    return {
        "resource": CONNECTOR_RESOURCE,
        "authorization_servers": [ISSUER],
        "scopes_supported": [
            "openid",
            "profile",
            "email",
            "offline_access",
            CONNECTOR_SCOPE,
        ],
        "bearer_methods_supported": ["header"],
    }


@app.get("/.well-known/oauth-authorization-server")
def auth_server():
    return {
        "issuer": ISSUER,
        "authorization_endpoint": f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/authorize",
        "token_endpoint": f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/token",
        "jwks_uri": JWKS_URL,
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none", "client_secret_post"],
        "scopes_supported": [
            "openid",
            "profile",
            "email",
            "offline_access",
            CONNECTOR_SCOPE,
        ],
    }


@app.get("/.well-known/ai-plugin.json")
def ai_plugin_manifest():
    """Legacy ChatGPT plugin discovery (pre-Agents format).

    Older ChatGPT surfaces still probe /.well-known/ai-plugin.json on the
    connector host. Auth delegates to the same Entra OAuth metadata served
    above; token endpoint discovery resolves via
    /.well-known/oauth-authorization-server on this host.
    """
    base = "https://mcp-sovereign-entra.korenet.cloud"
    return {
        "schema_version": "v1",
        "name_for_model": "korenet_sovereign",
        "name_for_human": "KoreNet Sovereign Intelligence",
        "description_for_model": (
            "Governed KoreNet fleet surface: discovery, health, treasury, "
            "bank network, knowledge graph, agent memory, Node Desk USETTL "
            "membership and crossings, and payroll planning. Every result "
            "carries a provenance envelope; surface originClassification "
            "honestly. Financial execution, ledger/vault writes and bank "
            "instructions are not available."
        ),
        "description_for_human": (
            "Live KoreNet sovereign intelligence — fleet status, treasury, "
            "bank network, Node Desk crossings and payroll planning — "
            "authenticated per user with Microsoft Entra ID."
        ),
        "auth": {
            "type": "oauth",
            "client_url": f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/authorize",
            "scope": ("openid profile email offline_access " f"{CONNECTOR_SCOPE}"),
            "authorization_url": f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/authorize",
            "authorization_content_type": "application/json",
        },
        "api": {
            "type": "openapi",
            "url": "https://mcp-sovereign.korenet.cloud/openapi.json",
        },
        "logo_url": "https://mcp-sovereign.korenet.cloud/logo.png",
        "contact_email": "ops@korenet.cloud",
        "legal_info_url": f"{base}/health",
    }


PLUGIN_DIR = Path(
    os.environ.get("PLUGIN_PACKAGE_DIR", Path(__file__).resolve().parent / "plugin")
).resolve()
PLUGIN_ZIP = "korenet-sovereign-intelligence.zip"


@app.get("/plugin")
@app.get("/plugin/")
def plugin_index():
    """Public plugin-creator index: package URLs and connector OAuth values.

    The package carries no secrets; the client secret is entered once in
    the connector form and is never served here.
    """
    base = "https://mcp-sovereign-entra.korenet.cloud/plugin"
    manifest = json.loads((PLUGIN_DIR / "plugin.json").read_text("utf-8"))
    skills = sorted(p.parent.name for p in (PLUGIN_DIR / "skills").glob("*/SKILL.md"))
    return {
        "name": manifest.get("name"),
        "version": manifest.get("version"),
        "package": f"{base}/{PLUGIN_ZIP}",
        "pluginJson": f"{base}/plugin.json",
        "mcpJson": f"{base}/mcp.json",
        "skills": {s: f"{base}/skills/{s}/SKILL.md" for s in skills},
        "mcpServer": {
            "url": CONNECTOR_RESOURCE,
            "transport": "streamable-http",
            "auth": {
                "type": "oauth",
                "clientId": CLIENT_ID,
                "clientSecret": "entered in the connector form; never served",
                "tokenEndpointAuthMethod": "client_secret_post",
                "authorizationUrl": f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/authorize",
                "tokenUrl": f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/token",
                "scopes": [
                    "openid",
                    "profile",
                    "email",
                    "offline_access",
                    CONNECTOR_SCOPE,
                ],
                "resource": CONNECTOR_RESOURCE,
                "protectedResourceMetadata": RESOURCE_METADATA,
            },
        },
    }


@app.get("/plugin/{path:path}")
def plugin_file(path: str):
    target = (PLUGIN_DIR / path).resolve()
    if PLUGIN_DIR not in target.parents or not target.is_file():
        raise HTTPException(status_code=404)
    media = {
        ".json": "application/json",
        ".md": "text/markdown; charset=utf-8",
        ".zip": "application/zip",
        ".png": "image/png",
    }.get(target.suffix)
    return FileResponse(target, media_type=media)


def verify_token(token: str) -> dict:
    signing_key = jwks.get_signing_key_from_jwt(token)
    claims = jwt.decode(
        token,
        signing_key.key,
        algorithms=["RS256"],
        audience=None,
        issuer=ISSUER,
        options={"require": ["exp", "iss", "aud", "tid"], "verify_aud": False},
    )
    aud = claims.get("aud")
    auds = aud if isinstance(aud, list) else [aud]
    if not any(a in ACCEPTED_AUDIENCES for a in auds):
        raise jwt.InvalidAudienceError("unrecognised audience")
    if claims.get("tid") != TENANT_ID:
        raise jwt.InvalidTokenError("wrong tenant")
    # ID tokens and tokens for other apps carry no delegated connector scope.
    if REQUIRED_SCOPE not in str(claims.get("scp", "")).split():
        raise jwt.InvalidTokenError(f"missing {REQUIRED_SCOPE} scope")
    return claims


async def delegated_graph_token(
    client: httpx.AsyncClient, assertion: str, secret: str
) -> str:
    """Exchange a verified resource token for Graph; never return it to a caller."""
    response = await client.post(
        f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/token",
        data={
            "client_id": CLIENT_ID,
            "client_secret": secret,
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "requested_token_use": "on_behalf_of",
            "assertion": assertion,
            "scope": "https://graph.microsoft.com/.default",
        },
    )
    response.raise_for_status()
    access_token = response.json().get("access_token")
    if not isinstance(access_token, str) or not access_token:
        raise ValueError("Missing delegated Graph access token")
    return access_token


def obo_secret():
    """Prefer the mounted, rotated Key Vault secret; never log its contents."""
    path = os.environ.get("ENTRA_OBO_CLIENT_SECRET_FILE")
    if path:
        try:
            return Path(path).read_text(encoding="utf-8").strip() or None
        except OSError:
            return None
    return os.environ.get("ENTRA_OBO_CLIENT_SECRET")


async def delegated_graph_me(
    client: httpx.AsyncClient, assertion: str, secret: str
) -> dict:
    access_token = await delegated_graph_token(client, assertion, secret)
    result = await client.get(
        "https://graph.microsoft.com/v1.0/me",
        params={"$select": "id,userPrincipalName"},
        headers={"Authorization": f"Bearer {access_token}"},
    )
    result.raise_for_status()
    return result.json()


@app.get("/identity/workiq/me")
async def workiq_identity_proof(request: Request):
    """Opt-in operator diagnostic; no app-only fallback and no arbitrary Graph URL."""
    corr_id = chatgpt_policy.correlation_id(
        None, request.headers.get("x-correlation-id")
    )
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer ") or not auth[7:].strip():
        return oauth_challenge(corr_id)
    assertion = auth[7:].strip()
    try:
        claims = verify_token(assertion)
        oid = claims.get("oid")
        if not isinstance(oid, str) or not oid:
            raise ValueError("Missing user object ID")
    except Exception:
        return oauth_challenge(corr_id, invalid=True)

    def outcome(status: int, state: str):
        audit(
            "identity.workiq.proof",
            corr_id,
            status=state,
            subject={"oid": oid, "tid": TENANT_ID},
        )
        return Response(
            json.dumps({"status": state, "correlationId": corr_id}),
            status_code=status,
            media_type="application/json",
            headers={"Cache-Control": "no-store", "X-Correlation-Id": corr_id},
        )

    if POLICY is None:
        return outcome(503, "POLICY_UNAVAILABLE")
    secret = obo_secret()
    if not secret:
        return outcome(503, "OBO_NOT_CONFIGURED")
    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=False) as client:
            result = await delegated_graph_me(client, assertion, secret)
        if not isinstance(result.get("id"), str) or result["id"].lower() != oid.lower():
            return outcome(403, "DELEGATED_IDENTITY_MISMATCH")
    except (httpx.HTTPError, ValueError, TypeError, AttributeError):
        return outcome(502, "DELEGATED_GRAPH_UNAVAILABLE")
    return outcome(200, "DELEGATED_IDENTITY_VERIFIED")


async def delegated_workiq_call(message, assertion, oid, corr_id):
    """Only the validated caller's Graph session can serve M365 tools."""
    name = message["params"]["name"]
    args = message["params"].get("arguments", {}).get("args", {})
    result = {"isError": True, "content": []}
    state = "DELEGATED_GRAPH_UNAVAILABLE"
    failure_details = {}
    secret = obo_secret()
    try:
        method, path, params, body = delegated_workiq.graph_request(name, args, oid)
        if not secret:
            state = "OBO_NOT_CONFIGURED"
        else:
            async with httpx.AsyncClient(
                timeout=30.0, follow_redirects=False
            ) as client:
                graph_token = await delegated_graph_token(client, assertion, secret)
                headers = {"Authorization": f"Bearer {graph_token}"}
                me = await client.get(
                    delegated_workiq.GRAPH + "/me",
                    params={"$select": "id"},
                    headers=headers,
                )
                me.raise_for_status()
                if str(me.json().get("id", "")).lower() != oid.lower():
                    state = "DELEGATED_IDENTITY_MISMATCH"
                else:
                    response = await client.request(
                        method,
                        delegated_workiq.GRAPH + path,
                        params=params,
                        json=body,
                        headers=headers,
                    )
                    response.raise_for_status()
                    data = delegated_workiq.redact_links(response.json())
                    result["isError"] = False
                    result["content"] = [
                        {
                            "type": "text",
                            "text": json.dumps({"authMode": "DELEGATED", "data": data}),
                        }
                    ]
                    state = "DELEGATED_READ"
    except (ValueError, TypeError, AttributeError):
        state = "INVALID_DELEGATED_REQUEST"
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in (401, 403):
            state = "DELEGATED_CONSENT_OR_ACCESS_REQUIRED"
    except httpx.HTTPError:
        failure_details["outcome"] = "UNKNOWN"
        await report_transport_failure(corr_id, state)
    if result["isError"]:
        result["content"] = [
            {
                "type": "text",
                "text": json.dumps(
                    {"status": state, "correlationId": corr_id, **failure_details}
                ),
            }
        ]
    audit("identity.workiq.read", corr_id, tool=name, status=state, oid=oid)
    return {"jsonrpc": "2.0", "id": message.get("id"), "result": result}


async def payment_gateway_token(assertion: str) -> str:
    """Obtain a user-bound token for the gateway only, with no app-only fallback."""
    gateway = UUID(os.environ.get("PAYMENT_GATEWAY_CLIENT_ID", ""))
    secret = obo_secret()
    if not secret or not UPSTREAM.startswith("https://"):
        raise ValueError("Payment delegation unavailable")
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=False) as client:
        response = await client.post(
            f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/token",
            data={
                "client_id": CLIENT_ID,
                "client_secret": secret,
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "requested_token_use": "on_behalf_of",
                "assertion": assertion,
                "scope": f"api://{gateway}/KoreNet.Write",
            },
        )
        response.raise_for_status()
        data = response.json()
        token = data.get("access_token") if isinstance(data, dict) else None
        if not isinstance(token, str) or not token:
            raise ValueError("Missing payment delegation")
        return token


async def execution_gateway_token(assertion: str) -> str:
    """User-bound OBO for the fixed operational execution endpoint only."""
    if os.environ.get("CHATGPT_OPERATIONAL_EXECUTION_ENABLED") != "true":
        raise ValueError("Operational execution disabled")
    if UPSTREAM != "https://mcp-sovereign.korenet.cloud/mcp":
        raise ValueError("Execution gateway binding unavailable")
    gateway = UUID(os.environ.get("EXECUTION_GATEWAY_CLIENT_ID", ""))
    secret = obo_secret()
    if not secret:
        raise ValueError("Execution delegation unavailable")
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=False) as client:
        response = await client.post(
            f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/token",
            data={
                "client_id": CLIENT_ID,
                "client_secret": secret,
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "requested_token_use": "on_behalf_of",
                "assertion": assertion,
                "scope": f"api://{gateway}/KoreNet.Execute",
            },
        )
        response.raise_for_status()
        data = response.json()
        token = data.get("access_token") if isinstance(data, dict) else None
        if not isinstance(token, str) or not token:
            raise ValueError("Missing execution delegation")
        # Gateway independently validates the audience, scope and exact operator grant.
        return token


async def forward(method: str, body: bytes, headers: dict) -> httpx.Response:
    async with httpx.AsyncClient(timeout=60.0) as client:
        return await client.request(method, UPSTREAM, content=body, headers=headers)


def unstructured_upstream_failure(response: httpx.Response) -> bool:
    """Distinguish a proxy/server failure from an MCP response with its own outcome."""
    if not response.is_server_error:
        return False
    media = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media == "text/event-stream" and response.content:
        return False
    try:
        data = response.json()
    except ValueError:
        return True
    messages = data if isinstance(data, list) else [data]
    return not messages or not all(
        isinstance(item, dict)
        and item.get("jsonrpc") == "2.0"
        and ("error" in item or "result" in item)
        for item in messages
    )


@app.api_route("/mcp", methods=["GET", "POST", "DELETE"])
async def mcp_proxy(request: Request):
    header_corr = request.headers.get("x-correlation-id")
    if POLICY is None:
        corr_id = chatgpt_policy.correlation_id(None, header_corr)
        audit("chatgpt.policy.unavailable", corr_id, reason=POLICY_ERROR)
        return _json(
            503,
            {
                "error": "ChatGPT tool policy unavailable",
                "status": "FAIL_CLOSED",
                "correlationId": corr_id,
            },
        )

    corr_id = chatgpt_policy.correlation_id(None, header_corr)
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer ") or not auth[7:].strip():
        audit("chatgpt.auth.denied", corr_id, reason="missing bearer token")
        return oauth_challenge(corr_id)
    token = auth[7:].strip()
    try:
        claims = verify_token(token)
    except Exception:
        audit("chatgpt.auth.denied", corr_id, reason="invalid bearer token")
        return oauth_challenge(corr_id, invalid=True)

    if request.method == "GET":
        # Authenticated clients can fall back to POST; no unfiltered SSE stream.
        return Response(status_code=405, headers={"allow": "POST, DELETE"})

    subject = {
        "oid": claims.get("oid"),
        "tid": claims.get("tid"),
        "azp": claims.get("azp"),
    }
    body = await request.body()
    upstream_token = UPSTREAM_TOKEN

    if request.method == "POST":
        try:
            payload = json.loads(body or b"null")
        except ValueError:
            audit(
                "chatgpt.policy.decision",
                corr_id,
                decision="DENY",
                reason="invalid JSON",
                subject=subject,
            )
            return _json(
                400,
                {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": "Parse error"},
                },
            )
        batch = payload if isinstance(payload, list) else [payload]
        if not batch:
            return _json(
                400,
                {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32600, "message": "Empty batch"},
                },
            )
        forwarded = []
        for message in batch:
            msg_corr = chatgpt_policy.correlation_id(message, header_corr)
            decision = POLICY.decide(message)
            audit(
                "chatgpt.policy.decision",
                msg_corr,
                decision="ALLOW" if decision.allowed else "DENY",
                method=decision.method,
                tool=decision.tool,
                tier=decision.tier,
                reason=decision.reason,
                subject=subject,
            )
            if not decision.allowed:
                # Fail closed on the whole batch: nothing is forwarded.
                return _json(200, chatgpt_policy.denial(message, decision, msg_corr))
            if decision.tool == "executor.execute":
                # The signed nested request is immutable. Never replace its correlation
                # or attach an installation bearer. No mixed/batched execution.
                try:
                    args = message["params"]["arguments"]
                    signed_request = args["request"]
                    original = signed_request["correlationId"]
                    if (
                        isinstance(payload, list)
                        or "id" not in message
                        or set(args) != {"request"}
                        or not isinstance(original, str)
                        or not isinstance(subject["oid"], str)
                        or str(UUID(original)) != original
                        or str(UUID(subject["oid"])) != subject["oid"]
                        or (header_corr and header_corr != original)
                    ):
                        raise ValueError("invalid execution request")
                    corr_id = original
                    upstream_token = await execution_gateway_token(token)
                except (KeyError, TypeError, ValueError, httpx.HTTPError, OSError):
                    audit("execution.delegation.denied", msg_corr)
                    return _json(
                        403,
                        {"error": "Execution delegation unavailable", "correlationId": msg_corr},
                    )
            elif decision.tool:
                message = chatgpt_policy.with_correlation(message, msg_corr)
                # Both spellings must use caller-bound Graph delegation below.
                # Never route a Microsoft alias to the installation bearer.
                if decision.tool.startswith("m365_"):
                    message["params"]["name"] = decision.tool.replace("_", ".", 1)
                corr_id = msg_corr
            forwarded.append(message)
        if any(
            msg.get("method") == "tools/call"
            and msg["params"]["name"] == "payments.initiate"
            for msg in forwarded
        ):
            # Never forward payment requests with the installation bearer.
            if isinstance(payload, list) or not subject["oid"] or "id" not in payload:
                return _json(
                    400,
                    {
                        "error": "Single user-bound request required",
                        "correlationId": corr_id,
                    },
                )
            try:
                upstream_token = await payment_gateway_token(token)
            except (ValueError, httpx.HTTPError, OSError):
                audit("payment.delegation.denied", corr_id)
                return _json(
                    403,
                    {
                        "error": "Payment delegation unavailable",
                        "correlationId": corr_id,
                    },
                )
        delegated = [
            msg
            for msg in forwarded
            if msg.get("method") == "tools/call"
            and msg["params"]["name"].startswith("m365.")
        ]
        if delegated:
            # Do not send any M365 request to the privileged app-only upstream.
            # Mixed batches are rejected before any tool executes.
            if (
                len(forwarded) != 1
                or not isinstance(subject["oid"], str)
                or not subject["oid"]
            ):
                return _json(
                    400,
                    {
                        "error": "Delegated M365 calls require a single user-bound request",
                        "correlationId": corr_id,
                    },
                )
            reply = await delegated_workiq_call(
                delegated[0], token, subject["oid"], corr_id
            )
            return Response(
                json.dumps([reply] if isinstance(payload, list) else reply),
                media_type="application/json",
                headers={"Cache-Control": "no-store", "X-Correlation-Id": corr_id},
            )
        body = json.dumps(
            forwarded if isinstance(payload, list) else forwarded[0]
        ).encode()

    headers = {
        "Authorization": f"Bearer {upstream_token}",
        "Content-Type": request.headers.get("content-type", "application/json"),
        "Accept": request.headers.get("accept", "application/json, text/event-stream"),
        "X-Correlation-Id": corr_id,
    }
    for h in ("mcp-session-id", "mcp-protocol-version"):
        v = request.headers.get(h)
        if v:
            headers[h] = v
    state = None
    timed_out = False
    try:
        upstream = await forward(request.method, body, headers)
    except httpx.RequestError as exc:
        timed_out = isinstance(exc, httpx.TimeoutException)
        state = "UPSTREAM_TIMEOUT" if timed_out else "UPSTREAM_UNAVAILABLE"
        error_class = type(exc).__name__
    else:
        if request.method == "POST" and unstructured_upstream_failure(upstream):
            state = f"UPSTREAM_HTTP_{upstream.status_code}"
            error_class = "HTTPStatusError"
    if state:
        # A failure may occur after dispatch. Never retry or infer execution.
        # Exclude raw error pages, request data and credentials from diagnostics.
        audit(
            "chatgpt.upstream.unavailable",
            corr_id,
            status=state,
            errorClass=error_class,
        )
        await report_transport_failure(corr_id, state)
        response_headers = {
            "X-Correlation-Id": corr_id,
            "Cache-Control": "no-store",
        }
        if request.method == "POST":
            # Preserve each request's ID, not notifications or client responses.
            errors = [
                {
                    "jsonrpc": "2.0",
                    "id": msg["id"],
                    "error": {
                        "code": -32001,
                        "message": "Sovereign gateway transport unavailable",
                        "data": {
                            "status": state,
                            "correlationId": chatgpt_policy.correlation_id(
                                msg, corr_id
                            ),
                            "outcome": "UNKNOWN",
                        },
                    },
                }
                for msg in forwarded
                if "id" in msg and "method" in msg
            ]
            if errors:
                return Response(
                    json.dumps(errors if isinstance(payload, list) else errors[0]),
                    status_code=200,
                    media_type="application/json",
                    headers=response_headers,
                )
        return Response(status_code=504 if timed_out else 502, headers=response_headers)
    log.info("proxied %s /mcp -> upstream %s", request.method, upstream.status_code)

    content = upstream.content
    content_type = upstream.headers.get("content-type", "application/json")
    removed: list[str] = []
    if content_type.startswith("text/event-stream"):
        text, removed = chatgpt_policy.rewrite_sse(
            content.decode("utf-8", "replace"), POLICY
        )
        content = text.encode()
    elif content_type.startswith("application/json") and content:
        try:
            filtered, removed = POLICY.filter_tools_list(json.loads(content))
            content = json.dumps(filtered).encode()
        except ValueError:
            pass
    if removed:
        audit(
            "chatgpt.policy.tools_filtered",
            corr_id,
            hidden=sorted(removed),
            subject=subject,
        )

    resp_headers = {"content-type": content_type, "x-correlation-id": corr_id}
    v = upstream.headers.get("mcp-session-id")
    if v:
        resp_headers["mcp-session-id"] = v
    return Response(
        content=content, status_code=upstream.status_code, headers=resp_headers
    )
