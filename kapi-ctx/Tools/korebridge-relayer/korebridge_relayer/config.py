"""Environment-driven, fail-closed relayer configuration.

Nothing here invents defaults for security-critical values (RPC URLs,
contract addresses, keys). Missing required config raises at startup so the
relayer never silently runs against the wrong chain or a dev key.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


class ConfigError(RuntimeError):
    """Raised when required relayer configuration is missing or invalid."""


_TRUTHY = {"1", "true", "yes", "on"}


def _env(name: str, *, required: bool = False, default: str | None = None) -> str | None:
    val = os.environ.get(name, default)
    if required and (val is None or val.strip() == ""):
        raise ConfigError(f"required env var {name} is not set")
    return val.strip() if isinstance(val, str) else val


def _env_int(name: str, *, required: bool = False, default: int | None = None) -> int | None:
    raw = _env(name, required=required)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:  # pragma: no cover - defensive
        raise ConfigError(f"env var {name} must be an integer, got {raw!r}") from exc


def _env_bool(name: str, *, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in _TRUTHY


@dataclass(frozen=True)
class RelayerConfig:
    # --- chains ---
    source_rpc_url: str
    dest_rpc_url: str
    source_chain_id: int
    dest_chain_id: int

    # --- contracts ---
    escrow_vault_address: str        # source chain
    lockmint_bridge_address: str     # destination chain

    # --- relayer identity (must hold RELAYER_ROLE on the target contract) ---
    relayer_private_key: str

    # --- federation (M-of-N signature quorum over the mint/release digest) ---
    federation_mode: str             # "local" (dev) | "remote" (prod HSM/quorum service)
    federation_threshold: int
    federation_local_keys: list[str] = field(default_factory=list)
    remote_signer_url: str | None = None
    remote_signer_token: str | None = None

    # --- loop / safety ---
    poll_interval_s: int = 12
    confirmations: int = 5
    source_start_block: int | None = None
    dest_start_block: int | None = None
    state_path: str | None = None
    dry_run: bool = True             # fail-safe: never submits txs unless explicitly disabled

    # --- orchestrator correlation feedback (optional) ---
    orchestrator_url: str | None = None
    orchestrator_token: str | None = None

    @staticmethod
    def from_env() -> "RelayerConfig":
        mode = (_env("KOREBRIDGE_FEDERATION_MODE", default="local") or "local").lower()
        if mode not in {"local", "remote"}:
            raise ConfigError("KOREBRIDGE_FEDERATION_MODE must be 'local' or 'remote'")

        local_keys: list[str] = []
        if mode == "local":
            raw_keys = _env("KOREBRIDGE_FEDERATION_KEYS", default="") or ""
            local_keys = [k.strip() for k in raw_keys.split(",") if k.strip()]

        remote_url = _env("KOREBRIDGE_REMOTE_SIGNER_URL")
        if mode == "remote" and not remote_url:
            raise ConfigError("KOREBRIDGE_REMOTE_SIGNER_URL is required when FEDERATION_MODE=remote")

        threshold = _env_int("KOREBRIDGE_FEDERATION_THRESHOLD", required=True) or 0
        if threshold <= 0:
            raise ConfigError("KOREBRIDGE_FEDERATION_THRESHOLD must be > 0")
        if mode == "local" and len(local_keys) < threshold:
            raise ConfigError(
                f"FEDERATION_MODE=local needs at least {threshold} keys in "
                f"KOREBRIDGE_FEDERATION_KEYS, got {len(local_keys)}"
            )

        cfg = RelayerConfig(
            source_rpc_url=_env("KOREBRIDGE_SOURCE_RPC_URL", required=True),  # type: ignore[arg-type]
            dest_rpc_url=_env("KOREBRIDGE_DEST_RPC_URL", required=True),      # type: ignore[arg-type]
            source_chain_id=_env_int("KOREBRIDGE_SOURCE_CHAIN_ID", required=True),  # type: ignore[arg-type]
            dest_chain_id=_env_int("KOREBRIDGE_DEST_CHAIN_ID", required=True),      # type: ignore[arg-type]
            escrow_vault_address=_env("KOREBRIDGE_ESCROW_VAULT_ADDRESS", required=True),       # type: ignore[arg-type]
            lockmint_bridge_address=_env("KOREBRIDGE_LOCKMINT_BRIDGE_ADDRESS", required=True),  # type: ignore[arg-type]
            relayer_private_key=_env("KOREBRIDGE_RELAYER_PRIVATE_KEY", required=True),          # type: ignore[arg-type]
            federation_mode=mode,
            federation_threshold=threshold,
            federation_local_keys=local_keys,
            remote_signer_url=remote_url,
            remote_signer_token=_env("KOREBRIDGE_REMOTE_SIGNER_TOKEN"),
            poll_interval_s=_env_int("KOREBRIDGE_POLL_INTERVAL_S", default=12) or 12,
            confirmations=_env_int("KOREBRIDGE_CONFIRMATIONS", default=5) or 5,
            source_start_block=_env_int("KOREBRIDGE_SOURCE_START_BLOCK"),
            dest_start_block=_env_int("KOREBRIDGE_DEST_START_BLOCK"),
            state_path=_env("KOREBRIDGE_STATE_PATH"),
            dry_run=_env_bool("KOREBRIDGE_DRY_RUN", default=True),
            orchestrator_url=_env("KOREBRIDGE_ORCHESTRATOR_URL"),
            orchestrator_token=_env("KOREBRIDGE_ORCHESTRATOR_TOKEN"),
        )

        if cfg.source_chain_id == cfg.dest_chain_id:
            raise ConfigError("source and destination chain ids must differ")
        return cfg
