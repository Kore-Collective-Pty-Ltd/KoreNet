#!/usr/bin/env python3
"""Inject KoreNet webhook signing into Logic App workflow definitions.

Pattern applied to every Http action that targets a KoreNet-internal endpoint:

  Compose_Body_<action>   -> evaluates the original body ONCE (utcNow()/guid()
                             would otherwise differ between the sign call and
                             the send call, breaking the signature)
  Sign_Request_<action>   -> POST the composed body to the shared signing
                             function (korenet-canonical-func webhook-sign)
  <action>                -> sends @{string(outputs('Compose_Body_<action>'))}
                             verbatim with X-Webhook-Signature header

Byte-exactness contract: the string produced by
string(outputs('Compose_Body_*')) is what gets signed AND what gets sent, so
the receiver's HMAC over the raw request body always matches.

Fail-closed: if the sign call fails or the receiver rejects, the outbound
action never runs unsigned (runAfter: Succeeded + 401 on bad/empty signature).

External endpoints (Teams, ServiceBus REST, SWIFT, AppInsights, Graph,
ARM/MSI) are intentionally NOT signed - they have their own auth contract.
"""

import json
import sys
from pathlib import Path

SIGN_ENDPOINT_PARAM = "webhookSignEndpoint"
SIGN_KEY_PARAM = "webhookSignFunctionKey"
SIGN_SECRET_PARAM = "webhookSignSecretName"

NEW_PARAMS = {
    SIGN_ENDPOINT_PARAM: {
        "type": "String",
        "defaultValue": "https://korenet-canonical-func.azurewebsites.net/api/canonical/webhook-sign",
        "metadata": {"description": "Shared webhook signing oracle endpoint"},
    },
    SIGN_KEY_PARAM: {
        "type": "String",
        "defaultValue": "",
        "metadata": {"description": "Function key for the signing oracle (wired via app setting)"},
    },
    SIGN_SECRET_PARAM: {
        "type": "String",
        "defaultValue": "GENESIS_WEBHOOK_SECRET",
        "metadata": {"description": "Environment variable name on the signing function holding the HMAC secret"},
    },
}

# Endpoints that must NOT receive a KoreNet HMAC signature.
EXTERNAL_MARKERS = (
    "teamsWebhookUrl",
    "servicebus.windows.net",
    "visualstudio.com",
    "SWIFT_API_ENDPOINT",
    "login.microsoftonline",
    "graph.microsoft",
    "management.azure.com",
    "vault.azure.net",
)


def is_signed_http(action: dict) -> bool:
    """True when the action is an outbound HTTP call to a KoreNet-internal endpoint."""
    inputs = action.get("inputs")
    if not isinstance(inputs, dict):
        return False
    uri = inputs.get("uri")
    if not isinstance(uri, str) or "method" not in inputs:
        return False
    if str(action.get("type", "")).lower() not in ("http", "http+"):
        return False
    return not any(marker in uri for marker in EXTERNAL_MARKERS)


def transform_actions(actions: dict, counters: dict) -> None:
    """Rewrite an `actions` map in place, inserting sign steps per Http call."""
    for name in list(actions.keys()):
        action = actions[name]
        if not isinstance(action, dict):
            continue

        # Recurse into nested scopes first (condition/switch/foreach/until/scope).
        for key in ("actions", "else"):
            sub = action.get(key)
            if isinstance(sub, dict) and isinstance(sub.get("actions"), dict):
                transform_actions(sub["actions"], counters)
            elif isinstance(sub, dict):
                transform_actions(sub, counters)
        cases = action.get("cases")
        if isinstance(cases, dict):
            for case in cases.values():
                if isinstance(case, dict) and isinstance(case.get("actions"), dict):
                    transform_actions(case["actions"], counters)
        default = action.get("default")
        if isinstance(default, dict) and isinstance(default.get("actions"), dict):
            transform_actions(default["actions"], counters)

        if not is_signed_http(action):
            continue
        # Idempotent: never sign our own inserted steps or an already-signed call.
        if name.startswith(("Sign_Request_", "Compose_Body_")):
            continue
        if "X-Webhook-Signature" in (action.get("inputs", {}).get("headers") or {}):
            continue

        counters["signed"] += 1
        inputs = action["inputs"]
        original_run_after = action.get("runAfter", {})

        compose_name = f"Compose_Body_{name}"
        sign_name = f"Sign_Request_{name}"

        if "body" in inputs:
            # Evaluate the original body exactly once.
            actions[compose_name] = {
                "type": "Compose",
                "inputs": inputs["body"],
                "runAfter": original_run_after,
            }
            payload_expr = f"@{{string(outputs('{compose_name}'))}}"
            inputs["body"] = payload_expr
            sign_run_after = {compose_name: ["Succeeded"]}
        else:
            # Bodyless request (GET etc.) - sign the empty byte sequence.
            payload_expr = ""
            sign_run_after = original_run_after

        actions[sign_name] = {
            "type": "Http",
            "inputs": {
                "method": "POST",
                "uri": f"@parameters('{SIGN_ENDPOINT_PARAM}')",
                "headers": {
                    "Content-Type": "application/json",
                    "x-functions-key": f"@parameters('{SIGN_KEY_PARAM}')",
                },
                "body": {
                    "secretKey": f"@parameters('{SIGN_SECRET_PARAM}')",
                    "payload": payload_expr,
                },
            },
            "runAfter": sign_run_after,
        }

        headers = inputs.setdefault("headers", {})
        headers["X-Webhook-Signature"] = (
            f"@{{body('{sign_name}')?['detail']?['signature']}}"
        )
        action["runAfter"] = {sign_name: ["Succeeded"]}


def transform_workflow(workflow: dict) -> dict:
    # Deployed resources wrap everything in `properties`; repo files keep
    # definition/parameters at top level.
    body = workflow.get("properties", workflow)
    definition = body.get("definition", body)

    # Declarations live in definition.parameters (always) and, for repo
    # templates, the sibling top-level `parameters` map.
    def_params = definition.setdefault("parameters", {})
    for key, value in NEW_PARAMS.items():
        def_params.setdefault(key, {"type": value["type"],
                                    "defaultValue": value["defaultValue"]})

    if "parameters" in body or not isinstance(workflow.get("properties"), dict):
        outer = body.setdefault("parameters", {})
        for key, value in NEW_PARAMS.items():
            outer.setdefault(key, value)
        # Mirror every outer declaration into definition.parameters so
        # PUT-time validation accepts values for all of them.
        for key, value in outer.items():
            if isinstance(value, dict):
                decl = {"type": value.get("type", "String")}
                if "defaultValue" in value:
                    decl["defaultValue"] = value["defaultValue"]
                def_params.setdefault(key, decl)

    counters = {"signed": 0}
    actions = definition.get("actions")
    if isinstance(actions, dict):
        transform_actions(actions, counters)
    return counters


def main() -> int:
    files = [Path(p) for p in sys.argv[1:]]
    if not files:
        print("usage: sign_logic_app_workflows.py <workflow.json> [...]")
        return 2
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        counters = transform_workflow(data)
        path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"{path}: signed {counters['signed']} http action(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
