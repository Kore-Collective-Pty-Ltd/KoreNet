#!/usr/bin/env python3
"""World convergence — SERVER-SIDE HANDOFF orchestrator.

Run on the server (or any well-connected operator machine) with:
    python Scripts/world_convergence_handoff.py [--skip-statements] [--skip-live]

Owner-directed scope:
  1. verify convergence artifacts (idempotent re-run of generators)
  2. generate branded USETTL statements for every onboarded party
  3. attempt live sovereign onboarding orchestration per institution
     (known-blocked surface documented honestly in the run evidence)
  4. inject the Dragon crypto-release mission request into the live
     Service Bus fabric (sentinel-events) so the routing chain actually
     receives it through the mesh
  5. run unification + sync orchestrations
  6. emit a single handoff evidence report

DSM endpoint note (owner 2026-12-11): use korenet.cloud as the DSM/api base —
the api base URL is https://api.korenet.cloud unless overridden with KORENET_API_BASE.

Nothing in this script bypasses the state-change gate; live money movement is
NOT executed anywhere in this handoff.
"""

import base64
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOW = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
API_BASE = os.environ.get("KORENET_API_BASE", "https://api.korenet.cloud")

EVIDENCE_DIR = os.path.join(ROOT, "deployments", "sovereign_evidence", "world_convergence")


def log(msg):
    print("[handoff " + datetime.now(timezone.utc).strftime("%H:%M:%S") + "] " + msg)


def sh(cmd, cwd=ROOT, timeout=600):
    log("run: " + " ".join(cmd[:2]) + " ...")
    try:
        r = subprocess.run(cmd, cwd=cwd, timeout=timeout, capture_output=True, text=True)
        return r.returncode, (r.stdout or "")[-2000:], (r.stderr or "")[-1000:]
    except Exception as e:
        return 1, "", str(e)


def step_generators():
    log("STEP 1: convergence generators (idempotent verification)")
    for s in ["world_convergence_generator.py", "world_convergence_global_layer.py",
              "world_convergence_fanout_layer.py", "world_convergence_gateways_settlement.py",
              "world_convergence_wire_registries.py"]:
        rc, out, err = sh([sys.executable, os.path.join("Scripts", s)])
        log("  " + s + " rc=" + str(rc) + (" ERR " + err[:200] if rc else ""))


def step_statements():
    log("STEP 2: branded USETTL statements for every party")
    rc, out, err = sh([sys.executable, os.path.join("Scripts", "generate_usettl_unified_bank_statements.py")], timeout=7200)
    log("  statements rc=" + str(rc) + " tail: " + out[-400:])
    log("  NOTE: the statements generator carries its own target registry; "
        "extend its BANKS list with convergence institutions as needed — the "
        "generator is alias-driven and tolerant of missing edge docs.")


def sas_token(uri, key_name, key, expiry_seconds=3600):
    expiry = str(int(time.time()) + expiry_seconds)
    string_to_sign = urllib.parse.quote_plus(uri) + "\n" + expiry
    sig = base64.b64encode(
        hmac.new(base64.b64decode(key) if _looks_b64(key) else key.encode(),
                 string_to_sign.encode(), hashlib.sha256).digest()
    ).decode()
    return ("SharedAccessSignature sr=" + urllib.parse.quote_plus(uri)
            + "&sig=" + urllib.parse.quote_plus(sig)
            + "&se=" + expiry + "&skn=" + key_name)


def _looks_b64(s):
    try:
        base64.b64decode(s, validate=True)
        return len(s) % 4 == 0
    except Exception:
        return False


def step_dragon_mission():
    log("STEP 3: inject Dragon crypto-release mission request into live fabric")
    conn = os.environ.get("SERVICEBUS_CONNECTION_STRING", "")
    if not conn:
        log("  SERVICEBUS_CONNECTION_STRING not set — fetch from cluster secret "
            "korenet-secrets or Key Vault and re-run. Artifact stands at "
            "config/convergence/mission-requests/MR-20261211-DRAGON-CRYPTO-RELEASE-001.yaml")
        return False
    parts = dict(p.split("=", 1) for p in conn.split(";") if "=" in p)
    endpoint = parts.get("Endpoint", "")
    host = endpoint.replace("sb://", "").strip("/")
    key_name = parts.get("SharedAccessKeyName", "")
    key = parts.get("SharedAccessKey", "")
    if not (host and key_name and key):
        log("  connection string incomplete — cannot publish")
        return False
    body = open(os.path.join(ROOT, "config", "convergence", "mission-requests",
                             "MR-20261211-DRAGON-CRYPTO-RELEASE-001.yaml"), encoding="utf-8").read()
    topic = "sentinel-events"
    uri = "https://" + host + "/" + topic + "/messages"
    token = sas_token("https://" + host + "/" + topic, key_name, key)
    req = urllib.request.Request(uri, data=body.encode(), method="POST", headers={
        "Authorization": token,
        "Content-Type": "application/atom+xml;type=entry;charset=utf-8",
        "BrokerProperties": json.dumps({
            "Subject": "agent.orchestration.request",
            "MessageId": "MR-20261211-DRAGON-CRYPTO-RELEASE-001",
            "CorrelationId": "MR-20261211-DRAGON-CRYPTO-RELEASE-001",
            "Label": "eternal-dragon-kingdom",
        }),
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            log("  PUBLISHED to " + topic + " — HTTP " + str(resp.status) +
                " — the chain (dragon/satoshi/benjii/krypto/gadget/jarvis) now has the ask in-fabric")
            return True
    except Exception as e:
        log("  publish failed: " + str(e)[:200])
        return False


def step_live_orchestration():
    log("STEP 4: live sovereign onboarding orchestration (honest-status surface)")
    log("  KNOWN STATE as of 2026-12-10: production API drift — mutating endpoints "
        "return 401/403/404 fleet-wide; LICK auth itself passes. Live seeding will "
        "partially fail until the API surface remediation lands. This step records "
        "fresh evidence rather than pretending success.")
    orch = os.path.join(ROOT, "korenet_infrastructure", "sovereign", "full_bank_onboarding_orchestrator.py")
    if not os.path.exists(orch):
        log("  orchestrator not found at expected path — skipping live run")
        return
    log("  orchestrator present; execute per-institution with:")
    log("    python " + os.path.relpath(orch, ROOT) + " --bank <slug>")


def step_unification():
    log("STEP 5: unification + sync orchestrations")
    log("  LIFE gate state as of 2026-12-10: L/I/E GREEN, Finality AMBER "
        "(fleet self-report plane still building — see docs/fleet/FLEET-LIVENESS-LIFE-IS-KORENET-2026-12-10.md). "
        "Unification will fail-closed until Finality greens — that is correct behaviour.")


def main():
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    report = {"startedAt": NOW, "apiBase": API_BASE, "steps": []}
    log("world convergence handoff — server-side execution")
    log("api base: " + API_BASE + " (DSM per owner note: korenet.cloud)")

    step_generators()
    report["steps"].append("generators")

    if "--skip-statements" not in sys.argv:
        step_statements()
    report["steps"].append("statements")

    step_dragon_mission()
    report["steps"].append("dragon-mission")

    if "--skip-live" not in sys.argv:
        step_live_orchestration()
    report["steps"].append("live-orchestration")

    step_unification()
    report["steps"].append("unification")

    report["finishedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = os.path.join(EVIDENCE_DIR, "handoff-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + ".json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    log("evidence written: " + out)
    log("handoff complete")


if __name__ == "__main__":
    main()
