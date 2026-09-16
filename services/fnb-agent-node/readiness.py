"""FNB production-readiness orchestrator.

Runs every probe in section-18 order (A..O), assembles the checks, and hands
them to the pure state machine. Nothing here decides a state — it only gathers
evidence — which keeps the "is FNB ready" answer reproducible and auditable.

The whole evaluation is READINESS_ONLY. ``probe.assert_probe_safe`` gates every
outbound call, so this module cannot initiate, execute or reverse anything even
if a future edit tries to.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import probe
import states
from states import Check, Readiness, Verdict

from config import FnbNodeConfig


def evaluate_readiness(
    config: FnbNodeConfig,
    *,
    publisher: Any,
    store: Any,
    correlation_id: Optional[str] = None,
    include_network: bool = True,
    deep: bool = True,
) -> Dict[str, Any]:
    """Full A..O readiness evaluation. Returns a structured, publishable report.

    ``deep=False`` reports configuration without performing dependency I/O. The
    kubelet readiness probe uses it: a probe that opens an AMQP link and several
    database round trips per cycle makes pod readiness a function of third-party
    latency, and a slow dependency then rolls every replica out of service.
    """
    correlation_id = correlation_id or str(uuid.uuid4())
    started = datetime.now(timezone.utc)
    checks: List[Check] = []

    # A / O — node identity and deployment posture.
    checks.append(probe.probe_configuration(config))
    checks.append(probe.probe_node(config))
    checks.append(probe.probe_deployment())

    # B / C — endpoint coordinates and the network path to the bank.
    endpoint_check = probe.probe_endpoint(config)
    checks.append(endpoint_check)

    host, port = probe.endpoint_host_port(config.endpoint)
    if include_network and host:
        checks.append(probe.probe_dns(host))
        checks.append(probe.probe_tcp(host, port))
        tls_check, chain_check, mtls_check = probe.probe_tls(host, port)
        checks.extend((tls_check, chain_check, mtls_check))
        bank_check, date_header = probe.probe_http(
            config.endpoint, method="GET", path="/"
        )
        checks.append(bank_check)
        checks.append(probe.probe_clock(date_header, config.max_clock_skew_s))
    else:
        pending = (
            "skipped: no endpoint configured"
            if not host
            else "skipped: network probing disabled for this evaluation"
        )
        for name in (
            states.DNS,
            states.NETWORK,
            states.TLS,
            states.CERTIFICATE_CHAIN,
            states.MTLS,
            states.BANK_AGENT,
            states.CLOCK,
        ):
            checks.append(Check(name, Verdict.PENDING, pending))

    # F — credentials and authentication capability.
    credentials = probe.probe_credentials(config)
    checks.append(credentials)
    checks.append(probe.probe_authentication(config, credentials))

    # G / H / I / J — fabric bindings.
    service_bus_check = probe.probe_service_bus(config, publisher=publisher, deep=deep)
    checks.append(service_bus_check)
    checks.append(probe.probe_vault(config, store=store, deep=deep))
    primary, shadow = probe.probe_ledger(config, store=store, deep=deep)
    checks.extend((primary, shadow))

    # K / L — pipeline.
    sync_check, recon_check = probe.probe_pipeline(config, store=store, deep=deep)
    checks.extend((sync_check, recon_check))

    # M / N — observability and audit.
    monitoring, audit = probe.probe_observability(
        config, publisher=publisher, store=store, service_bus=service_bus_check
    )
    checks.extend((monitoring, audit))

    readiness: Readiness = states.evaluate(
        checks, production_enabled=config.production_enabled
    )

    return {
        "bankId": config.bank_id,
        "bankName": config.bank_name,
        "environment": config.environment,
        "region": config.region,
        "nodeId": config.agent_node_id,
        "bankAgentNodeId": config.bank_agent_node_id,
        "mode": "READINESS_ONLY" if deep else "READINESS_ONLY_SHALLOW",
        "correlationId": correlation_id,
        "evaluatedAt": started.isoformat(),
        "durationMs": round(
            (datetime.now(timezone.utc) - started).total_seconds() * 1000, 1
        ),
        **readiness.as_dict(),
    }


# Section-4 summary lines, in the order the operator asked for them.
_SUMMARY_ROWS = (
    ("KoreNet Agent.Node", states.NODE),
    ("Bank Agent.Node", states.BANK_AGENT),
    ("DNS", states.DNS),
    ("Network", states.NETWORK),
    ("TLS", states.TLS),
    ("mTLS", states.MTLS),
    ("Credentials", states.CREDENTIALS),
    ("Service Bus", states.SERVICE_BUS),
    ("Vault", states.VAULT),
    ("Primary Ledger", states.PRIMARY_LEDGER),
    ("Shadow Ledger", states.SHADOW_LEDGER),
    ("Reconciliation", states.RECONCILIATION),
    ("Ledger Sync", states.LEDGER_SYNC),
)


def summarise(report: Dict[str, Any]) -> str:
    """Human-readable FNB READINESS block."""
    by_name = {c["check"]: c for c in report.get("checks", [])}

    def word(name: str) -> str:
        verdict = by_name.get(name, {}).get("verdict", "UNKNOWN")
        return {
            "PASS": "READY",
            "PENDING": "PENDING",
            "BLOCKED": "BLOCKED",
            "FAIL": "FAILED",
            "SKIPPED": "SKIPPED",
            "UNKNOWN": "UNKNOWN",
        }.get(verdict, verdict)

    lines = [
        f"## FNB READINESS — {report['environment']} / {report['region']}",
        f"correlationId: {report['correlationId']}   evaluated: {report['evaluatedAt']}",
        "",
    ]
    width = max(len(label) for label, _ in _SUMMARY_ROWS) + 2
    for label, name in _SUMMARY_ROWS:
        lines.append(f"{label:<{width}}{word(name)}")
    lines.append(
        f"{'Production':<{width}}{'READY' if report.get('productionReady') else 'PENDING'}"
    )
    lines.append("")
    lines.append(f"STATE: {report['state']}")
    gaps = report.get("blockingGaps") or []
    if gaps:
        lines.append("")
        lines.append("Blocking gaps:")
        lines.extend(f"  - {g}" for g in gaps)
    return "\n".join(lines)
