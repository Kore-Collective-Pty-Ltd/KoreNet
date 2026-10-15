"""KoreNet Business Suite API ΓÇö standalone unified API for every business module.

Mounts the full Business Suite router set (BPM, Workspace, Intranet, Neobank,
Ticketing, HR, Accounting, Finance, Fleet, Driver, Suite aggregator) plus the
Project Management Office router, so the Business Suite portal
(suite.korenet.cloud) renders live KPIs from a single API.

These routers are the real, no-stub implementations from
``korenet_infrastructure.api.business_suite`` (event-sourced EntityStore over the
audit-trail store, with the AGENTS.md volatile in-memory fallback when
``KORENET_SQL_CONNECTION_STRING`` is unset). This service exists so the suite API
can ship independently of the large core payment/settlement API image.

Access is anonymous at the app layer (ingress mTLS / zero-trust is the security
boundary), matching how the portal consumes it. No financial execution occurs
here ΓÇö the modules are business-operations observability + CRUD only.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from fastapi import FastAPI

logging.basicConfig(level=logging.INFO)
_LOG = logging.getLogger("business-suite-api")


def create_app() -> FastAPI:
    app = FastAPI(
        title="KoreNet Business Suite API",
        version="7.7.7",
        description="Unified API for the KoreNet Business Suite modules.",
    )

    from korenet_infrastructure.api.business_suite.register import (
        register_business_suite,
    )

    module_count = register_business_suite(app)  # anonymous (no auth dependency)
    _LOG.info("Business Suite mounted: %d module routers", module_count)

    # Project Management Office (/api/v1/pmo/*, /api/v1/projects/*).
    pmo_mounted = False
    try:
        from korenet_infrastructure.api.project_office_router import (
            router as project_office_router,
        )

        app.include_router(project_office_router)
        pmo_mounted = True
        _LOG.info("Project Office router mounted")
    except Exception as exc:  # noqa: BLE001
        _LOG.error("PMO router mount failed (non-fatal): %s", exc)

    @app.get("/healthz")
    def healthz() -> Dict[str, Any]:
        return {"status": "ok", "modules": module_count, "pmo": pmo_mounted}

    @app.get("/readyz")
    def readyz() -> Dict[str, str]:
        return {"status": "ready"}

    return app


app = create_app()


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8080")),
        log_level="info",
    )
