"""Forward collected bank files to the inward-confirmation-ingestor.

Implements the WEBHOOK_HANDOVER contract: raw UTF-8 body, unmodified bytes,
``X-Kore-Signature: sha256=<hmac>`` over the exact body, no JSON wrapping.
Files that cannot be classified are NOT posted — a wrong-route capture is worse
than a skipped file because the ingestor would record evidence under the wrong
message type.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import uuid
from typing import Optional

import httpx

from .collect import CollectedFile

logger = logging.getLogger("edge-gateway.ingestor")

#: filename → ingestor route. Order matters: first match wins.
_ROUTE_MAP = (
    (r"camt\.?052", "/api/v1/inward/camt052"),
    (r"camt\.?053", "/api/v1/inward/camt053"),
    (r"camt\.?054", "/api/v1/inward/camt054"),
    (r"camt\.?029", "/api/v1/inward/camt029"),
    (r"camt\.?056", "/api/v1/inward/camt056"),
    (r"pacs\.?002", "/api/v1/inward/pacs002"),
    (r"pain\.?002", "/api/v1/inward/pain002"),
    (r"mt910|\.910", "/api/v1/inward/mt910"),
    (r"mt900|\.900", "/api/v1/inward/mt900"),
    (r"mt940|\.940|\.sta$", "/api/v1/inward/mt940"),
    (r"mt942|\.942", "/api/v1/inward/mt942"),
    (r"mt950|\.950", "/api/v1/inward/mt950"),
    (r"mt199|\.199", "/api/v1/inward/mt199"),
    (r"mt299|\.299", "/api/v1/inward/mt299"),
    (r"mt012|\.012", "/api/v1/inward/mt012"),
    (r"mt019|\.019", "/api/v1/inward/mt019"),
)


def classify(name: str) -> Optional[str]:
    lowered = name.lower()
    for pattern, route in _ROUTE_MAP:
        if re.search(pattern, lowered):
            return route
    return None


def _signature(secret: str, body: bytes) -> str:
    return (
        "sha256="
        + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    )


def post_to_ingestor(
    ingestor_url: str,
    secret: str,
    file: CollectedFile,
    *,
    timeout: int = 30,
) -> dict:
    """POST one raw bank file to the correct ingestor route. Returns metadata."""
    route = classify(file.name)
    if route is None:
        raise ValueError(
            f"unclassified bank file {file.name!r} — not posting; unknown "
            "message type cannot be evidence"
        )
    correlation_id = str(uuid.uuid4())
    content_type = (
        "application/xml; charset=utf-8"
        if file.content.lstrip()[:1] == b"<"
        else "text/plain; charset=utf-8"
    )
    resp = httpx.post(
        ingestor_url + route,
        content=file.content,
        headers={
            "Content-Type": content_type,
            "X-Kore-Signature": _signature(secret, file.content),
            "X-Correlation-Id": correlation_id,
        },
        timeout=timeout,
    )
    result = {
        "file": file.name,
        "route": route,
        "httpStatus": resp.status_code,
        "correlationId": correlation_id,
        "sha256": file.sha256,
    }
    if resp.status_code in (200, 201):
        try:
            result["isNew"] = resp.json().get("isNew", True)
        except Exception:
            result["isNew"] = None
        logger.info("ingestor accepted %s -> %s", file.name, route)
    else:
        logger.error(
            "ingestor rejected %s -> %s HTTP %s: %s",
            file.name,
            route,
            resp.status_code,
            resp.text[:300],
        )
    return result
