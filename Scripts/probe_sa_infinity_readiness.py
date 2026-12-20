#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SA Infinity readiness probe — feeds live cluster rail signals into the
per-bank Infinity engines and emits an honest evidence report.

Evidence discipline:
- service_bus_connected is read LIVE from each bank's agent-node /readyz
  endpoint (kubectl exec). No endpoint, no signal — the rail check stays
  honestly unverified rather than assumed.
- kubectl/transport failures are recorded as probe_errors and never
  interpreted as connectivity or as failure of the bank itself.
- Engines decide READY/DEGRADED/BLOCKED; this probe does not override them.

Usage: python Scripts/probe_sa_infinity_readiness.py [--output-json PATH]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.engines.bank_infinity_engine import (  # noqa: E402
    BankInfinityEngine,
)
from korenet_infrastructure.services.payment_infinity_absa_engine_r221 import (  # noqa: E402
    PaymentInfinityAbsaEngineR221,
)
from korenet_infrastructure.services.payment_infinity_african_engine_r224 import (  # noqa: E402
    PaymentInfinityAfricanBankEngineR224,
)
from korenet_infrastructure.services.payment_infinity_bidvest_engine_r224 import (  # noqa: E402
    PaymentInfinityBidvestEngineR224,
)
from korenet_infrastructure.services.payment_infinity_capitec_engine_r222 import (  # noqa: E402
    PaymentInfinityCapitecEngineR222,
)
from korenet_infrastructure.services.payment_infinity_discovery_engine_r223 import (  # noqa: E402
    PaymentInfinityDiscoveryEngineR223,
)
from korenet_infrastructure.services.payment_infinity_eml_engine_r302 import (  # noqa: E402
    PaymentInfinityEMLEngineR302,
)
from korenet_infrastructure.services.payment_infinity_fnb_engine_r221 import (  # noqa: E402
    PaymentInfinityFNBEngineR221,
)
from korenet_infrastructure.services.payment_infinity_grindrod_engine_r301 import (  # noqa: E402
    PaymentInfinityGrindrodEngineR301,
)
from korenet_infrastructure.services.payment_infinity_investec_engine_r222 import (  # noqa: E402
    PaymentInfinityInvestecEngineR222,
)
from korenet_infrastructure.services.payment_infinity_ithala_engine_r302 import (  # noqa: E402
    PaymentInfinityIthalaEngineR302,
)
from korenet_infrastructure.services.payment_infinity_mercantile_engine_r301 import (  # noqa: E402
    PaymentInfinityMercantileEngineR301,
)
from korenet_infrastructure.services.payment_infinity_ned_engine_r222 import (  # noqa: E402
    PaymentInfinityNedbankEngineR222,
)
from korenet_infrastructure.services.payment_infinity_rmb_engine_r302 import (  # noqa: E402
    PaymentInfinityRMBEngineR302,
)
from korenet_infrastructure.services.payment_infinity_sasfin_engine_r301 import (  # noqa: E402
    PaymentInfinitySasfinEngineR301,
)
from korenet_infrastructure.services.payment_infinity_standard_engine_r221 import (  # noqa: E402
    PaymentInfinityStandardBankEngineR221,
)
from korenet_infrastructure.services.payment_infinity_stanlib_engine_r302 import (  # noqa: E402
    PaymentInfinityStanlibEngineR302,
)
from korenet_infrastructure.services.payment_infinity_tyme_engine_r223 import (  # noqa: E402
    PaymentInfinityTymeBankEngineR223,
)
from korenet_infrastructure.services.payment_infinity_ubank_engine_r301 import (  # noqa: E402
    PaymentInfinityUbankEngineR301,
)

# slug -> (engine class, agent-node deployment name or None)
# Only deployments that actually exist in the cluster are listed; a missing
# agent-node means no live rail endpoint and the check stays unverified.
BANKS = [
    ("fnb", PaymentInfinityFNBEngineR221, "sn-bank-za-fnb"),
    ("standardbank", PaymentInfinityStandardBankEngineR221, "sn-bank-za-standardbank"),
    ("absa", PaymentInfinityAbsaEngineR221, "sn-bank-za-absa"),
    ("nedbank", PaymentInfinityNedbankEngineR222, "sn-bank-za-nedbank"),
    ("investec", PaymentInfinityInvestecEngineR222, "sn-bank-za-investec"),
    ("capitec", PaymentInfinityCapitecEngineR222, "sn-bank-za-capitec"),
    ("africanbank", PaymentInfinityAfricanBankEngineR224, "sn-bank-za-africanbank"),
    ("tymebank", PaymentInfinityTymeBankEngineR223, "sn-bank-za-tymebank"),
    ("discovery", PaymentInfinityDiscoveryEngineR223, "sn-bank-za-discovery"),
    ("bidvest", PaymentInfinityBidvestEngineR224, "sn-bank-za-bidvest"),
    ("grindrod", PaymentInfinityGrindrodEngineR301, "sn-bank-za-grindrod"),
    ("sasfin", PaymentInfinitySasfinEngineR301, "sn-bank-za-sasfin"),
    ("mercantile", PaymentInfinityMercantileEngineR301, "sn-bank-za-mercantile"),
    ("ubank", PaymentInfinityUbankEngineR301, "sn-bank-za-ubank"),
    ("eml-mutual", PaymentInfinityEMLEngineR302, "sn-bank-za-eml-mutual"),
    ("ithala", PaymentInfinityIthalaEngineR302, "sn-bank-za-ithala"),
    ("stanlib", PaymentInfinityStanlibEngineR302, "sn-bank-za-stanlib"),
    ("rmb", PaymentInfinityRMBEngineR302, "sn-bank-za-rmb"),
]

