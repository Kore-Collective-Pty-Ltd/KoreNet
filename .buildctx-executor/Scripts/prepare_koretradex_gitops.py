"""Produce a read-only, snapshot-bound KoreTradeX GitOps preparation plan."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

APPLICATION = "korenet-akskoreneet"
APPLICATION_SET = "korenet-umbrella-multicluster"
NAMESPACE = "argocd"
CONTEXT = "akskoreneet"
PARAMETER = "koretradex.ingress.enabled"
REPOSITORY = "https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git"
CHART = "Infrastructure/helm/korenet-umbrella"


def digest(value: Any) -> str:
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def paused(spec: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(spec)
    require(isinstance(result.get("syncPolicy"), dict), "Missing sync policy")
    result["syncPolicy"].pop("automated", None)
    return result


def disabled_ingress(spec: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(spec)
    source = result["source"]
    helm = source.setdefault("helm", {})
    require(
        not helm.get("values") and not helm.get("valuesObject"),
        "Inline values require separate review",
    )
    parameters = helm.setdefault("parameters", [])
    require(isinstance(parameters, list), "Helm parameters must be a list")
    names = [parameter["name"] for parameter in parameters]
    require(len(names) == len(set(names)), "Duplicate Helm parameters")
    require(
        PARAMETER not in names,
        "Ingress override already exists; reconcile its outcome first",
    )
    parameters.append({"name": PARAMETER, "value": "false"})
    return result


def spec_patch(
    uid: str, before: dict[str, Any], after: dict[str, Any]
) -> list[dict[str, Any]]:
    return [
        {"op": "test", "path": "/metadata/uid", "value": uid},
        {"op": "test", "path": "/spec", "value": before},
        {"op": "replace", "path": "/spec", "value": after},
    ]


def prepare_plan(snapshot: dict[str, Any]) -> dict[str, Any]:
    application = snapshot["application"]
    owner = snapshot["applicationSet"]
    for resource, name in ((application, APPLICATION), (owner, APPLICATION_SET)):
        metadata = resource["metadata"]
        require(
            metadata.get("name") == name and metadata.get("namespace") == NAMESPACE,
            "Wrong resource identity",
        )
        require(
            bool(metadata.get("uid")) and bool(metadata.get("resourceVersion")),
            "Missing resource identity/version",
        )
    require(
        not owner["metadata"].get("ownerReferences"), "ApplicationSet has another owner"
    )
    references = application["metadata"].get("ownerReferences", [])
    require(
        len(references) == 1
        and references[0].get("uid") == owner["metadata"]["uid"]
        and references[0].get("kind") == "ApplicationSet"
        and references[0].get("name") == APPLICATION_SET,
        "Application owner mismatch",
    )
    require(not application.get("operation"), "Application has an active operation")
    phase = application.get("status", {}).get("operationState", {}).get("phase")
    require(
        phase not in {"Running", "Terminating"}, "Application operation is still active"
    )
    owner_spec = owner["spec"]
    app_spec = application["spec"]
    require(
        not owner_spec.get("templatePatch"),
        "Existing templatePatch requires separate review",
    )
    require(
        not owner_spec.get("ignoreApplicationDifferences"),
        "Existing ApplicationSet exceptions require separate review",
    )
    generators = owner_spec.get("generators", [])
    require(
        len(generators) == 1 and set(generators[0]) == {"list"},
        "Only a single list generator is supported",
    )
    require(
        set(generators[0]["list"]) == {"elements"},
        "Dynamic generator inputs require separate review",
    )
    elements = generators[0]["list"]["elements"]
    require(
        len(elements) == 1
        and elements[0].get("cluster") == CONTEXT
        and elements[0].get("server") == "https://kubernetes.default.svc",
        "Plan must affect only akskoreneet",
    )
    require(
        owner_spec["template"]["metadata"]["name"] == "korenet-{{cluster}}",
        "Unexpected generated application name",
    )
    template = owner_spec["template"]["spec"]
    require(not owner_spec.get("goTemplate"), "Go templates require separate review")
    template_destination = template["destination"]
    require(
        template_destination.get("namespace") == "korenet"
        and template_destination.get("server")
        in {"{{server}}", "https://kubernetes.default.svc"},
        "Unexpected template destination",
    )
    revision = app_spec["source"]["targetRevision"]
    require(
        len(revision) == 40
        and all(character in "0123456789abcdef" for character in revision),
        "Revision must be immutable",
    )
    for spec in (app_spec, template):
        source = spec["source"]
        require(
            source.get("repoURL") == REPOSITORY
            and source.get("path") == CHART
            and source.get("targetRevision") == revision,
            "Source or revision mismatch",
        )
        require(
            not spec.get("sources"), "Multi-source applications require separate review"
        )
        require(
            isinstance(spec.get("syncPolicy", {}).get("automated"), dict),
            "Automatic sync is already absent",
        )
    destination = app_spec["destination"]
    require(
        destination.get("server") == "https://kubernetes.default.svc"
        and destination.get("namespace") == "korenet",
        "Unexpected destination",
    )
    require(
        app_spec["source"].get("helm", {}).get("parameters", [])
        == template["source"].get("helm", {}).get("parameters", []),
        "Application parameter drift requires review",
    )

    paused_owner = copy.deepcopy(owner_spec)
    paused_owner["template"]["spec"] = paused(template)
    paused_app = paused(app_spec)
    desired_owner = copy.deepcopy(paused_owner)
    desired_owner["template"]["spec"] = disabled_ingress(
        paused_owner["template"]["spec"]
    )
    desired_app = disabled_ingress(paused_app)
    uid = owner["metadata"]["uid"]
    evidence = {
        "application": {
            "metadata": {
                key: application["metadata"][key]
                for key in ("name", "namespace", "uid", "resourceVersion")
            },
            "spec": app_spec,
        },
        "applicationSet": {
            "metadata": {
                key: owner["metadata"][key]
                for key in ("name", "namespace", "uid", "resourceVersion")
            },
            "spec": owner_spec,
        },
    }
    return {
        "schemaVersion": "1.0.0",
        "planType": "koretradex.ingress.gitops.preparation",
        "status": "REVIEW_REQUIRED_NOT_EXECUTED",
        "snapshotSha256": digest(evidence),
        "expectedRevision": revision,
        "target": {
            "context": CONTEXT,
            "namespace": NAMESPACE,
            "kind": "ApplicationSet",
            "name": APPLICATION_SET,
        },
        "phaseOnePausePatch": spec_patch(uid, owner_spec, paused_owner),
        "pauseVerification": {
            "applicationUid": application["metadata"]["uid"],
            "expectedApplicationSpec": paused_app,
            "activeOperationAllowed": False,
        },
        "phaseTwoDesiredStatePatch": spec_patch(uid, paused_owner, desired_owner),
        "desiredStateVerification": {
            "expectedApplicationSpec": desired_app,
            "automaticSyncMustRemainAbsent": True,
        },
        "rollbackDesiredStatePatch": spec_patch(uid, desired_owner, paused_owner),
        "rollbackRestoresAutomaticSync": False,
        "deletesResources": False,
        "changesRevision": False,
        "enablesPrune": False,
        "executionAuthorized": False,
        "requirements": [
            "Fresh snapshot, signed approval and passing PNR preflight through an approved executor adapter before either patch",
            "Persist recovery evidence before mutation and reject UID/spec conflicts",
            "Verify generated Application has no automated policy and no active or terminating operation before phase two",
            "Render the unchanged revision with the override; verify only the duplicate ingress is excluded",
            "Keep automatic sync paused; do not start a full Application sync",
            "Use separately approved targeted retirement after desired-state verification",
            "Resume automatic sync only after a separately reviewed live-state reconciliation",
        ],
    }


def inspect_live() -> dict[str, Any]:
    snapshot = {}
    for key, kind, name in (
        ("application", "application", APPLICATION),
        ("applicationSet", "applicationset", APPLICATION_SET),
    ):
        result = subprocess.run(
            [
                "kubectl",
                "--context",
                CONTEXT,
                "--request-timeout=45s",
                "-n",
                NAMESPACE,
                "get",
                kind,
                name,
                "-o",
                "json",
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )
        snapshot[key] = json.loads(result.stdout)
    return snapshot


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--snapshot", type=Path)
    source.add_argument("--inspect-live", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    snapshot = (
        inspect_live()
        if args.inspect_live
        else json.loads(args.snapshot.read_text(encoding="utf-8"))
    )
    plan = prepare_plan(snapshot)
    plan["preparedAtUtc"] = datetime.now(timezone.utc).isoformat()
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(plan, output, indent=2)
        output.write("\n")
    print(
        json.dumps(
            {
                key: plan[key]
                for key in (
                    "status",
                    "snapshotSha256",
                    "expectedRevision",
                    "executionAuthorized",
                )
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
