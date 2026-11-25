# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Orchestrate KUSD -> ETH via VALE_EXCHANGE into a new KoreSafe wallet.

Flow (fail-closed):
  1. Preflight corridor + exchange + PNR + KoreSafe availability
  2. Create KoreSafe ETH destination wallet
  3. Size KUSD amount for target ETH notional (live Kraken rate)
  4. Quote + execute LifeBridge VALE_EXCHANGE lane
"""

from __future__ import annotations

import logging
import os
import uuid
from decimal import Decimal, ROUND_UP
from typing import Any, Dict, Optional

from korenet_infrastructure.api._sovereign_gate import pnr_preflight

from .config import load_config
from .exchange_client import get_exchange_client
from .koresafe_client import create_wallet, extract_eth_address, health as koresafe_health
from .models import BridgeDirection, BridgeLane, BridgeRequest
from .orchestrator import get_orchestrator

logger = logging.getLogger("KoreNet.LifeBridge.KoreSafeValeTransfer")

DEFAULT_SLIPPAGE_BPS = int(os.environ.get("LIFE_BRIDGE_KORESAFE_SLIPPAGE_BPS", "50"))

# KoreSafe Production Alpha — canonical KoreChain treasury (all sovereign coins).
_DEFAULT_KORECHAIN_SOURCE = "0x5b73C48d5829F8454B4f7087535480B55EA1Fc25"


def resolve_korechain_source_address(explicit: Optional[str] = None) -> str:
    """Resolve KoreChain lock source (KoreSafe alpha wallet by default)."""
    for candidate in (
        explicit,
        os.environ.get("fromAddress"),
        os.environ.get("KORESAFE_KORECHAIN_SOURCE_ADDRESS"),
        os.environ.get("KORECHAIN_BRIDGE_KORESAFE_ADDRESS"),
        os.environ.get("KORESAFE_ADDRESS"),
        _DEFAULT_KORECHAIN_SOURCE,
    ):
        addr = str(candidate or "").strip()
        if addr.startswith("0x") and len(addr) == 42:
            return addr
    raise ValueError(
        "KoreChain source address required. Set fromAddress or "
        "KORESAFE_KORECHAIN_SOURCE_ADDRESS (default KoreSafe alpha wallet)."
    )


def preflight(*, correlation_id: str) -> Dict[str, Any]:
    """Validate all dependencies before a KoreSafe Vale transfer."""
    cfg = load_config()
    corridor = cfg.corridors.get("KORECHAIN-ETHEREUM")
    checks: list[Dict[str, Any]] = []

    checks.append(
        {
            "name": "corridor",
            "ok": bool(corridor and corridor.enabled and not corridor.paused),
            "detail": "KORECHAIN-ETHEREUM enabled",
        }
    )
    checks.append(
        {
            "name": "valeExchange",
            "ok": bool(
                corridor
                and corridor.vale_exchange_supported
                and cfg.exchange_liquidity_configured
            ),
            "detail": "EXCHANGE_LIQUIDITY_URL + LIFE_BRIDGE_VALE_EXCHANGE",
        }
    )
    checks.append(
        {
            "name": "oracleQuorum",
            "ok": len(cfg.oracle_signer_keys) > 0,
            "detail": f"signers={len(cfg.oracle_signer_keys)}",
        }
    )
    checks.append(
        {
            "name": "ethereumRpc",
            "ok": bool(cfg.ethereum_rpc),
            "detail": "ETHEREUM_NODE_URL or ALCHEMY_API_KEY",
        }
    )
    checks.append(
        {
            "name": "sourceLock",
            "ok": bool(cfg.escrow_vault and cfg.submitter_key_present),
            "detail": "escrow + relayer submitter key",
        }
    )

    ks = koresafe_health()
    checks.append(
        {
            "name": "koreSafe",
            "ok": ks.get("success") is not False and ks.get("httpStatus", 200) < 400,
            "detail": ks,
        }
    )

    pnr_ok = True
    pnr_detail: Any = "armed"
    try:
        pnr_preflight(correlation_id, source="LifeBridge.koresafe_vale.preflight")
    except Exception as exc:
        pnr_ok = False
        pnr_detail = str(exc)
    checks.append({"name": "pnr", "ok": pnr_ok, "detail": pnr_detail})

    all_ok = all(c["ok"] for c in checks)
    return {
        "success": all_ok,
        "correlationId": correlation_id,
        "checks": checks,
        "config": {
            "exchangeLiquidityConfigured": cfg.exchange_liquidity_configured,
            "oracleSigners": len(cfg.oracle_signer_keys),
            "ethereumRpcConfigured": bool(cfg.ethereum_rpc),
            "submitterKeyConfigured": cfg.submitter_key_present,
        },
    }


def size_kusd_for_target_eth(
    target_eth: Decimal,
    *,
    asset_symbol: str = "KUSDV2",
    quote_asset: str = "ETH",
    slippage_bps: int = DEFAULT_SLIPPAGE_BPS,
) -> Dict[str, Any]:
    """Compute KUSD notional for a target ETH delivery using live exchange rates."""
    if target_eth <= 0:
        raise ValueError("target_eth must be positive")
    client = get_exchange_client()
    rates = client.get_exchange_rates(asset_symbol, quote_asset, ["kraken"])
    if not rates.get("success", False):
        raise RuntimeError(rates.get("errorMessage") or "Exchange rate lookup failed")
    best_ask = Decimal(str(rates.get("bestAsk") or "0"))
    if best_ask <= 0:
        raise RuntimeError("No valid Kraken ask for KUSD/ETH route")
    base_kusd = (target_eth * best_ask).quantize(Decimal("0.000001"), rounding=ROUND_UP)
    buffer = base_kusd * Decimal(slippage_bps) / Decimal("10000")
    kusd_amount = (base_kusd + buffer).quantize(Decimal("0.000001"), rounding=ROUND_UP)
    return {
        "targetEth": str(target_eth),
        "quotedRateKusdPerEth": str(best_ask),
        "kusdAmount": str(kusd_amount),
        "slippageBps": slippage_bps,
        "assetSymbol": asset_symbol,
    }


def execute_koresafe_vale_transfer(
    *,
    target_eth: Decimal,
    from_address: Optional[str] = None,
    wallet_name: Optional[str] = None,
    asset_symbol: str = "KUSDV2",
    correlation_id: Optional[str] = None,
    source_vault_id: str = "",
    dry_run: bool = True,
) -> Dict[str, Any]:
    """Create KoreSafe wallet and execute VALE_EXCHANGE bridge transfer."""
    cid = correlation_id or f"LIFE-KORESAFE-{uuid.uuid4().hex[:12].upper()}"
    source_address = resolve_korechain_source_address(from_address)
    pf = preflight(correlation_id=cid)
    if not pf.get("success"):
        return {
            "success": False,
            "failClosed": True,
            "phase": "PREFLIGHT",
            "correlationId": cid,
            "preflight": pf,
        }

    sizing = size_kusd_for_target_eth(target_eth, asset_symbol=asset_symbol)
    wname = wallet_name or f"LifeBridge-Vale-{target_eth}ETH-{cid[-8:]}"
    wallet_resp = create_wallet(name=wname)
    try:
        eth_address = extract_eth_address(wallet_resp)
    except RuntimeError as exc:
        return {
            "success": False,
            "failClosed": True,
            "phase": "KORESAFE_CREATE",
            "correlationId": cid,
            "error": str(exc),
            "koreSafeResponse": wallet_resp,
        }

    request = BridgeRequest(
        direction=BridgeDirection.KORECHAIN_TO_ETHEREUM,
        asset_symbol=asset_symbol,
        amount=Decimal(sizing["kusdAmount"]),
        from_address=source_address,
        to_address=eth_address,
        corridor="KORECHAIN-ETHEREUM",
        correlation_id=cid,
        requested_lane=BridgeLane.VALE_EXCHANGE,
        source_vault_id=source_vault_id,
        target_asset="ETH",
        destination_network="ethereum",
        metadata={
            "koreSafeWalletName": wname,
            "targetEth": sizing["targetEth"],
            "quotedRateKusdPerEth": sizing["quotedRateKusdPerEth"],
            "laneIntent": "VALE_EXCHANGE_KORESAFE",
        },
    )

    orch = get_orchestrator()
    quote = orch.quote(request)

    result: Dict[str, Any] = {
        "success": True,
        "dryRun": dry_run,
        "correlationId": cid,
        "sizing": sizing,
        "sourceKoreChainAddress": source_address,
        "koreSafe": {
            "walletName": wname,
            "walletId": wallet_resp.get("walletId"),
            "koreId": wallet_resp.get("koreId"),
            "ethAddress": eth_address,
        },
        "quote": quote.to_dict(),
    }

    if dry_run:
        result["phase"] = "DRY_RUN"
        result["message"] = (
            "Preflight, sizing, KoreSafe wallet, and quote succeeded. "
            "Re-run with dryRun=false to execute transfer."
        )
        return result

    receipt = orch.execute(request)
    result["phase"] = "UNVERIFIED"
    result["receipt"] = receipt.to_dict()
    result["success"] = receipt.status == "SETTLED"
    return result
