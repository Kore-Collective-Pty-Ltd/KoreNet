#!/usr/bin/env python3
"""Invoke LifeBridge VALE_EXCHANGE transfer into a new KoreSafe ETH wallet.

Examples:
  # Preflight + size + create wallet + quote (no on-chain movement)
  python Scripts/invoke-life-bridge-vale-koresafe-transfer.py \\
    --target-eth 100 \\
    --from-address 0xYourKoreChainLockAddress

  # Execute live transfer (requires armed PNR + full corridor secrets)
  python Scripts/invoke-life-bridge-vale-koresafe-transfer.py \\
    --target-eth 100 \\
    --from-address 0xYourKoreChainLockAddress \\
    --execute
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from decimal import Decimal
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))


def main() -> int:
    parser = argparse.ArgumentParser(description="LifeBridge Vale -> KoreSafe transfer")
    parser.add_argument("--target-eth", type=str, required=True, help="Target ETH delivery amount")
    parser.add_argument(
        "--from-address",
        type=str,
        default="",
        help="Source KoreChain lock address (default: KoreSafe alpha treasury)",
    )
    parser.add_argument("--asset", type=str, default="KUSDV2")
    parser.add_argument("--wallet-name", type=str, default="")
    parser.add_argument("--source-vault-id", type=str, default="")
    parser.add_argument("--correlation-id", type=str, default="")
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--execute", action="store_true", help="Execute transfer (default is dry-run)")
    args = parser.parse_args()

    cid = args.correlation_id or f"LIFE-KORESAFE-{uuid.uuid4().hex[:12].upper()}"

    from korenet_infrastructure.bridges.life_bridge.koresafe_vale_transfer import (
        execute_koresafe_vale_transfer,
        preflight,
        size_kusd_for_target_eth,
    )

    if args.preflight_only:
        result = preflight(correlation_id=cid)
        print(json.dumps(result, indent=2))
        return 0 if result.get("success") else 2

    target = Decimal(args.target_eth)
    sizing = size_kusd_for_target_eth(target, asset_symbol=args.asset.upper())
    print(json.dumps({"correlationId": cid, "sizing": sizing}, indent=2))

    result = execute_koresafe_vale_transfer(
        target_eth=target,
        from_address=args.from_address or None,
        wallet_name=args.wallet_name or None,
        asset_symbol=args.asset.upper(),
        correlation_id=cid,
        source_vault_id=args.source_vault_id,
        dry_run=not args.execute,
    )
    print(json.dumps(result, indent=2, default=str))
    return 0 if result.get("success") else 2


if __name__ == "__main__":
    raise SystemExit(main())
