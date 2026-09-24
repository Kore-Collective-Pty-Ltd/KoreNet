#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$", re.IGNORECASE)
TABLE = re.compile(r"^[A-Za-z][A-Za-z0-9]{2,62}$")
TABLE_ENDPOINT = re.compile(r"^https://[a-z0-9-]+\.table\.[a-z0-9.-]+$", re.IGNORECASE)
SERVICE_BUS_FQDN = re.compile(r"^[a-z0-9-]+\.servicebus\.[a-z0-9.-]+$", re.IGNORECASE)


def _value(outputs: dict[str, Any], name: str) -> str:
    entry = outputs.get(name)
    value = entry.get("value") if isinstance(entry, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"deployment output {name} is required")
    return value.strip()


def build_values(outputs: dict[str, Any], workload: str, namespace: str) -> dict[str, Any]:
    deployed_namespace = _value(outputs, "kubernetesNamespace")
    if deployed_namespace != namespace:
        raise ValueError(
            f"federated identity namespace {deployed_namespace!r} does not match deployment namespace {namespace!r}"
        )
    if workload == "koremessages":
        endpoint = _value(outputs, "tableEndpoint")
        client_id = _value(outputs, "messageIdentityClientId")
        table_name = _value(outputs, "messageReplayTableName")
        if TABLE_ENDPOINT.fullmatch(endpoint) is None:
            raise ValueError("tableEndpoint must be an Azure Table HTTPS endpoint")
        if UUID.fullmatch(client_id) is None or TABLE.fullmatch(table_name) is None:
            raise ValueError("KoreMessages identity or table output is invalid")
        return {
            "serviceAccount": {"clientId": client_id},
            "replayTable": {"endpoint": endpoint, "name": table_name},
        }
    if workload == "koretradex":
        client_id = _value(outputs, "tradingIdentityClientId")
        namespace_fqdn = _value(outputs, "serviceBusNamespaceFqdn")
        if UUID.fullmatch(client_id) is None or SERVICE_BUS_FQDN.fullmatch(namespace_fqdn) is None:
            raise ValueError("KoreTradeX identity or Service Bus output is invalid")
        return {
            "serviceAccount": {"clientId": client_id},
            "serviceBus": {"namespaceFqdn": namespace_fqdn},
        }
    raise ValueError(f"unsupported workload: {workload}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build non-secret Helm values from governed Azure deployment outputs")
    parser.add_argument("--outputs", type=Path, required=True)
    parser.add_argument("--workload", choices=("koremessages", "koretradex"), required=True)
    parser.add_argument("--namespace", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        outputs = json.loads(args.outputs.read_text(encoding="utf-8"))
        if not isinstance(outputs, dict):
            raise ValueError("deployment outputs must be a JSON object")
        values = build_values(outputs, args.workload, args.namespace)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(values, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
        return 0
    except (OSError, json.JSONDecodeError, ValueError) as exception:
        print(f"workload identity values rejected: {exception}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())