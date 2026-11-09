#!/usr/bin/env python
"""Package repo Standard-tier workflows + ARM-template workflows into a
Logic App Standard zip for the shared korenet-orchestrations app.

- Standard workflow files -> <name>/workflow.json ({definition, kind})
- ARM templates (Microsoft.Logic/workflows with Standard op types) -> extract
  definition, convert host.connection.name -> referenceName, fold declared
  parameters into definition.parameters with resolved default values.
"""
import json, os, re, zipfile

ROOT = r"C:\Code\KoreNetFinal\KoreNet"
SUB = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
RG = "korenetprod"
LOC = "eastus"
MAPIS = f"/subscriptions/{SUB}/providers/Microsoft.Web/locations/{LOC}/managedApis"
CONNS = f"/subscriptions/{SUB}/resourceGroups/{RG}/providers/Microsoft.Web/connections"
APP_ID = (f"/subscriptions/{SUB}/resourceGroups/{RG}/providers/"
          "Microsoft.Web/sites/korenet-orchestrations")

STANDARD_FILES = {
    "ledger-event-trigger": "Infrastructure/logic-apps/ledger-event-trigger.json",
    "regulator-pack-trigger": "Infrastructure/logic-apps/regulator-pack-trigger.json",
    "sentinel-escalation-trigger": "Infrastructure/logic-apps/sentinel-escalation-trigger.json",
    "cov29b-swift-workflow": "KoreEcoSystem/repos/LogicApps/deploy/infra/cov29b_swift_workflow.json",
    "sentinel-inbound-workflow": "Sentinel.Inbound.Module/LogicApp/workflow.json",
}

ARM_TEMPLATES = [
    "korenet-orchestration/security/sentinel-playbooks.logicapp.json",
    "korenet-orchestration/workflows/compensation.logicapp.json",
    "korenet-orchestration/workflows/compliance-approval.logicapp.json",
    "korenet-orchestration/workflows/containment.logicapp.json",
    "korenet-orchestration/workflows/executor.logicapp.json",
    "korenet-orchestration/workflows/vault-security.logicapp.json",
]

PARAM_VALUES = {
    "orchestratorApiBaseUrl": "https://api.korenet.cloud",
    "executorLogicAppResourceId": f"{APP_ID}/workflows/korenet-executor",
    "containmentWorkflowTriggerUri": "",
    "financeTeamsGroupId": "",
    "financeTeamsChannelId": "",
    "executiveTeamsGroupId": "",
    "executiveTeamsChannelId": "",
    "complianceTeamsGroupId": "",
    "complianceTeamsChannelId": "",
    "complianceOfficerEmail": "bryan@korenet.cloud",
    "approvalTimeoutMinutes": 60,
    "serviceBusConnectionName": "servicebus-treasury-transfer-orchestrator",
    "teamsConnectionName": "korenet-teams-connection",
}

MANAGED_CONN = {
    "servicebus": f"{CONNS}/servicebus-treasury-transfer-orchestrator",
    "eventhubs": f"{CONNS}/eventhubs-korenet-eu",
    "teams": f"{CONNS}/korenet-teams-connection",
    "azuresentinel": f"{CONNS}/azuresentinel-korenet",
    "keyvault": f"{CONNS}/keyvault-korenet",
    "azureblob": f"{CONNS}/azureblob-korenet",
}


def fix_conns(node, refs):
    """Standard-style binding: name:@parameters('$connections')[x][connId] -> referenceName."""
    if isinstance(node, dict):
        host = node.get("host")
        if isinstance(host, dict):
            conn = host.get("connection")
            if isinstance(conn, dict):
                if "referenceName" in conn:
                    refs.add(conn["referenceName"])
                else:
                    name = conn.get("name", "")
                    m = re.search(r"\$connections'\)\['([A-Za-z0-9_]+)'\]", str(name))
                    if m:
                        host["connection"] = {"referenceName": m.group(1)}
                        refs.add(m.group(1))
        for v in node.values():
            fix_conns(v, refs)
    elif isinstance(node, list):
        for v in node:
            fix_conns(v, refs)


