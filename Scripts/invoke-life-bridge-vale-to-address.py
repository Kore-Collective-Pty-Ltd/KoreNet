#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""LifeBridge VALE_EXCHANGE: KUSD on KoreChain -> ETH delivered to a fixed
Ethereum destination address (e.g. an exchange deposit address).

Same fail-closed path as invoke-life-bridge-vale-koresafe-transfer.py but the
ETH destination is supplied directly instead of creating a KoreSafe wallet.

Usage:
  python Scripts/invoke-life-bridge-vale-to-address.py \
      --target-eth 1.0 --to-address 0x189e...15d0 [--execute]

Default is dry-run (preflight + sizing + quote only). --execute moves funds.
"""

import argparse
import json
import sys
import uuid
from decimal import Decimal

sys.path.insert(0, ".")
sys.path.insert(0, "..")

from korenet_infrastructure.bridges.life_bridge.koresafe_vale_transfer import (  # noqa: E402
    preflight,
    resolve_korechain_source_address,
    size_kusd_for_target_eth,
)
from korenet_infrastructure.bridges.life_bridge.models import (  # noqa: E402
    BridgeDirection,
    BridgeLane,
    BridgeRequest,
)
from korenet_infrastructure.bridges.life_bridge.orchestrator import (  # noqa: E402
    get_orchestrator,
)


def main() -> int:
    p = argparse.ArgumentParser(description="LifeBridge Vale -> fixed ETH address")
    p.add_argument("--target-eth", type=str, required=True)
    p.add_argument("--to-address", type=str, required=True,
                   help="ETH destination address on Ethereum mainnet")
    p.add_argument("--from-address", type=str, default="",
                   help="KoreChain KUSD source (default KoreSafe alpha treasury)")
    p.add_argument("--asset", type=str, default="KUSDV2")
    p.add_argument("--correlation-id", type=str, default="")
    p.add_argument("--preflight-only", action="store_true")
    p.add_argument("--execute", action="store_true")
    args = p.parse_args()

    to_addr = args.to_address.strip()
    if not (to_addr.startswith("0x") and len(to_addr) == 42):
        print(json.dumps({"success": False, "error": "invalid --to-address"}))
        return 2

    cid = args.correlation_id or f"LIFE-DIRECT-{uuid.uuid4().hex[:12].upper()}"

    if args.preflight_only:
        print(json.dumps(preflight(correlation_id=cid), indent=2, default=str))
        return 0

    pf = preflight(correlation_id=cid)
    if not pf.get("success"):
        print(json.dumps({"success": False, "failClosed": True,
                          "correlationId": cid, "preflight": pf},
                         indent=2, default=str))
        return 1

    target = Decimal(args.target_eth)
    sizing = size_kusd_for_target_eth(target, asset_symbol=args.asset)
    source = resolve_korechain_source_address(args.from_address or None)

    request = BridgeRequest(
        direction=BridgeDirection.KORECHAIN_TO_ETHEREUM,
        asset_symbol=args.asset,
        amount=Decimal(sizing["kusdAmount"]),
        from_address=source,
        to_address=to_addr,
        corridor="KORECHAIN-ETHEREUM",
        correlation_id=cid,
        requested_lane=BridgeLane.VALE_EXCHANGE,
        target_asset="ETH",
        destination_network="ethereum",
        metadata={
            "destinationKind": "external-address",
            "targetEth": sizing["targetEth"],
            "quotedRateKusdPerEth": sizing["quotedRateKusdPerEth"],
            "laneIntent": "VALE_EXCHANGE_DIRECT",
        },
    )

    orch = get_orchestrator()
    quote = orch.quote(request)

    result = {
        "success": True,
        "dryRun": not args.execute,
        "correlationId": cid,
        "sizing": sizing,
        "sourceKoreChainAddress": source,
        "destinationAddress": to_addr,
        "quote": quote.to_dict(),
    }

    if not args.execute:
        result["phase"] = "DRY_RUN"
        result["message"] = "Preflight + sizing + quote OK. Re-run with --execute."
        print(json.dumps(result, indent=2, default=str))
        return 0

    receipt = orch.execute(request)
    result["phase"] = "UNVERIFIED"
    result["receipt"] = receipt.to_dict()
    result["success"] = receipt.status == "SETTLED"
    print(json.dumps(result, indent=2, default=str))
    return 0 if result["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
