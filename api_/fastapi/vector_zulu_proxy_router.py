"""Transparent bridge from the public gateway to Vector Zulu proposal APIs."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response
from korenet_api_proxy import proxy_to_korenet_api

router = APIRouter(
    prefix="/api/v1/vector-zulu/proposals",
    tags=["Vector Zulu"],
)


@router.get("/{transfer_id}/approval", response_model=None)
async def get_proposal_approval(transfer_id: str, request: Request) -> Response:
    return await proxy_to_korenet_api(
        "GET",
        f"/api/v1/vector-zulu/proposals/{transfer_id}/approval",
        request,
        preserve_response=True,
    )


@router.post("/{transfer_id}/authorize", response_model=None)
async def authorize_proposal(transfer_id: str, request: Request) -> Response:
    return await proxy_to_korenet_api(
        "POST",
        f"/api/v1/vector-zulu/proposals/{transfer_id}/authorize",
        request,
        raw_body=await request.body(),
        preserve_response=True,
    )
