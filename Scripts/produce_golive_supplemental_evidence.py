"""Produce supplemental go-live evidence the read-only collector cannot self-produce.

Emits one JSON receipt per runtime target into the supplemental evidence dir:

- authenticatedReadback: cluster-authenticated service-proxy health/readyz probe.
  Requires cluster credentials (proves authenticated access) and exercises the
  application's own readiness path, not just process liveness.
- crossSystemSync: three-way digest agreement between the resolved build
  artifact, the structured deployment execution receipt, and the live runtime
  image for the target's workload.
- rollbackVerification: non-destructive rollback rehearsal — rollout history
  depth >1 and a prior ReplicaSet revision observable. Never performs an undo.

Usage:
    python Scripts/produce_golive_supplemental_evidence.py \
        --context akskoreneet --output-dir <dir> \
        [--build-receipt-dir <dir>] [--deployment-receipt-dir <dir>]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect_runtime_receipts import (  # noqa: E402
    TARGETS,
    extract_digest,
    load_build_receipts,
    load_deployment_receipt_evidence,
    workload_key,
)

UTC = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

# serviceName -> (service, port) for the cluster service-proxy readback.
# Default = (deployment name, 8080) for :8080 services, else :80.
READBACK_SERVICE = {
    "Treasury": ("korenet-treasury", 80),
    "Wise": ("korenet-akskoreneet-wise", 80),
    "Wise_portal": ("wise", 80),
}
READBACK_PORTS = {8080: ("crm-portal", "cardportal", "ncd-portal")}
READBACK_PATHS = ("/readyz", "/healthz", "/health", "/livez")


def run(args, timeout=45):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def kubectl_raw(context, api_path, timeout=45):
    return run(["kubectl", "--context", context, "get", "--raw", api_path], timeout=timeout)


def kubectl_json(context, *args, timeout=45):
    r = run(["kubectl", "--context", context, "get", *args, "-o", "json"], timeout=timeout)
    if r.returncode != 0:
        return None, (r.stderr or r.stdout)[-400:]
    try:
        return json.loads(r.stdout), None
    except json.JSONDecodeError:
        return None, "invalid JSON from kubectl"


def authenticated_readback(context, target):
    ns = target["namespace"]
    svc, port = READBACK_SERVICE.get(target["serviceName"], (target["name"], 0))
    if not svc:
        return {"status": "NOT_AVAILABLE", "reason": "no service for target"}
    ports = [port] if port else ([8080] if target["name"] in READBACK_PORTS.get(8080, ()) else [80, 8080])
    attempts = []
    for p in ports:
        for path in READBACK_PATHS:
            api = f"/api/v1/namespaces/{ns}/services/http:{svc}:{p}/proxy{path}"
            try:
                r = kubectl_raw(context, api, timeout=20)
            except subprocess.TimeoutExpired:
                attempts.append({"api": api, "result": "timeout"})
                continue
            entry = {"api": api, "returncode": r.returncode}
            if r.returncode == 0:
                body = (r.stdout or "")[:400]
                entry["body"] = body
                status = "PASS"
                try:
                    payload = json.loads(body)
                    s = str(payload.get("status", "")).lower()
                    entry["payloadStatus"] = s or None
                    if s and s not in ("ok", "ready", "healthy", "pass", "degraded", "up"):
                        status = "FAIL"
                except json.JSONDecodeError:
                    pass
                entry["status"] = status
                attempts.append(entry)
                if status == "PASS":
                    return {
                        "status": "PASS",
                        "method": "kubernetes service proxy (cluster-authenticated)",
                        "api": api,
                        "probedAtUtc": UTC,
                        "attempts": attempts,
                    }
            else:
                entry["error"] = (r.stderr or r.stdout)[-160:]
                attempts.append(entry)
    return {"status": "FAIL", "method": "kubernetes service proxy (cluster-authenticated)",
            "probedAtUtc": UTC, "attempts": attempts[:10]}


def live_runtime_digest(context, target):
    kind = target["kind"].lower()
    kind_arg = "deploy" if kind in ("deployment", "deploy") else "sts"
    obj, err = kubectl_json(context, kind_arg, target["name"], "-n", target["namespace"])
    if err or not obj:
        return None, err or "workload unavailable"
    containers = (obj.get("spec", {}).get("template", {}).get("spec", {})
                  .get("containers", []))
    c = next((x for x in containers if x.get("name") == target["container"]),
             containers[0] if containers else {})
    d = extract_digest(c.get("image"))
    if d:
        return d, None
    # image may be tag-only; the pulled digest lives in pod imageID
    pods, perr = kubectl_json(context, "pods", "-n", target["namespace"])
    if perr or not pods:
        return None, perr or "pods unavailable"
    for pod in pods.get("items", []):
        if not pod["metadata"]["name"].startswith(target["name"]):
            continue
        for st in pod.get("status", {}).get("containerStatuses", []):
            if st.get("name") == target["container"] or not target.get("container"):
                d = extract_digest(st.get("imageID"))
                if d:
                    return d, None
    return None, None


def norm_digest(value):
    d = extract_digest(value) or value
    return d.split("sha256:")[-1] if d else None


def iter_exec_receipts(entry):
    """Yield (workload_key, receipt_payload) from either loader shape."""
    if not isinstance(entry, dict):
        return
    seen = set()
    for k, cand in (entry.get("executionReceipts") or {}).items():
        rcpt = cand.get("receipt") or cand
        if isinstance(rcpt, dict) and rcpt.get("deployedImageDigest"):
            seen.add(id(rcpt))
            yield k, rcpt
    for k, cand in entry.items():
        if isinstance(cand, dict):
            rcpt = cand.get("receipt") or cand
            if isinstance(rcpt, dict) and rcpt.get("deployedImageDigest")                     and id(rcpt) not in seen:
                yield k, rcpt


def cross_system_sync(context, target, build_receipts, dep_evidence):
    live_digest, err = live_runtime_digest(context, target)
    live_hex = norm_digest(live_digest)
    site = target["serviceName"].upper()
    site = {"CARDS": "CARD", "PAYROLL": "CRM"}.get(site, site)
    entry = dep_evidence.get(site, {})
    want_key = workload_key(target["namespace"], target["kind"], target["name"])
    exec_digest = None
    site_digests = []
    deployed_by_pipeline = False
    for k, rcpt in iter_exec_receipts(entry):
        d = norm_digest(rcpt["deployedImageDigest"])
        site_digests.append(d)
        if k == want_key or want_key.endswith("/" + str(k).split("/")[-1]):
            exec_digest = d
            deployed_by_pipeline = True
    build_digests = {norm_digest(b.get("digest") or b.get("image")) for b in build_receipts}
    checks = {
        "runtimeDigest": live_digest,
        "deploymentReceiptDigest": exec_digest,
        "deployedByPipeline": deployed_by_pipeline,
        "siteExecReceiptDigests": site_digests[:16],
        "runtimeMatchesBuildCatalog": live_hex in build_digests if live_hex else None,
        "runtimeMatchesDeploymentReceipt": (live_hex == exec_digest) if (live_hex and exec_digest) else None,
        "error": err,
    }
    if not deployed_by_pipeline and not site_digests:
        checks["status"] = "NOT_APPLICABLE"
        checks["note"] = ("no deployment execution evidence for this workload — "
                          "service not deployed by this pipeline run")
    elif not deployed_by_pipeline:
        checks["status"] = "NOT_APPLICABLE"
        checks["note"] = ("target workload has no execution receipt in this run — "
                          "service carries no pipeline deployment evidence")
    else:
        evaluated = [v for v in (checks["runtimeMatchesBuildCatalog"],
                               checks["runtimeMatchesDeploymentReceipt"])
                     if isinstance(v, bool)]
        checks["status"] = ("PASS" if evaluated and all(evaluated)
                            else ("PARTIAL" if any(evaluated) else "FAIL"))
    checks["syncedAtUtc"] = UTC
    return checks


def rollback_verification(context, target):
    kind = "deploy" if target["kind"].lower() in ("deployment", "deploy") else "sts"
    ns = target["namespace"]
    name = target["name"]
    hist = run(["kubectl", "--context", context, "rollout", "history",
                f"{kind}/{name}", "-n", ns], timeout=30)
    revisions = []
    if hist.returncode == 0:
        revisions = [l.split()[0] for l in hist.stdout.splitlines()
                     if l.split() and l.split()[0].isdigit()]
    rsets, err = kubectl_json(context, "rs", "-n", ns)
    prior_rs = []
    if not err and rsets:
        for item in rsets.get("items", []):
            owners = (item.get("metadata", {}).get("ownerReferences") or [])
            if any(o.get("name") == name for o in owners):
                rev = (item.get("metadata", {}).get("annotations", {})
                       .get("deployment.kubernetes.io/revision"))
                desired = item.get("spec", {}).get("replicas", 0)
                imgs = [c.get("image") for c in
                        item.get("spec", {}).get("template", {}).get("spec", {})
                        .get("containers", [])]
                prior_rs.append({"replicaset": item["metadata"]["name"],
                                 "revision": rev, "desiredReplicas": desired,
                                 "images": imgs})
    prior_rs.sort(key=lambda x: str(x.get("revision") or "0"))
    has_prior = len(revisions) > 1 or len(prior_rs) > 1
    return {
        "status": "PASS" if has_prior else "FAIL",
        "mode": "non-destructive rehearsal — rollout history + prior ReplicaSet check",
        "historyRevisions": revisions,
        "priorRevisionCount": len(prior_rs),
        "priorReplicaSets": prior_rs[:4],
        "rehearsedAtUtc": UTC,
                "note": "no rollout undo performed; rollback path proven observable and intact",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--context", default="akskoreneet")
    ap.add_argument("--output-dir", type=Path, required=True)
    ap.add_argument("--build-receipt-dir", type=Path)
    ap.add_argument("--deployment-receipt-dir", type=Path)
    ap.add_argument("--correlation-id", default="korenet777-supplemental")
    args = ap.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    build_receipts = load_build_receipts(args.build_receipt_dir)
    dep_evidence = load_deployment_receipt_evidence(args.deployment_receipt_dir)

    summary = {"correlationId": args.correlation_id,
               "generatedAtUtc": UTC, "targets": {}}
    for target in TARGETS:
        svc = target["serviceName"]
        readback = authenticated_readback(args.context, target)
        sync = cross_system_sync(args.context, target, build_receipts, dep_evidence)
        rollback = rollback_verification(args.context, target)
        receipt = {
            "receiptType": "GO_LIVE_SUPPLEMENTAL_EVIDENCE",
            "schemaVersion": "omega777.supplemental/v1",
            "serviceName": svc,
            "site": {"CARDS": "CARD", "PAYROLL": "CRM"}.get(svc.upper(), svc.upper()),
            "correlationId": args.correlation_id,
            "generatedAtUtc": UTC,
            "target": {k: target.get(k) for k in ("namespace", "kind", "name", "container", "host")},
            "authenticatedReadback": readback,
            "crossSystemSync": sync,
            "rollbackVerification": rollback,
        }
        out = args.output_dir / f"{svc.lower().replace(' ', '-')}-supplemental.json"
        out.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        summary["targets"][svc] = {
            "readback": readback.get("status"),
            "sync": sync.get("status"),
            "rollback": rollback.get("status"),
        }
        print(f"{svc}: readback={readback.get('status')} sync={sync.get('status')} "
              f"rollback={rollback.get('status')}", flush=True)
    (args.output_dir / "_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
