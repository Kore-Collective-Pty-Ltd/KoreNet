"""Entity registry connector — verifies a legal entity against GLEIF.

The identifier connector answers "does this instrument identifier exist?". This
one answers "does the issuing entity exist?", which is the other half of the same
question and is independently checkable.

GLEIF is the authoritative and complete register of Legal Entity Identifiers, so
unlike instrument reference data a miss here is meaningful: an LEI absent from
GLEIF has not been issued. That is a stronger claim than the identifier connector
makes, and it is only safe because GLEIF is definitive for this one thing.

Measured behaviour (2026-09-06)::

    7H6GLXDRUGQFU57RNE97 -> JPMorgan Chase Bank, National Association | US | ISSUED
    HWUPKR0MPOU8FGXBT394 -> Apple Inc. | US | ISSUED
    KORENET0000000000000 -> HTTP 404

An LEI carries its own ISO 17442 mod-97-10 checksum, so a malformed value is
rejected locally without spending a network call — and, as with instrument
identifiers, a correct checksum is arithmetic and proves nothing about issuance.

Unreachable is not "absent". Any transport failure RAISES.

stdlib only, no new dependency. No network call unless a lookup is requested.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

GLEIF_URL = "https://api.gleif.org/api/v1/lei-records"
DEFAULT_TIMEOUT_S = 15.0
LEI_LENGTH = 20


class EntityLookupUnavailableError(RuntimeError):
    """Raised when GLEIF could not be reached or answered unusably."""


@dataclass(frozen=True)
class EntityLookupResult:
    """Outcome of one LEI lookup. ``issued`` is only true for a live record."""

    lei: str
    found: bool
    legal_name: str | None = None
    country: str | None = None
    registration_status: str | None = None
    source: str = "gleif"
    detail: str | None = None

    @property
    def issued(self) -> bool:
        return self.found and self.registration_status == "ISSUED"

    def as_dict(self) -> dict[str, Any]:
        return {
            "lei": self.lei,
            "found": self.found,
            "legalName": self.legal_name,
            "country": self.country,
            "registrationStatus": self.registration_status,
            "issued": self.issued,
            "source": self.source,
            "detail": self.detail,
        }


def _timeout() -> float:
    raw = os.environ.get("KORE_ENTITY_REGISTRY_TIMEOUT_S", "").strip()
    try:
        return float(raw) if raw else DEFAULT_TIMEOUT_S
    except ValueError:
        return DEFAULT_TIMEOUT_S


def has_valid_lei_checksum(lei: str) -> bool:
    """ISO 17442 mod-97-10 over the whole 20 characters. Arithmetic only."""
    candidate = (lei or "").strip().upper()
    if len(candidate) != LEI_LENGTH or not candidate.isalnum():
        return False
    digits = ""
    for char in candidate:
        digits += str(ord(char) - ord("A") + 10) if char.isalpha() else char
    try:
        return int(digits) % 97 == 1
    except ValueError:
        return False


def lookup_lei(lei: str, *, url: str | None = None) -> EntityLookupResult:
    """Ask GLEIF whether this LEI is issued. Raises if unreachable."""
    candidate = (lei or "").strip().upper()
    if not candidate:
        raise ValueError("lei is required")
    if not has_valid_lei_checksum(candidate):
        # Malformed locally: no network call, and never a claim about GLEIF.
        return EntityLookupResult(
            candidate,
            found=False,
            detail="fails ISO 17442 checksum; not a well-formed LEI",
        )

    endpoint = (
        url or os.environ.get("KORE_ENTITY_REGISTRY_URL", "").strip() or GLEIF_URL
    )
    request = urllib.request.Request(
        f"{endpoint}/{candidate}", headers={"Accept": "application/vnd.api+json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=_timeout()) as response:
            if response.status != 200:
                raise EntityLookupUnavailableError(
                    f"GLEIF returned HTTP {response.status} for {candidate}"
                )
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            # GLEIF is complete for LEIs, so absence here is a real answer.
            return EntityLookupResult(candidate, found=False, detail="no GLEIF record")
        raise EntityLookupUnavailableError(
            f"GLEIF returned HTTP {exc.code} for {candidate}"
        ) from exc
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        raise EntityLookupUnavailableError(
            f"GLEIF unreachable for {candidate}: {exc}"
        ) from exc
    except (ValueError, TypeError) as exc:
        raise EntityLookupUnavailableError(
            f"GLEIF returned an unparseable body for {candidate}"
        ) from exc

    data = body.get("data") if isinstance(body, dict) else None
    if not isinstance(data, dict):
        raise EntityLookupUnavailableError(
            f"GLEIF returned an unexpected shape for {candidate}"
        )

    attributes = data.get("attributes") or {}
    entity = attributes.get("entity") or {}
    registration = attributes.get("registration") or {}
    return EntityLookupResult(
        candidate,
        found=True,
        legal_name=(entity.get("legalName") or {}).get("name"),
        country=(entity.get("legalAddress") or {}).get("country"),
        registration_status=registration.get("status"),
    )
