"""Fail-closed credential-shape guard for bank rail credentials.

Omega gap G-P0-010: bank rail credentials hydrate from Key Vault via
SecretProviderClass mounts (``/mnt/bank-secrets/*``) into env vars, and the
recorded defect class is placeholder pairs that *look* provisioned — e.g.
``FNB-CLIENT-ID`` byte-identical to ``FNB-CLIENT-SECRET``. Such values either
authenticate-fail opaquely or, worse, masquerade as real credentials.

This module is the single choke-point validator. It is generic across every
``{PREFIX}_*`` credential env (not bank-specific) and implements four
rejection rules, each treated exactly like the existing ``REPLACE_ME``
sentinels — the credential is marked *unset* so downstream fail-closed
behaviour (connector skip / 503 / ``transportConfigured: false``) is
preserved:

1. ``placeholder_literal`` / ``placeholder_prefix`` / ``placeholder_angle_brackets``
   — known placeholder literals (case-insensitive: ``REPLACE_ME``,
   ``PENDING``, ``PENDING_*``, ``CHANGEME``, ``CHANGE-ME``, ``TBD``, ``TODO``,
   ``XXX``, ``PLACEHOLDER``), ``your-*``/``example*`` prefixes, and
   ``<...>`` angle-bracket templates.
2. ``too_short`` — trimmed value shorter than ``MIN_CREDENTIAL_LENGTH`` (8).
3. ``repeated_characters`` — value is a single character repeated.
4. ``identical_credential_values`` — two credential envs sharing the same
   base prefix (e.g. ``FNB_CLIENT_ID`` vs ``FNB_CLIENT_SECRET``) hold
   byte-identical values after trim. This is the recorded FNB/Capitec/
   Standard-Bank-Open-Banking defect.

The guard NEVER logs or returns credential values — only env var NAMES and
rule names. It never raises: callers decide how to treat rejections, and a
single bad bank credential set can never crash a puller/dispatcher cycle
for sibling banks.
"""

from __future__ import annotations

import logging
import re
from typing import Dict, Iterable, List, Mapping, MutableMapping, Optional, Sequence, Set, Tuple

logger = logging.getLogger("KoreNet.BankingRails.CredentialGuard")

# Minimum length for any credential-shaped value. Real bank-issued client
# ids/secrets/keys are always longer; shorter values are placeholders or
# truncations that would only produce opaque auth failures.
MIN_CREDENTIAL_LENGTH = 8

# Known placeholder literals, compared case-insensitively after trim.
PLACEHOLDER_LITERALS = frozenset(
    {
        "REPLACE_ME",
        "PENDING",
        "CHANGEME",
        "CHANGE_ME",
        "CHANGE-ME",
        "TBD",
        "TODO",
        "XXX",
        "PLACEHOLDER",
    }
)

# Credential-shaped env name keywords, longest first so the suffix match
# captures e.g. CLIENT_SECRET rather than the bare SECRET inside it.
_CREDENTIAL_KEYWORDS = (
    "CLIENT_SECRET",
    "API_SECRET",
    "PRIVATE_KEY",
    "SIGNING_KEY",
    "ENCRYPTION_KEY",
    "ACCESS_TOKEN",
    "AUTH_TOKEN",
    "API_TOKEN",
    "CLIENT_ID",
    "API_KEY",
    "PASSPHRASE",
    "SECRET",
    "PASSWORD",
)

# Hyphenated CSI aliases (e.g. "FNB-CLIENT-ID") normalise to the canonical
# underscore form before matching.
_NORMALIZE_RE = re.compile(r"[^A-Za-z0-9]+")

_CREDENTIAL_SEARCH_RE = re.compile(
    "(" + "|".join(_CREDENTIAL_KEYWORDS) + ")", re.IGNORECASE
)
_CREDENTIAL_SUFFIX_RE = re.compile(
    "(" + "|".join(_CREDENTIAL_KEYWORDS) + ")$", re.IGNORECASE
)


def _norm(name: object) -> str:
    """Normalise an env var name for matching (upper, underscores)."""
    return _NORMALIZE_RE.sub("_", str(name)).strip("_").upper()


def is_credential_env(name: object) -> bool:
    """True when the env var name carries credential material.

    Matches anywhere in the (normalised) name so both ``FNB_CLIENT_ID`` and
    ``CAPITEC_BUSINESS_CLIENT_SECRET`` are covered. Non-secret config such as
    ``*_PORT``, ``*_HOST``, ``*_ACCOUNT_NUMBER``, ``*_BIC``, ``*_URL`` and
    ``*_HOST_KEY_SHA256`` intentionally does NOT match.
    """
    return bool(_CREDENTIAL_SEARCH_RE.search(_norm(name)))


def credential_base(name: object) -> Optional[str]:
    """Return the credential-set base for pairing, e.g. ``FNB`` for
    ``FNB_CLIENT_ID`` / ``FNB_CLIENT_SECRET``. ``None`` when the name is not
    credential-shaped or has no recognisable credential suffix."""
    norm = _norm(name)
    match = _CREDENTIAL_SUFFIX_RE.search(norm)
    if not match:
        return None
    return norm[: match.start()].rstrip("_")


