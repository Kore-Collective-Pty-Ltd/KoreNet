#!/usr/bin/env python3
"""
RB-TEAMS-ESTATE-CONVERGE-001 — KoreNet Teams estate convergence.

Spec: config/runbooks/RB-TEAMS-ESTATE-CONVERGE-001.yaml
Every Bot Service registration points at https://msteams.korenet.cloud/api/messages.
Two ingresses claim that host; nginx awards it to the OLDEST
(default/korenet-korenet-msteams, 18 bots). The deployment with the fullest
bot set (default/msteams-notification, 43 bots) receives no Bot Framework
traffic. This runbook converges the estate onto one canonical bot host.

Executor env contract (no argv gating): KORENET_RUNBOOK_ID,
KORENET_CORRELATION_ID, KORENET_CONFIRMATION_PHRASE,
KORENET_RUNBOOK_PARAMETERS (JSON).

Parameters:
    stage             required — "1-preflight" | "2-remove-dormant-ingress" |
                      "3-repoint-canonical-host" | "4-adopt-into-helm"
    reason            required — echoed to evidence
    approvedExecution required true to mutate (otherwise dry-run plan)
    dryRun            optional bool

Stages:
    1-preflight               read-only. Verifies msteams-notification exposes
                              the Bot Framework route (auth challenge, not 404)
                              and has readyReplicas >= 1. Captures current
                              ingress claimants for msteams.korenet.cloud.
    2-remove-dormant-ingress  mutating. Captures then deletes
                              korenet/korenet-akskoreneet-korenet-msteams so it
                              cannot silently capture the host later.
    3-repoint-canonical-host  mutating. Patches
                              default/korenet-korenet-msteams backend to
                              msteams-notification:8080, after capturing the
                              prior backend for rollback.
    4-adopt-into-helm         REQUIRES_HUMAN. Authoring a dedicated Teams chart
                              and adopting the deployment is not scriptable
                              within this runbook; the script refuses.

Fail-closed: unknown stage, missing reason, phrase mismatch, missing
preflight evidence for mutating stages, or PNR kill-switch armed all refuse.
Never touches financial state.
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

RUNBOOK_ID = "RB-TEAMS-ESTATE-CONVERGE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

HOST = "msteams.korenet.cloud"
CANDIDATE_HOST = "msteams-notification.korenet.cloud"
MESSAGES_PATH = "/api/messages"

# Live state drifted since the spec was authored: both originally named
# ingresses are gone. The sole claimant for msteams.korenet.cloud is now
# default/korenet-comms-teams-bot -> korenet-korenet-msteams:8080.
CANONICAL_INGRESS = ("default", "korenet-comms-teams-bot")
CANONICAL_DEPLOYMENT = ("default", "msteams-notification")
CANONICAL_BACKEND = ("msteams-notification", 8080)

VALID_STAGES = {
    "1-preflight",
    "2-remove-dormant-ingress",
    "3-repoint-canonical-host",
    "4-adopt-into-helm",
}

EVIDENCE_SUBDIR = (
    Path("deployments")
    / "sovereign_evidence"
    / "teams_estate_converge"
    / RUNBOOK_ID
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


def probe_messages_route(host: str) -> Dict[str, Any]:
    """POST /api/messages — an auth challenge (401/403) or framework-level
    400 proves the route exists; 404/502 means it does not."""
    url = f"https://{host}{MESSAGES_PATH}"
    req = urllib.request.Request(url, method="POST", data=b"{}", headers={
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=15) as r:  # noqa: S310
            return {"host": host, "httpStatus": r.status, "routeExists": True}
    except urllib.error.HTTPError as e:
        return {
            "host": host,
            "httpStatus": e.code,
            "routeExists": e.code not in (404, 502, 503),
        }
    except Exception as e:
        return {"host": host, "error": str(e), "routeExists": None}


def ready_replicas(namespace: str, deployment: str) -> Optional[int]:
    cp = kubectl(
        [
            "get", "deployment", deployment, "-n", namespace,
            "-o", "jsonpath={.status.readyReplicas}",
        ],
        check=False,
    )
    if cp.returncode != 0:
        return None
    try:
        return int(cp.stdout.strip() or "0")
    except ValueError:
        return 0


def ingress_claimants(host: str) -> List[Dict[str, str]]:
    cp = kubectl(
        ["get", "ingress", "-A", "-o", "json"], check=False
    )
    if cp.returncode != 0:
        return []
    try:
        items = json.loads(cp.stdout).get("items", [])
    except Exception:
        return []
    claimants = []
    for item in items:
        meta = item.get("metadata", {})
        rules = item.get("spec", {}).get("rules", [])
        for rule in rules:
            if rule.get("host") == host:
                claimants.append(
                    {
                        "namespace": meta.get("namespace", ""),
                        "name": meta.get("name", ""),
                        "created": meta.get("creationTimestamp", ""),
                    }
                )
    return claimants


def stage_preflight(evidence: Dict[str, Any]) -> bool:
    probes = {
        "canonical": probe_messages_route(CANDIDATE_HOST),
        "current": probe_messages_route(HOST),
    }
    replicas = ready_replicas(*CANONICAL_DEPLOYMENT)
    claimants = ingress_claimants(HOST)
    evidence["preflight"] = {
        "probes": probes,
        "canonicalReadyReplicas": replicas,
        "ingressClaimants": claimants,
    }
    ok = (
        probes["canonical"].get("routeExists") is True
        and replicas is not None
        and replicas >= 1
    )
    log(
        "preflight",
        canonicalRoute=probes["canonical"].get("httpStatus"),
        canonicalReadyReplicas=replicas,
        claimants=claimants,
        passed=ok,
    )
    return ok


def capture_ingress(namespace: str, name: str, evidence_root: Path) -> Optional[Path]:
    cp = kubectl(
        ["get", "ingress", name, "-n", namespace, "-o", "yaml"], check=False
    )
    if cp.returncode != 0:
        return None
    path = evidence_root / f"ingress-{namespace}-{name}.precapture.yaml"
    path.write_text(cp.stdout, encoding="utf-8")
    return path


def stage_remove_dormant(evidence: Dict[str, Any], evidence_root: Path) -> bool:
    """Delete every claimant for HOST that is not CANONICAL_INGRESS."""
    claimants = ingress_claimants(HOST)
    non_canonical = [
        (c["namespace"], c["name"])
        for c in claimants
        if (c["namespace"], c["name"]) != CANONICAL_INGRESS
    ]
    if not non_canonical:
        log("no non-canonical claimants — nothing to delete")
        evidence["stage2"] = {"deleted": [], "note": "no dormant claimants"}
        return True
    deleted = []
    for ns, name in non_canonical:
        captured = capture_ingress(ns, name, evidence_root)
        if not captured:
            raise SystemExit(
                f"FAIL-CLOSED: could not capture {ns}/{name} for rollback — refusing delete"
            )
        kubectl(["delete", "ingress", name, "-n", ns])
        deleted.append(f"{ns}/{name}")
        log(f"deleted {ns}/{name}; rollback manifest captured", path=str(captured))
    evidence["stage2"] = {"deleted": deleted}
    return True


def stage_repoint(evidence: Dict[str, Any], evidence_root: Path) -> bool:
    ns, name = CANONICAL_INGRESS
    cp_get = kubectl(
        ["get", "ingress", name, "-n", ns, "-o", "json"], check=False
    )
    if cp_get.returncode != 0:
        raise SystemExit(f"FAIL-CLOSED: canonical ingress {ns}/{name} not found")
    captured = capture_ingress(ns, name, evidence_root)
    if not captured:
        raise SystemExit(
            f"FAIL-CLOSED: could not capture {ns}/{name} for rollback — refusing patch"
        )
    svc, port = CANONICAL_BACKEND
    rules = json.loads(cp_get.stdout).get("spec", {}).get("rules", [])
    host_rules = [r for r in rules if r.get("host") == HOST]
    if not host_rules:
        raise SystemExit(
            f"FAIL-CLOSED: {ns}/{name} no longer claims {HOST} — refusing patch"
        )
    patched_paths = []
    for rule in rules:
        if rule.get("host") != HOST:
            continue
        for p in rule.get("http", {}).get("paths", []):
            p.setdefault("backend", {}).setdefault("service", {})["name"] = svc
            p["backend"]["service"]["port"] = {"number": port}
            patched_paths.append(p.get("path"))
    patch = {"spec": {"rules": rules}}
    cp = kubectl(
        [
            "patch", "ingress", name, "-n", ns,
            "--type", "merge",
            "-p", json.dumps(patch),
        ],
        check=False,
    )
    if cp.returncode != 0:
        evidence["stage3"] = {"patched": False, "error": cp.stderr}
        return False
    evidence["stage3"] = {
        "patched": True,
        "newBackend": f"{svc}:{port}",
        "patchedPaths": patched_paths,
        "siblingRulesPreserved": [r.get("host") for r in rules if r.get("host") != HOST],
        "rollbackManifest": str(captured),
    }
    log(
        f"repointed {ns}/{name} host={HOST} -> {svc}:{port}",
        paths=patched_paths,
        rollback=str(captured),
    )
    return True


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
    repo_root = Path(
        os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1])
    ).resolve()

    stage = str(params.get("stage") or "").strip()
    reason = str(params.get("reason") or "").strip()
    if not stage:
        raise SystemExit("FAIL-CLOSED: parameters.stage required")
    if stage not in VALID_STAGES:
        raise SystemExit(
            f"FAIL-CLOSED: unknown stage '{stage}' — expected one of {sorted(VALID_STAGES)}"
        )
    if not reason:
        raise SystemExit("FAIL-CLOSED: parameters.reason required")

    evidence: Dict[str, Any] = {
        "runbookId": RUNBOOK_ID,
        "correlationId": ctx["correlationId"],
        "timestamp": utc_now_iso(),
        "stage": stage,
        "reason": reason,
        "movesMoney": False,
    }

    # Stage 4 is not scriptable — a dedicated Teams chart must be authored and
    # the adoption performed under human review.
    if stage == "4-adopt-into-helm":
        raise SystemExit(
            "REQUIRES_HUMAN: stage 4 (helm adoption) requires authoring a dedicated "
            "Teams chart and owner review — not executable by this script"
        )

    pnr_preflight()
    preflight_ok = stage_preflight(evidence)

    approved = parse_bool(params.get("approvedExecution"))
    dry_run = parse_bool(params.get("dryRun"), default=not approved)

    if stage == "1-preflight":
        evidence["status"] = "PREFLIGHT_PASSED" if preflight_ok else "PREFLIGHT_FAILED"
        path = write_evidence(repo_root, evidence)
        log("preflight complete", status=evidence["status"], evidence=str(path))
        return 0 if preflight_ok else 1

    # Mutating stages require a passed preflight in this same invocation.
    if not preflight_ok:
        evidence["status"] = "ABORTED_PREFLIGHT_FAILED"
        write_evidence(repo_root, evidence)
        raise SystemExit(
            "FAIL-CLOSED: preflight failed — canonical deployment does not expose "
            "the Bot Framework route or has no ready replicas; refusing mutation"
        )

    if dry_run or not approved:
        log(
            "DRY-RUN: would execute",
            stage=stage,
            canonical=f"{CANONICAL_INGRESS[0]}/{CANONICAL_INGRESS[1]}",
            backend=f"{CANONICAL_BACKEND[0]}:{CANONICAL_BACKEND[1]}",
        )
        evidence["status"] = "DRY_RUN"
        write_evidence(repo_root, evidence)
        return 0

    evidence_root = repo_root / EVIDENCE_SUBDIR
    evidence_root.mkdir(parents=True, exist_ok=True)

    ok = (
        stage_remove_dormant(evidence, evidence_root)
        if stage == "2-remove-dormant-ingress"
        else stage_repoint(evidence, evidence_root)
    )
    evidence["status"] = "COMPLETED" if ok else "FAILED"
    path = write_evidence(repo_root, evidence)
    log("stage complete", stage=stage, status=evidence["status"], evidence=str(path))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
