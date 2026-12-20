#!/usr/bin/env python3
"""Build the QSM global bank handoff matrix from repository evidence.

Inputs are declarative routing/deployment artifacts only:
- Infrastructure/edge-nodes/configs/*.yaml
- deploy/k8s/**/*-agent-node.yaml

The generated matrix contains no credentials, workload-identity ids, tokens,
or secret references. It is routing metadata for the QSM relay, not execution
authority.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List

import yaml

SCHEMA = "korenet.qsm-handoff-matrix.v1"
VERSION = "1.1.0"

AFRICA_SOUTH = {"ZA", "SZ", "LS", "NA", "BW", "ZM", "ZW", "MW", "MZ", "AO"}
AFRICA_EAST = {"UG", "KE", "TZ", "RW", "BI", "ET", "SO", "SS", "DJ", "ER"}
AFRICA_WEST = {
    "NG",
    "GH",
    "CI",
    "SN",
    "ML",
    "BF",
    "NE",
    "TG",
    "BJ",
    "GN",
    "SL",
    "LR",
    "GM",
    "GW",
    "CV",
    "MR",
}
AFRICA_NORTH = {"MA", "DZ", "TN", "LY", "EG", "SD"}
AMERICAS_NORTH = {"US", "CA", "MX"}
AMERICAS_CENTRAL = {
    "AG",
    "BS",
    "BB",
    "BZ",
    "CR",
    "CU",
    "DO",
    "GT",
    "HN",
    "JM",
    "KN",
    "KY",
    "NI",
    "PA",
    "PR",
    "SV",
    "TT",
}
ASIA_EAST = {"JP", "CN", "HK", "KR", "TW", "MO", "MN"}
ASIA_SOUTHEAST = {"PH", "SG", "MY", "TH", "VN", "ID", "KH", "LA", "MM", "BN", "TL"}
ASIA_SOUTH = {"IN", "PK", "BD", "LK", "NP", "BT", "MV"}
ASIA_CENTRAL = {"KZ", "KG", "TJ", "TM", "UZ"}
EUROPE_WEST = {
    "GB",
    "IE",
    "FR",
    "BE",
    "NL",
    "LU",
    "MC",
    "AD",
    "PT",
    "ES",
    "CH",
    "LI",
    "AT",
    "DE",
}
EUROPE_NORTH = {"SE", "NO", "DK", "FI", "IS", "EE", "LV", "LT"}
EUROPE_EAST = {
    "SK",
    "CZ",
    "PL",
    "HU",
    "RO",
    "BG",
    "SI",
    "HR",
    "RS",
    "BA",
    "ME",
    "MK",
    "AL",
    "UA",
    "MD",
    "BY",
}
EUROPE_SOUTH = {"IT", "MT", "GR", "CY", "SM", "VA"}
MIDDLE_EAST = {"AE", "BH", "SA", "QA", "KW", "OM", "JO", "IL", "LB", "IQ", "TR", "YE"}
OCEANIA = {"AU", "NZ", "FJ", "PG", "WS", "TO", "VU", "SB", "NC", "PF"}
RUSSIA_CIS = {"RU", "AM", "AZ", "GE"}

REGION_HUBS = {
    "AFRICA_EAST": "qsm-relay-southafricanorth",
    "AFRICA_NORTH": "qsm-relay-southafricanorth",
    "AFRICA_OTHER": "qsm-relay-southafricanorth",
    "AFRICA_SOUTH": "qsm-relay-southafricanorth",
    "AFRICA_WEST": "qsm-relay-southafricanorth",
    "AMERICAS_CENTRAL": "qsm-relay-eastus",
    "AMERICAS_NORTH": "qsm-relay-eastus",
    "AMERICAS_SOUTH": "qsm-relay-eastus",
    "ASIA_CENTRAL": "qsm-relay-southeastasia",
    "ASIA_EAST": "qsm-relay-eastasia",
    "ASIA_SOUTH": "qsm-relay-southeastasia",
    "ASIA_SOUTHEAST": "qsm-relay-southeastasia",
    "EUROPE_EAST": "qsm-relay-westeurope",
    "EUROPE_NORTH": "qsm-relay-westeurope",
    "EUROPE_SOUTH": "qsm-relay-westeurope",
    "EUROPE_WEST": "qsm-relay-westeurope",
    "MIDDLE_EAST": "qsm-relay-westeurope",
    "OCEANIA": "qsm-relay-australiaeast",
    "OTHER": "qsm-relay-southafricanorth",
    "RUSSIA_CIS": "qsm-relay-westeurope",
}


def region_for_bic(bic: str) -> str:
    country = bic[4:6].upper() if len(bic) >= 6 else ""
    if country in AFRICA_SOUTH:
        return "AFRICA_SOUTH"
    if country in AFRICA_EAST:
        return "AFRICA_EAST"
    if country in AFRICA_WEST:
        return "AFRICA_WEST"
    if country in AFRICA_NORTH:
        return "AFRICA_NORTH"
    if country in AMERICAS_NORTH:
        return "AMERICAS_NORTH"
    if country in AMERICAS_CENTRAL:
        return "AMERICAS_CENTRAL"
    if country in {
        "AR",
        "BO",
        "BR",
        "CL",
        "CO",
        "EC",
        "GY",
        "PE",
        "PY",
        "SR",
        "UY",
        "VE",
    }:
        return "AMERICAS_SOUTH"
    if country in ASIA_EAST:
        return "ASIA_EAST"
    if country in ASIA_SOUTHEAST:
        return "ASIA_SOUTHEAST"
    if country in ASIA_SOUTH:
        return "ASIA_SOUTH"
    if country in ASIA_CENTRAL:
        return "ASIA_CENTRAL"
    if country in EUROPE_WEST:
        return "EUROPE_WEST"
    if country in EUROPE_NORTH:
        return "EUROPE_NORTH"
    if country in EUROPE_EAST:
        return "EUROPE_EAST"
    if country in EUROPE_SOUTH:
        return "EUROPE_SOUTH"
    if country in MIDDLE_EAST:
        return "MIDDLE_EAST"
    if country in OCEANIA:
        return "OCEANIA"
    if country in RUSSIA_CIS:
        return "RUSSIA_CIS"
    return "OTHER"


def slugify(value: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return re.sub(r"-+", "-", value)


def host_slug(host: str) -> str:
    return host.split(".edge.korenet.cloud", 1)[0].strip().lower()


def first_host(ingress: Dict[str, Any]) -> str:
    for item in ingress.get("hosts") or []:
        host = str(item.get("host") or "").strip()
        if host:
            return host
    for item in ingress.get("tls") or []:
        for host in item.get("hosts") or []:
            if host:
                return str(host).strip()
    return ""


def merge_corridors(
    first: List[Dict[str, Any]], second: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    merged: Dict[str, Dict[str, Any]] = {}
    for corridor in list(first or []) + list(second or []):
        if not isinstance(corridor, dict):
            continue
        key = str(corridor.get("currency") or "*").upper()
        if key not in merged:
            merged[key] = dict(corridor)
            merged[key]["rails"] = list(dict.fromkeys(corridor.get("rails") or []))
            continue
        current = merged[key]
        current["rails"] = list(
            dict.fromkeys(
                list(current.get("rails") or []) + list(corridor.get("rails") or [])
            )
        )
        for field, value in corridor.items():
            if field not in current or current.get(field) in (None, "", [], {}):
                current[field] = value
    return [merged[key] for key in sorted(merged)]


def merge_bank(target: Dict[str, Any], source: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(target)
    for key, value in source.items():
        if key == "peerPatterns":
            merged[key] = list(dict.fromkeys(list(target.get(key, [])) + list(value)))
        elif key == "corridors":
            merged[key] = merge_corridors(target.get(key, []), value)
        elif key == "sourceEvidence":
            merged[key] = list(dict.fromkeys(list(target.get(key, [])) + list(value)))
        elif key not in merged or merged.get(key) in (None, "", [], {}):
            merged[key] = value
    if "ingressEnabled" in target or "ingressEnabled" in source:
        merged["ingressEnabled"] = bool(target.get("ingressEnabled")) or bool(
            source.get("ingressEnabled")
        )
    state_priority = {"registered": 1, "degraded": 2, "active": 3}
    target_state = str(target.get("handoffState") or "registered").lower()
    source_state = str(source.get("handoffState") or "registered").lower()
    if state_priority.get(source_state, 0) > state_priority.get(target_state, 0):
        merged["handoffState"] = source_state
    target_slug = str(target.get("slug") or "").lower()
    source_slug = str(source.get("slug") or "").lower()
    if target_slug and source_slug and target_slug != source_slug:
        aliases = list(merged.get("slugAliases") or [])
        if source_slug not in aliases:
            aliases.append(source_slug)
        merged["slugAliases"] = aliases
    return merged


def corridor_from_routing(
    routing: Dict[str, Any], tx: Dict[str, Any]
) -> List[Dict[str, Any]]:
    currency = str(routing.get("defaultSettlementCurrency") or "").upper()
    rails = [str(r).upper() for r in routing.get("rails") or [] if str(r).strip()]
    if not rails and tx.get("swiftEnabled") is True:
        rails = ["SWIFT"]
    corridor: Dict[str, Any] = {
        "rails": rails,
        "handoffMode": "edge-envelope",
        "maxIntermediaryHops": routing.get("maxIntermediaryHops", 3),
        "enforceJurisdictionRouting": bool(
            routing.get("enforceJurisdictionRouting", True)
        ),
    }
    if currency:
        corridor["currency"] = currency
    return [corridor] if rails or currency else []


def load_edge_configs(root: Path) -> Dict[str, Dict[str, Any]]:
    banks: Dict[str, Dict[str, Any]] = {}
    compliance_nodes: Dict[str, Dict[str, Any]] = {}
    compliance_path = (
        root / "Infrastructure/edge-nodes/configs/uganda_compliance_routes.yaml"
    )
    if compliance_path.exists():
        compliance_data = (
            yaml.safe_load(compliance_path.read_text(encoding="utf-8")) or {}
        )
        for node in compliance_data.get("edgeNodes") or []:
            bic = str(node.get("bic") or "").upper()
            if bic:
                compliance_nodes[bic] = dict(node)
    for path in sorted((root / "Infrastructure/edge-nodes/configs").glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        rel = path.relative_to(root).as_posix()
        if path.name == "uganda_compliance_routes.yaml":
            for node in data.get("edgeNodes") or []:
                bic = str(node.get("bic") or "").upper()
                if bic:
                    compliance_nodes[bic] = dict(node)
            continue
        bank = data.get("bank") or {}
        bic = str(bank.get("swiftBic") or "").upper()
        if not bic:
            continue
        ingress = data.get("ingress") or {}
        host = first_host(ingress)
        slug = str(
            bank.get("slug")
            or (
                host_slug(host) if host else slugify(str(bank.get("code") or path.stem))
            )
        )
        routing = data.get("edgeNode", {}).get("routing") or {}
        tx = data.get("edgeNode", {}).get("transactionRelay") or {}
        compliance_node = compliance_nodes.get(bic, {})
        if compliance_node.get("hostname"):
            host = str(compliance_node["hostname"])
        live_status = str(compliance_node.get("status") or "").upper()
        ingress_enabled = bool(host) and (
            ingress.get("enabled") is True or live_status == "LIVE"
        )
        if live_status == "LIVE" or ingress_enabled:
            state = "active"
        elif host:
            state = "degraded"
        else:
            state = "registered"
        entry = {
            "bankKey": str(
                bank.get("code") or compliance_node.get("bankKey") or slug
            ).upper(),
            "bankName": str(bank.get("name") or bank.get("code") or slug),
            "bic": bic,
            "slug": slug,
            "region": region_for_bic(bic),
            "tier": str(bank.get("tier") or compliance_node.get("tier") or "standard"),
            "handoffState": state,
            "ingressEnabled": ingress_enabled,
            "peerPatterns": [f"https://{host}"] if ingress_enabled else [],
            "corridors": corridor_from_routing(routing, tx),
            "sourceEvidence": [rel],
        }
        if compliance_node:
            entry["sourceEvidence"].append(
                "Infrastructure/edge-nodes/configs/uganda_compliance_routes.yaml"
            )
        banks[bic] = merge_bank(banks.get(bic, {}), entry)
    # Some Uganda edge nodes are declared only in the compliance matrix.
    for bic, node in compliance_nodes.items():
        if bic in banks:
            continue
        host = str(node.get("hostname") or "")
        slug = host_slug(host) if host else slugify(str(node.get("bankKey") or bic))
        banks[bic] = {
            "bankKey": str(node.get("bankKey") or slug).upper(),
            "bankName": str(node.get("bankKey") or slug).replace("_", " ").title(),
            "bic": bic,
            "slug": slug,
            "region": region_for_bic(bic),
            "tier": str(node.get("tier") or "standard"),
            "handoffState": (
                "active"
                if str(node.get("status") or "").upper() == "LIVE"
                else "registered"
            ),
            "ingressEnabled": bool(host),
            "peerPatterns": [f"https://{host}"] if host else [],
            "corridors": [
                {
                    "currency": "UGX",
                    "rails": ["UNISS", "RTGS", "SWIFT"],
                    "handoffMode": "edge-envelope",
                }
            ],
            "sourceEvidence": [
                "Infrastructure/edge-nodes/configs/uganda_compliance_routes.yaml"
            ],
        }
    return banks


def env_map(container: Dict[str, Any]) -> Dict[str, str]:
    out = {}
    for item in container.get("env") or []:
        if "name" in item and "value" in item:
            out[str(item["name"])] = str(item["value"])
    return out


def load_agent_node_deployments(root: Path) -> Dict[str, Dict[str, Any]]:
    banks: Dict[str, Dict[str, Any]] = {}
    for path in sorted((root / "deploy/k8s").glob("**/*-agent-node.yaml")):
        docs = [
            d
            for d in yaml.safe_load_all(path.read_text(encoding="utf-8"))
            if isinstance(d, dict)
        ]
        env: Dict[str, str] = {}
        service_name = ""
        service_namespace = ""
        service_port = 0
        for doc in docs:
            if doc.get("kind") == "Deployment":
                containers = (
                    ((doc.get("spec") or {}).get("template") or {}).get("spec") or {}
                ).get("containers") or []
                if containers:
                    env = env_map(containers[0])
            elif doc.get("kind") == "Service":
                meta = doc.get("metadata") or {}
                service_name = str(meta.get("name") or "")
                service_namespace = str(meta.get("namespace") or "default")
                ports = (doc.get("spec") or {}).get("ports") or []
                if ports:
                    service_port = int(ports[0].get("port") or 0)
        bic = env.get("KORENET_BANK_BIC", "").upper()
        slug = env.get("KORENET_BANK_SLUG", "").lower()
        if not bic or not slug:
            continue
        rel = path.relative_to(root).as_posix()
        peer = ""
        if service_name and service_port:
            port = "" if service_port == 80 else f":{service_port}"
            peer = f"http://{service_name}.{service_namespace}.svc.cluster.local{port}"
        banks[bic] = {
            "bankKey": env.get("KORENET_BANK_KEY", slug).upper(),
            "bankName": env.get("KORENET_BANK_NAME", slug),
            "bic": bic,
            "slug": slug,
            "region": region_for_bic(bic),
            "tier": "standard",
            "handoffState": "active" if peer else "registered",
            "ingressEnabled": False,
            "peerPatterns": [peer] if peer else [],
            "corridors": [],
            "sourceEvidence": [rel],
        }
    return banks


def load_desired_state_desks(root: Path) -> Dict[str, Dict[str, Any]]:
    """Read global RTN desk desired-state manifests.

    These manifests prove that a bank desk exists in a regional cluster, but
    they do not by themselves prove a QSM-reachable ingress/service. They are
    therefore registered routing evidence, not active handoff authorization.
    """
    banks: Dict[str, Dict[str, Any]] = {}
    for path in sorted((root / "config/desired-state").glob("cluster-*.banks.json")):
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        cluster = str(document.get("ScopeKey") or path.stem.replace(".banks", ""))
        rel = path.relative_to(root).as_posix()
        for component in document.get("Components") or []:
            if component.get("Kind") != "Deployment":
                continue
            name = str(component.get("Name") or "")
            if not name.endswith("-agent-node"):
                continue
            namespace = str(component.get("Namespace") or "")
            match = re.fullmatch(r"bank-([a-z0-9]{8}(?:[a-z0-9]{3})?)", namespace)
            if not match:
                continue
            bic = match.group(1).upper()
            slug = name[: -len("-agent-node")]
            baseline = component.get("Baseline") or {}
            banks[bic] = {
                "bankKey": slug.upper().replace("-", "_"),
                "bankName": slug.replace("-", " ").title(),
                "bic": bic,
                "slug": slug,
                "region": region_for_bic(bic),
                "tier": "standard",
                "handoffState": "registered",
                "ingressEnabled": False,
                "peerPatterns": [],
                "corridors": [],
                "deskState": (
                    "desired-state-live"
                    if component.get("Required")
                    else "desired-state"
                ),
                "deskCluster": cluster,
                "deskNamespace": namespace,
                "edgePresence": str(baseline.get("edgeDeployment") or "unknown"),
                "sourceEvidence": [rel],
            }
    return banks


def load_regional_edge_routes(root: Path) -> Dict[str, Dict[str, Any]]:
    """Read corridor metadata from the regional edge mesh.

    Regional edge nodes are corridor-ingress evidence. They are not treated as
    edge-to-edge envelope targets unless a separate ingress/service exists,
    because their nginx configuration proxies to the central API rather than
    terminating bank-agent edge envelopes itself.
    """
    path = root / "config/edge-routing/regional-edge-routes.json"
    if not path.exists():
        return {}
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    routes = document.get("routes") or []
    banks: Dict[str, Dict[str, Any]] = {}
    rel = path.relative_to(root).as_posix()
    for node in document.get("nodes") or []:
        bic = str(node.get("bic") or "").upper()
        slug = str(node.get("koreNetBankSlug") or "").lower()
        if not bic or not slug:
            continue
        edge_id = str(node.get("edgeId") or "")
        all_rails = set()
        currency_rails: Dict[str, set] = {}
        for route in routes:
            if edge_id not in (route.get("from"), route.get("to")):
                continue
            route_bic = str(route.get("bic") or "").upper()
            if route_bic and route_bic != bic:
                continue
            rail = str(route.get("rail") or "").upper()
            if not rail:
                continue
            currency = str(route.get("currency") or "").upper()
            if currency:
                currency_rails.setdefault(currency, set()).add(rail)
            else:
                all_rails.add(rail)
        if not all_rails and not currency_rails and node.get("rtgs"):
            all_rails.add(str(node["rtgs"]).upper())
        currencies = [str(c).upper() for c in node.get("currencies") or []]
        if not currencies and node.get("currency"):
            currencies = [str(node["currency"]).upper()]
        corridors = [
            {
                "currency": currency,
                "rails": sorted(all_rails | currency_rails.get(currency, set())),
                "handoffMode": "regional-corridor-ingress",
            }
            for currency in currencies
        ]
        banks[bic] = {
            "bankKey": str(node.get("bankKey") or slug).upper(),
            "bankName": str(node.get("corridorBank") or slug.replace("-", " ").title()),
            "bic": bic,
            "slug": slug,
            "region": region_for_bic(bic),
            "tier": "standard",
            "handoffState": "registered",
            "ingressEnabled": False,
            "peerPatterns": [],
            "corridors": corridors,
            "edgeNodeId": edge_id,
            "edgeNodeRole": "regional-corridor-ingress",
            "edgeCluster": str(node.get("cluster") or ""),
            "sourceEvidence": [rel],
        }
    return banks


def supplemental_entries() -> List[Dict[str, Any]]:
    return [
        {
            "bankKey": "METROBANK",
            "bankName": "Metropolitan Bank and Trust Company",
            "bic": "MBTCPHMM",
            "slug": "metrobank",
            "region": "ASIA_SOUTHEAST",
            "tier": "standard",
            "handoffState": "registered",
            "ingressEnabled": False,
            "peerPatterns": [],
            "corridors": [
                {"currency": "PHP", "rails": ["SWIFT"], "handoffMode": "edge-envelope"},
                {"currency": "CHF", "rails": ["SWIFT"], "handoffMode": "edge-envelope"},
            ],
            "sourceEvidence": ["korenet_infrastructure/api/orchestrator_router.py"],
        },
        {
            "bankKey": "GLOBAL_BANK_COMMERCE",
            "bankName": "Global Bank of Commerce Ltd",
            "bic": "GBCLAGAG",
            "slug": "global-bank-commerce",
            "region": "AMERICAS_CENTRAL",
            "tier": "standard",
            "handoffState": "registered",
            "ingressEnabled": False,
            "peerPatterns": [],
            "corridors": [
                {"currency": "USD", "rails": ["SWIFT"], "handoffMode": "edge-envelope"}
            ],
            "sourceEvidence": ["config/desired-state/cluster-westeurope.banks.json"],
        },
    ]


def build(root: Path) -> Dict[str, Any]:
    banks = load_edge_configs(root)
    for bic, entry in load_agent_node_deployments(root).items():
        banks[bic] = merge_bank(banks.get(bic, {}), entry) if bic in banks else entry
    for bic, entry in load_desired_state_desks(root).items():
        banks[bic] = merge_bank(banks.get(bic, {}), entry) if bic in banks else entry
    for bic, entry in load_regional_edge_routes(root).items():
        banks[bic] = merge_bank(banks.get(bic, {}), entry) if bic in banks else entry
    for entry in supplemental_entries():
        banks.setdefault(entry["bic"], entry)
    slug_counts: Dict[str, int] = {}
    for entry in banks.values():
        slug = str(entry.get("slug") or "")
        slug_counts[slug] = slug_counts.get(slug, 0) + 1
    for bic, entry in banks.items():
        slug = str(entry.get("slug") or "")
        if slug_counts.get(slug, 0) > 1:
            entry["slug"] = f"{slug}-{bic.lower()}"
            entry["nameCollision"] = f"duplicate slug {slug}; qualified by BIC"
    regions = [
        {
            "region": region,
            "handoffHub": hub,
            "corridorPriorities": ["direct-edge", "qsm", "swift-store-forward"],
            "complianceScreening": "inherited-from-edge-and-corridor-control-plane",
        }
        for region, hub in REGION_HUBS.items()
    ]
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "defaults": {
            "unknownBankPolicy": "deny",
            "peerPatterns": [
                "http://{slug}-agent-node.korenet.svc.cluster.local:8080",
                "https://{slug}.edge.korenet.cloud",
            ],
        },
        "regions": regions,
        "banks": [banks[bic] for bic in sorted(banks)],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--repo-root", type=Path, default=Path(__file__).resolve().parents[2]
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).with_name("qsm_relay")
        / "global_bank_handoff_matrix.json",
    )
    args = parser.parse_args()
    document = build(args.repo_root.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    print(
        f"wrote {args.output} banks={len(document['banks'])} regions={len(document['regions'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
