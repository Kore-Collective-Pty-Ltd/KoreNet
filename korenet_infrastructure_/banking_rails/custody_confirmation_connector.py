"""KoreNet custody-confirmation connector — fail-closed external-CSD lookup.

Retrieves a REAL registration/custody confirmation for an instrument (by ISIN)
from an external Central Securities Depository (Clearstream, Euroclear, DTC/DTCC)
and returns it in the exact shape the KoreNet custody guard
(``services/shared/custody_registration_guard.py``) accepts:

    {"reference": <CSD confirmation ref>, "source": <who confirmed>,
     "confirmedAtUtc": <ISO8601>}

Anti-fabrication contract (fail-closed, matches the guard's intent):
  * The connector NEVER fabricates, defaults, or infers a registration. It only
    returns a confirmation when the configured CSD endpoint affirmatively
    returns one for that exact ISIN.
  * If it is not configured (no base URL / no credentials) it RAISES — it never
    silently returns "unregistered" as if it had checked.
  * If the endpoint returns not-found / a negative / a malformed body, it
    returns ``None`` (no confirmation) — never a positive.
  * All secrets are pulled from Azure Key Vault via Workload Identity
    (``DefaultAzureCredential``) using operator-supplied secret NAMES; no
    credential values live in this repo, image, or config map.

Configuration (operator precondition — nothing fabricated in-repo):
    <SYS>_CUSTODY_API_BASE_URL       e.g. CLEARSTREAM_CUSTODY_API_BASE_URL
    <SYS>_CUSTODY_LOOKUP_PATH        path template, default "/registrations/{isin}"
    <SYS>_CUSTODY_REF_FIELD          JSON field holding the reference, default "reference"
    <SYS>_CUSTODY_REGISTERED_FIELD   optional bool field that must be true, default "registered"
    KEY_VAULT_NAME                   Key Vault holding the API credentials
    <SYS>_CUSTODY_APIKEY_SECRET      Key Vault secret NAME for the API key/token
where <SYS> is CLEARSTREAM / EUROCLEAR / DTC / DTCC.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, Optional

logger = logging.getLogger("KoreNet.BankingRails.CustodyConfirmation")

_EXTERNAL_CSDS = {"EUROCLEAR", "CLEARSTREAM", "DTC", "DTCC"}


class CustodyConfirmationError(RuntimeError):
    """Raised for configuration / connectivity failures (fail-closed).

    NOT raised for a legitimate 'not registered' answer — that returns None.
    """


def _iso_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class CustodyConfirmationConnector:
    """Fail-closed connector to an external CSD's registration-lookup API."""

    def __init__(
        self,
        system: str,
        *,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        lookup_path: Optional[str] = None,
        ref_field: Optional[str] = None,
        registered_field: Optional[str] = None,
        timeout_s: float = 20.0,
    ) -> None:
        sys_norm = (system or "").strip().upper()
        if sys_norm not in _EXTERNAL_CSDS:
            raise CustodyConfirmationError(
                f"unknown external CSD '{system}' — refusing to construct a connector"
            )
        self.system = sys_norm
        self._base_url = (
            (base_url or os.getenv(f"{sys_norm}_CUSTODY_API_BASE_URL", ""))
            .strip()
            .rstrip("/")
        )
        self._api_key = api_key  # may be lazily loaded from Key Vault
        self._lookup_path = (
            lookup_path
            or os.getenv(f"{sys_norm}_CUSTODY_LOOKUP_PATH", "/registrations/{isin}")
        ).strip()
        self._ref_field = (
            ref_field or os.getenv(f"{sys_norm}_CUSTODY_REF_FIELD", "reference")
        ).strip()
        self._registered_field = (
            registered_field
            or os.getenv(f"{sys_norm}_CUSTODY_REGISTERED_FIELD", "registered")
        ).strip()
        self._timeout_s = timeout_s

    # ---------------------------------------------------------------- key vault
    def _load_api_key(self) -> str:
        if self._api_key:
            return self._api_key
        secret_name = os.getenv(f"{self.system}_CUSTODY_APIKEY_SECRET", "").strip()
        vault = os.getenv("KEY_VAULT_NAME", "").strip()
        if not secret_name or not vault:
            raise CustodyConfirmationError(
                f"{self.system}: no API credential configured — set KEY_VAULT_NAME "
                f"+ {self.system}_CUSTODY_APIKEY_SECRET (Key Vault secret name). "
                f"Refusing to call the CSD API unauthenticated (fail-closed)."
            )
        try:
            from azure.identity import DefaultAzureCredential
            from azure.keyvault.secrets import SecretClient
        except ImportError as exc:  # pragma: no cover - dependency presence
            raise CustodyConfirmationError(
                "azure-identity / azure-keyvault-secrets not available to load the "
                "CSD API credential"
            ) from exc
        client = SecretClient(
            vault_url=f"https://{vault}.vault.azure.net",
            credential=DefaultAzureCredential(),
        )
        value = client.get_secret(secret_name).value
        if not value:
            raise CustodyConfirmationError(
                f"{self.system}: Key Vault secret '{secret_name}' is empty"
            )
        self._api_key = value
        return value

    # ------------------------------------------------------------- http (overridable)
    def _http_get_json(
        self, url: str, headers: Dict[str, str]
    ) -> Optional[Dict[str, Any]]:
        """GET ``url`` and return parsed JSON, or None on 404/negative.

        Overridable in tests. Raises CustodyConfirmationError on transport /
        auth failures so the caller fails closed rather than assuming 'no reg'.
        """
        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=self._timeout_s) as resp:
                raw = resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None  # legitimately not found -> no confirmation
            raise CustodyConfirmationError(
                f"{self.system}: CSD API returned HTTP {exc.code}"
            ) from exc
        except urllib.error.URLError as exc:
            raise CustodyConfirmationError(
                f"{self.system}: CSD API unreachable: {exc.reason}"
            ) from exc
        try:
            data = json.loads(raw)
        except (ValueError, TypeError):
            return None  # malformed -> treat as no confirmation (never positive)
        return data if isinstance(data, dict) else None

    # ---------------------------------------------------------------- lookup
    def fetch_confirmation(self, isin: str) -> Optional[Dict[str, Any]]:
        """Return a verified confirmation dict for ``isin`` or ``None``.

        Fail-closed: raises CustodyConfirmationError if the connector is not
        configured (no base URL / no credentials) or on transport failure.
        Returns None when the CSD affirmatively has no registration (404 /
        registered=false / no reference).
        """
        inst = (isin or "").strip()
        if not inst:
            raise CustodyConfirmationError(f"{self.system}: isin is required")
        if not self._base_url:
            raise CustodyConfirmationError(
                f"{self.system}: no API base URL configured — set "
                f"{self.system}_CUSTODY_API_BASE_URL. Refusing to answer "
                f"registration status without a real endpoint (fail-closed)."
            )
        api_key = self._load_api_key()
        path = self._lookup_path.replace("{isin}", urllib.parse.quote(inst, safe=""))
        url = f"{self._base_url}{path}"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
            "User-Agent": "KoreNet-CustodyConfirmation/1.0",
        }
        data = self._http_get_json(url, headers)
        if not data:
            return None

        # Optional explicit registered=false guard.
        if self._registered_field and self._registered_field in data:
            if not bool(data.get(self._registered_field)):
                return None

        reference = str(data.get(self._ref_field, "")).strip()
        if not reference:
            return None  # no reference => no verifiable confirmation

        confirmed_at = str(
            data.get("confirmedAtUtc") or data.get("confirmed_at") or _iso_now()
        ).strip()
        return {
            "reference": reference,
            "source": f"{self.system} custody API @ {self._base_url}",
            "confirmedAtUtc": confirmed_at,
            "isin": inst,
            "system": self.system,
            "raw": data,
        }

    # --------------------------------------------------- guard-format bridge
    def to_guard_entry(self, isin: str) -> Optional[Dict[str, Any]]:
        """Fetch and return only the {reference, source, confirmedAtUtc} the
        custody guard consumes, or None if unregistered."""
        conf = self.fetch_confirmation(isin)
        if conf is None:
            return None
        return {
            "reference": conf["reference"],
            "source": conf["source"],
            "confirmedAtUtc": conf["confirmedAtUtc"],
        }


