import os
import hmac
import json
from urllib.request import urlopen, Request
from mcp.server.fastmcp import FastMCP
from starlette.responses import PlainTextResponse

TOKEN = os.environ["BENJII_MCP_TOKEN"]
if len(TOKEN) < 32:
    raise RuntimeError("Adapter token must be at least 32 characters")
BASE = "http://benjii-prime.default.svc.cluster.local:80"
mcp = FastMCP("benjii-prime", host="0.0.0.0", port=8080,
              stateless_http=True, json_response=True)

def read(path):
    with urlopen(Request(BASE + path, headers={"Accept": "application/json"}), timeout=10) as response:
        return json.loads(response.read(1048577))

@mcp.tool()
def health() -> dict:
    """Read actual Benjii Prime health."""
    return read("/healthz")

@mcp.tool()
def status() -> dict:
    """Read actual Benjii Prime authority status."""
    return read("/api/v1/prime/status")

@mcp.tool()
def bindings() -> dict:
    """Read actual control plane bindings."""
    return read("/api/v1/controlplane/bindings")

class Auth:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = dict(scope["headers"])
            supplied = headers.get(b"authorization", b"")
            if not hmac.compare_digest(supplied, ("Bearer " + TOKEN).encode()):
                await PlainTextResponse("Unauthorized", status_code=401)(scope, receive, send)
                return
        await self.app(scope, receive, send)

app = Auth(mcp.streamable_http_app())
