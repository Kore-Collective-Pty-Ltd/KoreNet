"""KoreNet bank-ledger account registry — the source of truth for *which*
accounts the scheduled puller pulls statements for.

The puller (``ledger_puller``) iterates this registry, groups entries by their
connector BIC, and calls each connector's ``fetch_statement`` for every account.
Unlike the legacy ``BANK_LEDGER_ACCOUNTS`` (``{BIC: account}``) map, the registry
supports **multiple labelled accounts at the same bank** (e.g. several Capitec
accounts) and carries the holder / currency / credential-secret metadata.

Doctrine
--------
* Account numbers and API credentials are **never** hardcoded here. Built-in
  entries carry an empty ``account`` until a real value is supplied via the
  ``BANK_LEDGER_REGISTRY`` config (a JSON map of ``label -> overrides``). An
  entry without a resolved account / BIC is **not pullable** and is skipped
  explicitly (fail-closed, logged) by the puller — never silently no-op'd.
* ``credential_secret`` names a Key Vault secret holding the bank API
  credentials; the connector resolves it at runtime via Workload Identity.
* BICs are public ISO 9362 routing identifiers, not secrets.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, replace
from typing import Iterable

logger = logging.getLogger("korenet.banking_rails.account_registry")

# Env var holding a JSON object of ``{label: {account, bic?, credential_secret?,
# currency?, holder?, bank?, country?, rail?}}`` overrides/additions applied on
# top of the built-in registry. This is where real account numbers + KV secret
# names are injected at deploy time (ConfigMap), never committed to the repo.
REGISTRY_ENV = "BANK_LEDGER_REGISTRY"

# Env var holding a JSON **array** of CRM account objects to merge into the
# registry (one per crm_accounts row). Populated by the operator-run extract
# generator (Scripts/extract_crm_accounts_to_registry.py), which reads the CRM
# database via a DSN from env/Key Vault — never a hardcoded credential.
CRM_ENV = "CRM_ACCOUNTS_JSON"

# Sentinel prefix marking an unfilled placeholder value.
_UNSET_PREFIX = "<"


@dataclass(frozen=True, slots=True)
class LedgerAccount:
    """One bank account registered for scheduled statement pulling."""

    label: str  # unique stable key (slug)
    holder: str  # legal account-holder name
    bank: str  # human-readable bank name
    bic: str  # ISO 9362 BIC (connector key); "" if not yet known
    country: str  # ISO 3166-1 alpha-2
    currency: str  # ISO 4217 alpha-3
    account: str = ""  # account number / IBAN — supplied via config, never hardcoded
    credential_secret: str = ""  # Key Vault secret name holding the bank API creds
    rail: str = ""  # informational rail label

    def __post_init__(self) -> None:
        if not self.label or not self.label.strip():
            raise ValueError("LedgerAccount.label is required")
        if len(self.currency) != 3:
            raise ValueError(f"currency must be ISO-4217 alpha-3: {self.currency!r}")
        object.__setattr__(self, "currency", self.currency.upper())
        object.__setattr__(self, "country", self.country.upper())
        object.__setattr__(self, "bic", self.bic.upper())

    @property
    def has_account(self) -> bool:
        a = self.account.strip()
        return bool(a) and not a.startswith(_UNSET_PREFIX)

    @property
    def has_bic(self) -> bool:
        b = self.bic.strip()
        return bool(b) and not b.startswith(_UNSET_PREFIX)

    @property
    def is_pullable(self) -> bool:
        """True only when both a real BIC and a real account are resolved."""
        return self.has_bic and self.has_account

    @property
    def missing(self) -> list[str]:
        gaps: list[str] = []
        if not self.has_bic:
            gaps.append("bic")
        if not self.has_account:
            gaps.append("account")
        return gaps


# ---------------------------------------------------------------------------
# Built-in registry — the entities KoreNet operations registered for pulling.
# account = "" (unset) until the real number is injected via BANK_LEDGER_REGISTRY.
# BICs are public routing identifiers. Where the bank is not yet confirmed the
# bic is left "" and the entry stays non-pullable until supplied.
# ---------------------------------------------------------------------------
BUILTIN_ACCOUNTS: tuple[LedgerAccount, ...] = (
    # --- FNB South Africa — BW Maiden (cheque account 63143136273) ---
    LedgerAccount(
        label="maiden-fnb-bw",
        holder="BW Maiden",
        bank="First National Bank",
        bic="FIRNZAJJ",
        country="ZA",
        currency="ZAR",
        credential_secret="bank-fnb-api",
        rail="OPEN_BANKING_SA",
    ),
    # --- Capitec Business — Kore Collective (Pty) Ltd ---
    LedgerAccount(
        label="kore-collective-capitec-business",
        holder="Kore Collective (Pty) Ltd",
        bank="Capitec Business",
        bic="CABLZAJJ",
        country="ZA",
        currency="ZAR",
        credential_secret="bank-capitec-business-api",
        rail="OPEN_BANKING_SA",
    ),
    # --- Capitec — Capiteous (personal/business, distinct account) ---
    LedgerAccount(
        label="capiteous-capitec",
        holder="Capiteous",
        bank="Capitec",
        bic="CABLZAJJ",
        country="ZA",
        currency="ZAR",
        credential_secret="bank-capitec-api",
        rail="OPEN_BANKING_SA",
    ),
    # --- Kore Chain (Pty) Ltd — bank to be confirmed ---
    LedgerAccount(
        label="kore-chain-ptyltd",
        holder="Kore Chain (Pty) Ltd",
        bank="<SET-bank>",
        bic="",
        country="ZA",
        currency="ZAR",
        credential_secret="bank-kore-chain-api",
    ),
    # --- Dixon Attorneys — trust/business account, bank to be confirmed ---
    LedgerAccount(
        label="dixon-attorneys",
        holder="Dixon Attorneys",
        bank="<SET-bank>",
        bic="",
        country="ZA",
        currency="ZAR",
        credential_secret="bank-dixon-attorneys-api",
    ),
    # --- Ambient Morrison Connect — FNB South Africa (account 63137403232) ---
    LedgerAccount(
        label="ambient-morrison-connect",
        holder="Ambient Morrison Connect",
        bank="First National Bank",
        bic="FIRNZAJJ",
        country="ZA",
        currency="ZAR",
        credential_secret="bank-fnb-api",
        rail="OPEN_BANKING_SA",
    ),
    # --- KoreNet nostro at RBC (ROYCCAT2-TENANT vault mirror) ---
    LedgerAccount(
        label="rbc-nostro-cad",
        holder="KoreNet Sovereign Treasury",
        bank="Royal Bank of Canada",
        bic="ROYCCAT2XXX",
        country="CA",
        currency="CAD",
        credential_secret="bank-rbc-api",
        rail="PAYMENTS_API",
    ),
    # --- GUY R VANDAL — RBC CAD 08577-5498696 (beneficiary pull) ---
    LedgerAccount(
        label="vandal-rbc-cad",
        holder="GUY R VANDAL",
        bank="Royal Bank of Canada",
        bic="ROYCCAT2XXX",
        country="CA",
        currency="CAD",
        credential_secret="bank-rbc-api",
        rail="PAYMENTS_API",
    ),
    # --- Kore Collective Sovereign Treasury — Standard Bank ZA ---
    LedgerAccount(
        label="kore-collective-standardbank-treasury",
        holder="Kore Collective (Pty) Ltd",
        bank="Standard Bank of South Africa",
        bic="SBZAZAJJ",
        country="ZA",
        currency="ZAR",
        credential_secret="bank-standardbank-api",
        rail="OPEN_BANKING_SA",
    ),
    # --- BW Maiden Signature — Standard Bank ZA (beneficiary pull) ---
    LedgerAccount(
        label="maiden-standardbank-signature",
        holder="Bryan Wayne Maiden",
        bank="Standard Bank of South Africa",
        bic="SBZAZAJJ",
        country="ZA",
        currency="ZAR",
        credential_secret="bank-standardbank-api",
        rail="OPEN_BANKING_SA",
    ),
)


def _coerce_overrides(raw: object) -> dict[str, dict]:
    if not isinstance(raw, dict):
        raise ValueError(f"{REGISTRY_ENV} must be a JSON object of label->overrides")
    out: dict[str, dict] = {}
    for label, body in raw.items():
        if not isinstance(body, dict):
            raise ValueError(f"{REGISTRY_ENV}[{label!r}] must be an object")
        out[str(label)] = body
    return out


def _apply_override(
    base: LedgerAccount | None, label: str, body: dict
) -> LedgerAccount:
    """Merge a config override onto a built-in (or build a new) LedgerAccount."""
    if base is None:
        # New account defined entirely in config.
        return LedgerAccount(
            label=label,
            holder=str(body.get("holder", label)),
            bank=str(body.get("bank", "")),
            bic=str(body.get("bic", "")),
            country=str(body.get("country", "ZA")),
            currency=str(body.get("currency", "ZAR")),
            account=str(body.get("account", "")),
            credential_secret=str(body.get("credential_secret", "")),
            rail=str(body.get("rail", "")),
        )
    fields = {}
    for key in (
        "holder",
        "bank",
        "bic",
        "country",
        "currency",
        "account",
        "credential_secret",
        "rail",
    ):
        if key in body and body[key] is not None:
            fields[key] = str(body[key])
    return replace(base, **fields)


def slugify(value: str) -> str:
    """Lowercase, hyphenate, strip to a safe label slug."""
    out = []
    prev_dash = False
    for ch in (value or "").strip().lower():
        if ch.isalnum():
            out.append(ch)
            prev_dash = False
        elif not prev_dash:
            out.append("-")
            prev_dash = True
    return "".join(out).strip("-") or "account"


def _crm_entry_to_account(entry: dict) -> "LedgerAccount | None":
    """Map one CRM account dict to a LedgerAccount, or None if unusable."""
    account = str(entry.get("account") or entry.get("account_number") or "").strip()
    iban = str(entry.get("iban") or "").strip()
    acct_id = account or iban  # prefer account number; fall back to IBAN
    bic = str(entry.get("bic") or entry.get("swift_bic") or "").strip()
    holder = str(entry.get("holder") or entry.get("beneficiary") or "").strip()
    currency = str(entry.get("currency") or "ZAR").strip() or "ZAR"
    if len(currency) != 3:
        return None
    country = str(entry.get("country") or (bic[:2] if len(bic) >= 2 else "ZA")).strip()
    explicit_label = str(entry.get("label") or "").strip()
    label = (
        explicit_label
        or f"crm-{slugify(holder or 'account')}-{slugify(acct_id or bic)}"
    )
    try:
        return LedgerAccount(
            label=label,
            holder=holder or label,
            bank=str(entry.get("bank") or entry.get("bank_name") or "").strip(),
            bic=bic,
            country=country or "ZA",
            currency=currency,
            account=acct_id,
            credential_secret=str(entry.get("credential_secret") or "").strip(),
            rail=str(entry.get("rail") or "").strip(),
        )
    except ValueError as exc:
        logger.warning("skipping malformed CRM account %r: %s", label, exc)
        return None


def _load_crm_accounts(env: dict[str, str]) -> list[LedgerAccount]:
    """Parse ``CRM_ACCOUNTS_JSON`` (a JSON array of CRM account objects)."""
    raw = (env.get(CRM_ENV) or "").strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"invalid {CRM_ENV}: {exc}")
    if not isinstance(data, list):
        raise SystemExit(f"{CRM_ENV} must be a JSON array of account objects")
    out: list[LedgerAccount] = []
    seen: set[str] = set()
    for entry in data:
        if not isinstance(entry, dict):
            continue
        acct = _crm_entry_to_account(entry)
        if acct is not None and acct.label not in seen:
            seen.add(acct.label)
            out.append(acct)
    return out


def load_registry(env: dict[str, str] | None = None) -> list[LedgerAccount]:
    """Return the effective registry: built-ins with config overrides applied.

    Config is read from ``BANK_LEDGER_REGISTRY`` (a JSON ``{label: overrides}``
    object). Overrides may fill in account numbers / BICs on built-in entries
    and may add entirely new labelled accounts. CRM accounts supplied via
    ``CRM_ACCOUNTS_JSON`` (a JSON array) are also merged in.
    """
    env = env if env is not None else dict(os.environ)
    by_label: dict[str, LedgerAccount] = {a.label: a for a in BUILTIN_ACCOUNTS}

    raw = (env.get(REGISTRY_ENV) or "").strip()
    if raw:
        try:
            overrides = _coerce_overrides(json.loads(raw))
        except (json.JSONDecodeError, ValueError) as exc:
            raise SystemExit(f"invalid {REGISTRY_ENV}: {exc}")
        for label, body in overrides.items():
            by_label[label] = _apply_override(by_label.get(label), label, body)

    # Merge CRM accounts (operator-generated). CRM entries are keyed by their own
    # stable label and do not clobber built-ins unless the label collides.
    for acct in _load_crm_accounts(env):
        by_label.setdefault(acct.label, acct)

    return list(by_label.values())


def pull_entries(
    registry: Iterable[LedgerAccount],
) -> tuple[list[tuple[str, str, str]], list[dict]]:
    """Split a registry into pullable ``(bic, account, label)`` tuples and skips.

    Returns ``(entries, skipped)`` where ``skipped`` is a list of
    ``{"label": ..., "missing": [...]}`` describing why each non-pullable entry
    was excluded (fail-closed, surfaced — never silently dropped).
    """
    entries: list[tuple[str, str, str]] = []
    skipped: list[dict] = []
    for acct in registry:
        if acct.is_pullable:
            entries.append((acct.bic, acct.account, acct.label))
        else:
            skipped.append({"label": acct.label, "missing": acct.missing})
            logger.warning(
                "ledger account not pullable: label=%s missing=%s",
                acct.label,
                ",".join(acct.missing),
            )
    return entries, skipped