def subst_arm(text):
    """Replace ARM template expressions [parameters('x')] with literal values."""
    def rep(m):
        key = m.group(1)
        val = PARAM_VALUES.get(key, "")
        return json.dumps(val) if not isinstance(val, str) else val
    # whole-string "[parameters('x')]"
    text = re.sub(r'"\[parameters\(\'([^\']+)\'\)\]"',
                  lambda m: json.dumps(PARAM_VALUES.get(m.group(1), "")), text)
    # embedded [parameters('x')] inside longer strings
    text = re.sub(r"\[parameters\('([^']+)'\)\]",
                  lambda m: str(PARAM_VALUES.get(m.group(1), "")), text)
    return text


def workflow_from_arm(path):
    doc = json.load(open(os.path.join(ROOT, path), encoding="utf-8-sig"))
    wf_res = next(r for r in doc["resources"] if r["type"] == "Microsoft.Logic/workflows")
    tpl_params = doc.get("parameters", {})
    name = tpl_params.get("workflowName", {}).get(
        "defaultValue", os.path.basename(path).split(".")[0])
    raw = subst_arm(json.dumps(wf_res["properties"]["definition"]))
    dfn = json.loads(raw)
    # fold ARM-evaluated $connections/parameter value bag into definitions
    valbag = wf_res["properties"].get("parameters") or {}
    decl = dfn.setdefault("parameters", {})
    for k, spec in valbag.items():
        if k == "$connections":
            continue  # Standard binds via connections.json
        if isinstance(spec, dict) and "value" in spec:
            decl.setdefault(k, {"type": "string", "defaultValue": spec["value"]})
    # ensure every @parameters('x') ref is declared
    txt = json.dumps(dfn)
    for p in set(re.findall(r"@parameters\('([^']+)'\)", txt)):
        if p != "$connections" and p not in decl:
            decl[p] = {"type": "string",
                       "defaultValue": PARAM_VALUES.get(p, "")}
    refs = set()
    fix_conns(dfn, refs)
    return name, {"definition": dfn, "kind": "Stateful"}, refs


def workflow_from_file(path):
    doc = json.load(open(os.path.join(ROOT, path), encoding="utf-8-sig"))
    definition = doc.get("definition") if "definition" in doc and "triggers" not in doc else doc
    params_decl = doc.get("parameters") or {}
    if params_decl and "parameters" not in definition:
        definition = dict(definition)
        definition["parameters"] = params_decl
    refs = set()
    fix_conns(definition, refs)
    return {"definition": definition, "kind": doc.get("kind", "Stateful")}, refs


def main():
    zpath = os.path.join(ROOT, "artifacts", "la-standard.zip")
    workflows = {}
    all_refs = set()
    for name, path in STANDARD_FILES.items():
        wf, refs = workflow_from_file(path)
        workflows[name] = wf
        all_refs |= refs
    for path in ARM_TEMPLATES:
        name, wf, refs = workflow_from_arm(path)
        workflows[name] = wf
        all_refs |= refs
    missing = all_refs - set(MANAGED_CONN)
    if missing:
        print("UNBOUND connection referenceNames:", missing)

    host = {"version": "2.0",
            "extensionBundle": {"id": "Microsoft.Azure.Functions.ExtensionBundle.Workflows",
                                "version": "[1.*, 2.0.0)"}}
    managed = {ref: {"api": {"id": f"{MAPIS}/{ref}"},
                     "connection": {"id": cid},
                     "connectionRuntimeUrl": "",
                     "authentication": {"type": "ManagedServiceIdentity"},
                     "connectionProperties": {},
                     "displayName": ref}
               for ref, cid in MANAGED_CONN.items()}
    connections = {
        "managedApiConnections": managed,
        "serviceProviderConnections": {
            "serviceBus": {
                "displayName": "serviceBus",
                "parameterValues": {
                    "connectionString": "@appsetting('serviceBus_connectionString')"},
                "serviceProvider": {"id": "/serviceProviders/serviceBus"}}},
    }
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("host.json", json.dumps(host, indent=2))
        z.writestr("connections.json", json.dumps(connections, indent=2))
        for name, wf in workflows.items():
            z.writestr(f"{name}/workflow.json", json.dumps(wf, indent=2))
            print("packaged", name)
    print("refs used:", sorted(all_refs))
    print("zip:", zpath)


if __name__ == "__main__":
    main()
