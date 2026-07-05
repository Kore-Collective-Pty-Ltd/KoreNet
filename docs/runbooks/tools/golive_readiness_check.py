#!/usr/bin/env python3
"""
GO-LIVE readiness check for RB-MASTER-SOVEREIGN-FULL-STACK-V1.

READ-ONLY. NEVER ARMS. NEVER MUTATES. NEVER CALLS runbooks.execute.

This tool only performs HTTP GET health probes and (optionally) a read-only
kubectl deployment-readiness sample, then reports green/red against the
preconditions in docs/runbooks/GO_LIVE_AUTHORIZATION_CHECKLIST.md.

It authorizes nothing. Arming remains a human, quorum-gated decision.

Usage:
    python golive_readiness_check.py [--registry PATH] [--timeout SEC]
                                     [--no-planes] [--kubectl]
                                     [--json OUT.json]

Exit code 0 = all *probed* checks green; non-zero = at least one red /
not-configured (fail-closed). Manual checklist items are never auto-passed.
"""
from __future__ import annotations

import argparse
import json
import os
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

DEFAULT_REGISTRY = os.path.join(
    os.path.dirname(__file__), "..", "..", "..",
    "KoreNet.API", "Fleet", "fleet-sovereign-control-planes.json",
)

# Hard invariant: this module issues GET only. There is intentionally no POST,
# PUT, PATCH, DELETE, no arming flag, and no runbook-executor call anywhere.
_ALLOWED_METHOD = "GET"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def http_get(url: str, timeout: float) -> dict:
    """Read-only GET probe. Returns a result dict; never raises to caller."""
    started = time.monotonic()
    ctx = ssl.create_default_context()
    req = urllib.request.Request(url, method=_ALLOWED_METHOD)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            body = resp.read(4096).decode("utf-8", errors="replace")
            latency = round((time.monotonic() - started) * 1000)
            return {
                "url": url, "ok": 200 <= resp.status < 400,
                "status": resp.status, "latencyMs": latency,
                "body": body[:1024], "error": None, "mtlsEnforced": False,
            }
    except urllib.error.HTTPError as e:
        latency = round((time.monotonic() - started) * 1000)
        # A sovereign, mTLS-gated plane (e.g. api.korenet.cloud) answers an
        # anonymous GET with nginx's client-certificate challenge. That 400
        # proves the zero-trust edge is UP and correctly enforcing mutual TLS
        # — it is a healthy control-plane signal, not an outage. We NEVER weaken
        # mTLS to let an unauthenticated probe through; instead we classify the
        # challenge as reachable+enforced and flag it so the gate stays honest.
        err_body = ""
        try:
            err_body = e.read(1024).decode("utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
        mtls = e.code == 400 and "No required SSL certificate was sent" in err_body
        return {"url": url, "ok": mtls, "status": e.code,
                "latencyMs": latency, "body": err_body[:256] if mtls else None,
                "error": None if mtls else f"HTTP {e.code}",
                "mtlsEnforced": mtls}
    except Exception as e:  # noqa: BLE001 — report, never crash the readiness run
        latency = round((time.monotonic() - started) * 1000)
        return {"url": url, "ok": False, "status": None,
                "latencyMs": latency, "body": None, "error": str(e),
                "mtlsEnforced": False}


def probe_control_planes(registry_path: str, timeout: float) -> list[dict]:
    with open(registry_path, "r", encoding="utf-8") as fh:
        registry = json.load(fh)
    results = []
    for cp in registry.get("controlPlanes", []):
        r = http_get(cp["url"], timeout)
        r.update({"id": cp.get("id"), "plane": cp.get("plane")})
        results.append(r)
    return results


def probe_pnr(timeout: float) -> dict:
    """Read-only PNR preflight. Reports state + killSwitchArmed. Does NOT arm."""
    base = os.environ.get("PNR_PREFLIGHT_URL")
    if not base:
        return {"configured": False, "ok": False,
                "reason": "PNR_PREFLIGHT_URL not set (fail-closed)"}
    url = base.rstrip("/") + "/api/v1/pnr/go-live/status"
    r = http_get(url, timeout)
    state = killswitch = None
    if r.get("body"):
        try:
            data = json.loads(r["body"])
            state = data.get("state")
            killswitch = data.get("killSwitchArmed")
        except json.JSONDecodeError:
            pass
    # GREEN requires a reachable PNR reporting Armed AND killswitch not armed.
    green = bool(r["ok"] and state == "Armed" and killswitch is False)
    return {"configured": True, "ok": green, "url": url,
            "state": state, "killSwitchArmed": killswitch,
            "httpError": r.get("error")}


def kubectl_sample(timeout: float) -> list[dict]:
    """Optional read-only in-cluster deployment readiness sample."""
    try:
        out = subprocess.run(
            ["kubectl", "get", "deploy", "-n", "default",
             "-o", "jsonpath={range .items[*]}{.metadata.name}{\"=\"}"
             "{.status.readyReplicas}{\"/\"}{.spec.replicas}{\"\\n\"}{end}"],
            capture_output=True, text=True, timeout=timeout * 6,
        )
    except Exception as e:  # noqa: BLE001
        return [{"error": str(e)}]
    rows = []
    for line in out.stdout.splitlines():
        if "=" in line:
            name, _, rep = line.partition("=")
            rows.append({"deployment": name, "replicas": rep})
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description="GO-LIVE readiness check (read-only)")
    ap.add_argument("--registry", default=DEFAULT_REGISTRY)
    ap.add_argument("--timeout", type=float, default=5.0)
    ap.add_argument("--no-planes", action="store_true",
                    help="skip control-plane HTTP probes")
    ap.add_argument("--kubectl", action="store_true",
                    help="include read-only in-cluster deployment sample")
    ap.add_argument("--json", dest="json_out", default=None)
    args = ap.parse_args()

    report = {
        "tool": "golive_readiness_check",
        "runbookId": "RB-MASTER-SOVEREIGN-FULL-STACK-V1",
        "mode": "READ_ONLY",
        "armed": False,
        "mutates": False,
        "capturedAt": _utc_now(),
    }

    planes = [] if args.no_planes else probe_control_planes(args.registry, args.timeout)
    pnr = probe_pnr(args.timeout)
    report["controlPlanes"] = planes
    report["pnr"] = pnr
    if args.kubectl:
        report["kubectlSample"] = kubectl_sample(args.timeout)

    planes_total = len(planes)
    planes_green = sum(1 for p in planes if p["ok"])

    # Checklist mapping (Section 1). Only #2 (planes) and #3 (PNR) are
    # machine-verifiable here; the rest are MANUAL and never auto-passed.
    checks = {
        "1_shadow_run_complete": "MANUAL",
        "2_control_planes_healthy": ("GREEN" if planes_total and planes_green == planes_total
                                     else ("AMBER" if planes_green else "RED")) if not args.no_planes else "SKIPPED",
        "3_pnr_armed_killswitch_clear": "GREEN" if pnr["ok"] else "RED",
        "4_no_error_bus_flood": "MANUAL",
        "5_keyvault_secrets_present": "MANUAL",
        "6_rollback_rehearsed": "MANUAL",
        "7_change_window_approved": "MANUAL",
    }
    report["checklist"] = checks
    report["summary"] = {
        "controlPlanesGreen": planes_green,
        "controlPlanesTotal": planes_total,
        "pnrGreen": pnr["ok"],
    }

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2)

    # Human-readable summary
    print("=" * 64)
    print("GO-LIVE READINESS CHECK  ·  READ-ONLY · ARMS NOTHING · MUTATES NOTHING")
    print("RB-MASTER-SOVEREIGN-FULL-STACK-V1  ·  " + report["capturedAt"])
    print("=" * 64)
    if not args.no_planes:
        print(f"Control planes: {planes_green}/{planes_total} healthy")
        for p in planes:
            mark = "OK " if p["ok"] else "RED"
            if p.get("mtlsEnforced"):
                extra = "mTLS-enforced (zero-trust edge up)"
            else:
                extra = p["error"] or f"HTTP {p['status']}"
            print(f"  [{mark}] {p['id']:<26} {p['plane']:<12} {extra}")
    print(f"PNR preflight: {'GREEN' if pnr['ok'] else 'RED'} "
          f"(state={pnr.get('state')}, killSwitchArmed={pnr.get('killSwitchArmed')}, "
          f"configured={pnr.get('configured')})")
    print("-" * 64)
    print("Checklist (Section 1):")
    for k, v in checks.items():
        print(f"  {v:<8} {k}")
    print("-" * 64)
    print("MANUAL items are NOT auto-passed. This tool authorizes nothing.")
    print("Arming remains a human, quorum-gated decision. ARMED=false.")

    # Exit non-zero if any machine-verifiable check is not GREEN (fail-closed).
    machine = [checks["3_pnr_armed_killswitch_clear"]]
    if not args.no_planes:
        machine.append(checks["2_control_planes_healthy"])
    return 0 if all(c == "GREEN" for c in machine) else 1


if __name__ == "__main__":
    sys.exit(main())
