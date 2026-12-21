# -*- coding: utf-8 -*-
"""Load sovereign-sealed banks from activated corridor vault pairing."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
PAIRING_PATH = REPO_ROOT / "config" / "vaults" / "sovereign-activated-corridor-vault-pairing.yaml"
SOV_CONFIG_DIR = REPO_ROOT / "deployments" / "sovereign_configs"

_SWIFT_DEPLOY_INDEX: Dict[str, Path] | None = None
_VAULT_BY_KEY: Dict[Tuple[str, str], str] | None = None
_POOL_BY_KEY: Dict[Tuple[str, str], str] | None = None
_PAIRING_BY_KEY: Dict[Tuple[str, str], str] | None = None


def _load_pairing_yaml(path: Path | None = None) -> Dict[str, Any]:
    p = path or PAIRING_PATH
    text = p.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        return yaml.safe_load(text) or {}
    except ImportError:
        from korenet_infrastructure.sovereign.emergency_payroll_config import _parse_minimal_yaml

        return _parse_minimal_yaml(text)


def _slug_from_edge(edge_node_id: str) -> str:
    if not edge_node_id or not edge_node_id.startswith("edge-"):
        return ""
    base = edge_node_id[5:]
    for suffix in (
        "-eastus",
        "-westeurope",
        "-switzerlandnorth",
        "-southafricanorth",
        "-uaenorth",
        "-japaneast",
        "-southeastasia",
        "-eastafrica",
        "-canadacentral",
        "-southeastasia",
        "-australiaeast",
        "-chinaeast2",
        "-eastasia",
        "-japaneast",
    ):
        if base.endswith(suffix):
            base = base[: -len(suffix)]
            break
    return base


def stamp_all_primary_corridor_seals(path: Path | None = None) -> int:
    """Set sovereign_seal and sovereign_override on every primaryCorridors entry."""
    p = path or PAIRING_PATH
    data = _load_pairing_yaml(p)
    corridors = list(data.get("primaryCorridors") or [])
    stamped = 0
    for entry in corridors:
        if not isinstance(entry, dict):
            continue
        entry["sovereign_seal"] = True
        entry["sovereign_override"] = True
        slug = _slug_from_edge(str(entry.get("edge_node_id", "")))
        if slug and not entry.get("multi_currency_config"):
            mc_rel = f"config/vaults/{slug}-multi-currency-corridors.yaml"
            if (REPO_ROOT / mc_rel).is_file():
                entry["multi_currency_config"] = mc_rel
        if not entry.get("vault_pairing_config") and slug:
            vp_rel = f"config/vaults/{slug}-vault-pairing.yaml"
            if (REPO_ROOT / vp_rel).is_file():
                entry["vault_pairing_config"] = vp_rel
            else:
                vp_treasury = f"config/vaults/{slug}-treasury-vault-pairing.yaml"
                if (REPO_ROOT / vp_treasury).is_file():
                    entry["vault_pairing_config"] = vp_treasury
        stamped += 1
    data["primaryCorridors"] = corridors
    try:
        import yaml  # type: ignore

        p.write_text(yaml.dump(data, default_flow_style=False, sort_keys=False), encoding="utf-8")
    except ImportError:
        pass
    return stamped


def primary_corridors(sealed_only: bool = True) -> List[Dict[str, Any]]:
    data = _load_pairing_yaml()
    rows = [c for c in (data.get("primaryCorridors") or []) if isinstance(c, dict)]
    if sealed_only:
        rows = [c for c in rows if c.get("sovereign_seal")]
    return rows


def unique_swifts(corridors: Optional[List[Dict[str, Any]]] = None) -> List[str]:
    seen: set[str] = set()
    out: List[str] = []
    for c in corridors or primary_corridors(sealed_only=True):
        swift = str(c.get("swift", "")).upper()
        if swift and swift not in seen:
            seen.add(swift)
            out.append(swift)
    return out


def corridor_activation_rows(corridors: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, str]]:
    """Rows for run_targeted_corridor_activations (swift + currency + account)."""
    rows: List[Dict[str, str]] = []
    for c in corridors or primary_corridors(sealed_only=True):
        swift = str(c.get("swift", "")).upper()
        currency = str(c.get("currency", "USD")).upper()
        account = str(c.get("account_ref", ""))
        bank = str(c.get("bank", swift))
        if swift and currency and account:
            rows.append(
                {
                    "bank": bank,
                    "swift": swift,
                    "currency": currency,
                    "account": account,
                    "bank_officer": "Sovereign Seal Desk",
                }
            )
        mc_path = c.get("multi_currency_config")
        if mc_path and (REPO_ROOT / str(mc_path)).is_file():
            try:
                import yaml  # type: ignore

                mc = yaml.safe_load((REPO_ROOT / str(mc_path)).read_text(encoding="utf-8"))
                for corridor in mc.get("corridors") or []:
                    ccy = str(corridor.get("currency", "")).upper()
                    acct = str(corridor.get("account_ref", ""))
                    if ccy and acct and not any(
                        r["swift"] == swift and r["currency"] == ccy for r in rows
                    ):
                        rows.append(
                            {
                                "bank": bank,
                                "swift": swift,
                                "currency": ccy,
                                "account": acct,
                                "bank_officer": "Sovereign Seal Desk",
                            }
                        )
            except Exception:
                pass
    return rows


def _is_swift_code(token: str) -> bool:
    return bool(re.fullmatch(r"[A-Z0-9]{8,11}", token.upper()))


def _ingest_corridor_maps(
    swift: str,
    currency: str,
    vault_id: str,
    pool_id: str,
    pairing_id: str,
) -> None:
    assert _VAULT_BY_KEY is not None
    assert _POOL_BY_KEY is not None
    assert _PAIRING_BY_KEY is not None
    key = (swift.upper(), currency.upper())
    if vault_id:
        _VAULT_BY_KEY[key] = vault_id
        _VAULT_BY_KEY.setdefault((swift.upper(), ""), vault_id)
    if pool_id:
        _POOL_BY_KEY[key] = pool_id
        _POOL_BY_KEY.setdefault((swift.upper(), ""), pool_id)
    if pairing_id:
        _PAIRING_BY_KEY[key] = pairing_id
        _PAIRING_BY_KEY.setdefault((swift.upper(), ""), pairing_id)


def _ensure_corridor_maps() -> None:
    global _VAULT_BY_KEY, _POOL_BY_KEY, _PAIRING_BY_KEY
    if _VAULT_BY_KEY is not None:
        return
    _VAULT_BY_KEY = {}
    _POOL_BY_KEY = {}
    _PAIRING_BY_KEY = {}
    for c in primary_corridors(sealed_only=True):
        swift = str(c.get("swift", "")).upper()
        currency = str(c.get("currency", "USD")).upper()
        if not swift:
            continue
        _ingest_corridor_maps(
            swift,
            currency,
            str(c.get("vault_id", "")),
            str(c.get("liquidity_pool_id", "")),
            str(c.get("bank_pairing_id", "")),
        )
        mc_path = c.get("multi_currency_config")
        if mc_path and (REPO_ROOT / str(mc_path)).is_file():
            try:
                import yaml  # type: ignore

                mc = yaml.safe_load((REPO_ROOT / str(mc_path)).read_text(encoding="utf-8"))
                for corridor in mc.get("corridors") or []:
                    if not isinstance(corridor, dict):
                        continue
                    ccy = str(corridor.get("currency", "")).upper()
                    if not ccy:
                        continue
                    _ingest_corridor_maps(
                        swift,
                        ccy,
                        str(corridor.get("vault_id", "")),
                        str(corridor.get("liquidity_pool_id", "")),
                        str(corridor.get("bank_pairing_id", "")),
                    )
            except Exception:
                pass


def deployment_config_for_swift(swift: str) -> Optional[Path]:
    """Resolve sov-*.json by exact SWIFT in globalBanks."""
    global _SWIFT_DEPLOY_INDEX
    if _SWIFT_DEPLOY_INDEX is None:
        _SWIFT_DEPLOY_INDEX = {}
        if SOV_CONFIG_DIR.is_dir():
            for path in sorted(SOV_CONFIG_DIR.glob("sov-*.json")):
                try:
                    cfg = json.loads(path.read_text(encoding="utf-8"))
                except Exception:
                    continue
                for entry in cfg.get("globalBanks") or []:
                    token = str(entry).strip().upper()
                    if _is_swift_code(token):
                        _SWIFT_DEPLOY_INDEX.setdefault(token, path)
    return _SWIFT_DEPLOY_INDEX.get(swift.upper())


def vault_id_for(swift: str, currency: str = "") -> str:
    _ensure_corridor_maps()
    assert _VAULT_BY_KEY is not None
    swift_u = swift.upper()
    ccy_u = currency.upper()
    if (swift_u, ccy_u) in _VAULT_BY_KEY:
        return _VAULT_BY_KEY[(swift_u, ccy_u)]
    if (swift_u, "") in _VAULT_BY_KEY:
        return _VAULT_BY_KEY[(swift_u, "")]
    if swift_u == "SBZAZAJJ":
        return "STANDBANK_ZAR_CORRIDOR"
    if swift_u == "FIRNZAJJ":
        return "FIRNZAJJ_CORRIDOR"
    if swift_u == "ABSAZAJJ":
        return "ABSAZAJJ_CORRIDOR"
    if swift_u == "CITIUS33" and ccy_u:
        if ccy_u == "USD":
            return "CITIUS33_USD_CORRIDOR"
        return f"CITIUS33_{ccy_u}_CORRIDOR"
    if ccy_u:
        return f"{swift_u}_{ccy_u}_CORRIDOR"
    return f"{swift_u}_CORRIDOR"


def pool_id_for(swift: str, currency: str = "") -> str:
    _ensure_corridor_maps()
    assert _POOL_BY_KEY is not None
    swift_u = swift.upper()
    ccy_u = currency.upper()
    if (swift_u, ccy_u) in _POOL_BY_KEY:
        return _POOL_BY_KEY[(swift_u, ccy_u)]
    if (swift_u, "") in _POOL_BY_KEY:
        return _POOL_BY_KEY[(swift_u, "")]
    if swift_u == "CITIUS33" and ccy_u:
        return f"POOL-CITIUS33-{ccy_u}"
    if swift_u in ("FIRNZAJJ", "ABSAZAJJ", "SBZAZAJJ"):
        return f"POOL-{swift_u}"
    if ccy_u:
        return f"POOL-{swift_u}-{ccy_u}"
    return f"POOL-{swift_u}"


def pairing_id_for(swift: str, currency: str = "") -> str:
    _ensure_corridor_maps()
    assert _PAIRING_BY_KEY is not None
    swift_u = swift.upper()
    ccy_u = currency.upper()
    if (swift_u, ccy_u) in _PAIRING_BY_KEY:
        return _PAIRING_BY_KEY[(swift_u, ccy_u)]
    if (swift_u, "") in _PAIRING_BY_KEY:
        return _PAIRING_BY_KEY[(swift_u, "")]
    if swift_u == "CITIUS33" and ccy_u:
        return f"PAIR-CITIUS33-{ccy_u}"
    if swift_u in ("FIRNZAJJ", "ABSAZAJJ", "SBZAZAJJ"):
        return f"PAIR-{swift_u}"
    if ccy_u:
        return f"PAIR-{swift_u}-{ccy_u}"
    return f"PAIR-{swift_u}"


def swifts_missing_from_legacy_target() -> List[str]:
    try:
        from Scripts.run_targeted_corridor_activations import TARGET_CORRIDORS
    except Exception:
        return unique_swifts()
    legacy = {str(c.get("swift", "")).upper() for c in TARGET_CORRIDORS}
    return [s for s in unique_swifts() if s not in legacy]
