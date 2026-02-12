"""
Key Vault LICK Key Provider for KoreNet Gating
Provides fail-closed LICK key retrieval from Azure Key Vault.
"""

import logging
import os
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger("KoreNet.KeyVaultProvider")


@dataclass
class LickKeyResult:
    """Result of LICK key retrieval"""
    success: bool
    key: Optional[bytes] = None
    key_id: Optional[str] = None
    error: Optional[str] = None


class KeyVaultLickKeyProvider:
    """
    Provides LICK keys from Azure Key Vault with fail-closed behavior.
    
    CRITICAL SECURITY:
    - If Key Vault retrieval fails, execution MUST NOT proceed
    - Local key fallback is FORBIDDEN for execution modes
    - Only validation-only mode is permitted when Key Vault is unavailable
    """

    def __init__(
        self,
        vault_url: Optional[str] = None,
        secret_name: str = "KORE-LICK-HMAC-KEY"
    ):
        """
        Initialize Key Vault provider.
        
        Args:
            vault_url: Azure Key Vault URL (default from env)
            secret_name: Name of LICK key secret in Key Vault
        """
        self.vault_url = vault_url or os.getenv(
            "AZURE_KEYVAULT_URL",
            "https://koreconfigsa.vault.azure.net/"
        )
        self.secret_name = secret_name
        self._cached_key: Optional[bytes] = None
        self._key_id: Optional[str] = None
        self._retrieval_attempted = False
        self._retrieval_success = False
        
        # Check if local keys are allowed (ONLY for dev, NEVER for execution modes)
        self._dev_allow_local = os.getenv("DEV_ALLOW_LOCAL_KEYS", "false").lower() == "true"
        self._fail_closed = os.getenv("FAIL_CLOSED_ON_KEYVAULT_ERROR", "true").lower() == "true"
        
        logger.info(f"KeyVaultLickKeyProvider initialized for {self.vault_url}")
        logger.info(f"Fail-closed mode: {self._fail_closed}, Dev local keys: {self._dev_allow_local}")

    def get_lick_key(self, for_execution: bool = False) -> LickKeyResult:
        """
        Retrieve LICK key from Azure Key Vault.
        
        Args:
            for_execution: If True, this is for execution (not just validation)
                          and local fallback is FORBIDDEN
        
        Returns:
            LickKeyResult with key or error
            
        CRITICAL: If for_execution=True and Key Vault fails, returns error.
                  Local fallback is NEVER allowed for execution.
        """
        # Return cached key if available
        if self._cached_key is not None:
            return LickKeyResult(
                success=True,
                key=self._cached_key,
                key_id=self._key_id
            )
        
        # Try Azure Key Vault
        try:
            key_result = self._fetch_from_key_vault()
            if key_result.success:
                self._cached_key = key_result.key
                self._key_id = key_result.key_id
                self._retrieval_success = True
                logger.info(f"Successfully retrieved LICK key from Key Vault: {self._key_id}")
                return key_result
        except Exception as e:
            logger.error(f"Key Vault retrieval failed: {e}")
            key_result = LickKeyResult(success=False, error=str(e))
        
        self._retrieval_attempted = True
        
        # CRITICAL: For execution mode, NEVER fall back to local keys
        if for_execution:
            if self._fail_closed:
                logger.critical(
                    "FAIL-CLOSED: Key Vault retrieval failed for execution mode. "
                    "Execution is BLOCKED. Local fallback is FORBIDDEN."
                )
                return LickKeyResult(
                    success=False,
                    error="Key Vault retrieval failed. Execution blocked (fail-closed)."
                )
            else:
                logger.warning(
                    "Key Vault retrieval failed but fail-closed is disabled. "
                    "THIS IS A SECURITY RISK."
                )
        
        # For validation-only mode, check if dev local keys are allowed
        if not for_execution and self._dev_allow_local:
            logger.warning(
                "Using local LICK key for VALIDATION ONLY. "
                "This is only allowed in dev mode and NOT for execution."
            )
            local_key = self._get_local_key()
            if local_key:
                return LickKeyResult(
                    success=True,
                    key=local_key,
                    key_id="LOCAL-DEV-KEY"
                )
        
        return LickKeyResult(
            success=False,
            error=key_result.error or "Key Vault retrieval failed and local fallback not allowed"
        )

    def _fetch_from_key_vault(self) -> LickKeyResult:
        """
        Fetch LICK key from Azure Key Vault.
        
        Returns:
            LickKeyResult with key or error
        """
        try:
            # Try to import Azure SDK
            from azure.identity import DefaultAzureCredential, ClientSecretCredential
            from azure.keyvault.secrets import SecretClient
        except ImportError:
            logger.error("Azure SDK not available. Install azure-identity and azure-keyvault-secrets.")
            return LickKeyResult(
                success=False,
                error="Azure SDK not installed"
            )
        
        try:
            # Try service principal credentials first
            client_id = os.getenv("AZURE_AD_CLIENT_ID") or os.getenv("AZURE_CLIENT_ID")
            client_secret = os.getenv("AZURE_AD_CLIENT_SECRET") or os.getenv("AZURE_CLIENT_SECRET")
            tenant_id = os.getenv("AZURE_AD_TENANT_ID") or os.getenv("AZURE_TENANT_ID")
            
            if client_id and client_secret and tenant_id:
                credential = ClientSecretCredential(
                    tenant_id=tenant_id,
                    client_id=client_id,
                    client_secret=client_secret
                )
                logger.info("Using service principal credentials for Key Vault")
            else:
                credential = DefaultAzureCredential()
                logger.info("Using DefaultAzureCredential for Key Vault")
            
            client = SecretClient(vault_url=self.vault_url, credential=credential)
            
            # Fetch the secret
            secret = client.get_secret(self.secret_name)
            
            # Decode the key (may be base64 encoded)
            key_value = secret.value
            try:
                import base64
                key_bytes = base64.b64decode(key_value)
            except Exception:
                key_bytes = key_value.encode('utf-8')
            
            return LickKeyResult(
                success=True,
                key=key_bytes,
                key_id=f"{self.vault_url}/{self.secret_name}/{secret.properties.version}"
            )
            
        except Exception as e:
            logger.error(f"Failed to fetch from Key Vault: {e}")
            return LickKeyResult(
                success=False,
                error=str(e)
            )

    def _get_local_key(self) -> Optional[bytes]:
        """
        Get local LICK key from environment variable.
        ONLY for validation in dev mode, NEVER for execution.
        """
        local_key = os.getenv("KORE_LICK_HMAC_KEY")
        if local_key:
            try:
                import base64
                return base64.b64decode(local_key)
            except Exception:
                return local_key.encode('utf-8')
        return None

    @property
    def is_key_available(self) -> bool:
        """Check if LICK key is available (cached or retrievable)"""
        if self._cached_key is not None:
            return True
        result = self.get_lick_key(for_execution=False)
        return result.success

    @property
    def execution_enabled(self) -> bool:
        """
        Check if execution is enabled (Key Vault key available).
        Returns False if Key Vault retrieval failed and fail-closed is enabled.
        """
        if self._cached_key is not None:
            return True
        if self._retrieval_attempted and not self._retrieval_success:
            return not self._fail_closed
        result = self.get_lick_key(for_execution=True)
        return result.success

    def clear_cache(self):
        """Clear cached key (for testing or key rotation)"""
        self._cached_key = None
        self._key_id = None
        self._retrieval_attempted = False
        self._retrieval_success = False
