"""Environment-driven, fail-closed configuration for the federation signer.

Nothing here has an unsafe default. Missing required values raise ConfigError
at startup so a misconfigured signer never silently produces zero signatures
or runs without authentication in production.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    if value is None:
        return default
    value = value.strip()
    return value or default


def _split_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class SignerConfig:
    mode: str
    threshold: int
    host: str
    port: int
    # keys mode
    signer_keys: list[str] = field(default_factory=list)
    # quorum mode
    node_urls: list[str] = field(default_factory=list)
    node_token: str | None = None
    node_timeout_s: int = 20
    # inbound auth (token clients must present on POST /sign)
    auth_token: str | None = None
    require_auth: bool = True

    @staticmethod
    def from_env() -> "SignerConfig":
        mode = (_env("FEDERATION_SIGNER_MODE", "keys") or "keys").lower()
        if mode not in ("keys", "quorum"):
            raise ConfigError(
                f"FEDERATION_SIGNER_MODE must be 'keys' or 'quorum', got '{mode}'"
            )

        threshold_raw = _env("FEDERATION_THRESHOLD")
        if not threshold_raw:
            raise ConfigError("FEDERATION_THRESHOLD is required (M of N)")
        try:
            threshold = int(threshold_raw)
        except ValueError as exc:
            raise ConfigError(f"FEDERATION_THRESHOLD must be an integer: {exc}") from exc
        if threshold < 1:
            raise ConfigError("FEDERATION_THRESHOLD must be >= 1")

        host = _env("FEDERATION_SIGNER_HOST", "0.0.0.0")
        port = int(_env("FEDERATION_SIGNER_PORT", "8088"))

        auth_token = _env("FEDERATION_SIGNER_TOKEN")
        # Fail-closed: auth is required unless explicitly disabled for local dev.
        require_auth = (_env("FEDERATION_SIGNER_AUTH_DISABLED", "false") or "false").lower() != "true"
        if require_auth and not auth_token:
            raise ConfigError(
                "FEDERATION_SIGNER_TOKEN is required unless "
                "FEDERATION_SIGNER_AUTH_DISABLED=true (dev only)"
            )

        signer_keys: list[str] = []
        node_urls: list[str] = []
        node_token: str | None = None
        node_timeout_s = int(_env("FEDERATION_NODE_TIMEOUT_S", "20"))

        if mode == "keys":
            signer_keys = _split_csv(_env("FEDERATION_SIGNER_KEYS"))
            # Also support indexed keys FEDERATION_SIGNER_KEY_1..N (one secret per env).
            idx = 1
            while True:
                k = _env(f"FEDERATION_SIGNER_KEY_{idx}")
                if not k:
                    break
                signer_keys.append(k)
                idx += 1
            if not signer_keys:
                raise ConfigError(
                    "keys mode requires FEDERATION_SIGNER_KEYS (csv) or "
                    "FEDERATION_SIGNER_KEY_1..N"
                )
        else:  # quorum
            node_urls = _split_csv(_env("FEDERATION_SIGNER_NODES"))
            if not node_urls:
                raise ConfigError("quorum mode requires FEDERATION_SIGNER_NODES (csv of URLs)")
            if len(node_urls) < threshold:
                raise ConfigError(
                    f"quorum mode has {len(node_urls)} nodes but threshold is {threshold}"
                )
            node_token = _env("FEDERATION_NODE_TOKEN")

        return SignerConfig(
            mode=mode,
            threshold=threshold,
            host=host,
            port=port,
            signer_keys=signer_keys,
            node_urls=node_urls,
            node_token=node_token,
            node_timeout_s=node_timeout_s,
            auth_token=auth_token,
            require_auth=require_auth,
        )
