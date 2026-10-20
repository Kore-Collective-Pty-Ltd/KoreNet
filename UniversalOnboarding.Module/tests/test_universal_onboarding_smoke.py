"""Universal Onboarding Module — smoke test.

Verifies the service surfaces required by the KoreNation onboarding directive:
health/readiness, registry reads, onboarding initiation, and the DSM surface.
Run the module locally (requires a MSSQL connection string) then:

    python test_universal_onboarding_smoke.py [base_url]
"""

import json
import os
import sys
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080"
ACTOR = {"X-Kore-Actor": "smoke-test", "Content-Type": "application/json"}


def req(method: str, path: str, body=None, expect=(200, 201)):
    url = f"{BASE}{path}"
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data=data, method=method, headers=ACTOR)
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            status = resp.status
            payload = json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        status, payload = e.code, e.read().decode()
    assert status in expect, f"{method} {path} -> {status}: {payload}"
    return payload


def main() -> int:
    checks = 0

    # Liveness / readiness
    for path in ("/health", "/healthz", "/readyz"):
        req("GET", path)
        checks += 1

    # Registries (§12-§13, §53)
    for path in (
        "/api/templates",
        "/api/capabilities",
        "/api/modules",
        "/api/policies",
        "/api/jurisdictions",
    ):
        result = req("GET", path)
        assert isinstance(result, list) and result, f"{path} empty"
        checks += 1

    # Onboarding lifecycle — initiate (§6)
    app = req(
        "POST",
        "/api/onboarding",
        {
            "kind": "BANK",
            "subtype": "commercial-bank",
            "entityName": "Smoke Test Bank",
            "jurisdiction": "ZA",
            "entryChannel": "public_portal",
        },
    )
    for key in (
        "onboardingId",
        "candidateTenantId",
        "koreId",
        "workflowId",
        "correlationId",
    ):
        assert app.get(key), f"missing {key}"
    checks += 1

    oid = app["onboardingId"]
    req("GET", f"/api/onboarding/{oid}")
    req("PATCH", f"/api/onboarding/{oid}", {"templateKey": "commercial-bank"})
    req("POST", f"/api/onboarding/{oid}/submit")
    req("POST", f"/api/onboarding/{oid}/template", {"templateKey": "commercial-bank"})
    checks += 4

    # Approval chain (bank: compliance → risk → security → operations → final)
    for stage in ("compliance", "risk", "security", "operations", "final"):
        req(
            "POST",
            f"/api/onboarding/{oid}/approve",
            {"stage": stage, "decision": "APPROVED"},
        )
        checks += 1

    # Blueprint → DSM (§23-§24)
    req("POST", f"/api/onboarding/{oid}/blueprint")
    dsm = req("POST", f"/api/dsm/{oid}/generate")
    assert dsm["state"] == "GENERATED" and len(dsm["hash"]) == 64
    checks += 2

    validated = req("POST", f"/api/dsm/{dsm['dsmId']}/validate")
    assert validated["valid"], validated["errors"]
    for stage in ("compliance", "risk", "security", "operations", "final"):
        req(
            "POST",
            f"/api/dsm/{dsm['dsmId']}/approve",
            {"stage": stage, "decision": "APPROVED", "signature": "smoke"},
        )
        checks += 1

    plan = req("POST", f"/api/dsm/{dsm['dsmId']}/plan")
    assert plan["state"] == "PLANNED"
    req("POST", f"/api/dsm/plans/{plan['planId']}/apply")
    req("POST", f"/api/dsm/plans/{plan['planId']}/complete")
    checks += 3

    # History + graph
    req("GET", f"/api/dsm/{oid}/history")
    req("GET", f"/api/graph/{oid}")
    checks += 2

    print(f"SMOKE OK — {checks} checks passed against {BASE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
