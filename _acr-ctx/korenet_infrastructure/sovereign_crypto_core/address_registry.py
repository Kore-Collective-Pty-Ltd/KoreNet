"""Enhancement #12 — Cross-domain address registry.

Maps a human-friendly alias to a canonical address per domain, tagged with a
trust level. Callers can require a minimum trust level on resolution so that,
e.g., a payment path refuses to resolve an alias that has only been self-
asserted (UNVERIFIED).

Fail-closed:
* an unknown ``(alias, domain)`` → raises;
* resolution below the caller's ``min_trust`` → raises;
* re-registration may only *raise* the trust level or update the address at an
  equal-or-higher trust — a silent trust downgrade is refused.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from enum import IntEnum
from typing import Dict, Optional, Tuple

from .errors import SovereignCoreError


class AddressRegistryError(SovereignCoreError):
    code = "ADDRESS_REGISTRY_ERROR"
    category = "compliance"


class TrustLevel(IntEnum):
    UNVERIFIED = 0
    ATTESTED = 1
    VERIFIED = 2

    @property
    def label(self) -> str:
        return self.name


@dataclass(frozen=True)
class AddressRecord:
    alias: str
    domain: str
    canonical_address: str
    trust_level: TrustLevel

    def __post_init__(self) -> None:
        if not self.alias or not self.domain or not self.canonical_address:
            raise AddressRegistryError(
                "alias, domain and canonical_address are required"
            )


def _key(alias: str, domain: str) -> Tuple[str, str]:
    return (alias, domain)


class CrossDomainAddressRegistry:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._records: Dict[Tuple[str, str], AddressRecord] = {}

    def register(self, record: AddressRecord) -> None:
        with self._lock:
            key = _key(record.alias, record.domain)
            prior = self._records.get(key)
            if prior is not None:
                if record.trust_level < prior.trust_level:
                    raise AddressRegistryError(
                        "refusing silent trust downgrade for "
                        f"{record.alias}@{record.domain}"
                    )
                if (
                    record.canonical_address != prior.canonical_address
                    and record.trust_level < prior.trust_level
                ):
                    raise AddressRegistryError(
                        "address change requires equal-or-higher trust"
                    )
            self._records[key] = record

    def resolve(
        self,
        alias: str,
        domain: str,
        *,
        min_trust: TrustLevel = TrustLevel.UNVERIFIED,
    ) -> str:
        with self._lock:
            record = self._records.get(_key(alias, domain))
            if record is None:
                raise AddressRegistryError(
                    f"unknown alias '{alias}' in domain '{domain}'"
                )
            if record.trust_level < min_trust:
                raise AddressRegistryError(
                    f"alias '{alias}@{domain}' trust {record.trust_level.label} "
                    f"below required {min_trust.label}"
                )
            return record.canonical_address

    def reverse(self, canonical_address: str, domain: str) -> Optional[str]:
        with self._lock:
            for (alias, dom), rec in self._records.items():
                if dom == domain and rec.canonical_address == canonical_address:
                    return alias
            return None
