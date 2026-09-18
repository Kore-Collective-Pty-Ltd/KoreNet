"""READINESS_ONLY probe of FNB endpoints, executed inside the SA bank cluster.

Uses the Agent.Node's own probe module, so the same safety interlocks apply:
only GET/HEAD/OPTIONS, and any path that could move money is refused before a
socket opens. Nothing here authenticates, and nothing submits a transaction.
"""

import json
import sys

sys.path.insert(0, "/app")

import probe  # noqa: E402

TARGETS = [
    # api.p.fnb.co.za is the gateway FNB declares in its issued KORE_COLLECTIVE.yaml, and
    # the only host our credentials authenticate against. api.fnb.co.za IS live under
    # /apigateway — measured 2026-09-18, it answers invalid_client to those same
    # credentials. Probing its ROOT is what produced the earlier "serves no API"
    # conclusion; the root is dead and /apigateway is not, so probe both and keep the
    # distinction visible. Which host is production is FNB's to confirm.
    ("issued-gateway", "https://api.p.fnb.co.za/apigateway"),
    ("alternate-gateway", "https://api.fnb.co.za/apigateway"),
    ("alternate-root-known-dead", "https://api.fnb.co.za"),
    ("fnbconnect-unverified", "https://api.fnbconnect.co.za/apigateway"),
]

report = {"podLocalIp": None, "targets": []}

for label, endpoint in TARGETS:
    host, port = probe.endpoint_host_port(endpoint)
    entry = {
        "label": label,
        "endpoint": endpoint,
        "host": host,
        "port": port,
        "checks": [],
    }

    dns = probe.probe_dns(host, timeout=6.0)
    entry["checks"].append(dns.as_dict())

    tcp = probe.probe_tcp(host, port, timeout=10.0)
    entry["checks"].append(tcp.as_dict())
    if tcp.evidence and tcp.evidence.get("podLocalIp"):
        report["podLocalIp"] = tcp.evidence["podLocalIp"]

    if tcp.ok:
        tls, chain, mtls = probe.probe_tls(host, port, timeout=12.0)
        entry["checks"].extend([tls.as_dict(), chain.as_dict(), mtls.as_dict()])

        http_check, date_header = probe.probe_http(
            endpoint, method="GET", path="/", timeout=20.0
        )
        entry["checks"].append(http_check.as_dict())
        entry["checks"].append(probe.probe_clock(date_header, 120).as_dict())

    report["targets"].append(entry)

# Prove the safety interlock is live in this exact runtime, not just in tests.
interlock = {}
for method, path in (
    ("POST", "/"),
    ("GET", "/paymentExecution/initiate/v1"),
    ("GET", "/transfer"),
):
    try:
        probe.assert_probe_safe(method, path)
        interlock[f"{method} {path}"] = "ALLOWED - INTERLOCK FAILED"
    except probe.UnsafeProbeError as exc:
        interlock[f"{method} {path}"] = f"refused: {exc}"
report["safetyInterlock"] = interlock

print(json.dumps(report, indent=2, default=str))
