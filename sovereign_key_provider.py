"""
KoreNet Sovereign Key Provider — Production Module
===================================================
Provides fail-closed access to:
  - LICK HMAC signing key (koreconfigsa/lick-signing-key)
  - JWT HMAC key (koreconfigsa/jwt-hmac-key)
  - Service Bus connection string (koreconfigsa/sb-connection-string)
  - Graph client secret (koreconfigsa/graph-client-secret)

DOCTRINE:
  - NEVER generates fallback keys
  - NEVER hardcodes secrets
  - NEVER silently falls back to local generation
  - Fail-closed: if KV is unavailable, raise RuntimeError immediately
  - All errors published to korenet-vault-errors Service Bus topic

Authentication:
  - In-cluster: Workload Identity via DefaultAzureCredential
  - Local dev: azure-cli credential (az login required, no service principal secrets)

Usage:
  from sovereign_key_provider import SovereignKeyProvider
  kp = SovereignKeyProvider()
  hmac_key = kp.get_lick_hmac_key()
"""

from __future__ import annotations

import json
import logging
import os
import time
from functools import lru_cache
from typing import Optional

logger = logging.getLogger("korenet.sovereign_key_provider")


class SovereignKeyProvider:
    """
    Production-only Key Vault key provider.
    Fail-closed: raises RuntimeError if any secret cannot be retrieved.
    No fallbacks, no local generation, no hardcoding.
    """

    _VAULT_URL_ENV = "KORENET_KV_URL"
    _DEFAULT_VAULT_URL = "https://koreconfigsa.vault.azure.net/"
    _SB_ERROR_TOPIC = "korenet-vault-errors"

    # Secret names in koreconfigsa
    _SECRET_LICK_HMAC       = "lick-signing-key"
    _SECRET_JWT_HMAC        = "jwt-hmac-key"
    _SECRET_SB_CONN         = "sb-connection-string"
    _SECRET_GRAPH_SECRET    = "graph-client-secret"

    def __init__(self, vault_url: Optional[str] = None) -> None:
        self._vault_url = vault_url or os.environ.get(
            self._VAULT_URL_ENV, self._DEFAULT_VAULT_URL
        )
        self._client = self._build_client()

    def _build_client(self):
        """Build SecretClient with DefaultAzureCredential (Workload Identity / AZ CLI)."""
        try:
            from azure.identity import DefaultAzureCredential
            from azure.keyvault.secrets import SecretClient
            credential = DefaultAzureCredential()
            return SecretClient(vault_url=self._vault_url, credential=credential)
        except ImportError as exc:
            raise RuntimeError(
                "azure-identity and azure-keyvault-secrets packages are required. "
                "Install: pip install azure-identity azure-keyvault-secrets"
            ) from exc

    def _get_secret(self, name: str) -> str:
        """
        Retrieve a secret from Key Vault.
        Fail-closed: raises RuntimeError on any failure.
        Never returns empty string.
        """
        try:
            secret = self._client.get_secret(name)
            value = secret.value
            if not value:
                raise RuntimeError(
                    f"[SOVEREIGN_KEY_PROVIDER] Secret '{name}' in Key Vault is empty. "
                    f"Vault: {self._vault_url}. Fail-closed."
                )
            return value
        except Exception as exc:
            # Do NOT fallback. Publish error and re-raise.
            self._publish_vault_error(name, str(exc))
            raise RuntimeError(
                f"[SOVEREIGN_KEY_PROVIDER] CRITICAL: Cannot retrieve secret '{name}' "
                f"from {self._vault_url}. Fail-closed. Original error: {exc}"
            ) from exc

    def _publish_vault_error(self, secret_name: str, error_detail: str) -> None:
        """Publish structured error to korenet-vault-errors Service Bus topic."""
        import uuid
        correlation_id = str(uuid.uuid4())
        error_envelope = {
            "correlationId": correlation_id,
            "severity": "CRITICAL",
            "topic": self._SB_ERROR_TOPIC,
            "source": "sovereign-key-provider",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "error": {
                "code": "KEY_VAULT_SECRET_RETRIEVAL_FAILED",
                "message": f"Failed to retrieve secret '{secret_name}' from Key Vault",
                "category": "vault",
                "detail": error_detail,
            },
            "context": {
                "vaultUrl": self._vault_url,
                "secretName": secret_name,
            },
        }
        # Log structured JSON — the control plane picks this up for routing
        logger.critical(json.dumps(error_envelope))
        # Best-effort SB publish (if SB credentials are available via env)
        _try_publish_sb_error(error_envelope)

    def get_lick_hmac_key(self) -> bytes:
        """Return LICK HMAC signing key as bytes. Fail-closed."""
        raw = self._get_secret(self._SECRET_LICK_HMAC)
        return raw.encode("utf-8") if isinstance(raw, str) else raw

    def get_jwt_hmac_key(self) -> bytes:
        """Return JWT HMAC key as bytes. Fail-closed."""
        raw = self._get_secret(self._SECRET_JWT_HMAC)
        return raw.encode("utf-8") if isinstance(raw, str) else raw

    def get_sb_connection_string(self) -> str:
        """Return Service Bus connection string. Fail-closed."""
        return self._get_secret(self._SECRET_SB_CONN)

    def get_graph_client_secret(self) -> str:
        """Return Microsoft Graph client secret. Fail-closed."""
        return self._get_secret(self._SECRET_GRAPH_SECRET)


# ── Module-level singleton (cached per process) ───────────────────────────────

@lru_cache(maxsize=1)
def get_provider() -> SovereignKeyProvider:
    """Return the process-singleton SovereignKeyProvider instance."""
    return SovereignKeyProvider()


# ── Convenience helpers ───────────────────────────────────────────────────────

def get_lick_hmac_key() -> bytes:
    """Module-level convenience: get LICK HMAC key. Fail-closed."""
    return get_provider().get_lick_hmac_key()


def get_jwt_hmac_key() -> bytes:
    """Module-level convenience: get JWT HMAC key. Fail-closed."""
    return get_provider().get_jwt_hmac_key()


def get_sb_connection_string() -> str:
    """Module-level convenience: get SB connection string. Fail-closed."""
    return get_provider().get_sb_connection_string()


# ── Internal: best-effort SB error publish ────────────────────────────────────

def _try_publish_sb_error(envelope: dict) -> None:
    """
    Best-effort publish to korenet-vault-errors.
    Uses AZURE_SERVICEBUS_NAMESPACE env var + DefaultAzureCredential.
    Silently fails (cannot publish error about error publisher failing).
    """
    try:
        from azure.servicebus import ServiceBusClient, ServiceBusMessage
        from azure.identity import DefaultAzureCredential
<<<<<<< origin/main
        ns = os.environ.get("AZURE_SERVICEBUS_NAMESPACE", "korenet-sbus-alias.servicebus.windows.net")
=======
        ns = os.environ.get("AZURE_SERVICEBUS_NAMESPACE", "korenet-servicebus-premium.servicebus.windows.net")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        cred = DefaultAzureCredential()
        with ServiceBusClient(fully_qualified_namespace=ns, credential=cred) as sb_client:
            sender = sb_client.get_topic_sender("korenet-vault-errors")
            with sender:
                msg = ServiceBusMessage(
                    body=json.dumps(envelope).encode("utf-8"),
                    content_type="application/json",
                    application_properties={
                        "correlationId": envelope.get("correlationId", ""),
                        "severity": "CRITICAL",
                        "source": "sovereign-key-provider",
                    },
                )
                sender.send_messages(msg)
    except Exception:
        pass  # Never raise — this is best-effort only
