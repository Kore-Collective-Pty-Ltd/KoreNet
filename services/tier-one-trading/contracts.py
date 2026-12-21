"""Canonical Tier One Trading Platform panel and action contracts."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Final
from urllib.parse import urlparse


@dataclass(frozen=True)
class PanelContract:
    key: str
    label: str
    environment_variable: str
    path: str


@dataclass(frozen=True)
class ActionContract:
    key: str
    label: str
    approval_mode: str
    financial: bool = True
    autonomous: bool = False


def _manifest_candidates(module_file: str) -> tuple[Path, ...]:
    module_path = Path(module_file).resolve()
    candidates = [module_path.parent / "config/kcm-upstream-sources.v1.json"]
    if len(module_path.parents) > 2:
        candidates.append(
            module_path.parents[2] / "config/fleet/kcm-upstream-sources.v1.json"
        )
    return tuple(candidates)


def _manifest_path(module_file: str = __file__) -> Path:
    configured = os.getenv("KCM_UPSTREAM_SOURCES_MANIFEST", "").strip()
    candidates = (
        (Path(configured),) if configured else _manifest_candidates(module_file)
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise RuntimeError("KCM_UPSTREAM_SOURCES_MANIFEST_MISSING")


def _load_source_panels() -> tuple[PanelContract, ...]:
    try:
        document = json.loads(_manifest_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError("KCM_UPSTREAM_SOURCES_MANIFEST_INVALID") from error
    if (
        document.get("version") != 1
        or document.get("contract") != "korenet.kcm.upstream-sources.v1"
        or document.get("evidencePolicy") != "configuration-is-not-availability"
        or not isinstance(document.get("sources"), list)
    ):
        raise RuntimeError("KCM_UPSTREAM_SOURCES_SCHEMA_INVALID")
    panels: list[PanelContract] = []
    keys: set[str] = set()
    clients: set[str] = set()
    for source in document["sources"]:
        if not isinstance(source, dict):
            raise RuntimeError("KCM_UPSTREAM_SOURCE_INVALID")
        key = source.get("key")
        label = source.get("name")
        client_name = source.get("clientName")
        if not isinstance(key, str) or re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key) is None:
            raise RuntimeError("KCM_UPSTREAM_SOURCE_KEY_INVALID")
        if (
            key in keys
            or not isinstance(label, str)
            or not label.strip()
            or not isinstance(source.get("domain"), str)
            or not source["domain"].strip()
            or not isinstance(client_name, str)
            or not client_name.strip()
            or client_name in clients
            or not isinstance(source.get("configurationKey"), str)
            or not source["configurationKey"].strip()
        ):
            raise RuntimeError("KCM_UPSTREAM_SOURCE_DUPLICATE_OR_LABEL_INVALID")
        for url_key in ("defaultUrl", "screenUrl"):
            parsed = urlparse(str(source.get(url_key, "")))
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise RuntimeError("KCM_UPSTREAM_SOURCE_URL_INVALID")
        signals = source.get("signals")
        if not isinstance(signals, list) or not signals:
            raise RuntimeError("KCM_UPSTREAM_SOURCE_SIGNALS_REQUIRED")
        for signal in signals:
            parsed = urlparse(str(signal.get("url", ""))) if isinstance(signal, dict) else None
            if (
                parsed is None
                or not isinstance(signal.get("type"), str)
                or not signal["type"].strip()
                or parsed.scheme not in {"http", "https"}
                or not parsed.netloc
            ):
                raise RuntimeError("KCM_UPSTREAM_SOURCE_SIGNAL_INVALID")
        keys.add(key)
        clients.add(client_name)
        panels.append(PanelContract(
            f"source-{key}",
            label,
            "TIER_ONE_DATA_SOURCES_URL",
            "/api/ecosystem-control/project-inventory",
        ))
    if not panels:
        raise RuntimeError("KCM_UPSTREAM_SOURCES_EMPTY")
    return tuple(panels)


UPSTREAM_SOURCE_PANELS: Final[tuple[PanelContract, ...]] = _load_source_panels()


PANELS: Final[tuple[PanelContract, ...]] = (
    PanelContract(
        "data-sources",
        "Data sources",
        "TIER_ONE_DATA_SOURCES_URL",
        "/api/bff/orchestration/data-sources",
    ),
    PanelContract(
        "markets",
        "Markets",
        "TIER_ONE_MARKET_DATA_URL",
        "/api/v1/market/summary?symbol=BTC/USD&symbol=ETH/USD&symbol=USD/ZAR",
    ),
    PanelContract("signals", "Signals", "TIER_ONE_DATA_SOURCES_URL", "/api/signals"),
    PanelContract("trunks", "Trunks", "TIER_ONE_DATA_SOURCES_URL", "/api/trunks"),
    PanelContract("lights", "Lights", "TIER_ONE_DATA_SOURCES_URL", "/api/lights"),
    PanelContract("orders", "Orders", "TIER_ONE_ORDERS_URL", "/api/orders"),
    PanelContract("positions", "Positions", "TIER_ONE_POSITIONS_URL", "/api/positions"),
    PanelContract("risk", "Risk", "TIER_ONE_RISK_URL", "/api/risk"),
    PanelContract("custody", "Custody", "TIER_ONE_CUSTODY_URL", "/api/custody"),
    PanelContract(
        "tokenization",
        "Tokenization",
        "TIER_ONE_TOKENIZATION_URL",
        "/api/tokenization",
    ),
    PanelContract(
        "mint-proposals",
        "Mint proposals",
        "TIER_ONE_BPM_URL",
        "/api/v1/proposals?domain=asset-mint",
    ),
    PanelContract(
        "settlement",
        "Settlement",
        "TIER_ONE_SETTLEMENT_URL",
        "/api/settlement",
    ),
    PanelContract("audit", "Audit", "TIER_ONE_AUDIT_URL", "/api/audit"),
    *UPSTREAM_SOURCE_PANELS,
)

PANEL_BY_KEY: Final = {panel.key: panel for panel in PANELS}

ACTIONS: Final[tuple[ActionContract, ...]] = (
    ActionContract("trade-order", "Submit trade order", "HUMAN_RBAC"),
    ActionContract("asset-mint", "Propose asset mint", "BPM_APPROVAL"),
    ActionContract("asset-burn", "Propose asset burn", "BPM_APPROVAL"),
    ActionContract("cross-chain-bridge", "Propose cross-chain bridge", "BPM_APPROVAL"),
    ActionContract("settlement", "Propose settlement", "BPM_APPROVAL"),
)

ACTION_BY_KEY: Final = {action.key: action for action in ACTIONS}
