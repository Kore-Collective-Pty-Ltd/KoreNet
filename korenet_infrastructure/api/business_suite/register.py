"""Register every Business Suite router onto the unified KoreNet FastAPI app.

Called once from ``korenet_infrastructure/api/app.py`` so all module routes show
up under the single Swagger UI at ``/api/docs``. Each router is mounted behind
the platform auth dependency, except health endpoints which remain reachable for
liveness/readiness probes (health routes are defined per-module and the platform
probe layer treats ``*/health`` as public).
"""

from __future__ import annotations

import logging
from typing import Any, List, Optional

from fastapi import FastAPI

logger = logging.getLogger("KoreNet.BusinessSuite")


def register_business_suite(app: FastAPI, auth_dependency: Optional[Any] = None) -> int:
    """Include all business-suite routers on ``app``. Returns module count."""
    from .accounting_router import router as accounting_router
    from .bpm_router import router as bpm_router
    from .driver_router import router as driver_router
    from .finance_router import router as finance_router
    from .fleet_router import router as fleet_router
    from .fleet_router import zero_trust_router
    from .hr_router import router as hr_router
    from .intranet_router import router as intranet_router
    from .neobank_router import router as neobank_router
    from .orchestration_router import router as orchestration_router
    from .suite_router import router as suite_router
    from .ticketing_router import router as ticketing_router
    from .workspace_router import router as workspace_router

    routers = [
        bpm_router, workspace_router, intranet_router, neobank_router,
        ticketing_router, hr_router, accounting_router, finance_router,
        fleet_router, driver_router, suite_router, orchestration_router,
    ]

    dependencies = []
    if auth_dependency is not None:
        from fastapi import Depends

        dependencies = [Depends(auth_dependency)]

    for r in routers:
        app.include_router(r, dependencies=dependencies)

    # The nginx auth_request gate cannot sit behind auth_dependency — it IS the
    # auth check. Mount it unauthenticated or every gated ingress deadlocks.
    app.include_router(zero_trust_router)

    logger.info("Business Suite mounted: %d routers", len(routers))
    return len(routers)