NAMESPACE = "korenet"
KUBECTL_TIMEOUT = 25


def _kubectl(args: list[str]) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            ["kubectl", *args, f"--request-timeout={KUBECTL_TIMEOUT}s"],
            capture_output=True,
            text=True,
            timeout=KUBECTL_TIMEOUT + 10,
            check=False,
        )
        return proc.returncode == 0, (proc.stdout or "") + (proc.stderr or "")
    except Exception as exc:
        return False, str(exc)


def probe_agent_node(deployment: str) -> Dict[str, Any]:
    """Read serviceBusConnected live from an agent-node /readyz endpoint."""
    ok, pod_list = _kubectl(
        [
            "get",
            "pods",
            "-n",
            NAMESPACE,
            "-l",
            f"app={deployment}",
            "-o",
            "jsonpath={.items[0].metadata.name}",
        ]
    )
    if not ok or not pod_list.strip():
        # fallback: derive pod name from deployment selector-less lookup
        ok2, pods = _kubectl(
            [
                "get",
                "pods",
                "-n",
                NAMESPACE,
                "-o",
                "jsonpath={range .items[*]}{.metadata.name}{'\\n'}{end}",
            ]
        )
        pod = ""
        if ok2:
            for line in pods.splitlines():
                if line.startswith(deployment + "-"):
                    pod = line.strip()
                    break
    else:
        pod = pod_list.strip()
    if not pod:
        return {"signal": None, "error": f"no pod found for {deployment}"}

    py = (
        "import urllib.request,json;"
        "d=json.load(urllib.request.urlopen('http://localhost:8080/readyz',timeout=10));"
        "print(d['serviceBusConnected'])"
    )
    ok, out = _kubectl(["exec", "-n", NAMESPACE, pod, "--", "python", "-c", py])
    text = out.strip().lower()
    if ok and "true" in text:
        return {"signal": True, "pod": pod, "source": f"{deployment} /readyz live"}
    if ok and "false" in text:
        return {"signal": False, "pod": pod, "source": f"{deployment} /readyz live"}
    return {"signal": None, "pod": pod, "error": (out.strip() or "exec failed")[:200]}


def run_probe() -> Dict[str, Any]:
    started = datetime.now(timezone.utc).isoformat()
    results = []
    counts = {"INFINITY_READY": 0, "INFINITY_DEGRADED": 0, "INFINITY_BLOCKED": 0}
    for slug, cls, deployment in BANKS:
        live_signals: Dict[str, Any] = {}
        probe_meta: Dict[str, Any] = {"agent_node_deployment": deployment}
        if deployment:
            rail = probe_agent_node(deployment)
            probe_meta["rail_probe"] = rail
            if rail.get("signal") is not None:
                live_signals["service_bus_connected"] = rail["signal"]
        else:
            probe_meta["rail_probe"] = {
                "signal": None,
                "reason": "no agent-node deployment for this bank; rail unverified",
            }

        engine: BankInfinityEngine = cls()
        evaluation = engine.validate_readiness(
            {"kore_id": f"KORE-SA-INFINITY-PROBE-{slug.upper()}"},
            live_signals=live_signals,
        )
        counts[evaluation["status"]] = counts.get(evaluation["status"], 0) + 1
        results.append(
            {
                "slug": slug,
                "bic": evaluation["bic"],
                "probe": probe_meta,
                "evaluation": evaluation,
            }
        )

    return {
        "probe": "sa-infinity-readiness-v1",
        "startedAt": started,
        "finishedAt": datetime.now(timezone.utc).isoformat(),
        "namespace": NAMESPACE,
        "statusCounts": counts,
        "banksReady": counts.get("INFINITY_READY", 0),
        "banksTotal": len(BANKS),
        "evidenceNote": (
            "serviceBusConnected signals are live-read from agent-node /readyz. "
            "Banks without an agent-node deployment have honestly unverified rail. "
            "All prefunding entries are owner-DECLARED until bank attestation."
        ),
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output-json",
        default=str(REPO / "artifacts" / "sa_infinity_readiness" / "probe-latest.json"),
    )
    args = parser.parse_args()
    report = run_probe()
    out = Path(args.output_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {k: report[k] for k in ("statusCounts", "banksReady", "banksTotal")},
            indent=2,
        )
    )
    for r in report["results"]:
        print(
            f"{r['slug']:<14} {r['evaluation']['status']:<18} blocking={','.join(r['evaluation']['blocking']) or 'none'}"
        )
    print(f"evidence: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
