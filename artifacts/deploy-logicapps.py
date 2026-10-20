#!/usr/bin/env python
"""Deploy repo Logic App workflow definitions to Azure (Consumption tier, korenetprod).

Each Microsoft.Logic/workflows resource is created with its workflow definition.
Parameter values come from the file's declared defaults; $connections entries that
match an existing Microsoft.Web/connections resource are bound to it, otherwise
deployed empty (connection binding is a later ops step, not a code defect).
"""
import json, os, re, subprocess, sys

ROOT = r"C:\Code\KoreNetFinal\KoreNet"
RG = "korenetprod"
LOC = "eastus"  # API connections live in eastus; Consumption requires same-region
SUB = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
API_CONN_ID = (
    f"/subscriptions/{SUB}/resourceGroups/{RG}/providers/"
    "Microsoft.Web/connections/servicebus-treasury-transfer-orchestrator"
)
EH_CONN_ID = (
    f"/subscriptions/{SUB}/resourceGroups/{RG}/providers/"
    "Microsoft.Web/connections/eventhubs-korenet-eu"
)
CONN_BINDINGS = {
    "servicebus": (API_CONN_ID, "servicebus-treasury-transfer-orchestrator"),
    "eventhubs": (EH_CONN_ID, "eventhubs-korenet-eu"),
}
MANAGED_APIS = f"/subscriptions/{SUB}/providers/Microsoft.Web/locations/{LOC}/managedApis"

# Consumption-tier workflows (no Standard-only op types). Standard-tier files are
# deployed separately to a workflowapp host.
WORKFLOWS = {
    "la-drift-breach": "infra/logicapps/la-drift-breach.json",
    "la-envelope-fail": "infra/logicapps/la-envelope-fail.json",
    "la-sentinel-halt": "infra/logicapps/la-sentinel-halt.json",
    "la-settlement-stall": "infra/logicapps/la-settlement-stall.json",
}


def load(path):
    return json.load(open(os.path.join(ROOT, path), encoding="utf-8-sig", errors="replace"))


def build(name, path):
    doc = load(path)
    definition = doc.get("definition") if "definition" in doc and "triggers" not in doc else doc
    if "triggers" not in definition or "actions" not in definition:
        return None, "not a workflow definition"
    params_decl = dict(doc.get("parameters") or {})
    # Repo files use Standard-style host.connection.referenceName; Consumption
    # wants connection.name = @parameters('$connections')[<ref>]['connectionId'].
    def fix_conns(node):
        if isinstance(node, dict):
            host = node.get("host")
            if isinstance(host, dict):
                conn = host.get("connection")
                if isinstance(conn, dict) and "referenceName" in conn:
                    ref = conn["referenceName"]
                    host["connection"] = {
                        "name": f"@parameters('$connections')['{ref}']['connectionId']"
                    }
            for v in node.values():
                fix_conns(v)
        elif isinstance(node, list):
            for v in node:
                fix_conns(v)
    fix_conns(definition)
    # Workflows using inputs.host.connection.referenceName need a $connections
    # parameter declaration + binding, even if the file doesn't declare one.
    text = open(os.path.join(ROOT, path), encoding="utf-8-sig").read()
    ref_names = set(re.findall(r'"referenceName":\s*"([^"]+)"', text))
    if ref_names and "$connections" not in params_decl:
        params_decl["$connections"] = {"type": "Object"}
    # Consumption schema wants parameter *declarations* inside definition.parameters;
    # repo files often place them as a sibling of "definition" — hoist them in.
    if params_decl and "parameters" not in definition:
        definition["parameters"] = params_decl
    values = {}
    for key, spec in params_decl.items():
        default = spec.get("defaultValue") if isinstance(spec, dict) else None
        if key == "$connections":
            conn = default or {}
            keys = ref_names | set(re.findall(
                r"\$connections'\)\['([A-Za-z0-9_]+)'\]", json.dumps(definition)))
            for m in keys:
                conn_id, conn_name = CONN_BINDINGS.get(m, ("", m))
                conn.setdefault(m, {
                    "connectionId": conn_id,
                    "connectionName": conn_name,
                    "id": f"{MANAGED_APIS}/{m}",
                })
            values[key] = {"value": conn}
        else:
            values[key] = {"value": default if default is not None else ""}
    props = {
        "location": LOC,
        "properties": {
            "state": "Enabled",
            "definition": definition,
            "parameters": values,
        },
    }
    return props, None


def deploy(name, props):
    tmp = os.path.join(ROOT, "artifacts", f"_la_{name}.json")
    with open(tmp, "w") as f:
        json.dump(props, f)
    az = r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"
    cmd = [
        az, "resource", "create", "--resource-group", RG,
        "--namespace", "Microsoft.Logic", "--resource-type", "workflows",
        "-n", name, "--is-full-object", "--properties", f"@{tmp}",
        "-o", "json",
    ]
    r = subprocess.run(cmd, capture_output=True, text=True,
                       env={**os.environ, "MSYS_NO_PATHCONV": "1"})
    return r


if __name__ == "__main__":
    results = {}
    for name, path in WORKFLOWS.items():
        if not os.path.exists(os.path.join(ROOT, path)):
            results[name] = "MISSING FILE"; continue
        props, err = build(name, path)
        if err:
            results[name] = f"SKIP: {err}"; continue
        r = deploy(name, props)
        if r.returncode == 0:
            results[name] = "DEPLOYED"
        else:
            msg = (r.stderr or r.stdout).strip().replace("\n", " ")[:300]
            results[name] = f"FAILED: {msg}"
    for k, v in results.items():
        print(f"{k}: {v}")
