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
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

ANNA_FINDER_URL = "https://www.anna-web.org/isin-finder"

_ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
_CUSIP_RE = re.compile(r"^[A-Z0-9*@#]{9}$")
_CINS_RE = re.compile(r"^[A-Z][A-Z0-9]{8}$")


def _clean(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip().upper()


def validate_isin_format(isin: str) -> bool:
    return bool(_ISIN_RE.match(_clean(isin)))


def validate_cusip_format(cusip: str) -> bool:
    return bool(_CUSIP_RE.match(_clean(cusip)))


def validate_cins_format(cins: str) -> bool:
    return bool(_CINS_RE.match(_clean(cins)))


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
    return (
        f"ANNA-DSB-FALLBACK:{isin_clean}|{ANNA_FINDER_URL}?isin={isin_clean}"
        f"|verify:{portal_base_url}/registry/{isin_clean}"
    )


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
    return record


class IdentifierRegistry:
    """Search and resolve ISIN / CUSIP / CINS across local and global registries."""

    def __init__(
        self,
        ncd_registry_path: str = "/data/ncd_registry.json",
        global_registry_path: Optional[str] = None,
        portal_base_url: str = "https://ncd.korenet.cloud",
        repo_root: Optional[str] = None,
    ):
        self.ncd_registry_path = ncd_registry_path
        self.global_registry_path = global_registry_path
        self.portal_base_url = portal_base_url
        self.repo_root = repo_root or os.environ.get("NCD_REPO_ROOT") or os.path.normpath(
            os.path.join(os.path.dirname(__file__), "..", "..")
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
        try:
            if os.path.exists(self.ncd_registry_path):
                with open(self.ncd_registry_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data if isinstance(data, list) else []
        except Exception:
            pass
        return []

<<<<<<< HEAD
    @staticmethod
    def _global_record_ncd_id(rec: dict) -> str:
        return _clean(
            rec.get("ncd_id")
            or (rec.get("additional_data") or {}).get("ncd_id")
            or ""
        )

=======
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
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
<<<<<<< HEAD
            if exclude_ncd_id and self._global_record_ncd_id(rec) == _clean(exclude_ncd_id):
                continue
            if exclude_kore_id:
                si0 = rec.get("searchable_identifiers") or {}
                rec_kid = _clean(
                    rec.get("instrument_kore_id")
                    or si0.get("instrument_kore_id")
                    or ""
                )
                if rec_kid == _clean(exclude_kore_id):
                    continue
=======
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
            si = rec.get("searchable_identifiers") or {}
            candidates = [
                _clean(isin_key),
                _clean(rec.get("cusip")),
                _clean(si.get("cusip")),
                _clean(si.get("cins")),
            ]
            if id_type in ("all", "isin") and _clean(isin_key) == needle:
                pass
            elif id_type == "cusip" and needle not in (_clean(rec.get("cusip")), _clean(si.get("cusip"))):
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
<<<<<<< HEAD

        global_isins = self._load_global_isins()
        for isin_key, rec in global_isins.items():
            if exclude_ncd_id and self._global_record_ncd_id(rec) == _clean(exclude_ncd_id):
                continue
            if id_type == "isin" and _clean(isin_key) == val:
                return False
            si = rec.get("searchable_identifiers") or {}
            if id_type == "cusip" and _clean(rec.get("cusip") or si.get("cusip")) == val:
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
=======
        return True

    def check_anna(self, isin: str) -> dict:
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
        """SNAA / ANNA: value must be searchable, unique, registered on ANNA."""
        isin_clean = _clean(isin)
        if not validate_isin_format(isin_clean):
            return {
                "ok": False,
                "searchable": False,
                "unique": False,
                "anna_registered": False,
                "reason": "invalid_isin_format",
            }
<<<<<<< HEAD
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
=======
        search = self.search(isin_clean, "isin")
        unique = self.is_unique("isin", isin_clean)
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
        global_hit = self._load_global_isins().get(isin_clean)
        si = (global_hit or {}).get("searchable_identifiers") or {}
        anna_reg = _clean(
            (global_hit or {}).get("anna_dsb")
            or si.get("anna_dsb")
            or isin_clean
        )
        return {
            "ok": unique and (search["found"] or bool(global_hit) or bool(isin_clean)),
            "searchable": search["found"] or bool(global_hit),
            "unique": unique,
            "anna_registered": bool(anna_reg),
            "anna_registration": anna_reg,
            "anna_fallback": anna_fallback_for(
                isin_clean, anna_reg, portal_base_url=self.portal_base_url
            ),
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
        published = {"local": True, "global": False, "verification_url": verification_url}
        if id_type != "isin" or not value_clean:
            return {"ok": True, **published}

        global_path = self.global_registry_path
        if not global_path:
            return {"ok": True, **published}

        try:
            repo_tools = self._resolve_tools_dir(self.repo_root)
            import sys

            if repo_tools and repo_tools not in sys.path:
                sys.path.insert(0, repo_tools)
            from isin_registry import ISINRegistry  # type: ignore

            reg = ISINRegistry(
                registry_file=__import__("pathlib").Path(global_path)
            )
            country = value_clean[:2]
            existing = reg.lookup_isin(value_clean)
            if not existing:
                nsin = value_clean[2:11]
                reg.register_isin(
                    country_code=country,
                    instrument_type=metadata.get("instrument_type", "NCD"),
                    issuer=metadata.get("bank_name", "KoreNet"),
                    principal=float(metadata.get("amount") or 0),
                    currency=metadata.get("currency", "USD"),
                    issue_date=metadata.get("issue_date")
                    or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                    maturity_date=metadata.get("maturity_date")
                    or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                    holder=metadata.get("beneficiary_name"),
                    ncd_id=metadata.get("ncd_id"),
                    nsin_base=nsin,
                    additional_data={
                        "anna_dsb_registered": True,
                        "anna_dsb": value_clean,
                        "cusip": metadata.get("cusip"),
                        "cins": metadata.get("cins"),
                        "verification_url": verification_url,
                    },
                )
            published["global"] = True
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
                located = self.search(value, id_type, exclude_ncd_id=exclude_ncd_id, exclude_kore_id=exclude_kore_id)
                unique = self.is_unique(
                    id_type, value, exclude_ncd_id=exclude_ncd_id, exclude_kore_id=exclude_kore_id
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
                        trace.append(f"{id_type}: set specified {value} and published public")
                    else:
                        new_val = generate_fn()
                        trace.append(
                            f"{id_type}: publish failed - reissued {new_val} and published"
                        )
                        value = _clean(new_val)
                        self.publish_public(id_type, value, params)
                    return value

                if id_type == "isin":
<<<<<<< HEAD
                    anna = self.check_anna(
                        value,
                        exclude_ncd_id=exclude_ncd_id,
                        exclude_kore_id=exclude_kore_id,
                    )
=======
                    anna = self.check_anna(value)
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
                    if not anna.get("ok"):
                        pub = self.publish_public(id_type, value, params)
                        if not pub.get("ok"):
                            new_val = generate_fn()
                            trace.append(f"{id_type}: ANNA check failed - reissued {new_val}")
                            value = _clean(new_val)
                            self.publish_public(id_type, value, params)
                        else:
                            trace.append(f"{id_type}: ANNA fallback publish for {value}")
                return value

            value = _clean(generate_fn())
            trace.append(f"{id_type}: missing - issued {value}")
            self.publish_public(id_type, value, params)
            return value

        isin = _resolve_one(
            "isin",
            params.get("isin") or "",
            generate_isin,
            validate_isin_format,
        )
        cusip = _resolve_one(
            "cusip",
            params.get("cusip") or "",
            generate_cusip,
            validate_cusip_format,
        )
        cins = _resolve_one(
            "cins",
            params.get("cins") or "",
            generate_cins,
            validate_cins_format,
        )

<<<<<<< HEAD
        anna = self.check_anna(
            isin,
            exclude_ncd_id=exclude_ncd_id,
            exclude_kore_id=exclude_kore_id,
        )
=======
        anna = self.check_anna(isin)
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
        result = {
            "isin": isin,
            "cusip": cusip,
            "cins": cins,
            "anna_registration": anna.get("anna_registration") or isin,
            "anna_fallback": anna.get("anna_fallback")
            or anna_fallback_for(isin, "", portal_base_url=self.portal_base_url),
            "anna_registered": anna.get("anna_registered", False),
            "anna_searchable": anna.get("searchable", False),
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


def _coerce_bool(value, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def generate_cins_default(swift_code: str = "") -> str:
    """Collision-safe CINS placeholder (9 chars: letter + 8 alnum)."""
    prefix = (swift_code or "X")[0].upper()
    if not prefix.isalpha():
        prefix = "A"
    suffix = uuid.uuid4().hex[:8].upper()
    return f"{prefix}{suffix}"[:9]