def build_custody_confirmations(
    requests: Dict[str, str],
    *,
    connector_factory=None,
) -> Dict[str, Any]:
    """Build a ``KORE_CUSTODY_CONFIRMATIONS``-shaped mapping from live lookups.

    ``requests`` maps ``"<SYSTEM>:<ISIN>"`` -> ISIN (or pass the same ISIN as the
    value). Only ISINs the CSD affirmatively confirms are included; unregistered
    ISINs are omitted (the guard then fails closed for them). Configuration /
    transport errors propagate (fail-closed) — they are not swallowed.

    The returned mapping can be written to a JSON file referenced by
    ``KORE_CUSTODY_CONFIRMATIONS_FILE`` so the guarded generators run against
    genuinely attested data.
    """
    factory = connector_factory or (lambda system: CustodyConfirmationConnector(system))
    connectors: Dict[str, CustodyConfirmationConnector] = {}
    out: Dict[str, Any] = {}
    for key, isin in requests.items():
        system, _, key_isin = key.partition(":")
        system = system.strip().upper()
        target = (isin or key_isin).strip()
        conn = connectors.get(system) or factory(system)
        connectors[system] = conn
        entry = conn.to_guard_entry(target)
        if entry is not None:
            out[f"{system}:{target}"] = entry
    return out
