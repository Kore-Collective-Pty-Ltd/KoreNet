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
import threading
import time
from typing import Optional

logger = logging.getLogger("korenet.lick_key_shim")

# Suppress noisy IMDS 400 traces when running off-Azure (local dev / CI).
logging.getLogger("azure").setLevel(logging.WARNING)
logging.getLogger("azure.identity").setLevel(logging.WARNING)
logging.getLogger("azure.core.pipeline.policies.http_logging_policy").setLevel(logging.WARNING)

_VAULT_NAME = os.environ.get("AZURE_VAULT_NAME", "koreconfigsa")
_LICK_SECRET_NAMES = (
    "lick-signing-key",
    "KORE-LICK-HMAC-KEY",
    "LICK-HMAC-KEY",
)
_SB_ERROR_TOPIC = "korenet-vault-errors"

# Cached key to avoid repeated KV calls within a process lifetime
_cached_key: Optional[bytes] = None
_cache_lock = threading.Lock()
_credential = None
_credential_lock = threading.Lock()


def _on_azure_host() -> bool:
    """True when running on Azure (AKS/VM) where IMDS managed identity or
    Workload Identity is valid. Workload Identity pods do NOT set the IMDS
    markers (MSI_ENDPOINT etc.) — they inject AZURE_FEDERATED_TOKEN_FILE plus
    AZURE_CLIENT_ID/AZURE_TENANT_ID — so detect that case too, otherwise the
    credential is built with workload identity excluded and Key Vault auth
    fail-closes on every WI pod.
    """
    return bool(
        os.environ.get("MSI_ENDPOINT")
        or os.environ.get("IDENTITY_ENDPOINT")
        or os.environ.get("AZURE_POD_IDENTITY_AUTHORITY_HOST")
        or os.environ.get("AKS_CLUSTER_NAME")
        or os.environ.get("AZURE_FEDERATED_TOKEN_FILE")
        or (os.environ.get("AZURE_CLIENT_ID") and os.environ.get("AZURE_TENANT_ID"))
    )


def get_azure_credential():
    """Shared DefaultAzureCredential — skips IMDS off-Azure to avoid 400 spam."""
    global _credential
    if _credential is not None:
        return _credential
    with _credential_lock:
        if _credential is not None:
            return _credential
        from azure.identity import DefaultAzureCredential

        if _on_azure_host():
            _credential = DefaultAzureCredential()
        else:
            _credential = DefaultAzureCredential(
                exclude_managed_identity_credential=True,
                exclude_workload_identity_credential=True,
            )
        return _credential


def fetch_lick_hmac_key_from_azure() -> bytes:
    """
    Fetch LICK HMAC key — fail-closed production replacement.
    Raises RuntimeError if key cannot be retrieved.
    NEVER returns a hardcoded fallback.
    """
    global _cached_key
    if _cached_key is not None:
        return _cached_key

    with _cache_lock:
        if _cached_key is not None:
            return _cached_key

        # Priority 1: operator-injected env var (must be set from KV-derived value by CI/CD)
        env_key = (
            os.environ.get("KORE_LICK_HMAC_KEY")
            or os.environ.get("LICK_HMAC_KEY")
            or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
            or os.environ.get("LICK_HMAC_SECRET")
            or os.environ.get("LICK__HmacKey")
        )
        if env_key:
            logger.info("[LICK_KEY_SHIM] Using LICK HMAC key from operator-injected env var")
            _cached_key = get_lick_key_bytes(env_key)
            return _cached_key

        # Priority 2: Azure Key Vault via shared credential
        try:
            from azure.core.exceptions import ResourceNotFoundError
            from azure.keyvault.secrets import SecretClient
        except ImportError as exc:
            _publish_vault_error(
                "azure SDK not installed",
                "azure-identity and azure-keyvault-secrets are required",
            )
            raise RuntimeError(
                "[LICK_KEY_SHIM] CRITICAL: azure-identity / azure-keyvault-secrets not installed. "
                "Install: pip install azure-identity azure-keyvault-secrets. Fail-closed."
            ) from exc

        vault_url = f"https://{_VAULT_NAME}.vault.azure.net"
        try:
            client = SecretClient(vault_url=vault_url, credential=get_azure_credential())
            errors: list[str] = []
            for secret_name in _LICK_SECRET_NAMES:
                try:
                    secret_value = client.get_secret(secret_name).value
                except ResourceNotFoundError:
                    errors.append(f"{secret_name}: not found")
                    continue
                except Exception as exc:
                    errors.append(f"{secret_name}: {exc}")
                    continue
                if not secret_value:
                    errors.append(f"{secret_name}: empty")
                    continue
                try:
                    key_bytes = base64.b64decode(secret_value)
                except Exception:
                    key_bytes = secret_value.encode("utf-8")
                logger.info(
                    "[LICK_KEY_SHIM] LICK HMAC key from KV secret '%s' (%s bytes)",
                    secret_name,
                    len(key_bytes),
                )
                _cached_key = key_bytes
                return _cached_key

            detail = "; ".join(errors) or "no secrets tried"
            _publish_vault_error(",".join(_LICK_SECRET_NAMES), detail)
            raise RuntimeError(
                f"[LICK_KEY_SHIM] CRITICAL: No LICK HMAC key in {vault_url} "
                f"(tried {_LICK_SECRET_NAMES}). Fail-closed. {detail}"
            )

        except RuntimeError:
            raise
        except Exception as exc:
            _publish_vault_error(
                ",".join(_LICK_SECRET_NAMES),
                f"DefaultAzureCredential KV retrieval failed: {exc}",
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
        ns = os.environ.get(
            "AZURE_SERVICEBUS_NAMESPACE",
<<<<<<< origin/main
            "korenet-sbus-alias.servicebus.windows.net"
=======
            "korenet-servicebus-premium.servicebus.windows.net"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        )
        cred = get_azure_credential()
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
