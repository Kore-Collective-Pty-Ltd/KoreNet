"""Sovereign global stack routes proxied to KoreNet.API SovereignGlobalStackController."""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, Request

from korenet_infrastructure.api.korenet_upstream_proxy import proxy_to_korenet_api

sovereign_stack_router = APIRouter(prefix="/api/v1/sovereign/stack", tags=["SovereignStack"])

_STACK_PREFIX = "/api/v1/sovereign/stack"


async def _proxy(
    method: str,
    request: Request,
    suffix: str,
    body: Dict[str, Any] | None = None,
) -> Any:
    path = f"{_STACK_PREFIX}/{suffix.strip('/')}" if suffix else _STACK_PREFIX
    return await proxy_to_korenet_api(method, path, request, json_body=body)


@sovereign_stack_router.get("/health")
async def sovereign_stack_health(request: Request) -> Any:
    return await _proxy("GET", request, "health")


@sovereign_stack_router.post("/provision/global")
async def provision_global(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _proxy("POST", request, "provision/global", body)


@sovereign_stack_router.post("/orchestrate-all")
@sovereign_stack_router.post("/orchestrate")
@sovereign_stack_router.post("/run")
async def orchestrate_all(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _proxy("POST", request, "orchestrate-all", body)


@sovereign_stack_router.post("/bank-registration/register")
async def sovereign_bank_registration_register(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _proxy("POST", request, "bank-registration/register", body)


@sovereign_stack_router.post("/bank-registration/pair")
async def sovereign_bank_registration_pair(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _proxy("POST", request, "bank-registration/pair", body)
