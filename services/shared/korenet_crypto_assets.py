"""
KoreNet supported crypto assets for portal UIs.

Symbol list: Infrastructure/helm/KoreNet-umbrella/charts/kma/values.yaml (supportedCryptos)
Network/name metadata: CryptoHostService.Module/Services/CryptoHostService.cs
KoreChain natives: OnOffRamp.Module/Services/OnOffRampService.cs
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List

_CRYPTO_METADATA: Dict[str, Dict[str, Any]] = {
    "BTC": {"name": "Bitcoin", "networks": ["Bitcoin"]},
    "ETH": {"name": "Ethereum", "networks": ["Ethereum"]},
    "USDT": {"name": "Tether", "networks": ["Ethereum", "TRON", "BSC"]},
    "USDC": {"name": "USD Coin", "networks": ["Ethereum", "Solana", "Polygon"]},
    "BNB": {"name": "Binance Coin", "networks": ["BSC"]},
    "SOL": {"name": "Solana", "networks": ["Solana"]},
    "KUSD": {"name": "Kore USD", "networks": ["KoreChain"]},
    "KGOLD": {"name": "Kore Gold", "networks": ["KoreChain"]},
}

_NETWORK_ENUM = {
    "Bitcoin": "BITCOIN",
    "Ethereum": "ETHEREUM",
    "TRON": "TRON",
    "BSC": "BNB",
    "Solana": "SOLANA",
    "Polygon": "POLYGON",
    "KoreChain": "KORECHAIN",
}


def _default_repo_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def _load_kma_supported_symbols(repo_root: Path) -> List[str]:
    values_path = (
        repo_root
        / "Infrastructure"
        / "helm"
        / "KoreNet-umbrella"
        / "charts"
        / "kma"
        / "values.yaml"
    )
    if not values_path.is_file():
        return []
    text = values_path.read_text(encoding="utf-8", errors="replace")
    block = re.search(
        r"supportedCryptos:\s*\n((?:\s+-\s+\w+\s*\n)+)", text, re.IGNORECASE
    )
    if not block:
        return []
    return re.findall(r"^\s+-\s+(\w+)\s*$", block.group(1), re.MULTILINE)


@lru_cache(maxsize=4)
def get_supported_crypto_assets(repo_root: str | None = None) -> tuple[dict, ...]:
    root = Path(repo_root) if repo_root else _default_repo_root()
    symbols = _load_kma_supported_symbols(root)
    if not symbols:
        symbols = ["BTC", "ETH", "USDT", "USDC", "BNB", "SOL"]
    for extra in ("KUSD", "KGOLD"):
        if extra not in symbols:
            symbols.append(extra)

    options: List[dict] = []
    for symbol in symbols:
        meta = _CRYPTO_METADATA.get(symbol, {"name": symbol, "networks": ["Ethereum"]})
        name = meta["name"]
        for network_label in meta["networks"]:
            network_enum = _NETWORK_ENUM.get(network_label, network_label.upper())
            value = f"{symbol}:{network_enum}"
            options.append(
                {
                    "symbol": symbol,
                    "name": name,
                    "network": network_enum,
                    "network_label": network_label,
                    "value": value,
                    "label": f"{symbol} - {name} ({network_label})",
                }
            )
    options.sort(key=lambda o: (o["symbol"], o["network"]))
    return tuple(options)
