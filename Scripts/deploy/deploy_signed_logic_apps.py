#!/usr/bin/env python3
"""Deploy webhook-signing transforms to live Logic Apps.

For each deployed workflow: GET the resource, run the signing transform on the
LIVE definition (never the repo copy - deployed state wins), merge parameters
keeping existing values, PUT back.

The three signing parameters are written as runtime `value`s:
  webhookSignEndpoint   -> signing oracle URL
  webhookSignFunctionKey -> named function key (passed via --key-file)
  webhookSignSecretName  -> env var name on the oracle holding the HMAC secret
"""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from sign_logic_app_workflows import transform_workflow, NEW_PARAMS  # noqa: E402

API = "2019-05-01"


def az(*args, check=True):
    azbin = "az.cmd" if sys.platform == "win32" else "az"
    r = subprocess.run(
        [azbin, *args], capture_output=True, text=True, encoding="utf-8"
    )
    if check and r.returncode != 0:
        raise RuntimeError(f"az {' '.join(args[:3])} failed: {r.stderr[:400]}")
    return r.stdout


def main() -> int:
    key = Path(sys.argv[1]).read_text().strip()
    sub = az("account", "show", "--query", "id", "-o", "tsv").strip()
    workflows = json.loads(
        az(
            "resource", "list",
            "--resource-type", "Microsoft.Logic/workflows",
            "--query", "[].id", "-o", "json",
        )
    )
    for rid in workflows:
        name = rid.rsplit("/", 1)[-1]
        current = json.loads(
            az("rest", "--method", "get",
               "--url", f"https://management.azure.com{rid}?api-version={API}")
        )
        props = current.setdefault("properties", {})
        before = json.dumps(props.get("definition", {}))
        counters = transform_workflow(current)

        params = props.setdefault("parameters", {})
        for pname in NEW_PARAMS:
            existing = params.get(pname, {})
            params[pname] = {
                "type": "String",
                "value": existing.get(
                    "value",
                    {
                        "webhookSignEndpoint": NEW_PARAMS["webhookSignEndpoint"]["defaultValue"],
                        "webhookSignFunctionKey": key,
                        "webhookSignSecretName": "GENESIS_WEBHOOK_SECRET",
                    }[pname],
                ),
            }
        # Always (re)write the function key so key rotation redeploys work.
        params["webhookSignFunctionKey"]["value"] = key

        if before == json.dumps(props.get("definition", {})):
            print(f"{name}: already signed (params refreshed)")
        else:
            print(f"{name}: signed {counters['signed']} action(s), deploying")

        body = json.dumps(
            {
                "location": current["location"],
                "properties": {
                    "state": props.get("state", "Enabled"),
                    "definition": props["definition"],
                    "parameters": params,
                },
            },
            ensure_ascii=False,
        )
        tmp = Path(f"/tmp/wf-{name}.json")
        tmp.write_text(body, encoding="utf-8")
        az("rest", "--method", "put",
           "--url", f"https://management.azure.com{rid}?api-version={API}",
           "--body", f"@{tmp}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
