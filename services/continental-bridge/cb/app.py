"""Continental Bridge — deployable service surface.

Wraps the korenet_infrastructure.bridges.continental_bridge library router
(/api/v1/bridge/*) behind the fleet security posture. The library owns the
domain; this process owns identity, health and transport.

Every endpoint the router exposes is read-only or KORS-gated — this service
never submits, moves or settles value.
"""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse

# The bridge domain library ships inside the image at /app/korenet_infrastructure
_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from korenet_infrastructure.bridges.continental_bridge.router import router  # noqa: E402

from .security import FleetSecurity  # noqa: E402

app = FastAPI(title="KoreNet Continental Bridge", version="1.0.0")
SECURITY = FleetSecurity("continental-bridge", "CB", enforce_default=True)
app.state.fleet_security = SECURITY
app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "continental-bridge", "version": app.version}


@app.get("/readyz")
def readyz():
    catalog_ready = False
    try:
        from korenet_infrastructure.bridges.continental_bridge.router import _registry
        catalog_ready = _registry.configured
    except Exception:
        pass
    checks = {
        "catalogsLoaded": catalog_ready,
        "authEnforced": SECURITY.auth_enforce,
        "jwtKeyProvisioned": bool(SECURITY.jwt_public_key),
    }
    ready = all(checks.values())
    return JSONResponse(
        status_code=200 if ready else 503,
        content={"status": "ready" if ready else "not_ready",
                 "service": "continental-bridge", "checks": checks},
    )
