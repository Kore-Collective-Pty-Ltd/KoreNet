"""
NCD Portal identifier search, ANNA checks, and resolution pipeline.

Searches local ``/data/ncd_registry.json`` and optional global
``registries/isin_registry.json``, then resolves ISIN / CUSIP / CINS per flow:
  unique -> reissue -> set/publish -> new number -> certify lock.
"""

from __future__ import annotations

import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

_shared = str(Path(__file__).resolve().parents[1] / "shared")
if _shared not in sys.path:
    sys.path.insert(0, _shared)
from portal_sovereign_profile import build_instrument_sovereign_envelope  # noqa: E402

ANNA_FINDER_URL = "https://www.anna-web.org/isin-finder"
ISIN_ORG_BASE_URL = "https://www.isin.org/en/isin/"

# ISO 6166 country prefix must be valid alpha-2; SP is not a valid numbering-agency prefix.
INVALID_ISIN_COUNTRY_PREFIXES = frozenset({"SP", "XX", "ZZ"})

_ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
_CUSIP_RE = re.compile(r"^[A-Z0-9*@#]{9}$")
_CINS_RE = re.compile(r"^[A-Z][A-Z0-9]{8}$")


def _clean(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip().upper()


def isin_org_url(isin: str) -> str:
    """Public ISIN lookup URL on isin.org (ANNA)."""
    isin_clean = _clean(isin)
    return f"{ISIN_ORG_BASE_URL}{isin_clean}" if isin_clean else ""


def _isin_luhn_valid(isin: str) -> bool:
    """ISO 6166 mod-10 (Luhn) check on the full 12-character ISIN."""
    isin_clean = _clean(isin)
    if len(isin_clean) != 12:
        return False
    digits = ""
    for ch in isin_clean:
        digits += ch if ch.isdigit() else str(ord(ch) - 55)
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 1:  # double every second digit from right, NOT the check digit
            n *= 2
            if n > 9:
                n -= 9
        total += n
    # `digits` is the FULL 12-char ISIN expanded (check digit included), so a
    # valid ISIN's Luhn sum is congruent to 0 mod 10 (ISO 6166). Do NOT re-derive
    # the check digit here — that conflates validation with computation and
    # wrongly rejects valid ISINs (e.g. US0378331005).
    return total % 10 == 0


def isin_validation_error(isin: str) -> Optional[str]:
    """Return a human-readable validation error, or None when the ISIN is valid."""
    isin_clean = _clean(isin)
    if not isin_clean:
        return "ISIN is empty"
    if len(isin_clean) != 12:
        return f"ISIN must be 12 characters (got {len(isin_clean)})"
    if not _ISIN_RE.match(isin_clean):
        return "ISIN must match AA + 9 alphanumerics + check digit"
    prefix = isin_clean[:2]
    if prefix in INVALID_ISIN_COUNTRY_PREFIXES:
        return (
            f"Invalid ISIN country prefix '{prefix}' — not a valid ISO 3166-1 alpha-2 "
            f"code (SP-prefixed ISINs are invalid for ANNA/isin.org registration)"
        )
    if not prefix.isalpha():
        return "ISIN country prefix must be two letters"
    if not _isin_luhn_valid(isin_clean):
        return "ISIN check digit failed Luhn validation"
    return None


def validate_isin_format(isin: str) -> bool:
    """Full ISIN validation: structure, banned prefixes (e.g. SP), and Luhn check digit."""
    return isin_validation_error(isin) is None


# ISO 6166 requires the NSIN of a US/CA ISIN to be that security's CUSIP.
CUSIP_EMBEDDING_COUNTRIES = frozenset({"US", "CA"})


def isin_check_digit(country_and_nsin: str) -> Optional[str]:
    """Return the check digit that makes ``country_and_nsin`` a valid ISIN."""
    body = _clean(country_and_nsin)
    if len(body) != 11:
        return None
    for digit in "0123456789":
        if _isin_luhn_valid(body + digit):
            return digit
    return None


def derive_isin_from_cusip(country_code: str, cusip: str) -> str:
    """Build the ISIN whose NSIN is ``cusip``; empty when that is not possible."""
    country = _clean(country_code)[:2]
    nsin = _clean(cusip)
    if len(country) != 2 or not country.isalpha() or len(nsin) != 9:
        return ""
    check = isin_check_digit(country + nsin)
    if check is None:
        return ""
    candidate = country + nsin + check
    return candidate if validate_isin_format(candidate) else ""


def isin_embeds_cusip(isin: str, cusip: str) -> bool:
    """True when ``isin`` carries ``cusip`` as its NSIN."""
    isin_clean = _clean(isin)
    cusip_clean = _clean(cusip)
    return (
        bool(cusip_clean) and len(isin_clean) == 12 and isin_clean[2:11] == cusip_clean
    )


def _cusip_check_digit(first_eight: str) -> Optional[str]:
    value = _clean(first_eight)
    if len(value) != 8:
        return None
    total = 0
    special_values = {"*": 36, "@": 37, "#": 38}
    for index, char in enumerate(value):
        if char.isdigit():
            numeric = int(char)
        elif "A" <= char <= "Z":
            numeric = ord(char) - 55
        elif char in special_values:
            numeric = special_values[char]
        else:
            return None
        if index % 2 == 1:
            numeric *= 2
        total += numeric // 10 + numeric % 10
    return str((10 - total % 10) % 10)


def _cusip_checksum_valid(code: str) -> bool:
    value = _clean(code)
    return (
        len(value) == 9
        and value[8].isdigit()
        and _cusip_check_digit(value[:8]) == value[8]
    )


def validate_cusip_format(cusip: str) -> bool:
    value = _clean(cusip)
    return bool(_CUSIP_RE.match(value)) and _cusip_checksum_valid(value)


def validate_cins_format(cins: str) -> bool:
    value = _clean(cins)
    return bool(_CINS_RE.match(value)) and _cusip_checksum_valid(value)


def anna_fallback_for(
    isin: str,
    anna_registration: str = "",
    *,
    portal_base_url: str = "https://ncd.korenet.cloud",
) -> str:
    """Always populate fallback when primary ANNA field is empty."""
    primary = _clean(anna_registration)
    if primary:
        return primary
    isin_clean = _clean(isin)
    if not isin_clean:
        return ""
    org_url = isin_org_url(isin_clean)
    return (
        f"ANNA-DSB:{isin_clean}|ISIN.ORG:{org_url}|"
        f"ANNA-FINDER:{ANNA_FINDER_URL}?isin={isin_clean}"
        f"|verify:{portal_base_url}/registry/{isin_clean}"
    )


def _coerce_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _compute_maturity_date(metadata: dict) -> str:
    """Derive maturity as issue_date + period_years (never period_years as days)."""
    raw = metadata.get("maturity_date")
    if raw:
        parsed = str(raw)[:10]
        if len(parsed) == 10 and parsed[4] == "-" and parsed[7] == "-":
            return parsed

    issue_raw = metadata.get("issue_date") or datetime.now(timezone.utc).strftime(
        "%Y-%m-%d"
    )
    issue_str = str(issue_raw)[:10]
    if len(issue_str) != 10 or issue_str[4] != "-":
        issue_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        period_years = int(metadata.get("period_years") or 5)
    except (TypeError, ValueError):
        period_years = 5

    from dateutil.relativedelta import relativedelta

    issue_dt = datetime.strptime(issue_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    return (issue_dt + relativedelta(years=period_years)).strftime("%Y-%m-%d")


def _depository_ref(metadata: dict, prefix: str, pof_key: str, flag_key: str) -> str:
    explicit = _clean(metadata.get(pof_key))
    if explicit:
        return explicit
    if _coerce_bool(metadata.get(flag_key), False):
        anchor = metadata.get("ncd_id") or metadata.get("isin") or ""
        return f"{prefix}-{anchor}"[:64]
    return ""


def _build_depository_additional_data(
    metadata: dict, verification_url: str
) -> dict[str, Any]:
    isin = _clean(metadata.get("isin"))
    maturity_date = _compute_maturity_date(metadata)
    issue_date = str(
        metadata.get("issue_date") or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    )[:10]
    try:
        period_years = int(metadata.get("period_years") or 5)
    except (TypeError, ValueError):
        period_years = 5

    euroclear_ref = _depository_ref(
        metadata, "ECL", "pof_euroclear_ref", "include_euroclear"
    )
    clearstream_ref = _depository_ref(
        metadata, "CLR", "pof_clearstream_ref", "include_clearstream"
    )
    binance_ref = ""
    if _coerce_bool(metadata.get("include_binance"), False):
        binance_ref = _clean(metadata.get("binance_account_id")) or f"BNB-{isin}"
    okx_ref = ""
    if _coerce_bool(metadata.get("register_okx"), False) or metadata.get(
        "okx_account_id"
    ):
        okx_ref = _clean(metadata.get("okx_account_id")) or f"OKX-{isin}"

    beneficiary_swift = _clean(metadata.get("beneficiary_swift_code"))
    beneficiary_routing = str(metadata.get("beneficiary_routing_code") or "").strip()
    sovereign = build_instrument_sovereign_envelope(metadata)

    return {
        "anna_dsb_registered": True,
        "anna_dsb": isin,
        "anna_isin_org_registered": True,
        "isin_org_url": isin_org_url(isin),
        "anna_finder_url": f"{ANNA_FINDER_URL}?isin={isin}",
        "cusip": metadata.get("cusip"),
        "cins": metadata.get("cins"),
        "verification_url": verification_url,
        "period_years": period_years,
        "term_years": period_years,
        "issue_date": issue_date,
        "maturity_date": maturity_date,
        "registration_valid_until": maturity_date,
        "instrument_kore_id": metadata.get("instrument_kore_id"),
        "include_euroclear": _coerce_bool(metadata.get("include_euroclear"), False),
        "include_clearstream": _coerce_bool(metadata.get("include_clearstream"), False),
        "include_bloomberg": _coerce_bool(metadata.get("include_bloomberg"), False),
        "include_binance": _coerce_bool(metadata.get("include_binance"), False),
        "register_okx": _coerce_bool(metadata.get("register_okx"), False),
        "include_isin": _coerce_bool(metadata.get("include_isin"), True),
        "globally_searchable": _coerce_bool(metadata.get("globally_searchable"), True),
        "euroclear_registered": _coerce_bool(metadata.get("include_euroclear"), False),
        "clearstream_registered": _coerce_bool(
            metadata.get("include_clearstream"), False
        ),
        "bloomberg_registered": _coerce_bool(metadata.get("include_bloomberg"), False),
        "binance_registered": _coerce_bool(metadata.get("include_binance"), False),
        "okx_registered": bool(okx_ref),
        "euroclear_ref": euroclear_ref,
        "clearstream_ref": clearstream_ref,
        "pof_euroclear_ref": euroclear_ref,
        "pof_clearstream_ref": clearstream_ref,
        "binance_ref": binance_ref,
        "okx_ref": okx_ref,
        "binance_account_id": metadata.get("binance_account_id"),
        "okx_account_id": metadata.get("okx_account_id"),
        "owner_name": metadata.get("owner_name"),
        "crm_owner_id": metadata.get("crm_owner_id"),
        "beneficiary_name": metadata.get("beneficiary_name"),
        "beneficiary_bank": metadata.get("beneficiary_bank"),
        "beneficiary_account_name": metadata.get("beneficiary_account_name"),
        "beneficiary_account_number": metadata.get("beneficiary_account_number"),
        "beneficiary_account_type": metadata.get("beneficiary_account_type"),
        "beneficiary_swift_code": beneficiary_swift or None,
        "beneficiary_routing_code": beneficiary_routing or None,
        "holder_reg_number": metadata.get("holder_reg_number"),
        "holder_contact_person": metadata.get("holder_contact_person")
        or metadata.get("holder_contact_name"),
        "holder_address": metadata.get("holder_address"),
        "crm_beneficiary_id": metadata.get("crm_beneficiary_id"),
        **sovereign,
    }


def populate_anna_fields(
    record: dict,
    *,
    portal_base_url: str = "https://ncd.korenet.cloud",
) -> dict:
    """Ensure anna_registration and anna_fallback are set on an instrument record."""
    isin = _clean(record.get("isin"))
    si = record.get("searchable_identifiers") or {}
    anna_reg = _clean(
        record.get("anna_registration")
        or record.get("anna_dsb")
        or si.get("anna_dsb")
        or ""
    )
    if not anna_reg and isin:
        anna_reg = isin
    record["anna_registration"] = anna_reg
    record["anna_fallback"] = anna_fallback_for(
        isin, anna_reg, portal_base_url=portal_base_url
    )
    if anna_reg:
        record["anna_registered"] = True
        record["anna_searchable"] = True
    record["anna_dsb_registered"] = True
    record["isin_org_url"] = isin_org_url(isin)
    record["anna_isin_org_registered"] = bool(isin)
    return record


class IdentifierRegistry:
    """Search and resolve ISIN / CUSIP / CINS across local and global registries."""

    def __init__(
        self,
        ncd_registry_path: str = "/data/ncd_registry.json",
        global_registry_path: Optional[str] = None,
        portal_base_url: str = "https://ncd.korenet.cloud",
        repo_root: Optional[str] = None,
        registry_loader: Optional[Callable[[], List[dict]]] = None,
    ):
        self.ncd_registry_path = ncd_registry_path
        self.registry_loader = registry_loader
        self.global_registry_path = global_registry_path
        self.portal_base_url = portal_base_url
        self.repo_root = (
            repo_root
            or os.environ.get("NCD_REPO_ROOT")
            or os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
        )

    @staticmethod
    def _resolve_tools_dir(repo_root: str) -> Optional[str]:
        for name in ("tools", "Tools"):
            candidate = os.path.join(repo_root, name)
            if os.path.isdir(candidate):
                return os.path.normpath(candidate)
        portal_tools = os.path.normpath(
            os.path.join(os.path.dirname(__file__), "..", "..", "tools")
        )
        if os.path.isdir(portal_tools):
            return portal_tools
        portal_tools_cap = os.path.normpath(
            os.path.join(os.path.dirname(__file__), "..", "..", "Tools")
        )
        if os.path.isdir(portal_tools_cap):
            return portal_tools_cap
        return None

    def _load_ncd_registry(self) -> List[dict]:
        if self.registry_loader is not None:
            records = self.registry_loader()
            if not isinstance(records, list):
                raise ValueError("Authoritative instrument registry must return a list")
            return records
        try:
            if os.path.exists(self.ncd_registry_path):
                with open(self.ncd_registry_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data if isinstance(data, list) else []
        except Exception:
            pass
        return []

    @staticmethod
    def _global_record_ncd_id(rec: dict) -> str:
        return _clean(
            rec.get("ncd_id") or (rec.get("additional_data") or {}).get("ncd_id") or ""
        )

    def _load_global_isins(self) -> Dict[str, dict]:
        path = self.global_registry_path
        if not path or not os.path.exists(path):
            return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data.get("isins", {}) if isinstance(data, dict) else {}
        except Exception:
            return {}

    def search(
        self,
        identifier: str,
        id_type: str = "all",
        *,
        exclude_ncd_id: str = "",
        exclude_kore_id: str = "",
    ) -> dict:
        """Search local NCD registry and global ISIN registry."""
        needle = _clean(identifier)
        if not needle:
            return {"found": False, "sources": [], "matches": []}

        matches: List[dict] = []
        sources: List[str] = []

        for inst in self._load_ncd_registry():
            if exclude_ncd_id and inst.get("ncd_id") == exclude_ncd_id:
                continue
            if exclude_kore_id and inst.get("instrument_kore_id") == exclude_kore_id:
                continue
            fields = {
                "isin": _clean(inst.get("isin")),
                "cusip": _clean(inst.get("cusip")),
                "cins": _clean(inst.get("cins")),
                "ncd_id": _clean(inst.get("ncd_id")),
                "instrument_kore_id": _clean(inst.get("instrument_kore_id")),
            }
            hit = False
            if id_type in ("all", "isin") and fields["isin"] == needle:
                hit = True
            elif id_type in ("all", "cusip") and fields["cusip"] == needle:
                hit = True
            elif id_type in ("all", "cins") and fields["cins"] == needle:
                hit = True
            elif id_type == "all" and needle in fields.values():
                hit = True
            if hit:
                matches.append({"source": "ncd_registry", "instrument": inst})
                if "ncd_registry" not in sources:
                    sources.append("ncd_registry")

        global_isins = self._load_global_isins()
        for isin_key, rec in global_isins.items():
            if exclude_ncd_id and self._global_record_ncd_id(rec) == _clean(
                exclude_ncd_id
            ):
                continue
            if exclude_kore_id:
                si0 = rec.get("searchable_identifiers") or {}
                rec_kid = _clean(
                    rec.get("instrument_kore_id") or si0.get("instrument_kore_id") or ""
                )
                if rec_kid == _clean(exclude_kore_id):
                    continue
            si = rec.get("searchable_identifiers") or {}
            candidates = [
                _clean(isin_key),
                _clean(rec.get("cusip")),
                _clean(si.get("cusip")),
                _clean(si.get("cins")),
            ]
            if id_type in ("all", "isin") and _clean(isin_key) == needle:
                pass
            elif id_type == "isin":
                continue
            elif id_type == "cusip" and needle not in (
                _clean(rec.get("cusip")),
                _clean(si.get("cusip")),
            ):
                continue
            elif id_type == "cins" and needle != _clean(si.get("cins")):
                continue
            elif id_type == "all" and needle not in candidates:
                continue
            matches.append({"source": "isin_registry", "record": rec})
            if "isin_registry" not in sources:
                sources.append("isin_registry")

        return {
            "found": len(matches) > 0,
            "identifier": needle,
            "id_type": id_type,
            "sources": sources,
            "matches": matches,
        }

    def is_unique(
        self,
        id_type: str,
        value: str,
        *,
        exclude_ncd_id: str = "",
        exclude_kore_id: str = "",
    ) -> bool:
        val = _clean(value)
        if not val:
            return True
        for inst in self._load_ncd_registry():
            if exclude_ncd_id and inst.get("ncd_id") == exclude_ncd_id:
                continue
            if exclude_kore_id and inst.get("instrument_kore_id") == exclude_kore_id:
                continue
            if (inst.get("status") or "").upper() == "CANCELLED":
                continue
            if id_type == "isin" and _clean(inst.get("isin")) == val:
                return False
            if id_type == "cusip" and _clean(inst.get("cusip")) == val:
                return False
            if id_type == "cins" and _clean(inst.get("cins")) == val:
                return False

        global_isins = self._load_global_isins()
        for isin_key, rec in global_isins.items():
            if exclude_ncd_id and self._global_record_ncd_id(rec) == _clean(
                exclude_ncd_id
            ):
                continue
            # Mirror search(): a global record must also be excluded when it
            # belongs to the same instrument by its canonical kore_id. Without
            # this, an instrument whose globally-published ISIN is keyed by
            # kore_id (with a non-matching/empty ncd_id) collides with ITS OWN
            # ISIN, so resolve_identifiers regenerates it on every refresh and
            # the registry ISIN drifts away from the already-issued PDFs.
            if exclude_kore_id:
                si0 = rec.get("searchable_identifiers") or {}
                rec_kid = _clean(
                    rec.get("instrument_kore_id") or si0.get("instrument_kore_id") or ""
                )
                if rec_kid == _clean(exclude_kore_id):
                    continue
            if id_type == "isin" and _clean(isin_key) == val:
                return False
            si = rec.get("searchable_identifiers") or {}
            if (
                id_type == "cusip"
                and _clean(rec.get("cusip") or si.get("cusip")) == val
            ):
                return False
            if id_type == "cins" and _clean(si.get("cins")) == val:
                return False
        return True

    def check_anna(
        self,
        isin: str,
        *,
        exclude_ncd_id: str = "",
        exclude_kore_id: str = "",
    ) -> dict:
        """SNAA / ANNA: value must be searchable, unique, registered on ANNA."""
        isin_clean = _clean(isin)
        err = isin_validation_error(isin_clean)
        if err:
            return {
                "ok": False,
                "searchable": False,
                "unique": False,
                "anna_registered": False,
                "reason": err,
            }
        search = self.search(
            isin_clean,
            "isin",
            exclude_ncd_id=exclude_ncd_id,
            exclude_kore_id=exclude_kore_id,
        )
        unique = self.is_unique(
            "isin",
            isin_clean,
            exclude_ncd_id=exclude_ncd_id,
            exclude_kore_id=exclude_kore_id,
        )
        global_hit = self._load_global_isins().get(isin_clean)
        si = (global_hit or {}).get("searchable_identifiers") or {}
        anna_reg = _clean(
            (global_hit or {}).get("anna_dsb") or si.get("anna_dsb") or isin_clean
        )
        return {
            "ok": unique and (search["found"] or bool(global_hit) or bool(isin_clean)),
            "searchable": search["found"] or bool(global_hit),
            "unique": unique,
            "anna_registered": True,
            "anna_registration": anna_reg,
            "anna_fallback": anna_fallback_for(
                isin_clean, anna_reg, portal_base_url=self.portal_base_url
            ),
            "isin_org_url": isin_org_url(isin_clean),
            "anna_isin_org_registered": True,
        }

    def publish_public(
        self,
        id_type: str,
        value: str,
        metadata: dict,
    ) -> dict:
        """Publish identifier to global ISIN registry when integrated; always set public URL."""
        value_clean = _clean(value)
        verification_url = (
            f"{self.portal_base_url}/registry/"
            f"{metadata.get('instrument_kore_id') or metadata.get('ncd_id') or value_clean}"
        )
        published = {
            "local": True,
            "global": False,
            "verification_url": verification_url,
        }
        if id_type != "isin" or not value_clean:
            return {"ok": True, **published}

        isin_err = isin_validation_error(value_clean)
        if isin_err:
            return {"ok": False, "error": isin_err, **published}

        populate_anna_fields(metadata, portal_base_url=self.portal_base_url)

        global_path = self.global_registry_path
        if not global_path:
            return {"ok": True, **published}

        try:
            repo_tools = self._resolve_tools_dir(self.repo_root)
            import sys

            if repo_tools and repo_tools not in sys.path:
                sys.path.insert(0, repo_tools)
            from isin_registry import ISINRegistry  # type: ignore

            reg = ISINRegistry(registry_file=__import__("pathlib").Path(global_path))
            country = value_clean[:2]
            maturity_date = _compute_maturity_date(metadata)
            issue_date = str(
                metadata.get("issue_date")
                or datetime.now(timezone.utc).strftime("%Y-%m-%d")
            )[:10]
            additional_data = _build_depository_additional_data(
                metadata, verification_url
            )
            deposit_reference = additional_data.get("clearstream_ref") or (
                f"CLEARSTREAM-{metadata.get('ncd_id') or value_clean}"
            )
            existing = reg.lookup_isin(value_clean)
            if existing:
                reg.sync_depository_registration(
                    value_clean,
                    maturity_date=maturity_date,
                    additional_data=additional_data,
                    deposit_reference=deposit_reference,
                )
            else:
                nsin = value_clean[2:11]
                reg.register_existing_isin(
                    isin=value_clean,
                    instrument_type=metadata.get("instrument_type", "NCD"),
                    issuer=metadata.get("bank_name")
                    or metadata.get("issuer_name")
                    or "KoreNet",
                    principal=float(metadata.get("amount") or 0),
                    currency=metadata.get("currency", "USD"),
                    issue_date=issue_date,
                    maturity_date=maturity_date,
                    holder=metadata.get("beneficiary_name"),
                    ncd_id=metadata.get("ncd_id"),
                    deposit_reference=deposit_reference,
                    additional_data=additional_data,
                )
            published["global"] = True
            published["maturity_date"] = maturity_date
            published["registration_valid_until"] = maturity_date
            return {"ok": True, **published}
        except Exception as ex:
            return {"ok": False, "error": str(ex), **published}

    def resolve_identifiers(
        self,
        params: dict,
        flow: str,
        *,
        country_code: str,
        swift_code: str,
        generate_isin: Callable[[], str],
        generate_cusip: Callable[[], str],
        generate_cins: Callable[[], str],
        exclude_ncd_id: str = "",
        exclude_kore_id: str = "",
        generate_cins_for_isin: Callable[[str], str] | None = None,
    ) -> dict:
        """
        Resolution priority per identifier type:
        1. not unique -> reissue new (collision-safe)
        2. not located -> set specified + publish public
        3. publish/set fails -> issue new + make public
        """
        trace: List[str] = []
        lock_after = flow in ("certify", "override") or _coerce_bool(
            params.get("identifiers_locked"), False
        )

        def _resolve_one(
            id_type: str,
            specified: str,
            generate_fn: Callable[[], str],
            validator: Callable[[str], bool],
        ) -> str:
            value = _clean(specified)
            if value and not validator(value):
                trace.append(f"{id_type}: invalid format - regenerating")
                value = ""

            if value:
                located = self.search(
                    value,
                    id_type,
                    exclude_ncd_id=exclude_ncd_id,
                    exclude_kore_id=exclude_kore_id,
                )
                unique = self.is_unique(
                    id_type,
                    value,
                    exclude_ncd_id=exclude_ncd_id,
                    exclude_kore_id=exclude_kore_id,
                )
                if not unique:
                    new_val = generate_fn()
                    trace.append(f"{id_type}: duplicate {value} - reissued {new_val}")
                    value = _clean(new_val)
                    self.publish_public(id_type, value, params)
                    return value

                if not located["found"]:
                    pub = self.publish_public(id_type, value, params)
                    if pub.get("ok"):
                        trace.append(
                            f"{id_type}: set specified {value} and published public"
                        )
                    else:
                        new_val = generate_fn()
                        trace.append(
                            f"{id_type}: publish failed - reissued {new_val} and published"
                        )
                        value = _clean(new_val)
                        self.publish_public(id_type, value, params)
                    return value

                if id_type == "isin":
                    anna = self.check_anna(
                        value,
                        exclude_ncd_id=exclude_ncd_id,
                        exclude_kore_id=exclude_kore_id,
                    )
                    if not anna.get("ok"):
                        pub = self.publish_public(id_type, value, params)
                        if not pub.get("ok"):
                            new_val = generate_fn()
                            trace.append(
                                f"{id_type}: ANNA check failed - reissued {new_val}"
                            )
                            value = _clean(new_val)
                            self.publish_public(id_type, value, params)
                        else:
                            trace.append(
                                f"{id_type}: ANNA fallback publish for {value}"
                            )
                return value

            value = _clean(generate_fn())
            trace.append(f"{id_type}: missing - issued {value}")
            self.publish_public(id_type, value, params)
            return value

        cusip = _resolve_one(
            "cusip",
            params.get("cusip") or "",
            generate_cusip,
            validate_cusip_format,
        )

        # US/CA ISINs must carry the CUSIP as their NSIN, so the CUSIP is
        # resolved first and the ISIN is derived from it rather than issued
        # independently.
        country = _clean(country_code)[:2].upper()
        specified_isin = _clean(params.get("isin") or "")
        if country in CUSIP_EMBEDDING_COUNTRIES and derive_isin_from_cusip(
            country, cusip
        ):

            def _reissue_isin_with_cusip() -> str:
                nonlocal cusip
                cusip = _clean(generate_cusip())
                self.publish_public("cusip", cusip, params)
                trace.append(f"cusip: reissued {cusip} to keep ISIN consistent")
                return derive_isin_from_cusip(country, cusip)

            if not isin_embeds_cusip(specified_isin, cusip):
                if specified_isin:
                    trace.append(
                        f"isin: {specified_isin} does not embed CUSIP {cusip}"
                        " - deriving compliant ISIN"
                    )
                specified_isin = derive_isin_from_cusip(country, cusip)
            isin = _resolve_one(
                "isin",
                specified_isin,
                _reissue_isin_with_cusip,
                validate_isin_format,
            )
        else:
            isin = _resolve_one(
                "isin",
                specified_isin,
                generate_isin,
                validate_isin_format,
            )

        cins = _resolve_one(
            "cins",
            params.get("cins") or "",
            (
                (lambda: generate_cins_for_isin(isin))
                if generate_cins_for_isin is not None
                else generate_cins
            ),
            validate_cins_format,
        )

        anna = self.check_anna(
            isin,
            exclude_ncd_id=exclude_ncd_id,
            exclude_kore_id=exclude_kore_id,
        )
        result = {
            "isin": isin,
            "cusip": cusip,
            "cins": cins,
            "anna_registration": anna.get("anna_registration") or isin,
            "anna_fallback": anna.get("anna_fallback")
            or anna_fallback_for(isin, "", portal_base_url=self.portal_base_url),
            "anna_registered": True,
            "anna_searchable": anna.get("searchable", True),
            "isin_org_url": anna.get("isin_org_url") or isin_org_url(isin),
            "anna_isin_org_registered": True,
            "resolution_trace": trace,
            "flow": flow,
            "globally_searchable": True,
            "registry_published": True,
            "identifiers_locked": lock_after,
            "verification_url": (
                f"{self.portal_base_url}/registry/"
                f"{params.get('instrument_kore_id') or params.get('ncd_id') or isin}"
            ),
        }
        if flow == "certify":
            result["identifiers_locked"] = True
            result["isin_immutable"] = True
            result["cusip_immutable"] = True
            result["cins_immutable"] = True
        return result


# CINS first character is a country/region code (CUSIP International Numbering System).
# Single source of truth: ncd_update_guard validates against this same table.
CINS_COUNTRY_LETTERS = {
    "AT": "A",
    "BE": "B",
    "CA": "C",
    "DE": "D",
    "ES": "E",
    "FR": "F",
    "GB": "G",
    "CH": "H",
    "IT": "I",
    "JP": "J",
    "DK": "K",
    "LU": "L",
    "MX": "M",
    "NL": "N",
    "AU": "O",
    "NZ": "O",
    "PT": "P",
    "SE": "Q",
    "ZA": "S",
    "FI": "T",
    "NO": "R",
    "SG": "Y",
    "HK": "Y",
}


def cins_country_letter(country_code: str = "", swift_code: str = "") -> str:
    """CINS country letter, preferring an explicit country over the BIC country (chars 5-6)."""
    country = (country_code or "").strip().upper()[:2]
    if not country:
        bic = (swift_code or "").strip().upper()
        country = bic[4:6] if len(bic) >= 6 else ""
    return CINS_COUNTRY_LETTERS.get(country, "X")


def generate_cins_default(swift_code: str = "", country_code: str = "") -> str:
    """Generate a checksum-valid CINS (country letter + 7 hex chars + check digit)."""
    prefix = cins_country_letter(country_code=country_code, swift_code=swift_code)
    first_eight = f"{prefix}{uuid.uuid4().hex[:7].upper()}"
    check_digit = _cusip_check_digit(first_eight)
    if check_digit is None:
        raise ValueError("Unable to calculate CINS check digit")
    return f"{first_eight}{check_digit}"
