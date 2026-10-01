"""Shared LICK signing / Microsoft Graph email / NCD manifest helpers.

Consumers
---------

<<<<<<< Updated upstream
- ``Scripts/notify_depositories_kore_corporate_ncds.py`` (Clearstream + Euroclear)
- ``Scripts/notify_bloomberg_kore_corporate_ncds.py`` (Bloomberg NSS + OpenFIGI)
=======
- ``scripts/notify_depositories_kore_corporate_ncds.py`` (Clearstream + Euroclear)
- ``scripts/notify_bloomberg_kore_corporate_ncds.py`` (Bloomberg NSS + OpenFIGI)
>>>>>>> Stashed changes

Centralises the identical LICK canonicalisation, HMAC signing, Graph token
acquisition, Graph ``sendMail`` dispatch and Kore-corporate-NCD manifest
loading that previously existed verbatim in both notifiers. A single fix
(e.g. to LICK signing or to ``OPAQUE_VALUE_KEYS``) is now applied in one
place and picked up by every notifier.

Everything exported here is deliberately deterministic: no hidden retries,
no caching of tokens across calls, no ambient ``requests.Session``. Callers
still own their own output directory, log handlers and delivery manifest.

The server-side ``MT199Request`` model on ``SwiftModels.cs:19`` defines
``AuthorizedOfficers`` as ``Dictionary<string, string>``; :func:`camelize`
treats this key as opaque via :data:`OPAQUE_VALUE_KEYS` so person names
("Bryan Wayne Maiden", "General Benjii", "Kore Society") ride through the
canonical MT199 body without being lower-cased by the first-character
PascalCase -> camelCase pass.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

# ---------------------------------------------------------------------------
# Kore sender identity + default CC / recipients
# ---------------------------------------------------------------------------

<<<<<<< Updated upstream
KORE_SENDER_BIC = os.getenv("KORE_SENDER_BIC", "ECCLUS32XXX")
=======
KORE_SENDER_BIC = os.getenv("KORE_SENDER_BIC", "KORENETVXXX")
>>>>>>> Stashed changes
KORE_SENDER_NAME = "Kore Collective Pty Ltd"
KORE_SENDER_ADDRESS = (
    "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa"
)
KORE_SENDER_REGISTRATION = "2020/118214/07"
<<<<<<< Updated upstream

# The BIC belongs to Equitas, not to us. Authorisation EQCNY/2026/786/US clause 4
# requires every communication using it to name the holder and the originating
# party separately, so the two identities are kept apart rather than merged.
BIC_HOLDER_NAME = "Equitas Capital LLC"
BIC_HOLDER_ADDRESS = "105 Maxess Road, Suite 124S, Melville, NY 11747, United States"
BIC_HOLDER_LEI = "984500E43BD9E6899812"
BIC_AUTHORISATION_REF = "EQCNY/2026/786/US"
# SWIFT records ECCLUS32 as Non-Financial: ISO-registered for identification,
# not connected for FIN. Clause 3 of the authorisation says the same.
BIC_IS_FIN_CONNECTED = False
# BICs verified in the SWIFT directory as registered but NOT FIN-connected.
NON_FIN_CONNECTED_BICS = frozenset({"ECCLUS32", "ECCLUS32XXX"})


def bic_attribution() -> str:
    """One line naming the BIC's holder, as clause 4 requires."""
    return (
        f"{KORE_SENDER_BIC} (held by {BIC_HOLDER_NAME}, LEI {BIC_HOLDER_LEI}; "
        f"used under authorisation {BIC_AUTHORISATION_REF})"
    )


def bic_may_originate_fin(bic: Optional[str] = None) -> bool:
    """Whether ``bic`` can actually originate a FIN message.

    ECCLUS32 is ISO-registered but classified Non-Financial: it identifies
    Equitas for reference purposes and is not connected to the SWIFT network.
    Posting FIN under it would place a party on the rail that is not on it, so
    the transmit path refuses rather than emitting a message the network will
    not accept. Naming the BIC in a narrative is unaffected -- identification
    is what the authorisation grants; transmission is not.

    An empty BIC is also refused: a sender BIC is never invented here.
    """
    effective = (bic or KORE_SENDER_BIC or "").strip().upper()
    if not effective:
        return False
    return (
        effective not in NON_FIN_CONNECTED_BICS
        and effective[:8] not in NON_FIN_CONNECTED_BICS
    )


=======
>>>>>>> Stashed changes
FROM_EMAIL = os.getenv("KORE_OPS_FROM_EMAIL", "acbops@korenet.cloud")
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")