def credential_shape_rejection(name: object, value: object) -> Optional[str]:
    """Return the rejection rule name for a credential value, or ``None``
    when the value passes the shape guard.

    NEVER returns or logs the value itself — callers log the rule name only.
    """
    if value is None:
        return "empty_value"
    text = str(value).strip()
    if not text:
        return "empty_value"

    upper = text.upper()
    lower = text.lower()

    # Known placeholder literals and placeholder families.
    if upper in PLACEHOLDER_LITERALS or upper.startswith("PENDING_"):
        return "placeholder_literal"
    if lower.startswith(("your-", "your_", "example")):
        return "placeholder_prefix"
    if "<" in text and ">" in text:
        return "placeholder_angle_brackets"

    if len(text) < MIN_CREDENTIAL_LENGTH:
        return "too_short"

    if len(set(text)) == 1:
        return "repeated_characters"

    return None


def identical_credential_pairs(
    env: Mapping[str, object],
) -> List[Tuple[str, str]]:
    """Find pairs of credential env vars under the same base prefix that
    hold byte-identical (post-trim) values.

    Example: ``FNB_CLIENT_ID`` == ``FNB_CLIENT_SECRET`` — the recorded defect
    where a placeholder was copied into both slots and only *looked*
    provisioned. Returns ``(name_a, name_b)`` pairs; values are never
    returned.
    """
    # Collapse alias spellings of the same env identity first: a hyphenated
    # CSI file name (``FNB-CLIENT-ID``) and its canonical underscore export
    # (``FNB_CLIENT_ID``) carry the SAME value by construction — comparing
    # them as a "pair" would reject every valid hyphenated mount. Prefer the
    # canonical (already-normalised) spelling when both exist.
    canonical: Dict[str, Tuple[str, object]] = {}
    for name, raw in env.items():
        norm = _norm(name)
        if not norm:
            continue
        current = canonical.get(norm)
        if current is None or (current[0] != norm and str(name) == norm):
            canonical[norm] = (str(name), raw)

    groups: Dict[str, List[Tuple[str, str]]] = {}
    for name, raw in canonical.values():
        if not is_credential_env(name):
            continue
        base = credential_base(name)
        if not base:
            continue
        text = "" if raw is None else str(raw).strip()
        if not text:
            continue
        groups.setdefault(base, []).append((str(name), text))

    pairs: List[Tuple[str, str]] = []
    for members in groups.values():
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                if members[i][1] == members[j][1]:
                    pairs.append((members[i][0], members[j][0]))
    return pairs


def scrub_credential_env(
    env: MutableMapping[str, object],
    *,
    scope: str,
    only_prefixes: Optional[Sequence[str]] = None,
) -> List[Tuple[str, str]]:
    """Remove invalid credential env vars from ``env`` in place.

    Applies the shape rules to every credential-shaped env var in scope and
    the identical-pair rule across the whole env view (pairs are per-base, so
    a ``{PREFIX}_CLIENT_ID`` == ``{PREFIX}_CLIENT_SECRET`` match is caught
    regardless of which side was hydrated from a secret file vs. exported
    directly). Rejected names are popped so downstream readers see the
    credential as *unset* — the same fail-closed posture as ``REPLACE_ME``.

    Args:
        env: mutable env mapping (typically ``os.environ``).
        scope: short label for log lines (e.g. bank BIC or entrypoint).
        only_prefixes: when given, only env names under these prefixes
            (``PREFIX`` or ``PREFIX_*``) may be removed; out-of-scope names
            still participate in pair detection but are never popped.

    Returns:
        ``(env_name, rule_name)`` for every rejected var — names and rules
        only, never values. Never raises.
    """
    prefixes = tuple(_norm(p) for p in (only_prefixes or ()))

    def _in_scope(name: str) -> bool:
        if not prefixes:
            return True
        norm = _norm(name)
        return any(norm == p or norm.startswith(p + "_") for p in prefixes)

    rejected: Set[str] = set()
    rejections: List[Tuple[str, str]] = []

    # Pass 1 — per-value shape rules.
    for name in list(env.keys()):
        key = str(name)
        if not is_credential_env(key) or not _in_scope(key):
            continue
        rule = credential_shape_rejection(key, env.get(key))
        if rule:
            rejected.add(key)
            rejections.append((key, rule))

    # Pass 2 — identical-value pairs. The view spans the whole env so a
    # hydrated file value is compared against a directly-exported sibling.
    view = {
        str(n): env[n]
        for n in env
        if is_credential_env(n) and str(n) not in rejected
    }
    for name_a, name_b in identical_credential_pairs(view):
        for name in (name_a, name_b):
            if name in rejected or not _in_scope(name):
                continue
            rejected.add(name)
            rejections.append((name, "identical_credential_values"))
            logger.warning(
                "credential-shape guard [%s]: %s rejected - %s (pair: %s)",
                scope,
                name,
                "identical_credential_values",
                name_b if name == name_a else name_a,
            )

    # Pop every raw spelling of a rejected identity — including hyphenated
    # CSI aliases that normalise to the same env name.
    rejected_norms = {_norm(name) for name, _rule in rejections}
    for name, rule in rejections:
        if rule != "identical_credential_values":
            logger.warning(
                "credential-shape guard [%s]: %s rejected - %s",
                scope,
                name,
                rule,
            )
        try:
            for key in list(env.keys()):
                if str(key) == name or _norm(key) in rejected_norms:
                    env.pop(key, None)
        except Exception:  # noqa: BLE001 - guard must never break the cycle
            logger.warning(
                "credential-shape guard [%s]: failed to unset %s",
                scope,
                name,
            )

    return rejections
