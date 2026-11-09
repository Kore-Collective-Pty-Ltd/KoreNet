#!/usr/bin/env python3
"""
RB-WATCHDOG-ROUTE-REPAIR-001 — restore watchdog health routes for
koreid and fabric-data.

Spec: config/runbooks/RB-WATCHDOG-ROUTE-REPAIR-001.yaml

koreid:  koreid.korenet.cloud/health -> korenet/koreid-genesis-health ->
         korenet-akskoreneet-koreid:8080 (pod does not answer HTTP).
         Real KoreID is default/koreid (GET /health -> 200). The health
         route is relocated to an ingress in namespace default.

fabric-data: fabric.korenet.cloud/health -> 503. Two causes:
         (a) svc korenet/fabric-data selector requires app=fabric-data,
             absent on pods -> zero endpoints;
         (b) ingress routes to the grpc port with backend-protocol GRPC.
         Fix: drop the `app` key from the svc selector and add an HTTP
         /health Exact ingress to svc port `http` (5001 -> 8080).

Executor env contract (no argv gating): KORENET_RUNBOOK_ID,
KORENET_CORRELATION_ID, KORENET_CONFIRMATION_PHRASE,
KORENET_RUNBOOK_PARAMETERS (JSON).

Parameters:
    action            required — "preflight" | "repair-fabric-data" |
                      "repair-koreid-health" | "all"
    reason            required — echoed to evidence
    approvedExecution required true to mutate (otherwise dry-run plan)
    dryRun            optional bool

Fail-closed: unknown action, missing reason, phrase mismatch, preflight
not passing for mutating actions, selector mismatch on the live deployment,
or PNR kill-switch armed all refuse. Never touches financial state.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

RUNBOOK_ID = "RB-WATCHDOG-ROUTE-REPAIR-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

KOREID_HOST = "koreid.korenet.cloud"
KOREID_DEAD_INGRESS = ("korenet", "koreid-genesis-health")
KOREID_NEW_INGRESS = ("default", "koreid-genesis-health")
KOREID_SVC = ("default", "koreid", 80)
KOREID_HEALTH_URL = "http://koreid.default.svc.cluster.local/health"

FABRIC_SVC = ("korenet", "fabric-data")
FABRIC_HOST = "fabric.korenet.cloud"
FABRIC_HEALTH_INGRESS = ("korenet", "fabric-data-health")
FABRIC_HEALTH_URL = "http://fabric-data.korenet.svc.cluster.local:5001/health"
FABRIC_DRIFTED_SELECTOR_KEY = "app"
FABRIC_REQUIRED_SELECTOR = {
    "app.kubernetes.io/instance": "fabric-data",
    "app.kubernetes.io/name": "fabric-data",
}

VALID_ACTIONS = {
    "preflight",
    "repair-fabric-data",
    "repair-koreid-health",
    "all",
}

EVIDENCE_SUBDIR = (
    Path("deployments")
    / "sovereign_evidence"
    / "watchdog_route_repair"
    / RUNBOOK_ID
)

SECURITY_SNIPPET = (
    'more_set_headers "Strict-Transport-Security: max-age=63072000; '
    'includeSubDomains; preload";\n'
    'more_set_headers "X-Frame-Options: SAMEORIGIN";\n'
    'more_set_headers "X-Content-Type-Options: nosniff";\n'
    'more_set_headers "Referrer-Policy: strict-origin-when-cross-origin";\n'
    'more_set_headers "X-XSS-Protection: 1; mode=block";\n'
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def log(msg: str, **extra: Any) -> None:
    print(json.dumps({"runbook": RUNBOOK_ID, "msg": msg, **extra}), flush=True)


def parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


def kubectl(args: List[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["kubectl", *args], check=check, capture_output=True, text=True
    )


def load_context() -> Dict[str, Any]:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "").strip()
    phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "").strip()
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        params = json.loads(raw)
        if not isinstance(params, dict):
            raise ValueError("must decode to a JSON object")
    except Exception as exc:
        raise SystemExit(f"FAIL-CLOSED: invalid KORENET_RUNBOOK_PARAMETERS: {exc}")

    if not correlation_id:
        correlation_id = str(params.get("correlationId") or "").strip()
    if not correlation_id:
        raise SystemExit("FAIL-CLOSED: missing correlationId")
    if phrase != EXPECTED_PHRASE:
        raise SystemExit(
            f"FAIL-CLOSED: confirmation phrase required: '{EXPECTED_PHRASE}'"
        )
    return {"correlationId": correlation_id, "params": params}


def pnr_preflight() -> None:
    url = os.environ.get("PNR_PREFLIGHT_URL")
    if os.environ.get("PNR_PREFLIGHT_DISABLED") == "true":
        log("PNR preflight explicitly disabled via PNR_PREFLIGHT_DISABLED=true")
        return
    if not url:
        raise SystemExit(
            "FAIL-CLOSED: PNR_PREFLIGHT_URL unset and PNR_PREFLIGHT_DISABLED != true"
        )
    req = urllib.request.Request(
        f"{url}/api/v1/pnr/go-live/status", headers={"Accept": "application/json"}
    )
    token = os.environ.get("PNR_PREFLIGHT_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=15) as r:  # noqa: S310
        body = json.loads(r.read().decode())
    state = str(body.get("state", body.get("State", ""))).lower()
    if bool(body.get("killSwitchArmed", body.get("KillSwitchArmed", False))):
        raise SystemExit("FAIL-CLOSED: PNR kill-switch armed — refusing to proceed")
    if state not in ("armed", "1"):
        raise SystemExit(f"FAIL-CLOSED: PNR not Armed (state={state})")
    log("PNR preflight passed")


def get_json(kind: str, ns: str, name: str) -> Optional[Dict[str, Any]]:
    cp = kubectl(["get", kind, name, "-n", ns, "-o", "json"], check=False)
    if cp.returncode != 0:
        return None
    try:
        return json.loads(cp.stdout)
    except Exception:
        return None


def ingress_claimants(host: str) -> List[Dict[str, str]]:
    cp = kubectl(["get", "ingress", "-A", "-o", "json"], check=False)
    if cp.returncode != 0:
        return []
    try:
        items = json.loads(cp.stdout).get("items", [])
    except Exception:
        return []
    claimants = []
    for item in items:
        meta = item.get("metadata", {})
        for rule in item.get("spec", {}).get("rules", []):
            if rule.get("host") == host:
                paths = [
                    p.get("path")
                    for p in rule.get("http", {}).get("paths", [])
                ]
                claimants.append(
                    {
                        "namespace": meta.get("namespace", ""),
                        "name": meta.get("name", ""),
                        "created": meta.get("creationTimestamp", ""),
                        "paths": paths,
                    }
                )
    return claimants


def capture_resource(kind: str, ns: str, name: str, root: Path) -> Optional[Path]:
    cp = kubectl(["get", kind, name, "-n", ns, "-o", "yaml"], check=False)
    if cp.returncode != 0:
        return None
    path = root / f"{kind}-{ns}-{name}.precapture.yaml"
    path.write_text(cp.stdout, encoding="utf-8")
    return path


def http_probe(url: str) -> Dict[str, Any]:
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:  # noqa: S310
            return {"url": url, "httpStatus": r.status, "ok": r.status == 200}
    except urllib.error.HTTPError as e:
        return {"url": url, "httpStatus": e.code, "ok": False}
    except Exception as e:
        return {"url": url, "error": str(e), "ok": False}


def endpoints_ready(ns: str, svc: str) -> int:
    """Count ready backend addresses for svc. `get endpoints` is RBAC-denied
    for this executor SA in namespace `default`, so fall back to counting
    selector-matched Ready pods there."""
    ep = get_json("endpoints", ns, svc)
    if ep is not None:
        count = 0
        for subset in ep.get("subsets", []) or []:
            count += len(subset.get("addresses", []) or [])
        return count
    svc_obj = get_json("service", ns, svc)
    selector = (svc_obj or {}).get("spec", {}).get("selector") or {}
    if not selector:
        return 0
    label_arg = ",".join(f"{k}={v}" for k, v in selector.items())
    cp = kubectl(["get", "pods", "-n", ns, "-l", label_arg, "-o", "json"], check=False)
    if cp.returncode != 0:
        return 0
    try:
        pods = json.loads(cp.stdout).get("items", [])
    except Exception:
        return 0
    ready = 0
    for pod in pods:
        if pod.get("status", {}).get("phase") != "Running":
            continue
        statuses = pod.get("status", {}).get("containerStatuses", []) or []
        if statuses and all(s.get("ready") for s in statuses):
            ready += 1
    return ready


def build_health_ingress_manifest(
    name: str,
    namespace: str,
    host: str,
    path: str,
    svc_name: str,
    svc_port: int,
    tls_secret: str,
    extra_annotations: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    annotations = {
        "nginx.ingress.kubernetes.io/backend-protocol": "HTTP",
        "nginx.ingress.kubernetes.io/force-ssl-redirect": "true",
        "nginx.ingress.kubernetes.io/ssl-redirect": "true",
        "nginx.ingress.kubernetes.io/configuration-snippet": SECURITY_SNIPPET,
    }
    if extra_annotations:
        annotations.update(extra_annotations)
    return {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "Ingress",
        "metadata": {
            "name": name,
            "namespace": namespace,
            "annotations": annotations,
            "labels": {
                "app.kubernetes.io/managed-by": "runbook",
                "korenet.cloud/runbook": RUNBOOK_ID,
            },
        },
        "spec": {
            "ingressClassName": "nginx",
            "rules": [
                {
                    "host": host,
                    "http": {
                        "paths": [
                            {
                                "path": path,
                                "pathType": "Exact",
                                "backend": {
                                    "service": {
                                        "name": svc_name,
                                        "port": {"number": svc_port},
                                    }
                                },
                            }
                        ]
                    },
                }
            ],
            "tls": [{"hosts": [host], "secretName": tls_secret}],
        },
    }


def apply_manifest(manifest: Dict[str, Any]) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["kubectl", "apply", "-f", "-"],
        input=json.dumps(manifest),
        check=False,
        capture_output=True,
        text=True,
    )


def preflight(evidence: Dict[str, Any]) -> bool:
    fabric_ep = endpoints_ready(*FABRIC_SVC)
    fabric_svc = get_json("service", *FABRIC_SVC)
    koreid_claimants = ingress_claimants(KOREID_HOST)
    probes = {
        "koreidInCluster": http_probe(KOREID_HEALTH_URL),
        "fabricDataInCluster": http_probe(FABRIC_HEALTH_URL),
    }
    evidence["preflight"] = {
        "fabricDataEndpoints": fabric_ep,
        "fabricDataSelector": (fabric_svc or {}).get("spec", {}).get("selector"),
        "koreidClaimants": koreid_claimants,
        "probes": probes,
    }
    # Backends healthy in-cluster is the precondition: if the workloads
    # themselves are dead the route repair is pointless and we fail closed.
    ok = probes["koreidInCluster"].get("ok") is True
    log(
        "preflight",
        fabricDataEndpoints=fabric_ep,
        koreidClaimants=[f"{c['namespace']}/{c['name']}" for c in koreid_claimants],
        koreidBackendOk=probes["koreidInCluster"].get("ok"),
        fabricDataBackendOk=probes["fabricDataInCluster"].get("ok"),
        passed=ok,
    )
    return ok


def repair_fabric_data(evidence: Dict[str, Any], root: Path) -> bool:
    ns, name = FABRIC_SVC
    svc = get_json("service", ns, name)
    if not svc:
        raise SystemExit(f"FAIL-CLOSED: service {ns}/{name} not found")
    selector = dict(svc.get("spec", {}).get("selector", {}) or {})
    drifted = FABRIC_DRIFTED_SELECTOR_KEY in selector
    remainder = {k: v for k, v in selector.items() if k != FABRIC_DRIFTED_SELECTOR_KEY}
    if remainder != FABRIC_REQUIRED_SELECTOR:
        raise SystemExit(
            "FAIL-CLOSED: svc selector after removing 'app' would be "
            f"{remainder} — expected {FABRIC_REQUIRED_SELECTOR}; refusing patch"
        )
    deploy = get_json("deployment", ns, name)
    pod_labels = (
        (deploy or {}).get("spec", {}).get("template", {}).get("metadata", {}).get("labels", {})
    )
    if not deploy or not all(pod_labels.get(k) == v for k, v in remainder.items()):
        raise SystemExit(
            f"FAIL-CLOSED: deployment {ns}/{name} pod labels {pod_labels} do not "
            f"satisfy repaired selector {remainder} — endpoints would stay empty"
        )

    captured = capture_resource("service", ns, name, root)
    if not captured:
        raise SystemExit(f"FAIL-CLOSED: could not capture {ns}/{name} — refusing patch")

    if drifted:
        cp = kubectl(
            [
                "patch", "service", name, "-n", ns,
                "--type", "json",
                "-p", json.dumps(
                    [{"op": "remove", "path": "/spec/selector/app"}]
                ),
            ],
            check=False,
        )
        if cp.returncode != 0:
            evidence["fabricDataSvcPatch"] = {"patched": False, "error": cp.stderr}
            return False
        log(f"removed app= key from svc {ns}/{name} selector", rollback=str(captured))
    else:
        log(f"svc {ns}/{name} selector already repaired — no-op")

    ready = endpoints_ready(ns, name)
    if ready < 1:
        evidence["fabricDataSvcPatch"] = {"patched": True, "endpoints": 0}
        log(f"FAIL: svc {ns}/{name} endpoints still empty after selector repair")
        return False

    ing_ns, ing_name = FABRIC_HEALTH_INGRESS
    if get_json("ingress", ing_ns, ing_name):
        log(f"ingress {ing_ns}/{ing_name} already exists — no-op")
        created = False
    else:
        manifest = build_health_ingress_manifest(
            name=ing_name,
            namespace=ing_ns,
            host=FABRIC_HOST,
            path="/health",
            svc_name=name,
            svc_port=5001,
            tls_secret="wildcardcloudcert-fullchain",
        )
        cp = apply_manifest(manifest)
        if cp.returncode != 0:
            evidence["fabricDataHealthIngress"] = {"created": False, "error": cp.stderr}
            return False
        created = True
        log(f"created {ing_ns}/{ing_name} -> {name}:5001 /health")

    probe = http_probe(FABRIC_HEALTH_URL)
    evidence["fabricData"] = {
        "svcSelectorRepaired": drifted,
        "endpoints": ready,
        "healthIngressCreated": created,
        "probe": probe,
        "rollbackManifest": str(captured),
    }
    log(
        "fabric-data repair complete",
        endpoints=ready,
        healthIngressCreated=created,
        probe=probe.get("httpStatus"),
    )
    return probe.get("ok") is True


def repair_koreid_health(evidence: Dict[str, Any], root: Path) -> bool:
    old_ns, old_name = KOREID_DEAD_INGRESS
    new_ns, new_name = KOREID_NEW_INGRESS
    svc_ns, svc_name, svc_port = KOREID_SVC

    if endpoints_ready(svc_ns, svc_name) < 1:
        raise SystemExit(
            f"FAIL-CLOSED: canonical backend {svc_ns}/{svc_name} has no endpoints"
        )

    created = False
    if get_json("ingress", new_ns, new_name):
        log(f"ingress {new_ns}/{new_name} already exists — no-op")
    else:
        manifest = build_health_ingress_manifest(
            name=new_name,
            namespace=new_ns,
            host=KOREID_HOST,
            path="/health",
            svc_name=svc_name,
            svc_port=svc_port,
            tls_secret="wildcardcloudcert-fullchain",
        )
        cp = apply_manifest(manifest)
        if cp.returncode != 0:
            evidence["koreidHealthIngress"] = {"created": False, "error": cp.stderr}
            return False
        created = True
        log(f"created {new_ns}/{new_name} -> {svc_name}:{svc_port} /health")

    deleted = False
    rollback = None
    if get_json("ingress", old_ns, old_name):
        rollback = capture_resource("ingress", old_ns, old_name, root)
        if not rollback:
            raise SystemExit(
                f"FAIL-CLOSED: could not capture {old_ns}/{old_name} — refusing delete"
            )
        kubectl(["delete", "ingress", old_name, "-n", old_ns])
        deleted = True
        log(f"deleted {old_ns}/{old_name}; rollback manifest captured", path=str(rollback))
    else:
        log(f"{old_ns}/{old_name} already absent")

    claimants = ingress_claimants(KOREID_HOST)
    health_claimants = [
        c for c in claimants
        if "/health" in (c.get("paths") or [])
    ]
    probe = http_probe(KOREID_HEALTH_URL)
    evidence["koreid"] = {
        "newIngressCreated": created,
        "deadIngressDeleted": deleted,
        "rollbackManifest": str(rollback) if rollback else None,
        "healthClaimants": health_claimants,
        "probe": probe,
    }
    log(
        "koreid repair complete",
        newIngressCreated=created,
        deadIngressDeleted=deleted,
        healthClaimants=[f"{c['namespace']}/{c['name']}" for c in health_claimants],
        probe=probe.get("httpStatus"),
    )
    return probe.get("ok") is True


def write_evidence(repo_root: Path, payload: Dict[str, Any]) -> Path:
    evidence_root = repo_root / EVIDENCE_SUBDIR
    evidence_root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = evidence_root / f"{stamp}.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def main() -> int:
    ctx = load_context()
    params = ctx["params"]
    action = str(params.get("action") or "").strip()
    reason = str(params.get("reason") or "").strip()
    approved = parse_bool(params.get("approvedExecution"))
    dry_run = parse_bool(params.get("dryRun"))

    if action not in VALID_ACTIONS:
        raise SystemExit(f"FAIL-CLOSED: unknown action '{action}'")
    if not reason:
        raise SystemExit("FAIL-CLOSED: missing reason")

    repo_root = Path(os.environ.get("KORENET_REPO_ROOT", "/app"))
    evidence_root = repo_root / EVIDENCE_SUBDIR
    evidence_root.mkdir(parents=True, exist_ok=True)
    evidence: Dict[str, Any] = {
        "runbookId": RUNBOOK_ID,
        "correlationId": ctx["correlationId"],
        "action": action,
        "reason": reason,
        "approvedExecution": approved,
        "dryRun": dry_run,
        "startedAt": utc_now_iso(),
    }

    pnr_preflight()

    if not preflight(evidence):
        evidence["status"] = "PREFLIGHT_FAILED"
        write_evidence(repo_root, evidence)
        if action != "preflight":
            raise SystemExit("FAIL-CLOSED: preflight failed — refusing mutation")
        return 1

    if action == "preflight":
        evidence["status"] = "PREFLIGHT_PASSED"
        path = write_evidence(repo_root, evidence)
        log("preflight complete", evidence=str(path))
        return 0

    if dry_run or not approved:
        log(
            "DRY-RUN: would execute",
            action=action,
            fabricSvc=f"{FABRIC_SVC[0]}/{FABRIC_SVC[1]}",
            koreidNewIngress=f"{KOREID_NEW_INGRESS[0]}/{KOREID_NEW_INGRESS[1]}",
            koreidDeadIngress=f"{KOREID_DEAD_INGRESS[0]}/{KOREID_DEAD_INGRESS[1]}",
        )
        evidence["status"] = "DRY_RUN"
        write_evidence(repo_root, evidence)
        return 0

    ok = True
    if action in ("repair-fabric-data", "all"):
        ok = repair_fabric_data(evidence, evidence_root) and ok
    if action in ("repair-koreid-health", "all") and ok:
        ok = repair_koreid_health(evidence, evidence_root) and ok

    evidence["status"] = "COMPLETED" if ok else "FAILED"
    path = write_evidence(repo_root, evidence)
    log("action complete", action=action, status=evidence["status"], evidence=str(path))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
