"""Discover and register all api/fastapi routers into the sovereign FastAPI upstream."""

from __future__ import annotations

import importlib.util
import logging
import os
from pathlib import Path
from typing import Iterable, List, Optional

from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute

logger = logging.getLogger("KoreNet.UnifiedAPI")

_FASTAPI_DIR = Path(__file__).resolve().parents[2] / "api" / "fastapi"


def _is_production() -> bool:
    env = os.environ.get("ASPNETCORE_ENVIRONMENT", os.environ.get("ENVIRONMENT", "")).lower()
    if env in ("production", "prod"):
        return True
    return os.environ.get("KORENET_PRODUCTION", "").lower() in ("1", "true", "yes")


def discover_external_router_modules() -> List[str]:
    """Return sorted module stems for every api/fastapi/*_endpoints.py file."""
    if not _FASTAPI_DIR.is_dir():
        return []
    return sorted(
        path.stem
        for path in _FASTAPI_DIR.glob("*_endpoints.py")
        if path.is_file()
    )


def load_external_router(module_name: str) -> Optional[APIRouter]:
    module_path = _FASTAPI_DIR / f"{module_name}.py"
    if not module_path.exists():
        logger.warning("External FastAPI router module missing: %s", module_path)
        return None

    try:
        spec = importlib.util.spec_from_file_location(
            f"korenet_external_fastapi_{module_name}", module_path
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"Unable to load spec for {module_name}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        router = getattr(module, "router", None)
        if router is None:
            raise AttributeError(f"{module_name} does not expose 'router'")
        return router
    except Exception as exc:  # noqa: BLE001
        msg = f"Could not load external FastAPI router '{module_name}' from {module_path}: {exc}"
        if _is_production():
            raise RuntimeError(msg) from exc
        logger.warning(msg)
        return None


def _route_signature(path: str, methods: Iterable[str]) -> tuple[str, tuple[str, ...]]:
    method_set = methods or {"GET"}
    return path, tuple(sorted(str(method).upper() for method in method_set))


def mount_external_fastapi_routers(app: FastAPI, modules: Optional[List[str]] = None) -> dict[str, int]:
    """Mount api/fastapi routers onto ``app``, skipping duplicate method/path pairs."""
    module_names = modules if modules is not None else discover_external_router_modules()
    registered_signatures = {
        _route_signature(route.path, getattr(route, "methods", None) or [])
        for route in app.routes
        if getattr(route, "path", None) and getattr(route, "methods", None)
    }

    summary: dict[str, int] = {"modules": 0, "mounted": 0, "skipped": 0, "failed": 0}

    for module_name in module_names:
        external_router = load_external_router(module_name)
        if external_router is None:
            summary["failed"] += 1
            continue

        mounted_routes = 0
        skipped_routes = 0

        for route in external_router.routes:
            if not isinstance(route, APIRoute):
                continue

            signature = _route_signature(route.path, route.methods or [])
            if signature in registered_signatures:
                skipped_routes += 1
                logger.info(
                    "Skipped duplicate external FastAPI route from %s: %s %s",
                    module_name,
                    ",".join(signature[1]),
                    signature[0],
                )
                continue

            app.add_api_route(
                path=route.path,
                endpoint=route.endpoint,
                response_model=route.response_model,
                status_code=route.status_code,
                tags=route.tags,
                dependencies=route.dependencies,
                summary=route.summary,
                description=route.description,
                response_description=route.response_description,
                responses=route.responses,
                deprecated=route.deprecated,
                methods=list(route.methods or []),
                operation_id=route.operation_id,
                response_model_include=route.response_model_include,
                response_model_exclude=route.response_model_exclude,
                response_model_by_alias=route.response_model_by_alias,
                response_model_exclude_unset=route.response_model_exclude_unset,
                response_model_exclude_defaults=route.response_model_exclude_defaults,
                response_model_exclude_none=route.response_model_exclude_none,
                include_in_schema=route.include_in_schema,
                response_class=route.response_class,
                name=route.name,
                openapi_extra=route.openapi_extra,
                generate_unique_id_function=route.generate_unique_id_function,
            )
            registered_signatures.add(signature)
            mounted_routes += 1

        summary["modules"] += 1
        summary["mounted"] += mounted_routes
        summary["skipped"] += skipped_routes
        logger.info(
            "Included external FastAPI router: %s (mounted=%d skipped=%d)",
            module_name,
            mounted_routes,
            skipped_routes,
        )

    return summary