DEFAULT_KORE_CC: List[str] = [
    "treasury@korenet.cloud",
    "ops@korenet.cloud",
    "compliance@korenet.cloud",
    "audit@korenet.cloud",
    "bryan@korecollective.co.za",
]


def split_env_list(name: str, default: List[str]) -> List[str]:
    """Return ``$NAME`` parsed as comma-separated values, or ``default``."""
    raw = os.getenv(name)
    if not raw:
        return list(default)
    return [x.strip() for x in raw.split(",") if x.strip()]


# ---------------------------------------------------------------------------
# LICK canonicalisation + HMAC signing
# ---------------------------------------------------------------------------


def load_lick_key() -> Optional[bytes]:
    """Return the LICK HMAC secret as bytes, preferring base64 over raw UTF-8.

    Reads (in order) ``KORE_LICK_HMAC_KEY``, ``LICK_HMAC_KEY``, ``LICK_SECRET``.
    Returns ``None`` if none are set, so callers can downgrade gracefully to
    disk-only artefacts when no key is available.
    """
    secret = (
        os.getenv("KORE_LICK_HMAC_KEY")
        or os.getenv("LICK_HMAC_KEY")
        or os.getenv("LICK_SECRET")
    )
    if not secret:
        return None
    try:
        return base64.b64decode(secret, validate=True)
    except Exception:
        return secret.encode("utf-8")


def _pascal_to_camel(key: str) -> str:
    if not key:
        return key
    return key[0].lower() + key[1:]


# Keys whose dict values contain *data* (person names, free-form labels)
# rather than API field names. When camelize() encounters one of these keys,
# its value is carried through verbatim -- otherwise recursion would
# lower-case the first letter of every person name in AuthorizedOfficers
# (e.g. "Bryan Wayne Maiden" -> "bryan Wayne Maiden"), corrupting the data
# that SwiftMessageService persists into MetadataJson and the audit log.
# The server-side MT199Request model expects AuthorizedOfficers as
# Dictionary<string, string> (SwiftModels.cs:19), so this preserves both the
# camelCase API contract and the string data.
OPAQUE_VALUE_KEYS = frozenset({"AuthorizedOfficers", "authorizedOfficers"})


