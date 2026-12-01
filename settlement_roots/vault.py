"""KoreVault tokenized-credential boundary (SETTLEMENT-005).

Bank account numbers, routing numbers and tax identifiers NEVER appear in
configuration or instructions — only vault tokens. The engine resolves tokens
through this boundary immediately before building a rail artifact; resolved
values never enter state, events, Teams messages or the database.

Fail-closed: if no vault is configured, token resolution is impossible and
any operation needing account data blocks.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, Optional, Protocol

from .errors import SettlementBlocked

# Token format the vault issues; anything else passed as a "token" is
# rejected so raw account data can never be smuggled through a token field.
TOKEN_PATTERN = re.compile(r"^kv://[A-Za-z0-9._~/-]+$")


class VaultBoundary(Protocol):
    def resolve(self, token: str) -> str:
        """Resolve a vault token to the secret value. Must authenticate to
        KoreVault; raises VaultUnavailable if the vault cannot be reached."""
        ...

    def exists(self, token: str) -> bool:
        ...


class VaultUnavailable(Exception):
    pass


def assert_token(token: str, *, field_name: str = "token",
                 correlation_id: str = "", payment_id: str = "",
                 settlement_root_id: str = "") -> str:
    """Validate that a field carries a vault token — not raw bank data."""
    if not token:
        raise SettlementBlocked(
            "ACCOUNT_OWNERSHIP_UNVERIFIED", "TOKEN_MISSING",
            f"{field_name} carries no vault token",
            category="VAULT", correlation_id=correlation_id,
            payment_id=payment_id, settlement_root_id=settlement_root_id)
    if not TOKEN_PATTERN.match(str(token)):
        # A bare number/string here means somebody put raw bank data where a
        # token belongs — that is a hard security violation, not a soft fail.
        raise SettlementBlocked(
            "ACCOUNT_OWNERSHIP_UNVERIFIED", "RAW_CREDENTIAL_REJECTED",
            f"{field_name} is not a vault token (raw bank data is prohibited)",
            category="VAULT", severity="CRITICAL",
            correlation_id=correlation_id, payment_id=payment_id,
            settlement_root_id=settlement_root_id)
    return token


def resolve_token(vault: Optional[VaultBoundary], token: str, *,
                  field_name: str = "token",
                  correlation_id: str = "", payment_id: str = "",
                  settlement_root_id: str = "") -> str:
    """Validate + resolve a vault token. Fails closed without a vault."""
    checked = assert_token(
        token, field_name=field_name, correlation_id=correlation_id,
        payment_id=payment_id, settlement_root_id=settlement_root_id)
    if vault is None:
        raise SettlementBlocked(
            "ACCOUNT_OWNERSHIP_UNVERIFIED", "VAULT_UNAVAILABLE",
            "no vault boundary configured — cannot resolve credential token",
            category="VAULT", correlation_id=correlation_id,
            payment_id=payment_id, settlement_root_id=settlement_root_id)
    try:
        return vault.resolve(checked)
    except VaultUnavailable as exc:
        raise SettlementBlocked(
            "ACCOUNT_OWNERSHIP_UNVERIFIED", "VAULT_UNAVAILABLE",
            f"vault resolution failed: {exc}",
            category="VAULT", correlation_id=correlation_id,
            payment_id=payment_id, settlement_root_id=settlement_root_id)
    except KeyError:
        raise SettlementBlocked(
            "ACCOUNT_OWNERSHIP_UNVERIFIED", "TOKEN_UNKNOWN",
            f"{field_name} token not found in vault",
            category="VAULT", correlation_id=correlation_id,
            payment_id=payment_id, settlement_root_id=settlement_root_id)


@dataclass
class StaticVault:
    """Deterministic vault for tests/dev. Tokens map to pre-registered
    values; unknown tokens raise KeyError (fail closed)."""
    secrets: Dict[str, str] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        self.secrets = dict(self.secrets or {})

    def resolve(self, token: str) -> str:
        if token not in self.secrets:
            raise KeyError(token)
        return self.secrets[token]

    def exists(self, token: str) -> bool:
        return token in self.secrets
