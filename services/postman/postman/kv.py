"""NOMFC postbox writer — Key Vault as the bank's pickup box.

The postman writes the instruction envelope into ``kv-nomfc-<bic>`` as a
secret version. The bank's agreed channel (their agent, an ops runbook, an
SFTP pickup, a human teller process) reads the postbox — postman does not
model the pickup, it only proves the drop.

Fail-closed: a vault that is missing, unreachable, or denies write is a hard
delivery failure — the caller is told, an audit event is emitted, and NOTHING
is reported delivered. Idempotent: a postbox entry whose stored digest equals
the payload digest is the same delivery replayed, not a second drop.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger("postman.kv")

_secret_client_cache: Dict[str, Any] = {}
_credential = None


class PostboxUnavailable(RuntimeError):
    """Vault unreachable or write denied — delivery did not happen."""


class PostboxConflict(RuntimeError):
    """Same instruction identity resubmitted with DIFFERENT content.

    Payment-truth dedupe semantics: an instruction id is bound to one
    instruction hash. A mutated payload under a taken instruction_id is an
    ambiguity that must fail closed — never silently overwrite the postbox
    entry the bank may already have picked up."""


def _get_credential():
    global _credential
    if _credential is None:
        from azure.identity import DefaultAzureCredential

        _credential = DefaultAzureCredential()
    return _credential


def _client(vault_name: str):
    from azure.keyvault.secrets import SecretClient

    if vault_name not in _secret_client_cache:
        _secret_client_cache[vault_name] = SecretClient(
            vault_url=f"https://{vault_name}.vault.azure.net/",
            credential=_get_credential(),
        )
    return _secret_client_cache[vault_name]


def _secret_name(instruction_id: str) -> str:
    """KV secret names: [0-9a-zA-Z-], <=127 chars. Deterministic + digest suffix."""
    safe = re.sub(r"[^0-9a-zA-Z-]", "-", instruction_id)[:100]
    digest = hashlib.sha256(instruction_id.encode()).hexdigest()[:16]
    return f"instr-{safe}-{digest}"[:127]


def deliver_to_postbox(
    vault_name: str,
    instruction_id: str,
    envelope: Dict[str, Any],
) -> Dict[str, Any]:
    """Write the instruction into the NOMFC postbox. Idempotent on digest.

    Returns a delivery record on success; raises PostboxUnavailable on any
    failure — the caller must surface it, never swallow it.
    """
    from azure.core.exceptions import (
        ClientAuthenticationError,
        HttpResponseError,
        ResourceNotFoundError,
        ServiceRequestError,
    )

    payload = json.dumps(envelope, separators=(",", ":"), sort_keys=True, default=str)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    name = _secret_name(instruction_id)

    try:
        client = _client(vault_name)
    except Exception as exc:  # credential/client construction
        raise PostboxUnavailable(
            f"cannot construct vault client for {vault_name}: {exc}"
        ) from exc

    try:
        existing = client.get_secret(name)
        if existing.value == payload:
            return {
                "delivered": True,
                "idempotentReplay": True,
                "vault": vault_name,
                "secretName": name,
                "digest": f"sha256:{digest}",
                "version": existing.properties.version if existing.properties else None,
            }
        # Same deterministic secret name (same instruction_id) but different
        # payload — a mutation/replay ambiguity. Refuse rather than overwrite
        # evidence the bank may already have consumed (fail closed).
        raise PostboxConflict(
            f"instruction {instruction_id!r} already delivered with different "
            "content; refusing to overwrite the postbox entry"
        )
    except ResourceNotFoundError:
        pass
    except (ClientAuthenticationError, HttpResponseError, ServiceRequestError) as exc:
        raise PostboxUnavailable(
            f"postbox {vault_name} read failed for {name}: {exc.message or exc}"
        ) from exc

    try:
        result = client.set_secret(name, payload, content_type="application/json")
        client.set_secret(
            f"{name}-meta",
            json.dumps({
                "instructionId": instruction_id,
                "digest": f"sha256:{digest}",
                "deliveredBy": "postman",
            }),
            content_type="application/json",
        )
    except (ClientAuthenticationError, HttpResponseError, ServiceRequestError) as exc:
        raise PostboxUnavailable(
            f"postbox {vault_name} write denied for {name}: {exc.message or exc}"
        ) from exc

    return {
        "delivered": True,
        "idempotentReplay": False,
        "vault": vault_name,
        "secretName": name,
        "digest": f"sha256:{digest}",
        "version": result.properties.version if result.properties else None,
    }
