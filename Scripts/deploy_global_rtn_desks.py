#!/usr/bin/env python3
"""Deploy Terminal Routing Node (RTN) desks globally — bank-agent-node per USETTL member.

Stands up the 33 USETTL member desks declared in config/desired-state/
cluster-*.banks.json (+ fnb coverage) deployed 2026-11-25 across 10 regional
aks-korenet-banks-* clusters (RB-RTN-GLOBAL-DESKS-001.yaml). Covers waves
1-3 of the member-coverage gap closure; 11 duplicate-prone members are
intentionally excluded — see the NOTE above DESKS.

Per desk, mirroring the live regional desk pattern exactly:

1. Namespace ``bank-<bic>`` labelled ``korenet.io/bank-namespace: "true"``.
2. Secret ``edge-gateway-secrets`` copied verbatim from a sibling desk
   namespace on the SAME cluster (iciWebhookSecret + serviceBusConnection —
   values never printed or invented).
3. Service Bus subscription ``<slug>-ledger-sync`` on topic ``rail-events``
   (korenet-servicebus-premium / korenetprod) — created only if absent.
4. Deployment ``<name>-agent-node`` — bank-agent-node:1.1.7, 1 replica,
   env identical in shape to live desks (KORENET_BANK_*, ICI/US endpoints,
   rail-events subscription, secret refs, acr-pull-secret).

Doctrine: a conduit, never a simulator. No bank credentials are created;
the desks run in observation/evidence mode until bank-side issuance.

Usage:
    python scripts/deploy_global_rtn_desks.py --dry-run
    python scripts/deploy_global_rtn_desks.py --execute [--only <slug> ...]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from typing import Any, Dict, List, Optional

IMAGE = "korenetsacr.azurecr.io/bank-agent-node:1.1.7"
ICI_URL = "http://inward-confirmation-ingestor.default.svc.cluster.local"
US_URL = "http://universal-settlement.korenet.svc.cluster.local"
SB_NAMESPACE = "korenet-servicebus-premium"
SB_RESOURCE_GROUP = "korenetprod"
SB_TOPIC = "rail-events"

# Reference namespace per cluster to copy edge-gateway-secrets from —
# an existing live desk namespace on the same cluster.
SECRET_SOURCE_NS = {
    "australiasoutheast": "bank-anzbau3m",
    "eastasia": "bank-bkchcnbj",
    "eastus": "bank-chasus33",
    "southeastasia": "bank-bnorphmm",
    "ukwest": "bank-barcgb22",
    "westeurope": "bank-ubswchzh",
    "southafricanorth": "bank-sbzazajj",
    "japanwest": "bank-smbcjpjt",
    "uaenorth": "bank-ebilaead",
}

# (cluster_suffix, deployment_name, namespace, slug, bank_key, bic, region)
# region = KORENET_EDGE_REGION / label, matching sibling desks on that cluster.
DESKS: List[Dict[str, str]] = [
    # --- USETTL member coverage declared 2026-11-25 (Required=false) ---
    dict(
        cluster="australiasoutheast",
        name="macquarie-agent-node",
        ns="bank-macqau2s",
        slug="macquarie",
        key="MACQUARIE",
        bic="MACQAU2S",
        region="apac",
    ),
    dict(
        cluster="eastasia",
        name="bochk-agent-node",
        ns="bank-bkchhkhh",
        slug="bochk",
        key="BOCHK",
        bic="BKCHHKHH",
        region="apac",
    ),
    dict(
        cluster="eastus",
        name="us-bancorp-agent-node",
        ns="bank-usbkus44",
        slug="us-bancorp",
        key="US_BANCORP",
        bic="USBKUS44",
        region="usa",
    ),
    dict(
        cluster="eastus",
        name="global-bank-commerce-agent-node",
        ns="bank-gbclagag",
        slug="global-bank-commerce",
        key="GLOBAL_BANK_COMMERCE",
        bic="GBCLAGAG",
        region="usa",
    ),
    dict(
        cluster="eastus",
        name="hamilton-reserve-agent-node",
        ns="bank-hamrkn22",
        slug="hamilton-reserve",
        key="HAMILTON_RESERVE",
        bic="HAMRKN22",
        region="usa",
    ),
    dict(
        cluster="southeastasia",
        name="bangladesh-bank-agent-node",
        ns="bank-bblbbddh",
        slug="bangladesh-bank",
        key="BANGLADESH_BANK",
        bic="BBLBBDDH",
        region="apac",
    ),
    dict(
        cluster="southeastasia",
        name="dev-bank-maldives-agent-node",
        ns="bank-dmadmvmv",
        slug="dev-bank-maldives",
        key="DEV_BANK_MALDIVES",
        bic="DMADMVMV",
        region="apac",
    ),
    dict(
        cluster="southeastasia",
        name="idbi-agent-node",
        ns="bank-ibklinbb",
        slug="idbi",
        key="IDBI",
        bic="IBKLINBB",
        region="apac",
    ),
    dict(
        cluster="southeastasia",
        name="bni-agent-node",
        ns="bank-bninidja",
        slug="bni",
        key="BNI",
        bic="BNINIDJA",
        region="apac",
    ),
    dict(
        cluster="ukwest",
        name="hsbc-agent-node",
        ns="bank-midlgb22",
        slug="hsbc",
        key="HSBC",
        bic="MIDLGB22",
        region="emea",
    ),
    dict(
        cluster="ukwest",
        name="bank-of-ceylon-london-agent-node",
        ns="bank-bceygb2l",
        slug="bank-of-ceylon-london",
        key="BANK_OF_CEYLON_LONDON",
        bic="BCEYGB2L",
        region="emea",
    ),
    dict(
        cluster="westeurope",
        name="deutsche-bank-deutdedb-agent-node",
        ns="bank-deutdedb",
        slug="deutsche-bank-deutdedb",
        key="DEUTSCHE_BANK_DEUTDEDB",
        bic="DEUTDEDB",
        region="emea",
    ),
    dict(
        cluster="westeurope",
        name="lgt-agent-node",
        ns="bank-lgtbli22",
        slug="lgt",
        key="LGT",
        bic="LGTBLI22",
        region="emea",
    ),
    # --- SA manifest wave-2 Eswatini members (added 2026-11-25) ---
    dict(
        cluster="southafricanorth",
        name="central-bank-eswatini-agent-node",
        ns="bank-swazszmb",
        slug="central-bank-eswatini",
        key="CENTRAL_BANK_ESWATINI",
        bic="SWAZSZMB",
        region="south_africa",
    ),
    # Identity per governed runbook RB-ONBOARD-SBICSZMX-001 (slug sbicszmx,
    # key SBES, image 1.2.0-bankidfilter, region southafricanorth); deployment
    # name per DSM declaration standard-bank-eswatini-agent-node.
    dict(
        cluster="southafricanorth",
        name="standard-bank-eswatini-agent-node",
        ns="bank-sbicszmx",
        slug="sbicszmx",
        key="SBES",
        bic="SBICSZMX",
        region="southafricanorth",
        image="korenetsacr.azurecr.io/bank-agent-node:1.2.0-bankidfilter",
    ),
    # --- Declared-unverified DSM components (Required=false, no live desk) ---
    dict(
        cluster="eastus",
        name="capital-one-agent-node",
        ns="bank-hibkus44",
        slug="capital-one",
        key="CAPITAL_ONE",
        bic="HIBKUS44",
        region="usa",
    ),
    dict(
        cluster="eastus",
        name="federal-reserve-agent-node",
        ns="bank-frnyus33",
        slug="federal-reserve",
        key="FEDERAL_RESERVE",
        bic="FRNYUS33",
        region="usa",
    ),
    dict(
        cluster="eastus",
        name="goldman-sachs-agent-node",
        ns="bank-gsltus33",
        slug="goldman-sachs",
        key="GOLDMAN_SACHS",
        bic="GOLDUS33",
        region="usa",
    ),
    dict(
        cluster="eastus",
        name="morgan-stanley-agent-node",
        ns="bank-msbkus5w",
        slug="morgan-stanley",
        key="MORGAN_STANLEY",
        bic="MSNYUS33",
        region="usa",
    ),
    dict(
        cluster="eastus",
        name="pnc-agent-node",
        ns="bank-pnccus33",
        slug="pnc",
        key="PNC",
        bic="PNCCUS33",
        region="usa",
    ),
    dict(
        cluster="eastus",
        name="state-street-agent-node",
        ns="bank-sbosus33",
        slug="state-street",
        key="STATE_STREET",
        bic="SBOSUS33",
        region="usa",
    ),
    dict(
        cluster="japanwest",
        name="boj-agent-node",
        ns="bank-bojpjpjt",
        slug="boj",
        key="BOJ",
        bic="BOJPJPJT",
        region="apac",
    ),
    dict(
        cluster="uaenorth",
        name="adcb-agent-node",
        ns="bank-adcbaeaa",
        slug="adcb",
        key="ADCB",
        bic="ADCBAEAA",
        region="middle_east",
    ),
    dict(
        cluster="uaenorth",
        name="central-bank-uae-agent-node",
        ns="bank-cbauaeaa",
        slug="central-bank-uae",
        key="CENTRAL_BANK_UAE",
        bic="CBAUAEAA",
        region="middle_east",
    ),
    dict(
        cluster="uaenorth",
        name="first-abu-dhabi-agent-node",
        ns="bank-nbadomas",
        slug="first-abu-dhabi",
        key="FIRST_ABU_DHABI",
        bic="NBADOMAS",
        region="middle_east",
    ),
    dict(
        cluster="uaenorth",
        name="central-bank-oman-agent-node",
        ns="bank-cbomomru",
        slug="central-bank-oman",
        key="CENTRAL_BANK_OMAN",
        bic="CBOMOMRU",
        region="middle_east",
    ),
    dict(
        cluster="uaenorth",
        name="sohar-international-agent-node",
        ns="bank-bsotomru",
        slug="sohar-international",
        key="SOHAR_INTERNATIONAL",
        bic="BSOTOMRU",
        region="middle_east",
    ),
    dict(
        cluster="westeurope",
        name="clearbank-europe-agent-node",
        ns="bank-clrbnl2a",
        slug="clearbank-europe",
        key="CLEARBANK_EUROPE",
        bic="CLRBNL2A",
        region="emea",
    ),
    dict(
        cluster="westeurope",
        name="de-nederlandse-bank-agent-node",
        ns="bank-flornl2a",
        slug="de-nederlandse-bank",
        key="DE_NEDERLANDSE_BANK",
        bic="FLORNL2A",
        region="emea",
    ),
    dict(
        cluster="westeurope",
        name="revolut-agent-node",
        ns="bank-revonl22",
        slug="revolut",
        key="REVOLUT",
        bic="REVONL22",
        region="emea",
    ),
    dict(
        cluster="westeurope",
        name="deutsche-bundesbank-agent-node",
        ns="bank-markdeff",
        slug="deutsche-bundesbank",
        key="DEUTSCHE_BUNDESBANK",
        bic="MARKDEFF",
        region="emea",
    ),
    dict(
        cluster="westeurope",
        name="ecb-agent-node",
        ns="bank-ecbfdeff",
        slug="ecb",
        key="ECB",
        bic="ECBFDEFF",
        region="emea",
    ),
    # NOTE: 10 ZA members (african-bank, discovery, grindrod, ithala,
    # postbank, sarb, sasfin, tymebank, ubank, zerobank) and modhumoti are
    # intentionally NOT in this list — live desks already exist under
    # legacy-BIC namespaces (bank-afrczajj etc.) consuming the same
    # <slug>-ledger-sync subscriptions. Registry BICs conflict with live env
    # BICs (see RB-RTN-GLOBAL-DESKS-001 flags) — owner decision pending;
    # do not redeploy duplicates.
    dict(
        cluster="eastus",
        name="td-bank-agent-node",
        ns="bank-tdomus33",
        slug="td-bank",
        key="TD_BANK",
        bic="TDOMUS33",
        region="usa",
    ),
]


def ctx(cluster: str) -> str:
    return f"aks-korenet-banks-{cluster}"


def run(
    cmd: List[str], stdin: Optional[str] = None, check: bool = False
) -> subprocess.CompletedProcess:
    if cmd[0] == "az" and sys.platform == "win32":
        cmd = ["cmd", "/c"] + cmd
    return subprocess.run(cmd, input=stdin, capture_output=True, text=True, check=check)


def kubectl(
    cluster: str, *args: str, stdin: Optional[str] = None, ns: Optional[str] = None
) -> subprocess.CompletedProcess:
    cmd = ["kubectl", "--context", ctx(cluster), "--request-timeout=60s"]
    if ns:
        cmd += ["-n", ns]
    return run(cmd + list(args), stdin=stdin)


def namespace_manifest(d: Dict[str, str]) -> Dict[str, Any]:
    return {
        "apiVersion": "v1",
        "kind": "Namespace",
        "metadata": {
            "name": d["ns"],
            "labels": {"korenet.io/bank-namespace": "true"},
        },
    }


def deployment_manifest(d: Dict[str, str]) -> Dict[str, Any]:
    labels = {
        "app": "bank-agent-node",
        "bank": d["slug"],
        "region": d["region"],
    }
    env = [
        {"name": "KORENET_EDGE_NODE_ID", "value": f"agent-{d['slug']}"},
        {"name": "KORENET_EDGE_REGION", "value": d["region"]},
        {"name": "KORENET_BANK_SLUG", "value": d["slug"]},
        {"name": "KORENET_BANK_KEY", "value": d["key"]},
        {"name": "KORENET_BANK_BIC", "value": d["bic"]},
        {"name": "KORENET_BANK_NAME", "value": d["slug"]},
        {"name": "ICI_WEBHOOK_URL", "value": ICI_URL},
        {"name": "UNIVERSAL_SETTLEMENT_URL", "value": US_URL},
        {"name": "BANK_SERVICE_BUS_TOPIC", "value": SB_TOPIC},
        {"name": "BANK_SERVICE_BUS_SUBSCRIPTION", "value": f"{d['slug']}-ledger-sync"},
        {
            "name": "ICI_WEBHOOK_SECRET",
            "valueFrom": {
                "secretKeyRef": {
                    "key": "iciWebhookSecret",
                    "name": "edge-gateway-secrets",
                    "optional": True,
                }
            },
        },
        {
            "name": "EDGE_INSTRUCTION_BUS_URL",
            "valueFrom": {
                "secretKeyRef": {
                    "key": "serviceBusConnection",
                    "name": "edge-gateway-secrets",
                    "optional": True,
                }
            },
        },
    ]
    return {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {
            "name": d["name"],
            "namespace": d["ns"],
            "labels": labels,
        },
        "spec": {
            "replicas": 1,
            "selector": {"matchLabels": labels},
            "template": {
                "metadata": {"labels": labels},
                "spec": {
                    "containers": [
                        {
                            "name": "bank-agent-node",
                            "image": d.get("image", IMAGE),
                            "imagePullPolicy": "IfNotPresent",
                            "env": env,
                            "ports": [
                                {
                                    "containerPort": 8080,
                                    "name": "http",
                                    "protocol": "TCP",
                                }
                            ],
                            "livenessProbe": {
                                "failureThreshold": 3,
                                "httpGet": {
                                    "path": "/health",
                                    "port": "http",
                                    "scheme": "HTTP",
                                },
                                "initialDelaySeconds": 5,
                                "periodSeconds": 30,
                                "successThreshold": 1,
                                "timeoutSeconds": 1,
                            },
                            "readinessProbe": {
                                "failureThreshold": 3,
                                "httpGet": {
                                    "path": "/readyz",
                                    "port": "http",
                                    "scheme": "HTTP",
                                },
                                "initialDelaySeconds": 5,
                                "periodSeconds": 10,
                                "successThreshold": 1,
                                "timeoutSeconds": 1,
                            },
                            "resources": {
                                "limits": {"cpu": "250m", "memory": "192Mi"},
                                "requests": {"cpu": "50m", "memory": "96Mi"},
                            },
                        }
                    ],
                    "imagePullSecrets": [{"name": "acr-pull-secret"}],
                },
            },
        },
    }


def namespace_exists(cluster: str, ns: str) -> bool:
    return kubectl(cluster, "get", "ns", ns).returncode == 0


def secret_exists(cluster: str, ns: str) -> bool:
    return (
        kubectl(cluster, "get", "secret", "edge-gateway-secrets", ns=ns).returncode == 0
    )


def copy_secret(cluster: str, src_ns: str, dst_ns: str) -> bool:
    """Copy edge-gateway-secrets between namespaces on the same cluster.

    Values transit through a JSON pipe only — never printed."""
    get = kubectl(
        cluster, "get", "secret", "edge-gateway-secrets", "-n", src_ns, "-o", "json"
    )
    if get.returncode != 0:
        print(
            f"    !! cannot read source secret in {src_ns}: "
            f"{get.stderr.strip()[:200]}"
        )
        return False
    obj = json.loads(get.stdout)
    obj["metadata"] = {
        "name": "edge-gateway-secrets",
        "namespace": dst_ns,
        "labels": {"korenet.io/bank-namespace": "true"},
    }
    for k in (
        "resourceVersion",
        "uid",
        "creationTimestamp",
        "managedFields",
        "ownerReferences",
        "annotations",
    ):
        obj["metadata"].pop(k, None)
    obj.pop("status", None)
    apply = kubectl(cluster, "apply", "-f", "-", ns=dst_ns, stdin=json.dumps(obj))
    if apply.returncode != 0:
        print(f"    !! secret apply failed: {apply.stderr.strip()[:200]}")
        return False
    return True


def subscription_exists(subscription: str) -> bool:
    proc = run(
        [
            "az",
            "servicebus",
            "topic",
            "subscription",
            "show",
            "--namespace-name",
            SB_NAMESPACE,
            "--resource-group",
            SB_RESOURCE_GROUP,
            "--topic-name",
            SB_TOPIC,
            "-n",
            subscription,
            "--query",
            "status",
            "-o",
            "tsv",
        ]
    )
    return proc.returncode == 0 and proc.stdout.strip() == "Active"


def ensure_subscription(subscription: str, execute: bool) -> str:
    if subscription_exists(subscription):
        return "EXISTS"
    if not execute:
        return "WOULD_CREATE"
    proc = run(
        [
            "az",
            "servicebus",
            "topic",
            "subscription",
            "create",
            "--namespace-name",
            SB_NAMESPACE,
            "--resource-group",
            SB_RESOURCE_GROUP,
            "--topic-name",
            SB_TOPIC,
            "-n",
            subscription,
        ]
    )
    if proc.returncode != 0:
        return f"FAILED: {proc.stderr.strip()[:200]}"
    return "CREATED"


def apply_manifest(cluster: str, obj: Dict[str, Any], execute: bool) -> str:
    if not execute:
        return "WOULD_APPLY"
    proc = kubectl(cluster, "apply", "-f", "-", stdin=json.dumps(obj))
    if proc.returncode != 0:
        return f"FAILED: {proc.stderr.strip()[:200]}"
    return proc.stdout.strip()


def deployment_ready(cluster: str, d: Dict[str, str]) -> str:
    proc = kubectl(
        cluster,
        "get",
        "deploy",
        d["name"],
        "-n",
        d["ns"],
        "-o",
        "jsonpath={.status.readyReplicas}/{.spec.replicas}",
    )
    if proc.returncode != 0:
        return "ABSENT"
    return proc.stdout.strip() or "0/1"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="Report planned actions without changing anything",
    )
    ap.add_argument(
        "--execute",
        action="store_true",
        help="Apply namespaces, secrets, subscriptions, deployments",
    )
    ap.add_argument(
        "--only", nargs="*", default=None, help="Restrict to these bank slugs"
    )
    args = ap.parse_args()
    execute = args.execute and not args.dry_run

    desks = DESKS
    if args.only:
        desks = [d for d in desks if d["slug"] in set(args.only)]
        missing = set(args.only) - {d["slug"] for d in desks}
        if missing:
            print(f"unknown slugs: {sorted(missing)}")
            return 2

    print(f"{'DRY-RUN' if not execute else 'EXECUTE'} — {len(desks)} RTN desks\n")
    results: List[Dict[str, Any]] = []

    # Pass 1: Service Bus subscriptions (cluster-independent)
    subs: Dict[str, str] = {}
    for d in desks:
        sub = f"{d['slug']}-ledger-sync"
        if sub not in subs:
            subs[sub] = ensure_subscription(sub, execute)
            print(f"[sb] {sub}: {subs[sub]}")

    # Pass 2: per-cluster k8s provisioning
    for d in desks:
        cluster = d["cluster"]
        print(f"\n[{cluster}] {d['name']} -> {d['ns']} " f"({d['slug']} / {d['bic']})")
        rec: Dict[str, Any] = {
            "desk": d["name"],
            "cluster": cluster,
            "ns": d["ns"],
            "steps": {},
        }

        if namespace_exists(cluster, d["ns"]):
            rec["steps"]["namespace"] = "EXISTS"
            print("    ns: EXISTS")
        else:
            out = apply_manifest(cluster, namespace_manifest(d), execute)
            rec["steps"]["namespace"] = out
            print(f"    ns: {out}")

        if secret_exists(cluster, d["ns"]):
            rec["steps"]["secret"] = "EXISTS"
            print("    secret: EXISTS")
        else:
            src = SECRET_SOURCE_NS[cluster]
            if execute:
                ok = copy_secret(cluster, src, d["ns"])
                rec["steps"]["secret"] = "COPIED" if ok else "FAILED"
                print(f"    secret: {'COPIED from ' + src if ok else 'FAILED'}")
            else:
                rec["steps"]["secret"] = f"WOULD_COPY from {src}"
                print(f"    secret: WOULD_COPY from {src}")

        out = apply_manifest(cluster, deployment_manifest(d), execute)
        rec["steps"]["deployment"] = out
        print(f"    deploy: {out}")
        results.append(rec)

    if execute:
        print("\nWaiting for rollouts...")
        for d in desks:
            kubectl(
                d["cluster"],
                "rollout",
                "status",
                f"deploy/{d['name']}",
                "-n",
                d["ns"],
                "--timeout=180s",
            )
        print("\n=== readiness ===")
        for d in desks:
            print(
                f"  {d['cluster']:20s} {d['name']:42s} "
                f"{deployment_ready(d['cluster'], d)}"
            )

    out_path = None
    try:
        import pathlib

        ev = pathlib.Path("deployments/sovereign_evidence/rtn_global_desks")
        ev.mkdir(parents=True, exist_ok=True)
        out_path = ev / "rtn_global_desks_result.json"
        out_path.write_text(
            json.dumps(
                {"mode": "EXECUTE" if execute else "DRY_RUN", "desks": results},
                indent=2,
            ),
            encoding="utf-8",
        )
    except OSError:
        pass
    if out_path:
        print(f"\nevidence: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
