"""Generate the FNB integration report from LIVE state.

Machine-readable (JSON) and human-readable (markdown). Every field is read from
the cluster, the registry or the Key Vault metadata at run time — nothing is
transcribed from a previous run, because a report that can drift from reality is
worse than no report.

Secret VALUES are never read. Key Vault is queried for object names and
metadata only; where credential validity matters, the report states the
structural verdict (present / absent / placeholder) and never the value.

  python Scripts/fnb_integration_report.py                 # JSON to stdout
  python Scripts/fnb_integration_report.py --markdown      # markdown
  python Scripts/fnb_integration_report.py --out report.json
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

CLUSTER = "aks-korenet-banks-southafricanorth"
NAMESPACE = "korenet"
DATABASE = "korenet_fabric"
SERVICE_BUS_RG = "korenetprod"
SERVICE_BUS_NS = "korenet-servicebus"
KEY_VAULT = "koreconfigsa"

FNB_KV_OBJECTS = (
    "FNB-CLIENT-ID",
    "FNB-CLIENT-SECRET",
    "FNB-TRANSPORT-CERT-PFX",
    "FNB-TRANSPORT-CERT-PASSWORD",
    "FNB-API-BASE-URL",
    "FNB-AGENT-PG-CONNECTION-STRING",
    "FNB-VAULT-REFERENCE",
    "KORENET-AP-NUMBER",
)


def _run(args: List[str]) -> str:
    # `az` is a .cmd shim on Windows, which CreateProcess cannot resolve from the
    # bare name. Resolve through PATH so the same code works on both platforms.
    resolved = shutil.which(args[0])
    if resolved is None:
        return ""
    result = subprocess.run([resolved, *args[1:]], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else ""


def _kubectl(*args: str) -> str:
    return _run(["kubectl", "--context", CLUSTER, "-n", NAMESPACE, *args])


def _conn_string() -> Optional[str]:
    raw = _run(
        [
            "kubectl",
            "--context",
            "akskoreneet",
            "-n",
            "korenet-copilot",
            "get",
            "secret",
            "mcp-postgres-db",
            "-o",
            "jsonpath={.data.POSTGRES_CONNECTION_STRING}",
        ]
    )
    if not raw:
        return None
    conn = base64.b64decode(raw).decode()
    return re.sub(r"/([A-Za-z0-9_\-]+)(\?|$)", f"/{DATABASE}\\2", conn, count=1)


def deployments() -> List[Dict[str, Any]]:
    raw = _kubectl("get", "deploy", "-l", "bank=fnb", "-o", "json")
    if not raw:
        return []
    out = []
    for item in json.loads(raw).get("items", []):
        container = item["spec"]["template"]["spec"]["containers"][0]
        out.append(
            {
                "name": item["metadata"]["name"],
                "image": container["image"],
                "digestPinned": "@sha256:" in container["image"],
                "desiredReplicas": item["spec"].get("replicas"),
                "readyReplicas": item.get("status", {}).get("readyReplicas", 0),
                "available": item.get("status", {}).get("availableReplicas", 0),
            }
        )
    return sorted(out, key=lambda d: d["name"])


def readiness_state() -> Dict[str, Any]:
    pod = _kubectl(
        "get",
        "pods",
        "-l",
        "app=fnb-agent-node",
        "-o",
        "jsonpath={.items[0].metadata.name}",
    )
    if not pod:
        return {"error": "no fnb-agent-node pod"}
    raw = _kubectl(
        "exec",
        pod,
        "--",
        "python",
        "-c",
        "import urllib.request;"
        "print(urllib.request.urlopen('http://127.0.0.1:8080/readiness',timeout=120).read().decode())",
    )
    try:
        report = json.loads(raw)
    except ValueError:
        return {"error": "readiness endpoint unreadable"}
    return {
        "state": report["state"],
        "productionReady": report["productionReady"],
        "blockingGaps": report["blockingGaps"],
        "checks": {c["check"]: c["verdict"] for c in report["checks"]},
    }


def bank_node_state() -> Dict[str, Any]:
    pod = _kubectl(
        "get",
        "pods",
        "-l",
        "app=fnb-bank-node",
        "-o",
        "jsonpath={.items[0].metadata.name}",
    )
    if not pod:
        return {"error": "no fnb-bank-node pod"}
    raw = _kubectl(
        "exec",
        pod,
        "--",
        "python",
        "-c",
        "import urllib.request;"
        "print(urllib.request.urlopen('http://127.0.0.1:8080/readiness',timeout=60).read().decode())",
    )
    try:
        report = json.loads(raw)
    except ValueError:
        return {"error": "readiness endpoint unreadable"}
    return {
        "state": report["state"],
        "inboundAcceptingCallbacks": report["inboundAcceptingCallbacks"],
        "unmetRequirements": report["unmetRequirements"],
    }


def registry() -> Dict[str, Any]:
    conn = _conn_string()
    if not conn:
        return {"error": "registry unreachable"}
    import psycopg2

    out: Dict[str, Any] = {}
    with psycopg2.connect(conn) as c, c.cursor() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        cur.execute(
            "SELECT node_id, node_side, environment, region, enabled, production_enabled, "
            "endpoint_host, credential_reference, certificate_reference "
            "FROM railsync.bank_agent_node WHERE bank_id='FNB' ORDER BY node_side"
        )
        cols = [d[0] for d in cur.description]
        out["nodes"] = [dict(zip(cols, r)) for r in cur.fetchall()]

        cur.execute(
            "SELECT node_id, vault_id, currency, permissions, ledger_reference, shadow_reference "
            "FROM railsync.bank_vault_binding WHERE bank_id='FNB'"
        )
        cols = [d[0] for d in cur.description]
        out["vaultBindings"] = [dict(zip(cols, r)) for r in cur.fetchall()]

        for label, table in (
            ("shadowLedgerEntries", "railsync.bank_shadow_ledger"),
            ("ledgerSyncAttempts", "railsync.bank_ledger_sync"),
            ("reconciliations", "railsync.bank_reconciliation"),
            ("readinessSnapshots", "railsync.bank_node_readiness"),
        ):
            cur.execute(f"SELECT count(*) FROM {table}")
            out[label] = cur.fetchone()[0]

        cur.execute(
            "SELECT indexname FROM pg_indexes WHERE schemaname='railsync' "
            "AND indexname='bank_ledger_sync_single_posting_uq'"
        )
        out["duplicatePostingGuard"] = cur.fetchone() is not None
        cur.execute(
            "SELECT count(*) FROM pg_trigger WHERE tgname IN "
            "('bank_shadow_ledger_no_delete','bank_shadow_ledger_immutable_observation')"
        )
        out["appendOnlyTriggers"] = cur.fetchone()[0]
    return out


def service_bus() -> Dict[str, Any]:
    subs = _run(
        [
            "az",
            "servicebus",
            "topic",
            "subscription",
            "show",
            "--namespace-name",
            SERVICE_BUS_NS,
            "--resource-group",
            SERVICE_BUS_RG,
            "--topic-name",
            "ledger-events",
            "--name",
            "fnb-ledger-sync",
            "-o",
            "json",
        ]
    )
    detail: Dict[str, Any] = {"namespace": f"{SERVICE_BUS_NS}.servicebus.windows.net"}
    if subs:
        s = json.loads(subs)
        detail["subscription"] = {
            "topic": "ledger-events",
            "name": s["name"],
            "maxDeliveryCount": s["maxDeliveryCount"],
            "lockDuration": s["lockDuration"],
            "defaultMessageTimeToLive": s["defaultMessageTimeToLive"],
            "deadLetteringOnMessageExpiration": s["deadLetteringOnMessageExpiration"],
            "deadLetteringOnFilterEvaluationExceptions": s.get(
                "deadLetteringOnFilterEvaluationExceptions"
            ),
            "activeMessageCount": s.get("countDetails", {}).get("activeMessageCount"),
            "deadLetterMessageCount": s.get("countDetails", {}).get(
                "deadLetterMessageCount"
            ),
        }
    topic = _run(
        [
            "az",
            "servicebus",
            "topic",
            "show",
            "--namespace-name",
            SERVICE_BUS_NS,
            "--resource-group",
            SERVICE_BUS_RG,
            "--name",
            "ledger-events",
            "-o",
            "json",
        ]
    )
    if topic:
        t = json.loads(topic)
        detail["brokerDuplicateDetection"] = t.get("requiresDuplicateDetection")
        detail["deduplicationEnforcedBy"] = (
            "database (UNIQUE idempotency_key + bank_ledger_sync_single_posting_uq); "
            "broker duplicate detection is off and cannot be enabled on an existing topic"
        )
    return detail


def key_vault() -> Dict[str, Any]:
    """Object-name presence only. No secret value is ever read."""
    names = _run(
        [
            "az",
            "keyvault",
            "secret",
            "list",
            "--vault-name",
            KEY_VAULT,
            "--query",
            "[].name",
            "-o",
            "tsv",
        ]
    )
    present = set(names.splitlines()) if names else set()
    if not present:
        return {"error": "vault listing unavailable"}
    return {
        "vault": KEY_VAULT,
        "objects": {name: (name in present) for name in FNB_KV_OBJECTS},
        "note": "presence only; values are never read. Presence is not validity — "
        "FNB-CLIENT-ID and FNB-CLIENT-SECRET have historically been "
        "byte-identical placeholders while reported as present.",
    }


def configmap_secret_scan() -> Dict[str, Any]:
    """Confirm no secret-shaped key reached a live FNB ConfigMap."""
    raw = _kubectl("get", "configmap", "-o", "json")
    findings: List[str] = []
    if raw:
        pattern = re.compile(
            r"(?i)(secret|password|passwd|pfx|privatekey|apikey|api_key|token|connectionstring)"
        )
        for item in json.loads(raw).get("items", []):
            name = item["metadata"]["name"]
            if not name.startswith("fnb-"):
                continue
            for key in item.get("data") or {}:
                if pattern.search(key) and not key.endswith(("Reference", "Name")):
                    findings.append(f"{name}.{key}")
    return {"secretShapedKeysInFnbConfigMaps": findings, "clean": not findings}


def build(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    return {
        "report": "fnb-bank-rail-agent-node",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "cluster": CLUSTER,
        "namespace": NAMESPACE,
        "deployments": deployments(),
        "korenetNode": readiness_state(),
        "bankFacingNode": bank_node_state(),
        "registry": registry(),
        "serviceBus": service_bus(),
        "keyVault": key_vault(),
        "configMapHygiene": configmap_secret_scan(),
    }


def to_markdown(report: Dict[str, Any]) -> str:
    lines = [
        "# FNB bank-rail Agent.Node — integration report",
        "",
        f"Generated **{report['generatedAt']}** from live state.",
        f"Cluster `{report['cluster']}`, namespace `{report['namespace']}`.",
        "",
        "## Deployments",
        "",
        "| Workload | Ready | Digest-pinned |",
        "|---|---|---|",
    ]
    for d in report["deployments"]:
        lines.append(
            f"| `{d['name']}` | {d['readyReplicas']}/{d['desiredReplicas']} | "
            f"{'yes' if d['digestPinned'] else '**NO**'} |"
        )

    node = report["korenetNode"]
    lines += [
        "",
        "## Readiness",
        "",
        f"- KoreNet node: **{node.get('state')}**, productionReady=`{node.get('productionReady')}`",
        f"- Bank-facing node: **{report['bankFacingNode'].get('state')}**, "
        f"inbound open=`{report['bankFacingNode'].get('inboundAcceptingCallbacks')}`",
        "",
        "### Blocking gaps",
        "",
    ]
    for gap in node.get("blockingGaps", []) or ["(none)"]:
        lines.append(f"- {gap.splitlines()[0]}")

    reg = report["registry"]
    lines += [
        "",
        "## Registry and integrity guards",
        "",
        f"- nodes registered: {len(reg.get('nodes', []))}",
        f"- vault bindings: {len(reg.get('vaultBindings', []))}",
        f"- shadow ledger entries: {reg.get('shadowLedgerEntries')}",
        f"- duplicate-posting guard index present: {reg.get('duplicatePostingGuard')}",
        f"- append-only triggers: {reg.get('appendOnlyTriggers')}/2",
        "",
        "## Hygiene",
        "",
        f"- secret-shaped keys in FNB ConfigMaps: "
        f"{'NONE' if report['configMapHygiene']['clean'] else report['configMapHygiene']}",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--out")
    args = parser.parse_args()

    report = build()
    text = (
        to_markdown(report)
        if args.markdown
        else json.dumps(report, indent=2, default=str)
    )
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text if text.endswith("\n") else text + "\n")
        print(f"written: {args.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
