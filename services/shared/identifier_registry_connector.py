"""Identifier registry connector — verifies an identifier against real reference data.

The provenance guard answers "was this assigned?" from evidence supplied
out-of-band. This connector is one way to obtain that evidence: it asks OpenFIGI
whether an ISIN or CUSIP is known to global securities reference data.

Measured behaviour (2026-09-06)::

    ID_ISIN  US0378331005  -> 263 records, "APPLE INC"     real, published
    ID_CUSIP CHASUS459     -> "No identifier found."       minted here
    ID_ISIN  GBTBL02304A1  -> "No identifier found."       minted here

WHAT A MATCH DOES AND DOES NOT MEAN
-----------------------------------
A match is positive evidence that the identifier exists in reference data used by
the market. A *miss* is not proof of non-existence — a genuinely private or
unlisted instrument may legitimately be absent. So a miss never becomes a
negative assertion here; it simply fails to supply evidence, and the caller stays
at INTERNAL_REFERENCE by default.

Unreachable is not "absent". Any transport failure RAISES, because silently
treating an outage as a verdict is how a fail-closed control becomes decorative.

stdlib only, no new dependency. No network call happens unless a lookup is
explicitly requested.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

OPENFIGI_URL = "https://api.openfigi.com/v3/mapping"
DEFAULT_TIMEOUT_S = 15.0

_ID_TYPE = {"ISIN": "ID_ISIN", "CUSIP": "ID_CUSIP", "CINS": "ID_CINS"}


class RegistryLookupUnavailableError(RuntimeError):
    """Raised when the registry could not be reached or answered unusably."""


@dataclass(frozen=True)
class RegistryLookupResult:
    """Outcome of one lookup. ``known`` is only true on a positive match."""

    kind: str
    value: str
    known: bool
    match_count: int = 0
    name: str | None = None
    source: str = "openfigi"
    detail: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "value": self.value,
            "known": self.known,
            "matchCount": self.match_count,
            "name": self.name,
            "source": self.source,
            "detail": self.detail,
        }


def _timeout() -> float:
    raw = os.environ.get("KORE_IDENTIFIER_REGISTRY_TIMEOUT_S", "").strip()
    try:
        return float(raw) if raw else DEFAULT_TIMEOUT_S
    except ValueError:
        return DEFAULT_TIMEOUT_S


def lookup(kind: str, value: str, *, url: str | None = None) -> RegistryLookupResult:
    """Ask the registry whether this identifier is known. Raises if unreachable."""
    kind_key = (kind or "").strip().upper()
    candidate = (value or "").strip().upper()
    if kind_key not in _ID_TYPE:
        raise ValueError(f"unsupported identifier kind: {kind!r}")
    if not candidate:
        raise ValueError("identifier value is required")

    endpoint = (
        url
        or os.environ.get("KORE_IDENTIFIER_REGISTRY_URL", "").strip()
        or OPENFIGI_URL
    )
    payload = json.dumps(
        [{"idType": _ID_TYPE[kind_key], "idValue": candidate}]
    ).encode()
    headers = {"Content-Type": "application/json"}
    api_key = os.environ.get("KORE_OPENFIGI_API_KEY", "").strip()
    if api_key:
        headers["X-OPENFIGI-APIKEY"] = api_key

    request = urllib.request.Request(endpoint, data=payload, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=_timeout()) as response:
            if response.status != 200:
                raise RegistryLookupUnavailableError(
                    f"registry returned HTTP {response.status} for {kind_key} {candidate}"
                )
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RegistryLookupUnavailableError(
            f"registry returned HTTP {exc.code} for {kind_key} {candidate}"
        ) from exc
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        raise RegistryLookupUnavailableError(
            f"registry unreachable for {kind_key} {candidate}: {exc}"
        ) from exc
    except (ValueError, TypeError) as exc:
        raise RegistryLookupUnavailableError(
            f"registry returned an unparseable body for {kind_key} {candidate}"
        ) from exc

    if not isinstance(body, list) or not body or not isinstance(body[0], dict):
        raise RegistryLookupUnavailableError(
            f"registry returned an unexpected shape for {kind_key} {candidate}"
        )

    record = body[0]
    matches = record.get("data")
    if isinstance(matches, list) and matches:
        first = matches[0] if isinstance(matches[0], dict) else {}
        return RegistryLookupResult(
            kind_key,
            candidate,
            known=True,
            match_count=len(matches),
            name=first.get("name"),
        )

    # A miss is an absence of evidence, never a positive claim of non-existence.
    return RegistryLookupResult(
        kind_key,
        candidate,
        known=False,
        detail=str(record.get("warning") or record.get("error") or "no match"),
    )
