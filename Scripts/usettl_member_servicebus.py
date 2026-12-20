#!/usr/bin/env python3
"""USETTL member-bank Service Bus orchestration for korenet-servicebus-premium.

Subcommands
  discover   Read-only. Snapshot rail-events subscriptions/rules (az) and every
             bank-agent consumer (kubectl get deploy) into
             config/usettl/servicebus/rail-events-live-inventory.json.
  plan       Offline. From the inventory + USETTL registry, write
             config/usettl/servicebus/rail-events-subscription-plan.json and the
             IaC infra/bicep/usettl-member-servicebus.bicep (+ parameters).
  apply      Live, dry-run unless --execute. Ensures the usettl-member-events
             topic, creates missing consumer subscriptions, then per
             subscription: create rule bank-scope-<phase>, verify it, and only
             then delete $Default / the previous bank-scope rule.
  check      Offline drift check of plan + Bicep against the inventory.
             --live additionally verifies live rules match the given phase.

Filter phases (per subscription, keys = every consumer's normalised bank key)
  transitional  bankId IN ('K1',...) OR bankId IS NULL
                Messages without a bankId application property still reach
                every subscription, so routing is unchanged until publishers
                set the property.
  strict        bankId IN ('K1',...)
                Only after every rail-events publisher sets bankId. Refused
                without --confirm-publishers-deployed.

Rule safety: the reserved $Default rule is never updated (an in-place PUT on
$Default removes it and leaves the subscription with zero rules, i.e. no
delivery). The new rule is always created and verified before any old rule is
deleted, so every subscription keeps at least one matching rule throughout.
Rules not owned by this tool halt the run untouched.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import re
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "usettl_member_servicebus"
RESOURCE_GROUP = "korenetprod"
NAMESPACE = "korenet-servicebus-premium"
RAIL_TOPIC = "rail-events"
MEMBER_TOPIC = "usettl-member-events"
MEMBER_TOPIC_SUBSCRIPTIONS = ("audit-consumer", "control-plane")
LEDGER_SUFFIX = "-ledger-sync"
DEFAULT_RULE = "$Default"
RULE_PREFIX = "bank-scope"
STAGING_RULE = f"{RULE_PREFIX}-staging"


def scope_rule_name(phase: str) -> str:
    return f"{RULE_PREFIX}-{phase}"


def is_managed_rule(name: str) -> bool:
    return name == DEFAULT_RULE or name.startswith(RULE_PREFIX)


INVENTORY_REL = "config/usettl/servicebus/rail-events-live-inventory.json"
PLAN_REL = "config/usettl/servicebus/rail-events-subscription-plan.json"
BICEP_REL = "infra/bicep/usettl-member-servicebus.bicep"
BICEP_PARAMS_REL = "infra/bicep/usettl-member-servicebus.parameters.json"
REGISTRY_REL = "config/usettl/member-bank-roots.json"
RESULTS_DIR_REL = "artifacts/usettl/servicebus"
KEY_PATTERN = re.compile(r"^[A-Z0-9_]+$")
PHASES = ("transitional", "strict")

# New consumer subscriptions copy the live rail-events fleet convention (uniform
# across all existing <bank>-ledger-sync subscriptions at discovery time).
SB_MAX_TIMESPAN = "P10675199DT2H48M5.4775807S"
NEW_SUBSCRIPTION_PROPERTIES = {
    "lockDuration": "PT1M",
    "maxDeliveryCount": 10,
    "defaultMessageTimeToLive": SB_MAX_TIMESPAN,
    "deadLetteringOnMessageExpiration": False,
    "deadLetteringOnFilterEvaluationExceptions": True,
    "enableBatchedOperations": True,
    "autoDeleteOnIdle": SB_MAX_TIMESPAN,
    "isClientAffine": False,
}
SUBSCRIPTION_PROPERTY_KEYS = (
    "lockDuration",
    "maxDeliveryCount",
    "defaultMessageTimeToLive",
    "deadLetteringOnMessageExpiration",
    "deadLetteringOnFilterEvaluationExceptions",
    "enableBatchedOperations",
    "autoDeleteOnIdle",
    "isClientAffine",
)

Runner = Callable[[list[str]], str]


class ServiceBusPlanError(RuntimeError):
    """Malformed input or a live operation failure. Never swallowed."""


def utc_now() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def log(
    severity: str, message: str, correlation_id: str | None = None, **context: Any
) -> None:
    print(
        json.dumps(
            {
                "timestamp": utc_now(),
                "severity": severity,
                "source": SOURCE,
                "correlationId": correlation_id,
                "message": message,
                "context": context,
            },
            sort_keys=True,
        ),
        file=sys.stderr,
    )


def render(obj: Any) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ServiceBusPlanError(f"cannot load {path}: {exc}") from exc


def normalise_key(raw: str | None) -> str | None:
    """Mirror services/bank-agent-node config: upper(), '-' -> '_'."""
    if raw is None:
        return None
    key = raw.strip().upper().replace("-", "_")
    return key if key and key != "UNKNOWN" else None


def sql_literal(key: str) -> str:
    if not KEY_PATTERN.match(key):
        raise ServiceBusPlanError(f"bank key {key!r} is not a safe filter literal")
    return f"'{key}'"


def filter_expression(keys: list[str], phase: str) -> str:
    if phase not in PHASES:
        raise ServiceBusPlanError(f"unknown phase {phase!r}")
    if not keys:
        raise ServiceBusPlanError("cannot build a filter without bank keys")
    scoped = f"bankId IN ({', '.join(sql_literal(k) for k in sorted(set(keys)))})"
    return f"{scoped} OR bankId IS NULL" if phase == "transitional" else scoped


# ── live runners (read-only for discover) ────────────────────────────────────


def az_runner(args: list[str]) -> str:
    exe = shutil.which("az") or shutil.which("az.cmd")
    if not exe:
        raise ServiceBusPlanError("Azure CLI 'az' not found on PATH")
    try:
        proc = subprocess.run(
            [exe, *args, "-o", "json"], capture_output=True, text=True, timeout=300
        )
    except subprocess.TimeoutExpired as exc:
        # Outcome unknown: halt so the run is re-entered idempotently, never blindly retried.
        raise ServiceBusPlanError(
            f"az {' '.join(args[:6])} timed out after {exc.timeout}s; outcome unknown"
        ) from exc
    if proc.returncode != 0:
        raise ServiceBusPlanError(
            f"az {' '.join(args[:4])} failed: {proc.stderr.strip()[:400]}"
        )
    return proc.stdout


def kubectl_runner(args: list[str]) -> str:
    exe = shutil.which("kubectl")
    if not exe:
        raise ServiceBusPlanError("kubectl not found on PATH")
    try:
        proc = subprocess.run([exe, *args], capture_output=True, text=True, timeout=240)
    except subprocess.TimeoutExpired as exc:
        raise ServiceBusPlanError(
            f"kubectl {' '.join(args[:3])} timed out after {exc.timeout}s"
        ) from exc
    if proc.returncode != 0:
        raise ServiceBusPlanError(
            f"kubectl {' '.join(args[:3])} failed: {proc.stderr.strip()[:400]}"
        )
    return proc.stdout


def sb_base(topic: str) -> list[str]:
    return ["-g", RESOURCE_GROUP, "--namespace-name", NAMESPACE, "--topic-name", topic]


def list_subscriptions(az: Runner, topic: str) -> list[dict[str, Any]]:
    return json.loads(
        az(["servicebus", "topic", "subscription", "list", *sb_base(topic)]) or "[]"
    )


def list_rules(az: Runner, topic: str, subscription: str) -> list[dict[str, Any]]:
    raw = az(
        [
            "servicebus",
            "topic",
            "subscription",
            "rule",
            "list",
            *sb_base(topic),
            "--subscription-name",
            subscription,
        ]
    )
    return [
        {"name": r["name"], "sql": ((r.get("sqlFilter") or {}).get("sqlExpression"))}
        for r in json.loads(raw or "[]")
    ]


def discover_consumers(kubectl: Runner, contexts: list[str]) -> list[dict[str, Any]]:
    consumers: list[dict[str, Any]] = []
    for ctx in contexts:
        items = json.loads(
            kubectl(
                [
                    "--context",
                    ctx,
                    "get",
                    "deploy",
                    "-A",
                    "-o",
                    "json",
                    "--request-timeout=60s",
                ]
            )
        )
        for dep in items.get("items", []):
            for container in dep["spec"]["template"]["spec"].get("containers", []):
                env: dict[str, Any] = {}
                unresolved: list[str] = []
                for e in container.get("env") or []:
                    if "value" in e:
                        env[e["name"]] = e["value"]
                    elif "valueFrom" in e:
                        unresolved.append(e["name"])
                if (
                    "BANK_SERVICE_BUS_SUBSCRIPTION" not in env
                    and "KORENET_BANK_KEY" not in env
                ):
                    continue
                # The node only opens a receiver when EDGE_INSTRUCTION_BUS_URL is set
                # (often via secretKeyRef). envFrom may also supply it, so treat that as
                # a possible consumer rather than silently dropping it.
                bus_configured = (
                    "EDGE_INSTRUCTION_BUS_URL" in env
                    or "EDGE_INSTRUCTION_BUS_URL" in unresolved
                    or bool(container.get("envFrom"))
                )
                if not bus_configured:
                    continue
                topic = env.get("BANK_SERVICE_BUS_TOPIC", RAIL_TOPIC)
                slug = env.get("KORENET_BANK_SLUG", "unknown")
                image = container.get("image", "")
                consumers.append(
                    {
                        "context": ctx,
                        "namespace": dep["metadata"]["namespace"],
                        "deployment": dep["metadata"]["name"],
                        "container": container["name"],
                        "image": image,
                        "consumerKind": (
                            "bank-agent-node"
                            if re.search(r"/bank-agent-node[:@]", image)
                            else "other-image-possible-consumer"
                        ),
                        "replicas": dep["spec"].get("replicas"),
                        "bankSlug": slug,
                        "bankKeyRaw": env.get("KORENET_BANK_KEY"),
                        "bankKeyUnresolved": "KORENET_BANK_KEY" in unresolved,
                        "topic": topic,
                        "subscription": env.get(
                            "BANK_SERVICE_BUS_SUBSCRIPTION", f"{slug}{LEDGER_SUFFIX}"
                        ),
                    }
                )
    return sorted(
        consumers,
        key=lambda c: (
            c["subscription"],
            c["context"],
            c["namespace"],
            c["deployment"],
        ),
    )


def default_contexts(kubectl: Runner) -> list[str]:
    names = kubectl(["config", "get-contexts", "-o", "name"]).split()
    banks = sorted(
        n
        for n in names
        if n.startswith("aks-korenet-banks-") and not n.endswith("-admin")
    )
    return banks + (["akskoreneet"] if "akskoreneet" in names else [])


def arm_rules_fetcher(az: Runner) -> Callable[[str], list[dict[str, Any]]]:
    """Parallel-safe rule reads: one ARM token, then plain HTTPS GETs.

    Concurrent `az` processes contend on the MSAL token-cache lock on Windows.
    The token stays in memory and is never logged or written.
    """
    import urllib.request

    token = json.loads(
        az(
            [
                "account",
                "get-access-token",
                "--resource",
                "https://management.azure.com/",
            ]
        )
    )
    sub_id = json.loads(az(["account", "show"]))["id"]
    base = (
        f"https://management.azure.com/subscriptions/{sub_id}/resourceGroups/{RESOURCE_GROUP}"
        f"/providers/Microsoft.ServiceBus/namespaces/{NAMESPACE}/topics/{RAIL_TOPIC}/subscriptions"
    )

    def fetch(subscription: str) -> list[dict[str, Any]]:
        url = f"{base}/{subscription}/rules?api-version=2022-10-01-preview"
        req = urllib.request.Request(
            url, headers={"Authorization": f"Bearer {token['accessToken']}"}
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except OSError as exc:
            raise ServiceBusPlanError(
                f"ARM rules read failed for {subscription}: {exc}"
            ) from exc
        return [
            {
                "name": r["name"],
                "sql": ((r.get("properties") or {}).get("sqlFilter") or {}).get(
                    "sqlExpression"
                ),
            }
            for r in body.get("value", [])
        ]

    return fetch


def discover(
    root: Path,
    az: Runner,
    kubectl: Runner,
    contexts: list[str] | None,
    fetch_rules: Callable[[str], list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    contexts = contexts or default_contexts(kubectl)
    subs = list_subscriptions(az, RAIL_TOPIC)
    names = sorted(s["name"] for s in subs)
    fetch_rules = fetch_rules or arm_rules_fetcher(az)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        rules = dict(zip(names, pool.map(fetch_rules, names)))
    subscriptions = []
    for s in sorted(subs, key=lambda x: x["name"]):
        subscriptions.append(
            {
                "name": s["name"],
                **{k: s.get(k) for k in SUBSCRIPTION_PROPERTY_KEYS},
                "requiresSession": s.get("requiresSession"),
                "rules": rules[s["name"]],
            }
        )
    inventory = {
        "capturedAtUtc": utc_now(),
        "resourceGroup": RESOURCE_GROUP,
        "namespace": NAMESPACE,
        "topic": RAIL_TOPIC,
        "contexts": contexts,
        "subscriptions": subscriptions,
        "consumers": discover_consumers(kubectl, contexts),
    }
    path = root / INVENTORY_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(inventory), encoding="utf-8", newline="\n")
    return inventory


# ── plan ─────────────────────────────────────────────────────────────────────


def build_plan(inventory: dict[str, Any], registry: dict[str, Any]) -> dict[str, Any]:
    live = {s["name"]: s for s in inventory["subscriptions"]}
    consumers = [c for c in inventory["consumers"] if c["topic"] == RAIL_TOPIC]
    by_sub: dict[str, list[dict[str, Any]]] = {}
    for c in consumers:
        by_sub.setdefault(c["subscription"], []).append(c)

    key_owners: dict[str, set[str]] = {}
    for c in consumers:
        key = normalise_key(c["bankKeyRaw"])
        if key:
            key_owners.setdefault(key, set()).add(c["subscription"])

    entries = []
    for name in sorted(set(live) | set(by_sub)):
        subs_consumers = by_sub.get(name, [])
        keys = sorted(
            {k for k in (normalise_key(c["bankKeyRaw"]) for c in subs_consumers) if k}
        )
        anomalies: list[str] = []
        if any(
            c["bankKeyUnresolved"] or not normalise_key(c["bankKeyRaw"])
            for c in subs_consumers
        ):
            anomalies.append("CONSUMER_BANK_KEY_UNRESOLVED")
        if len(keys) > 1:
            agent_keys = {
                normalise_key(c["bankKeyRaw"])
                for c in subs_consumers
                if c.get("consumerKind") == "bank-agent-node"
            } - {None}
            anomalies.append(
                "COMPETING_BANK_AGENTS_WITH_DIVERGENT_KEYS"
                if len(agent_keys) > 1
                else "COMPETING_CONSUMERS_WITH_DIVERGENT_KEYS_UNCONFIRMED"
            )
        for k in keys:
            if len(key_owners.get(k, ())) > 1:
                anomalies.append(f"BANK_KEY_SHARED_ACROSS_SUBSCRIPTIONS:{k}")
        rules = (live.get(name) or {}).get("rules", [])
        extra_rules = sorted(r["name"] for r in rules if not is_managed_rule(r["name"]))
        if extra_rules:
            anomalies.append("UNMANAGED_RULES_PRESENT")

        if not subs_consumers:
            action = "LEAVE_UNFILTERED_NO_CONSUMER"
        elif "CONSUMER_BANK_KEY_UNRESOLVED" in anomalies or extra_rules:
            action = "LEAVE_UNFILTERED_REVIEW"
        elif name not in live:
            action = "CREATE_AND_FILTER"
        else:
            action = "FILTER"

        entry: dict[str, Any] = {
            "subscription": name,
            "exists": name in live,
            "action": action,
            "bankKeys": keys,
            "consumers": [
                {
                    k: c.get(k)
                    for k in (
                        "context",
                        "namespace",
                        "deployment",
                        "consumerKind",
                        "bankSlug",
                        "bankKeyRaw",
                        "replicas",
                    )
                }
                for c in subs_consumers
            ],
            "anomalies": sorted(set(anomalies)),
            "liveRules": [{"name": r["name"], "sql": r["sql"]} for r in rules],
        }
        if action in ("FILTER", "CREATE_AND_FILTER"):
            entry["filters"] = {
                phase: filter_expression(keys, phase) for phase in PHASES
            }
        entries.append(entry)

    sub_index = {e["subscription"]: e for e in entries}
    members = []
    for m in registry["members"]:
        node_id = m["bankNodeId"]
        own = f"{node_id}{LEDGER_SUFFIX}"
        consumed = sorted(
            {
                c["subscription"]
                for c in consumers
                if c["bankSlug"] == node_id
                or c["deployment"] == f"{node_id}-agent-node"
            }
        )
        aliases = [s for s in consumed if s != own]
        own_entry = sub_index.get(own)
        if own_entry is None:
            status = "NO_SUBSCRIPTION_AND_NO_CONSUMER"
        elif own_entry["exists"]:
            status = "SUBSCRIPTION_LIVE"
        else:
            status = "SUBSCRIPTION_MISSING_CONSUMER_WAITING"
        members.append(
            {
                "bankNodeId": node_id,
                "bic": m["bic"],
                "membership": m["membership"],
                "canonicalSubscription": own,
                "canonicalStatus": status,
                "aliasSubscriptions": aliases,
                "bankKeys": own_entry["bankKeys"] if own_entry else [],
            }
        )

    def tally(rows: list[dict[str, Any]], key: str) -> dict[str, int]:
        out: dict[str, int] = {}
        for r in rows:
            out[r[key]] = out.get(r[key], 0) + 1
        return dict(sorted(out.items()))

    inventory_hash = hashlib.sha256(
        json.dumps(inventory, sort_keys=True).encode()
    ).hexdigest()
    return {
        "planVersion": 1,
        "inventoryRef": {
            "ref": INVENTORY_REL,
            "sha256": inventory_hash,
            "capturedAtUtc": inventory["capturedAtUtc"],
        },
        "namespace": NAMESPACE,
        "topic": RAIL_TOPIC,
        "memberTopic": {
            "name": MEMBER_TOPIC,
            "subscriptions": list(MEMBER_TOPIC_SUBSCRIPTIONS),
        },
        "summary": {
            "subscriptions": len(entries),
            "byAction": tally(entries, "action"),
            "withAnomalies": sum(1 for e in entries if e["anomalies"]),
            "members": len(members),
            "membersByCanonicalStatus": tally(members, "canonicalStatus"),
        },
        "subscriptions": entries,
        "members": members,
    }


def bicep_identifier(name: str) -> str:
    return "sub_" + re.sub(r"[^A-Za-z0-9]", "_", name)


def bicep_string(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def bicep_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    return bicep_string(str(value))


def render_bicep(plan: dict[str, Any], inventory: dict[str, Any]) -> str:
    live = {s["name"]: s for s in inventory["subscriptions"]}
    lines = [
        "// GENERATED by Scripts/usettl_member_servicebus.py plan — do not edit by hand.",
        f"// Source: {INVENTORY_REL} (sha256 {plan['inventoryRef']['sha256']}).",
        "// Declares every rail-events <bank>-ledger-sync consumer subscription with its",
        "// per-bank bank-scope-<phase> SQL rule, plus the usettl-member-events topic.",
        "// ARM incremental deployments cannot delete child rules, and the reserved $Default",
        "// rule must never be PUT (that removes it). Removing $Default / previous-phase",
        "// rules is done only by `usettl_member_servicebus.py apply` after the new rule is verified.",
        "",
        "@description('Service Bus namespace hosting rail-events and usettl-member-events')",
        f"param serviceBusNamespaceName string = '{NAMESPACE}'",
        "",
        "@description('Filter phase: transitional keeps bankId-less messages broadcast; strict requires bankId')",
        "@allowed(['transitional', 'strict'])",
        "param filterPhase string = 'transitional'",
        "",
        "resource serviceBusNamespace 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {",
        "  name: serviceBusNamespaceName",
        "}",
        "",
        "resource railEvents 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' existing = {",
        "  parent: serviceBusNamespace",
        f"  name: '{RAIL_TOPIC}'",
        "}",
        "",
        "resource memberEvents 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {",
        "  parent: serviceBusNamespace",
        f"  name: '{MEMBER_TOPIC}'",
        "  properties: {",
        "    defaultMessageTimeToLive: 'P7D'",
        "    enableBatchedOperations: true",
        "    requiresDuplicateDetection: true",
        "    duplicateDetectionHistoryTimeWindow: 'PT10M'",
        "    maxSizeInMegabytes: 1024",
        "    supportOrdering: true",
        "    enableExpress: false",
        "    enablePartitioning: false",
        f"    autoDeleteOnIdle: '{SB_MAX_TIMESPAN}'",
        "  }",
        "}",
        "",
    ]
    for sub in MEMBER_TOPIC_SUBSCRIPTIONS:
        lines += [
            f"resource {bicep_identifier('member_' + sub)} 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {{",
            "  parent: memberEvents",
            f"  name: '{sub}'",
            "  properties: {",
            "    lockDuration: 'PT1M'",
            "    maxDeliveryCount: 10",
            "    deadLetteringOnMessageExpiration: true",
            f"    defaultMessageTimeToLive: '{SB_MAX_TIMESPAN}'",
            "    enableBatchedOperations: true",
            f"    autoDeleteOnIdle: '{SB_MAX_TIMESPAN}'",
            "    isClientAffine: false",
            "  }",
            "}",
            "",
        ]
    for entry in plan["subscriptions"]:
        if entry["action"] not in ("FILTER", "CREATE_AND_FILTER"):
            continue
        name = entry["subscription"]
        props = live.get(name) or NEW_SUBSCRIPTION_PROPERTIES
        ident = bicep_identifier(name)
        prop_lines = []
        for key in SUBSCRIPTION_PROPERTY_KEYS:
            if props.get(key) is not None:
                prop_lines.append(f"    {key}: {bicep_value(props[key])}")
        lines += [
            f"// keys: {', '.join(entry['bankKeys'])}"
            + (
                f" | anomalies: {', '.join(entry['anomalies'])}"
                if entry["anomalies"]
                else ""
            ),
            f"resource {ident} 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {{",
            "  parent: railEvents",
            f"  name: '{name}'",
            "  properties: {",
            *prop_lines,
            "  }",
            "}",
            "",
            f"resource {ident}_scope 'Microsoft.ServiceBus/namespaces/topics/subscriptions/rules@2022-10-01-preview' = {{",
            f"  parent: {ident}",
            f"  name: '{RULE_PREFIX}-${{filterPhase}}'",
            "  properties: {",
            "    filterType: 'SqlFilter'",
            "    sqlFilter: {",
            f"      sqlExpression: filterPhase == 'strict' ? {bicep_string(entry['filters']['strict'])} : {bicep_string(entry['filters']['transitional'])}",
            "    }",
            "  }",
            "}",
            "",
        ]
    filtered = [
        e["subscription"]
        for e in plan["subscriptions"]
        if e["action"] in ("FILTER", "CREATE_AND_FILTER")
    ]
    lines += [
        "output memberEventsTopic string = memberEvents.name",
        f"output filteredSubscriptionCount int = {len(filtered)}",
        "",
    ]
    return "\n".join(lines)


def render_bicep_params() -> str:
    return render(
        {
            "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
            "contentVersion": "1.0.0.0",
            "parameters": {
                "serviceBusNamespaceName": {"value": NAMESPACE},
                "filterPhase": {"value": "transitional"},
            },
        }
    )


def plan_outputs(root: Path) -> dict[str, str]:
    inventory = load_json(root / INVENTORY_REL)
    registry = load_json(root / REGISTRY_REL)
    plan = build_plan(inventory, registry)
    return {
        PLAN_REL: render(plan),
        BICEP_REL: render_bicep(plan, inventory),
        BICEP_PARAMS_REL: render_bicep_params(),
    }


def write_outputs(root: Path, outputs: dict[str, str]) -> list[str]:
    changed = []
    for rel, content in outputs.items():
        path = root / rel
        if path.is_file() and path.read_text(encoding="utf-8") == content:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
        changed.append(rel)
    return changed


def check_outputs(root: Path, outputs: dict[str, str]) -> list[str]:
    problems = []
    for rel, content in outputs.items():
        path = root / rel
        if not path.is_file():
            problems.append(f"missing: {rel}")
        elif path.read_text(encoding="utf-8") != content:
            problems.append(f"out of date: {rel}")
    return problems


# ── apply ────────────────────────────────────────────────────────────────────


def ensure_member_topic(az: Runner, execute: bool) -> list[dict[str, Any]]:
    steps = []
    topics = json.loads(
        az(
            [
                "servicebus",
                "topic",
                "list",
                "-g",
                RESOURCE_GROUP,
                "--namespace-name",
                NAMESPACE,
                "--query",
                "[].name",
            ]
        )
    )
    if MEMBER_TOPIC not in topics:
        args = [
            "servicebus",
            "topic",
            "create",
            "-g",
            RESOURCE_GROUP,
            "--namespace-name",
            NAMESPACE,
            "-n",
            MEMBER_TOPIC,
            "--default-message-time-to-live",
            "P7D",
            "--enable-duplicate-detection",
            "true",
            "--duplicate-detection-history-time-window",
            "PT10M",
            "--enable-batched-operations",
            "true",
            "--max-size",
            "1024",
        ]
        if execute:
            az(args)
        steps.append({"step": f"create topic {MEMBER_TOPIC}", "executed": execute})
    existing = (
        {s["name"] for s in list_subscriptions(az, MEMBER_TOPIC)}
        if MEMBER_TOPIC in topics
        else set()
    )
    for sub in MEMBER_TOPIC_SUBSCRIPTIONS:
        if sub in existing:
            continue
        args = [
            "servicebus",
            "topic",
            "subscription",
            "create",
            *sb_base(MEMBER_TOPIC),
            "-n",
            sub,
            "--lock-duration",
            "PT1M",
            "--max-delivery-count",
            "10",
            "--enable-dead-lettering-on-message-expiration",
            "true",
        ]
        if execute:
            az(args)
        steps.append(
            {"step": f"create subscription {MEMBER_TOPIC}/{sub}", "executed": execute}
        )
    return steps


def apply_subscription(
    az: Runner, entry: dict[str, Any], phase: str, execute: bool
) -> dict[str, Any]:
    """Create-verify-then-delete. A subscription always keeps >=1 matching rule."""
    name = entry["subscription"]
    expected = entry["filters"][phase]
    target = scope_rule_name(phase)
    result: dict[str, Any] = {
        "subscription": name,
        "phase": phase,
        "rule": target,
        "expected": expected,
        "steps": [],
    }
    rule_args = [*sb_base(RAIL_TOPIC), "--subscription-name", name]

    def rules_now() -> list[dict[str, Any]]:
        return list_rules(az, RAIL_TOPIC, name)

    live_names = (
        {s["name"] for s in list_subscriptions(az, RAIL_TOPIC)}
        if entry["action"] == "CREATE_AND_FILTER"
        else {name}
    )
    created_subscription = False
    if name not in live_names:
        # CLI defaults already equal the remaining fleet convention (unlimited TTL,
        # no dead-letter on expiry, dead-letter on filter exceptions, batched ops).
        args = [
            "servicebus",
            "topic",
            "subscription",
            "create",
            *sb_base(RAIL_TOPIC),
            "-n",
            name,
            "--lock-duration",
            NEW_SUBSCRIPTION_PROPERTIES["lockDuration"],
            "--max-delivery-count",
            str(NEW_SUBSCRIPTION_PROPERTIES["maxDeliveryCount"]),
        ]
        if execute:
            az(args)
            created_subscription = True
        result["steps"].append({"step": "create subscription", "executed": execute})

    if name not in live_names and not execute:
        result["before"] = []
        result["status"] = "WOULD_APPLY"
        result["steps"] += [
            {"step": f"create rule {target}", "executed": False},
            {"step": f"delete rule {DEFAULT_RULE}", "executed": False},
        ]
        return result

    before = rules_now()
    result["before"] = before
    unmanaged = sorted(r["name"] for r in before if not is_managed_rule(r["name"]))
    if unmanaged:
        raise ServiceBusPlanError(
            f"{name}: unmanaged rules present {unmanaged}; left untouched for review"
        )
    existing_target = next((r for r in before if r["name"] == target), None)
    stale = sorted(r["name"] for r in before if r["name"] != target)
    key_change = bool(existing_target and existing_target["sql"] != expected)
    if existing_target and not key_change and not stale:
        result["status"] = "ALREADY_APPLIED"
        return result
    if not execute:
        if key_change:
            result["steps"].append(
                {
                    "step": f"replace {target} via {STAGING_RULE} (key change)",
                    "executed": False,
                }
            )
        elif not existing_target:
            result["steps"].append({"step": f"create rule {target}", "executed": False})
        result["steps"] += [
            {"step": f"delete rule {r}", "executed": False}
            for r in stale
            if r != STAGING_RULE
        ]
        result["status"] = "WOULD_APPLY"
        return result

    def create_rule(rule: str) -> None:
        az(
            [
                "servicebus",
                "topic",
                "subscription",
                "rule",
                "create",
                *rule_args,
                "-n",
                rule,
                "--filter-sql-expression",
                expected,
            ]
        )
        result["steps"].append({"step": f"create rule {rule}", "executed": True})
        verified = next((r for r in rules_now() if r["name"] == rule), None)
        if not verified or verified["sql"] != expected:
            raise ServiceBusPlanError(
                f"{name}: new rule {rule} not verified (got {verified!r}); other rules left in place"
            )

    def delete_rule(rule: str, must_remain: str) -> None:
        az(
            [
                "servicebus",
                "topic",
                "subscription",
                "rule",
                "delete",
                *rule_args,
                "-n",
                rule,
            ]
        )
        result["steps"].append({"step": f"delete rule {rule}", "executed": True})
        remaining = rules_now()
        if not any(
            r["name"] == must_remain and r["sql"] == expected for r in remaining
        ):
            raise ServiceBusPlanError(
                f"{name}: {must_remain} missing after deleting {rule}; remaining {remaining!r}"
            )

    if key_change:
        # Never update in place: stage the new filter, swap the target, then drop the stage.
        if any(r["name"] == STAGING_RULE for r in before):
            az(
                [
                    "servicebus",
                    "topic",
                    "subscription",
                    "rule",
                    "delete",
                    *rule_args,
                    "-n",
                    STAGING_RULE,
                ]
            )
            result["steps"].append(
                {"step": f"delete leftover {STAGING_RULE}", "executed": True}
            )
        create_rule(STAGING_RULE)
        delete_rule(target, STAGING_RULE)
        create_rule(target)
        delete_rule(STAGING_RULE, target)
        stale = [r for r in stale if r != STAGING_RULE]
    elif not existing_target:
        create_rule(target)

    for old in stale:
        delete_rule(old, target)

    after = rules_now()
    result["after"] = after
    if after != [{"name": target, "sql": expected}]:
        raise ServiceBusPlanError(
            f"{name}: final verification failed, live rules {after!r}"
        )
    result["createdSubscription"] = created_subscription
    result["status"] = "APPLIED"
    return result


def apply(
    root: Path,
    az: Runner,
    phase: str,
    execute: bool,
    only: list[str] | None,
    confirm_publishers: bool,
    correlation_id: str,
) -> dict[str, Any]:
    if phase == "strict" and not confirm_publishers:
        raise ServiceBusPlanError(
            "strict phase drops bankId-less messages; refused without --confirm-publishers-deployed"
        )
    plan = load_json(root / PLAN_REL)
    targets = [
        e
        for e in plan["subscriptions"]
        if e["action"] in ("FILTER", "CREATE_AND_FILTER")
    ]
    if only:
        unknown = sorted(set(only) - {e["subscription"] for e in targets})
        if unknown:
            raise ServiceBusPlanError(f"not filterable per plan: {unknown}")
        targets = [e for e in targets if e["subscription"] in set(only)]
    report: dict[str, Any] = {
        "correlationId": correlation_id,
        "startedAtUtc": utc_now(),
        "phase": phase,
        "execute": execute,
        "memberTopic": ensure_member_topic(az, execute),
        "subscriptions": [],
    }
    for entry in targets:
        try:
            report["subscriptions"].append(
                apply_subscription(az, entry, phase, execute)
            )
        except ServiceBusPlanError as exc:
            report["subscriptions"].append(
                {
                    "subscription": entry["subscription"],
                    "status": "FAILED",
                    "error": str(exc),
                }
            )
            report["haltedAt"] = entry["subscription"]
            break
    report["finishedAtUtc"] = utc_now()
    report["byStatus"] = {}
    for s in report["subscriptions"]:
        report["byStatus"][s["status"]] = report["byStatus"].get(s["status"], 0) + 1
    if execute:
        out = root / RESULTS_DIR_REL / f"apply-{phase}-{correlation_id}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render(report), encoding="utf-8", newline="\n")
        report["reportRef"] = out.relative_to(root).as_posix()
    return report


def isolation_targets(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """For each subscription where bank-agent consumers hold different keys, keep the
    key of `<slug>-agent-node` on the canonical subscription and move every other
    key group to its own `<slug>-<key>-ledger-sync` subscription."""
    moves = []
    for entry in plan["subscriptions"]:
        if "COMPETING_BANK_AGENTS_WITH_DIVERGENT_KEYS" not in entry["anomalies"]:
            continue
        name = entry["subscription"]
        slug = name[: -len(LEDGER_SUFFIX)]
        canonical = {
            normalise_key(c["bankKeyRaw"])
            for c in entry["consumers"]
            if c["deployment"] == f"{slug}-agent-node"
        } - {None}
        if len(canonical) != 1:
            raise ServiceBusPlanError(
                f"{name}: cannot determine canonical key from {slug}-agent-node ({canonical})"
            )
        keep = canonical.pop()
        groups: dict[str, list[dict[str, Any]]] = {}
        for c in entry["consumers"]:
            key = normalise_key(c["bankKeyRaw"])
            if key and key != keep:
                groups.setdefault(key, []).append(c)
        for key, consumers in sorted(groups.items()):
            moves.append(
                {
                    "from": name,
                    "keep": keep,
                    "subscription": f"{slug}-{key.lower().replace('_', '-')}{LEDGER_SUFFIX}",
                    "key": key,
                    "consumers": consumers,
                }
            )
    return moves


def isolate(
    root: Path,
    az: Runner,
    kubectl: Runner,
    phase: str,
    execute: bool,
    correlation_id: str,
) -> dict[str, Any]:
    """Create each isolated subscription (with its filter) first, then repoint the
    deployments. The old shared subscription keeps its rule throughout, so no
    message is ever unroutable."""
    plan = load_json(root / PLAN_REL)
    report: dict[str, Any] = {
        "correlationId": correlation_id,
        "startedAtUtc": utc_now(),
        "phase": phase,
        "execute": execute,
        "moves": [],
    }
    for move in isolation_targets(plan):
        rec: dict[str, Any] = {
            k: move[k] for k in ("from", "keep", "subscription", "key")
        }
        entry = {
            "subscription": move["subscription"],
            "action": "CREATE_AND_FILTER",
            "filters": {p: filter_expression([move["key"]], p) for p in PHASES},
        }
        try:
            rec["servicebus"] = apply_subscription(az, entry, phase, execute)
            rec["deployments"] = []
            for c in move["consumers"]:
                ref = f"{c['context']}/{c['namespace']}/{c['deployment']}"
                if execute:
                    base = ["--context", c["context"], "-n", c["namespace"]]
                    kubectl(
                        [
                            *base,
                            "annotate",
                            f"deploy/{c['deployment']}",
                            "--overwrite",
                            f"korenet.io/change-cause=usettl isolate {correlation_id}: "
                            f"{move['from']} -> {move['subscription']} (key {move['key']})",
                        ]
                    )
                    kubectl(
                        [
                            *base,
                            "set",
                            "env",
                            f"deploy/{c['deployment']}",
                            f"BANK_SERVICE_BUS_SUBSCRIPTION={move['subscription']}",
                        ]
                    )
                    kubectl(
                        [
                            *base,
                            "rollout",
                            "status",
                            f"deploy/{c['deployment']}",
                            "--timeout=300s",
                        ]
                    )
                rec["deployments"].append({"deployment": ref, "repointed": execute})
            rec["status"] = "APPLIED" if execute else "WOULD_APPLY"
        except ServiceBusPlanError as exc:
            rec["status"] = "FAILED"
            rec["error"] = str(exc)
            report["moves"].append(rec)
            report["haltedAt"] = move["subscription"]
            break
        report["moves"].append(rec)
    report["finishedAtUtc"] = utc_now()
    if execute:
        out = root / RESULTS_DIR_REL / f"isolate-{phase}-{correlation_id}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render(report), encoding="utf-8", newline="\n")
        report["reportRef"] = out.relative_to(root).as_posix()
    return report


def live_check(root: Path, az: Runner, phase: str) -> list[str]:
    plan = load_json(root / PLAN_REL)
    problems = []
    live = {s["name"] for s in list_subscriptions(az, RAIL_TOPIC)}
    for entry in plan["subscriptions"]:
        if entry["action"] not in ("FILTER", "CREATE_AND_FILTER"):
            continue
        name = entry["subscription"]
        if name not in live:
            problems.append(f"missing live subscription: {name}")
            continue
        rules = list_rules(az, RAIL_TOPIC, name)
        expected = [{"name": scope_rule_name(phase), "sql": entry["filters"][phase]}]
        if rules != expected:
            problems.append(f"{name}: live rules {rules!r}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--root", default=str(ROOT), help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("discover")
    d.add_argument("--context", action="append", dest="contexts")
    sub.add_parser("plan")
    a = sub.add_parser("apply")
    a.add_argument("--phase", choices=PHASES, required=True)
    a.add_argument("--execute", action="store_true")
    a.add_argument("--only", action="append")
    a.add_argument("--confirm-publishers-deployed", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("--live", choices=PHASES)
    i = sub.add_parser("isolate")
    i.add_argument("--phase", choices=PHASES, default="transitional")
    i.add_argument("--execute", action="store_true")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    correlation_id = str(uuid.uuid4())
    try:
        if args.command == "isolate":
            report = isolate(
                root,
                az_runner,
                kubectl_runner,
                args.phase,
                args.execute,
                correlation_id,
            )
            log(
                "HIGH" if report.get("haltedAt") else "INFO",
                "isolate finished",
                correlation_id,
                moves=[
                    (m["from"], m["subscription"], m["status"]) for m in report["moves"]
                ],
                haltedAt=report.get("haltedAt"),
                reportRef=report.get("reportRef"),
            )
            if report.get("haltedAt"):
                return 1
        elif args.command == "discover":
            inv = discover(root, az_runner, kubectl_runner, args.contexts)
            log(
                "INFO",
                "inventory captured",
                correlation_id,
                subscriptions=len(inv["subscriptions"]),
                consumers=len(inv["consumers"]),
            )
        elif args.command == "plan":
            changed = write_outputs(root, plan_outputs(root))
            plan = load_json(root / PLAN_REL)
            log(
                "INFO",
                "plan written",
                correlation_id,
                changed=changed,
                summary=plan["summary"],
            )
        elif args.command == "apply":
            report = apply(
                root,
                az_runner,
                args.phase,
                args.execute,
                args.only,
                args.confirm_publishers_deployed,
                correlation_id,
            )
            severity = "HIGH" if report.get("haltedAt") else "INFO"
            log(
                severity,
                "apply finished",
                correlation_id,
                byStatus=report["byStatus"],
                haltedAt=report.get("haltedAt"),
                reportRef=report.get("reportRef"),
            )
            if report.get("haltedAt"):
                return 1
        elif args.command == "check":
            problems = check_outputs(root, plan_outputs(root))
            if args.live:
                problems += live_check(root, az_runner, args.live)
            if problems:
                log("MEDIUM", "drift detected", correlation_id, problems=problems)
                return 1
            log("INFO", "in sync", correlation_id, live=args.live)
    except ServiceBusPlanError as exc:
        log(
            "HIGH",
            f"{args.command} failed",
            correlation_id,
            topic="korenet-infrastructure-errors",
            error={"code": "USETTL_SERVICEBUS", "message": str(exc)},
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