def camelize(obj: Any, _parent_key: Optional[str] = None) -> Any:
    """Recursively PascalCase -> camelCase every dict key.

    Dict values under a key in :data:`OPAQUE_VALUE_KEYS` are returned verbatim
    so person-name keys inside ``AuthorizedOfficers`` are preserved.
    """
    if isinstance(obj, dict):
        if _parent_key in OPAQUE_VALUE_KEYS:
            return dict(obj)
        return {_pascal_to_camel(k): camelize(v, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [camelize(item, _parent_key) for item in obj]
    return obj


def canonicalize(payload: Any) -> str:
    """Return the LICK-canonical JSON string for ``payload``.

    Matches what ``LickHmac.Canonicalize`` on the server produces for a
    PascalCase-keyed ``JsonElement``: compact separators, no BOM, no key
    reordering (insertion order preserved), and camelCase keys everywhere
    except inside :data:`OPAQUE_VALUE_KEYS`.
    """
    camel = camelize(payload)
    return json.dumps(camel, separators=(",", ":"), ensure_ascii=False, sort_keys=False)


def lick_sign(payload: Any) -> Tuple[str, str, str]:
    """Return ``(canonical, timestamp, signature_hex)`` for ``payload``.

    When :func:`load_lick_key` returns ``None`` the signature is the empty
    string so callers can short-circuit delivery but still persist the
    canonical payload for later replay.
    """
    canonical = canonicalize(payload)
    timestamp = str(int(datetime.now(timezone.utc).timestamp()))
    key = load_lick_key()
    if key is None:
        return canonical, timestamp, ""
    sig = hmac.new(key, f"{canonical}\n{timestamp}".encode("utf-8"), hashlib.sha256)
    return canonical, timestamp, sig.hexdigest()


# ---------------------------------------------------------------------------
# Microsoft Graph helpers (email channel)
# ---------------------------------------------------------------------------


def graph_access_token(logger: Optional[logging.Logger] = None) -> Optional[str]:
    """Exchange ``Azure_Service_Principal`` for a Graph access token.

    ``Azure_Service_Principal`` is a JSON blob with ``tenantId`` /
    ``clientId`` / ``clientSecret``. Returns ``None`` (and warns via
    ``logger`` if provided) when the secret is missing / malformed /
    rejected by AAD, so callers can downgrade to disk-only artefacts.
    """
    sp_raw = os.getenv("Azure_Service_Principal")
    if not sp_raw:
        return None
    try:
        sp = json.loads(sp_raw)
    except json.JSONDecodeError:
        if logger is not None:
            logger.warning(
                "Azure_Service_Principal is not valid JSON; email channel disabled"
            )
        return None
    tenant = sp.get("tenantId") or os.getenv("AZURE_TENANT_ID")
    client_id = sp.get("clientId") or os.getenv("AZURE_CLIENT_ID")
    client_secret = sp.get("clientSecret") or os.getenv("AZURE_CLIENT_SECRET")
    if not (tenant and client_id and client_secret):
        if logger is not None:
            logger.warning(
                "Azure_Service_Principal missing fields; email channel disabled"
            )
        return None
    resp = requests.post(
        f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token",
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "https://graph.microsoft.com/.default",
            "grant_type": "client_credentials",
        },
        timeout=30,
    )
    if resp.status_code != 200:
        if logger is not None:
            logger.warning(
                "Graph token request failed: %s %s", resp.status_code, resp.text[:200]
            )
        return None
    return resp.json().get("access_token")


def send_graph_email(
    token: str,
    *,
    subject: str,
    body_html: str,
    to: List[str],
    cc: List[str],
    from_email: str = FROM_EMAIL,
) -> Dict[str, Any]:
    """Send an HTML email via Microsoft Graph ``sendMail``.

    Returns ``{"status_code": int, "response": str}``. A 202 Accepted means
    Graph has queued the message for delivery.
    """
    message = {
        "message": {
            "subject": subject,
            "body": {"contentType": "HTML", "content": body_html},
            "toRecipients": [{"emailAddress": {"address": a}} for a in to],
            "ccRecipients": [{"emailAddress": {"address": a}} for a in cc],
            "from": {"emailAddress": {"address": from_email}},
        },
        "saveToSentItems": True,
    }
    resp = requests.post(
        f"https://graph.microsoft.com/v1.0/users/{from_email}/sendMail",
        json=message,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        timeout=60,
    )
    return {
        "status_code": resp.status_code,
        "response": (resp.text[:500] if resp.text else ""),
    }


# ---------------------------------------------------------------------------
# Kore corporate NCD manifest loader
# ---------------------------------------------------------------------------


def load_ncds_from_manifest(
    repo_root: Path,
    logger: Optional[logging.Logger] = None,
) -> List[Dict[str, Any]]:
    """Load Kore corporate NCD records from the newest master manifest.

    Honors ``NCD_MANIFEST`` env var as an explicit manifest path override.
    Each entry in the manifest is expanded to the full NCD record JSON
    when its ``json_file`` exists on disk; otherwise the manifest entry
    itself is used so the notifier can still key on ISIN / issuer.
    """
    override = os.getenv("NCD_MANIFEST")
    candidates: List[Path]
    if override:
        candidates = [Path(override)]
    else:
        candidates = sorted(
            repo_root.glob("kore_corporate_ncds_*/master_manifest.json"),
            reverse=True,
        )
    if not candidates:
        raise FileNotFoundError(
            "No kore_corporate_ncds_*/master_manifest.json found; "
            "set NCD_MANIFEST or run issue_kore_corporate_ncds_500m_2_5b.py first."
        )
    manifest_path = candidates[0]
    if logger is not None:
        logger.info("Loading NCDs from %s", manifest_path)
    manifest = json.loads(manifest_path.read_text())
    records: List[Dict[str, Any]] = []
    for entry in manifest.get("ncds") or []:
        record_path = entry.get("json_file")
        if record_path and Path(record_path).exists():
            records.append(json.loads(Path(record_path).read_text()))
        else:
            records.append(entry)
    return records


__all__ = [
    "API_BASE_URL",
    "DEFAULT_KORE_CC",
    "FROM_EMAIL",
    "KORE_SENDER_ADDRESS",
    "KORE_SENDER_BIC",
<<<<<<< Updated upstream
    "BIC_AUTHORISATION_REF",
    "BIC_HOLDER_ADDRESS",
    "BIC_HOLDER_LEI",
    "BIC_HOLDER_NAME",
    "BIC_IS_FIN_CONNECTED",
    "NON_FIN_CONNECTED_BICS",
    "bic_attribution",
    "bic_may_originate_fin",
=======
>>>>>>> Stashed changes
    "KORE_SENDER_NAME",
    "KORE_SENDER_REGISTRATION",
    "OPAQUE_VALUE_KEYS",
    "camelize",
    "canonicalize",
    "graph_access_token",
    "lick_sign",
    "load_lick_key",
    "load_ncds_from_manifest",
    "send_graph_email",
    "split_env_list",
]
