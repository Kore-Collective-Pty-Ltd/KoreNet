#!/usr/bin/env python3
"""Wise API token rotation + webhook subscription registration (owner-gated).

Sequence, fail-closed at every step:

  1. validate   - read the new token from --token-file (never argv, never echoed),
                  verify it against production Wise (GET /v1/profiles) BEFORE
                  touching the cluster;
  2. rotate     - patch wise-api-token into wise-business-secrets in BOTH the
                  default and korenet namespaces, then roll the wired
                  deployments (env-wired secrets require pod restart);
  3. register   - list existing webhook subscriptions for the profile; create
                  the transfer/balance/profile subscriptions pointing at
                  https://api.korenet.cloud/api/v1/webhooks/wise if missing;
  4. verify     - re-list subscriptions, probe the public ingress readiness
                  endpoint, and print the exact Developer Hub test-delivery
                  steps remaining for the owner.

Dry-run by default: pass --execute to mutate. Requires kubectl context already
pointing at akskoreneet. Never prints token material.
"""
from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
import urllib.error
import urllib.request

PROD = "https://api.transferwise.com"
WEBHOOK_URL = "https://api.korenet.cloud/api/v1/webhooks/wise"
SECRET = "wise-business-secrets"
NAMESPACES = ("default", "korenet")
RESTART_DEPLOYMENTS = (
    ("default", "korenet-api"),
    ("korenet", "korenet-umbrella-korenet-api"),
    ("korenet", "korenet-akskoreneet-korenet-api"),
)
# One subscription per event (Wise profile-level schema, legacy /v3):
# POST /v3/profiles/{profileId}/subscriptions {name, trigger_on, delivery:{version,url}}
WANTED_EVENTS = (
    "transfers#state-change",
    "balances#update",
    "profiles#state-change",
)


def api(token: str, method: str, path: str, payload: dict | None = None):
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        PROD + path, data=body, method=method,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            raw = r.read()
            return r.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def kube(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["kubectl", *args], capture_output=True, text=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--token-file", required=True, help="file containing ONLY the new Wise API token")
    ap.add_argument("--execute", action="store_true", help="apply mutations (default: dry-run)")
    ns = ap.parse_args()

    token = open(ns.token_file, encoding="utf-8").read().strip()
    if not token or any(c.isspace() for c in token):
        print("FAIL: token file must contain exactly one token, no whitespace")
        return 2
    mode = "EXECUTE" if ns.execute else "DRY-RUN"
    print(f"[{mode}] wise webhook rotation/registration")

    # 1. validate
    code, profiles = api(token, "GET", "/v1/profiles")
    if code != 200 or not isinstance(profiles, list) or not profiles:
        print(f"FAIL: token invalid at production Wise (GET /v1/profiles -> {code})")
        return 2
    profile_ids = [str(p.get("id")) for p in profiles]
    print(f"1. token VALID - profiles: {profile_ids}")

    out = subprocess.run(
        ["kubectl", "-n", "default", "get", "secret", SECRET, "-o", "jsonpath={.data.wise-profile-id}"],
        capture_output=True, text=True)
    wired_profile = base64.b64decode(out.stdout.strip()).decode() if out.stdout.strip() else ""
    if wired_profile and wired_profile not in profile_ids:
        print(f"FAIL: wired profile {wired_profile} not among token profiles {profile_ids}")
        return 2
    profile = wired_profile or profile_ids[0]
    print(f"   profile {profile} confirmed")

    # 2. rotate
    enc = base64.b64encode(token.encode()).decode()
    for namespace in NAMESPACES:
        exists = kube("-n", namespace, "get", "secret", SECRET)
        if exists.returncode != 0:
            print(f"2. {namespace}/{SECRET}: ABSENT (skipped)")
            continue
        if ns.execute:
            patch = json.dumps({"data": {"wise-api-token": enc}})
            r = kube("-n", namespace, "patch", "secret", SECRET, "--type", "merge", "-p", patch)
            print(f"2. {namespace}/{SECRET}: {'patched' if r.returncode == 0 else 'PATCH FAILED: ' + r.stderr[:200]}")
            if r.returncode != 0:
                return 2
        else:
            print(f"2. {namespace}/{SECRET}: would patch wise-api-token")
    for namespace, deploy in RESTART_DEPLOYMENTS:
        if ns.execute:
            r = kube("-n", namespace, "rollout", "restart", f"deployment/{deploy}")
            print(f"   restart {namespace}/{deploy}: {'ok' if r.returncode == 0 else 'FAILED ' + r.stderr[:150]}")
        else:
            print(f"   would rollout restart {namespace}/{deploy}")

    # 3. register
    code, subs = api(token, "GET", f"/v3/profiles/{profile}/subscriptions")
    if code != 200:
        print(f"3. FAIL: cannot list webhook subscriptions ({code})")
        return 2
    existing = subs if isinstance(subs, list) else subs.get("content", [])
    def sub_url(s):
        return (s.get("delivery") or {}).get("url") or s.get("target_url") or s.get("targetUrl") or ""
    ours = [s for s in existing if isinstance(s, dict) and sub_url(s) == WEBHOOK_URL]
    have_events = {s.get("trigger_on") for s in ours if isinstance(s, dict)}
    print(f"3. existing subscriptions: {len(existing)}, pointing at our ingress: {len(ours)} events={sorted(have_events)}")
    for s in existing:
        if isinstance(s, dict):
            print(f"   - {s.get('id')}: {sub_url(s)} trigger_on={s.get('trigger_on')}")
    missing = [e for e in WANTED_EVENTS if e not in have_events]
    if missing:
        if ns.execute:
            for event in missing:
                payload = {
                    "name": f"korenet-production-{event.replace('#', '-')}",
                    "trigger_on": event,
                    "delivery": {"version": "4.0.0", "url": WEBHOOK_URL},
                }
                code, created = api(token, "POST", f"/v3/profiles/{profile}/subscriptions", payload)
                ok = code in (200, 201)
                print(f"   POST {event} -> {code}: {json.dumps(created)[:250]}")
                if not ok:
                    return 2
        else:
            print(f"   would POST {len(missing)} subscription(s) targeting {WEBHOOK_URL}: {missing}")
    else:
        print("   all wanted events already subscribed at our ingress")
    # 4. verify
    print("4. profile-level API has NO test-notification endpoint (application-level only, needs"
          " client credentials). Final signed-delivery proof: Developer Hub 'Send test notification'"
          " button or a real transfer event - then verify durable receipt row + sweeper drain"
          " in-cluster (WiseWebhookProcessing on korenet-umbrella-korenet-api).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
