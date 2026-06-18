"""Banking rails dispatch on the production API gateway (before /api/v1 proxy)."""
from __future__ import annotations

import logging
import os

from fastapi import Depends, FastAPI

from korenet_infrastructure.api.rails_router import (
    rails_router,
    swift_pacs_router,
    transfer_router,
)
from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher

logger = logging.getLogger(__name__)


def _init_rail_dispatcher(app: FastAPI) -> None:
    if getattr(app.state, "rail_dispatcher", None) is not None:
        return
    dispatcher = RailDispatcher()
    dispatcher.initialize(
        credentials={
            "client_id": os.environ.get("KORENET_CLIENT_ID", "korenet-api"),
            "client_secret": os.environ.get("KORENET_CLIENT_SECRET", ""),
            "api_key": os.environ.get("KORENET_API_KEY", ""),
        },
        lick_variants=["LICK-OMNIVISION", "LICK-SOVEREIGN"],
        uv_variants=["UV-CORE", "UV-UNIVERSAL"],
    )
    app.state.rail_dispatcher = dispatcher
    logger.info("RailDispatcher initialized on API gateway")


def register_rails_gateway(app: FastAPI, auth_dependency) -> None:
    """Mount rails routes locally so /api/v1/rails/* is not proxied to KoreNet.API."""
    _init_rail_dispatcher(app)
    deps = [Depends(auth_dependency)]
    app.include_router(rails_router, dependencies=deps)
    app.include_router(swift_pacs_router, dependencies=deps)
    app.include_router(transfer_router, dependencies=deps)
    logger.info("Rails gateway endpoints mounted at /api/v1/rails and /api/v1/swift-pacs")
