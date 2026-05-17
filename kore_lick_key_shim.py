"""
KoreNet LICK Key Shim — Drop-in replacement for fetch_lick_hmac_key_from_azure()
=================================================================================
Replaces the hardcoded-fallback pattern across 20+ payment execution scripts.

MIGRATION:
  In each execute_*.py that contains:
    def fetch_lick_hmac_key_from_azure() -> Optional[bytes]:
        ...
        return b"kore-lick-hmac-secret-key-v7-..."  # HARDCODED FALLBACK

  Replace the function with an import:
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure, get_lick_key_bytes

DOCTRINE:
  - NEVER returns hardcoded fallback key bytes
  - NEVER silently falls back to local generation
  - Fail-closed: raises RuntimeError if KV unavailable
  - Env var KORE_LICK_HMAC_KEY accepted ONLY from operator-injected secret (not hardcoded default)
  - Error published to korenet-vault-errors topic before raising

Auth chain (in order):
  1. KORE_LICK_HMAC_KEY env var (operator injection — must be set from KV-derived value)
  2. DefaultAzureCredential → koreconfigsa KV (Workload Identity / AZ CLI)
  3. FAIL CLOSED — raise RuntimeError, publish to korenet-vault-errors
"""

from __future__ import annotations

import base64
import json
import logging
import os
import time
from typing import Optional

logger = logging.getLogger("korenet.lick_key_shim")

_VAULT_NAME = os.environ.get("AZURE_VAULT_NAME", "koreconfigsa")
_LICK_SECRET_NAME = "lick-signing-key"
_SB_ERROR_TOPIC = "korenet-vault-errors"

# Cached key to avoid repeated KV calls within a process lifetime
_cached_key: Optional[bytes] = None


def fetch_lick_hmac_key_from_azure() -> bytes:
    """
    Fetch LICK HMAC key — fail-closed production replacement.
    Raises RuntimeError if key cannot be retrieved.
    NEVER returns a hardcoded fallback.
    """
    global _cached_key
    if _cached_key is not None:
        return _cached_key

    # Priority 1: operator-injected env var (must be set from KV-derived value by CI/CD)
    env_key = os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_SECRET")
    if env_key:
        logger.info("[LICK_KEY_SHIM] Using LICK HMAC key from operator-injected env var")
        result = get_lick_key_bytes(env_key)
        _cached_key = result
        return result

    # Priority 2: Azure Key Vault via DefaultAzureCredential
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient
    except ImportError as exc:
        _publish_vault_error(
            "azure SDK not installed",
            "azure-identity and azure-keyvault-secrets are required"
        )
        raise RuntimeError(
            "[LICK_KEY_SHIM] CRITICAL: azure-identity / azure-keyvault-secrets not installed. "
            "Install: pip install azure-identity azure-keyvault-secrets. Fail-closed."
        ) from exc

    vault_url = f"https://{_VAULT_NAME}.vault.azure.net"
    try:
        credential = DefaultAzureCredential()
        client = SecretClient(vault_url=vault_url, credential=credential)
        secret_value = client.get_secret(_LICK_SECRET_NAME).value

        if not secret_value:
            _publish_vault_error(_LICK_SECRET_NAME, "Secret value is empty in Key Vault")
            raise RuntimeError(
                f"[LICK_KEY_SHIM] CRITICAL: Secret '{_LICK_SECRET_NAME}' in {vault_url} "
                "is empty. Fail-closed."
            )

        try:
            key_bytes = base64.b64decode(secret_value)
        except Exception:
            key_bytes = secret_value.encode("utf-8")

        logger.info(f"[LICK_KEY_SHIM] LICK HMAC key retrieved from KV ({len(key_bytes)} bytes)")
        _cached_key = key_bytes
        return key_bytes

    except RuntimeError:
        raise
    except Exception as exc:
        _publish_vault_error(
            _LICK_SECRET_NAME,
            f"DefaultAzureCredential KV retrieval failed: {exc}"
        )
        raise RuntimeError(
            f"[LICK_KEY_SHIM] CRITICAL: Cannot retrieve LICK HMAC key from {vault_url}. "
            f"Fail-closed. No fallback. Error: {exc}"
        ) from exc


def get_lick_key_bytes(secret: str) -> bytes:
    """
    Convert secret string to bytes — base64 preferred, UTF-8 fallback.
    Raises RuntimeError on empty input (no hardcoded fallback).
    """
    if not secret:
        raise RuntimeError(
            "[LICK_KEY_SHIM] CRITICAL: get_lick_key_bytes called with empty secret. "
            "Fail-closed. Cannot proceed without a valid LICK HMAC key."
        )
    try:
        return base64.b64decode(secret)
    except Exception:
        return secret.encode("utf-8")


def _publish_vault_error(secret_name: str, detail: str) -> None:
    """Best-effort: publish structured error to korenet-vault-errors."""
    import uuid
    envelope = {
        "correlationId": str(uuid.uuid4()),
        "severity": "CRITICAL",
        "topic": _SB_ERROR_TOPIC,
        "source": "kore-lick-key-shim",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "error": {
            "code": "LICK_KEY_RETRIEVAL_FAILED",
            "message": f"Failed to retrieve LICK HMAC key '{secret_name}'",
            "category": "vault",
            "detail": detail,
        },
        "context": {"vaultName": _VAULT_NAME, "secretName": secret_name},
    }
    logger.critical(json.dumps(envelope))
    try:
        from azure.servicebus import ServiceBusClient, ServiceBusMessage
        from azure.identity import DefaultAzureCredential
        ns = os.environ.get(
            "AZURE_SERVICEBUS_NAMESPACE",
            "korenet-bond-servicebus.servicebus.windows.net"
        )
        cred = DefaultAzureCredential()
        with ServiceBusClient(fully_qualified_namespace=ns, credential=cred) as sbc:
            with sbc.get_topic_sender(_SB_ERROR_TOPIC) as sender:
                sender.send_messages(ServiceBusMessage(
                    body=json.dumps(envelope).encode("utf-8"),
                    content_type="application/json",
                    application_properties={
                        "correlationId": envelope["correlationId"],
                        "severity": "CRITICAL",
                    },
                ))
    except Exception:
        pass  # Never raise from error publisher
