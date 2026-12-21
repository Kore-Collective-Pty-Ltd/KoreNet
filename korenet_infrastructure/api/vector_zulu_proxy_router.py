"""Transparent public bridge for Vector Zulu proposal authorization."""

from __future__ import annotations

import os

from fastapi import APIRouter, Request, Response

from korenet_infrastructure.api.korenet_upstream_proxy import proxy_to_korenet_api

VECTOR_ZULU_API_UPSTREAM = os.getenv(
    "VECTOR_ZULU_API_UPSTREAM",
    "http://korenet-api.korenet.svc.cluster.local:8080",
).rstrip("/")

vector_zulu_proxy_router = APIRouter(
    prefix="/api/v1/vector-zulu/proposals",
    tags=["Vector Zulu"],
)


@vector_zulu_proxy_router.get("/{transfer_id}/approval", response_model=None)
async def get_proposal_approval(transfer_id: str, request: Request) -> Response:
    return await proxy_to_korenet_api(
        "GET",
        f"/api/v1/vector-zulu/proposals/{transfer_id}/approval",
        request,
        preserve_response=True,
        upstream=VECTOR_ZULU_API_UPSTREAM,
    )


@vector_zulu_proxy_router.post("/{transfer_id}/authorize", response_model=None)
async def authorize_proposal(transfer_id: str, request: Request) -> Response:
    return await proxy_to_korenet_api(
        "POST",
        f"/api/v1/vector-zulu/proposals/{transfer_id}/authorize",
        request,
        raw_body=await request.body(),
        preserve_response=True,
        upstream=VECTOR_ZULU_API_UPSTREAM,
    )
