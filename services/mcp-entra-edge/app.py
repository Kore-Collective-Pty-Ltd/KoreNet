"""KoreNet MCP Entra edge — validates Microsoft Entra OAuth JWTs and proxies
to the sovereign MCP gateway with its static bearer token injected upstream.

ChatGPT (or any MCP client) completes OAuth against login.microsoftonline.com;
the resulting Bearer JWT is verified here (signature via Entra JWKS, issuer,
audience, tenant, expiry) and the request is forwarded to the sovereign MCP
endpoint with the gateway credential attached server-side. The gateway token
never leaves the cluster.
"""
import os, time, json, urllib.request, logging
import jwt
from jwt import PyJWKClient
from fastapi import FastAPI, Request, Response
import httpx

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("mcp-entra-edge")

TENANT_ID = os.environ["ENTRA_TENANT_ID"]
CLIENT_ID = os.environ["ENTRA_CLIENT_ID"]          # app registration (client) id
ACCEPTED_AUDIENCES = {
    CLIENT_ID,
    f"api://{CLIENT_ID}",
    "api://korenet-production",
}
UPSTREAM = os.environ.get("MCP_UPSTREAM", "https://mcp-sovereign.korenet.cloud/mcp")
UPSTREAM_TOKEN = os.environ["MCP_UPSTREAM_TOKEN"]
ISSUER = f"https://login.microsoftonline.com/{TENANT_ID}/v2.0"
JWKS_URL = f"https://login.microsoftonline.com/{TENANT_ID}/discovery/v2.0/keys"

jwks = PyJWKClient(JWKS_URL, cache_keys=True, lifespan=3600)
app = FastAPI(title="korenet-mcp-entra-edge")


@app.get("/health")
def health():
    return {"ok": True, "upstream": UPSTREAM.split("/")[2]}


@app.get("/.well-known/oauth-protected-resource")
def protected_resource():
    return {
        "resource": "https://mcp-sovereign-entra.korenet.cloud/mcp",
        "authorization_servers": [ISSUER],
        "scopes_supported": [
            "openid", "profile", "email", "offline_access",
            f"api://{CLIENT_ID}/user_impersonation",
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
            "openid", "profile", "email", "offline_access",
            f"api://{CLIENT_ID}/user_impersonation",
        ],
    }


@app.api_route("/mcp", methods=["GET", "POST", "DELETE"])
async def mcp_proxy(request: Request):
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return Response(json.dumps({"error": "missing bearer token"}), status_code=401,
                        media_type="application/json")
    token = auth[7:].strip()
    try:
        signing_key = jwks.get_signing_key_from_jwt(token)
        header = jwt.get_unverified_header(token)
        claims = jwt.decode(
            token, signing_key.key,
            algorithms=["RS256"],
            audience=None,
            issuer=ISSUER,
            options={"require": ["exp", "iss", "aud", "tid"]},
        )
        aud = claims.get("aud")
        auds = aud if isinstance(aud, list) else [aud]
        if not any(a in ACCEPTED_AUDIENCES for a in auds):
            raise jwt.InvalidAudienceError("unrecognised audience")
        if claims.get("tid") != TENANT_ID:
            raise jwt.InvalidTokenError("wrong tenant")
    except Exception as exc:
        try:
            unverified = jwt.decode(token, options={"verify_signature": False})
            log.warning("token rejected: %s | iss=%s aud=%s tid=%s azp=%s",
                        exc, unverified.get("iss"), unverified.get("aud"),
                        unverified.get("tid"), unverified.get("azp"))
        except Exception:
            log.warning("token rejected: %s", exc)
        return Response(json.dumps({"error": "invalid token", "detail": str(exc)[:120]}),
                        status_code=401, media_type="application/json")

    body = await request.body()
    headers = {
        "Authorization": f"Bearer {UPSTREAM_TOKEN}",
        "Content-Type": request.headers.get("content-type", "application/json"),
        "Accept": request.headers.get("accept", "application/json, text/event-stream"),
    }
    for h in ("mcp-session-id", "mcp-protocol-version"):
        v = request.headers.get(h)
        if v:
            headers[h] = v
    async with httpx.AsyncClient(timeout=60.0) as client:
        upstream = await client.request(
            request.method, UPSTREAM, content=body, headers=headers)
    log.info("proxied %s /mcp -> upstream %s", request.method, upstream.status_code)
    resp_headers = {"content-type": upstream.headers.get("content-type", "application/json")}
    for h in ("mcp-session-id",):
        v = upstream.headers.get(h)
        if v:
            resp_headers[h] = v
    return Response(content=upstream.content, status_code=upstream.status_code,
                    headers=resp_headers)
