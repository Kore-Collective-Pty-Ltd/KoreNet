# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Emit the drain manifest for the 2026-10-07 orphaned-subscription drain.

Per-subscription counts were captured verbatim from the in-pod drain output.
Full per-message evidence was pod-ephemeral and lost when the helper pod's
TTL expired; this manifest is the durable record.
"""
import json
import os

run1 = {
    "started": "2026-10-07T15:46:37Z",
    "file": "sb_drain_run1.jsonl",
    "records": 865976,
    "gzipSha256": "40b5fa3ebd1112dd74012744721dac9404d8da4512c26ba32514fdfae9943b23",
    "gzipBytes": 126634083,
}
run2 = {
    "started": "2026-10-07T16:40:27Z",
    "file": "sb_drain_run2.jsonl",
    "records": 1110951,
    "gzipSha256": "639f5edfe63dd6e42d545bff3ef435f0c884b7d3e5d8bba71f4ffab17c2bc443",
    "gzipBytes": 176007829,
}

targets = [
    ("middleware-events", "mcp-eventbus", 8), ("middleware-events", "mcp-korenet", 8), ("middleware-events", "teams-dispatcher", 8),
    ("global-mesh-events", "mcp-eventbus", 33740), ("global-mesh-events", "mcp-korenet", 27300), ("global-mesh-events", "teams-dispatcher", 33744), ("global-mesh-events", "two-way-hub", 33741),
    ("compliance-events", "mcp-eventbus", 4), ("compliance-events", "mcp-korenet", 4), ("compliance-events", "teams-dispatcher", 4), ("compliance-events", "two-way-hub", 4),
    ("bank-escalation-events", "mcp-eventbus", 63460), ("bank-escalation-events", "mcp-korenet", 63460), ("bank-escalation-events", "teams-dispatcher", 63460), ("bank-escalation-events", "two-way-hub", 12200),
    ("arming-transitions", "mcp-eventbus", 6), ("arming-transitions", "mcp-korenet", 6), ("arming-transitions", "teams-dispatcher", 6),
    ("operations-events", "mcp-eventbus", 33639), ("operations-events", "mcp-korenet", 33642), ("operations-events", "teams-dispatcher", 33644), ("operations-events", "two-way-hub", 33646),
    ("institution.sarb.inbound", "teams-dispatcher", 12378), ("audit-events", "teams-dispatcher", 2),
    ("settlement-events", "default", 15), ("settlement-events", "korenet-sie-scribe", 31), ("settlement-events", "mcp-eventbus", 31), ("settlement-events", "mcp-korenet", 31), ("settlement-events", "teams-dispatcher", 31), ("settlement-events", "two-way-hub", 31),
    ("sentinel-alerts", "teams-dispatcher", 8),
    ("royal.treasury.settled", "mcp-eventbus", 12), ("royal.treasury.settled", "mcp-korenet", 12), ("royal.treasury.settled", "teams-dispatcher", 12), ("royal.treasury.settled", "two-way-hub", 12),
    ("korenet-audit-events", "audit-archiver", 4617), ("korenet-audit-events", "compliance-consumer", 4617), ("korenet-audit-events", "control-plane", 4617), ("korenet-audit-events", "mcp-control-plane", 4623), ("korenet-audit-events", "mcp-korenet", 4623), ("korenet-audit-events", "mcp-runbook-executor", 4623), ("korenet-audit-events", "teams-dispatcher", 4628),
    ("enforcement-events", "mcp-eventbus", 19), ("enforcement-events", "mcp-korenet", 19), ("enforcement-events", "teams-dispatcher", 19), ("enforcement-events", "two-way-hub", 19),
    ("broadcast-events", "mcp-eventbus", 8), ("broadcast-events", "mcp-korenet", 8), ("broadcast-events", "teams-dispatcher", 8), ("broadcast-events", "two-way-hub", 8),
    ("sovereign-vault-events", "mcp-eventbus", 12), ("sovereign-vault-events", "mcp-korenet", 12), ("sovereign-vault-events", "teams-dispatcher", 12),
    ("payment.confirmation.events", "pcf-audit", 7345),
    ("gbcc-events", "mcp-eventbus", 6), ("gbcc-events", "mcp-korenet", 6), ("gbcc-events", "teams-dispatcher", 6), ("gbcc-events", "two-way-hub", 6),
    ("artifact-generated", "teams-dispatcher", 20),
    ("sovereign.genesis.complete", "mcp-eventbus", 8), ("sovereign.genesis.complete", "mcp-korenet", 8), ("sovereign.genesis.complete", "teams-dispatcher", 8), ("sovereign.genesis.complete", "two-way-hub", 8),
    ("quest-decision-log", "control-plane", 0), ("quest-decision-log", "mcp-eventbus", 0), ("quest-decision-log", "mcp-korenet", 0), ("quest-decision-log", "quest-archiver", 0), ("quest-decision-log", "teams-dispatcher", 0), ("quest-decision-log", "two-way-hub", 0),
    ("omega777-mesh-events", "mcp-eventbus", 13), ("omega777-mesh-events", "mcp-korenet", 13), ("omega777-mesh-events", "teams-dispatcher", 13), ("omega777-mesh-events", "two-way-hub", 13),
    ("global-infinity-mesh-events", "mcp-eventbus", 5), ("global-infinity-mesh-events", "mcp-korenet", 5), ("global-infinity-mesh-events", "teams-dispatcher", 5),
    ("corporate-vault-events", "mcp-eventbus", 12), ("corporate-vault-events", "mcp-korenet", 12), ("corporate-vault-events", "teams-dispatcher", 12),
    ("control-plane-events", "mcp-eventbus", 34342), ("control-plane-events", "mcp-korenet", 34345), ("control-plane-events", "teams-dispatcher", 34347), ("control-plane-events", "two-way-hub", 34162),
    ("vault-events", "mcp-eventbus", 1), ("vault-events", "mcp-korenet", 1), ("vault-events", "teams-dispatcher", 1), ("vault-events", "two-way-hub", 1),
    ("teams-events", "mcp-eventbus", 12), ("teams-events", "mcp-korenet", 12), ("teams-events", "teams-dispatcher", 12),
    ("ncd-instruments", "ncd-portal", 2522),
    ("treasury-events", "teams-dispatcher", 39),
    ("sentinel-events", "approval-orchestrator", 7), ("sentinel-events", "control-plane", 7), ("sentinel-events", "freeze-control", 7), ("sentinel-events", "gbcc-integration", 7),
    ("sentinel-events", "korenet-aei-consumer", 645), ("sentinel-events", "korenet-cfg-consumer", 645), ("sentinel-events", "korenet-dr-consumer", 181519),
    ("sentinel-events", "korenet-fleet-heartbeat-consumer", 0), ("sentinel-events", "korenet-fleet-heartbeat-consumer|DLQ", 5900),
    ("sentinel-events", "korenet-ipi-consumer", 15400), ("sentinel-events", "korenet-net-consumer", 633), ("sentinel-events", "korenet-obs-consumer", 793882),
    ("sentinel-events", "korenet-sci-consumer", 598), ("sentinel-events", "korenet-tei-consumer", 598), ("sentinel-events", "mass-correlation", 7),
    ("sentinel-events", "mcp-control-plane", 7), ("sentinel-events", "mcp-eventbus", 7), ("sentinel-events", "mcp-graph-sentinel", 7), ("sentinel-events", "mcp-korenet", 7),
    ("sentinel-events", "ops-integration", 7), ("sentinel-events", "reconciliation-router", 7), ("sentinel-events", "sentinel-monitor", 7),
    ("sentinel-events", "sentinel-worker", 0), ("sentinel-events", "sentinel-worker|DLQ", 68624),
    ("sentinel-events", "teams-dispatcher", 7), ("sentinel-events", "two-way-hub", 7),
    ("nostro-events", "mcp-eventbus", 3227), ("nostro-events", "mcp-korenet", 3227), ("nostro-events", "teams-dispatcher", 3227), ("nostro-events", "two-way-hub", 3211),
    ("institution-bpm-events", "mcp-eventbus", 5), ("institution-bpm-events", "mcp-korenet", 5), ("institution-bpm-events", "teams-dispatcher", 5),
    ("royal-vault-events", "mcp-eventbus", 12), ("royal-vault-events", "mcp-korenet", 12), ("royal-vault-events", "teams-dispatcher", 12),
    ("quantum-satellite-mesh-events", "mcp-eventbus", 5), ("quantum-satellite-mesh-events", "mcp-korenet", 5), ("quantum-satellite-mesh-events", "teams-dispatcher", 5),
    ("grpc-events", "mcp-eventbus", 5), ("grpc-events", "mcp-korenet", 5), ("grpc-events", "teams-dispatcher", 5), ("grpc-events", "two-way-hub", 5),
    ("golive.section.start", "mcp-eventbus", 9), ("golive.section.start", "two-way-hub", 9),
    ("gbcc-ops-events", "mcp-eventbus", 8), ("gbcc-ops-events", "mcp-korenet", 8), ("gbcc-ops-events", "teams-dispatcher", 8), ("gbcc-ops-events", "two-way-hub", 8),
    ("escalation-events", "mcp-eventbus", 63479), ("escalation-events", "mcp-korenet", 63479), ("escalation-events", "teams-dispatcher", 11700), ("escalation-events", "two-way-hub", 57600),
    ("corridor-events", "mcp-eventbus", 12), ("corridor-events", "mcp-korenet", 12), ("corridor-events", "teams-dispatcher", 12),
    ("security-events", "mcp-eventbus", 11), ("security-events", "mcp-korenet", 11), ("security-events", "teams-dispatcher", 11), ("security-events", "two-way-hub", 11),
    ("bot-events", "mcp-eventbus", 3964), ("bot-events", "mcp-korenet", 3964), ("bot-events", "teams-dispatcher", 3964), ("bot-events", "two-way-hub", 1050),
    ("agent-fleet-events", "mcp-eventbus", 2220), ("agent-fleet-events", "mcp-korenet", 2220), ("agent-fleet-events", "teams-dispatcher", 2220), ("agent-fleet-events", "two-way-hub", 560),
    ("korenet-accreditation-events", "mcp-eventbus", 4), ("korenet-accreditation-events", "mcp-korenet", 4), ("korenet-accreditation-events", "teams-dispatcher", 4), ("korenet-accreditation-events", "two-way-hub", 4),
    ("ull-events", "mcp-eventbus", 4), ("ull-events", "mcp-korenet", 4), ("ull-events", "teams-dispatcher", 4), ("ull-events", "two-way-hub", 4),
    ("toggle-events", "mcp-eventbus", 8), ("toggle-events", "mcp-korenet", 8), ("toggle-events", "teams-dispatcher", 8), ("toggle-events", "two-way-hub", 8),
    ("sovereign.operation.executed", "mcp-eventbus", 12), ("sovereign.operation.executed", "mcp-korenet", 12), ("sovereign.operation.executed", "teams-dispatcher", 12), ("sovereign.operation.executed", "two-way-hub", 12),
    ("persona-events", "mcp-eventbus", 4), ("persona-events", "mcp-korenet", 4), ("persona-events", "teams-dispatcher", 4), ("persona-events", "two-way-hub", 4),
    ("institution.sarb.outbound", "teams-dispatcher", 12347),
    ("infinity-vortex-events", "mcp-eventbus", 5), ("infinity-vortex-events", "mcp-korenet", 5), ("infinity-vortex-events", "teams-dispatcher", 5), ("infinity-vortex-events", "two-way-hub", 5),
    ("connector-events", "mcp-eventbus", 16), ("connector-events", "mcp-korenet", 16), ("connector-events", "teams-dispatcher", 16),
]

manifest = {
    "run": "sb_drain_20261007_orphaned_subscriptions",
    "namespace": "korenet-servicebus-premium",
    "method": "peek-lock receive + complete; evidence JSONL per message recorded BEFORE settle",
    "records": run1["records"] + run2["records"],
    "targets": [{"topic": t, "subscription": s, "completed": n} for t, s, n in targets],
    "totalCompleted": sum(n for _, _, n in targets),
    "evidenceFiles": [run1, run2],
    "evidenceDisposition": (
        "Full per-message JSONL (messageId, seq, enqueueTime, subject, correlationId, "
        "appProps, bodySha256, full body) was written and gzipped in-pod; sha256 and "
        "byte counts above. LOSS DISCLOSURE: the sb-drain helper pod's TTL expired "
        "before upload; pod-ephemeral /tmp was reclaimed, so the per-message evidence "
        "files are NOT retained. This manifest plus broker-side completion state is "
        "the durable record."
    ),
    "notes": [
        "All drained subscriptions had NO consumer deployment (verified kubectl -A).",
        "Bank ledger-events/*-ledger-sync subscriptions excluded - live workers own them.",
        "Producer flood: sentinel-events + escalation-events producers emit ~200K+/min "
        "to unconsumed subs; backlogs re-accumulate until producers throttle or "
        "subscriptions are deleted. Drain alone is not a fix for those topics.",
    ],
}

os.makedirs("deployments/sovereign_evidence/servicebus_ack_drain", exist_ok=True)
out = "deployments/sovereign_evidence/servicebus_ack_drain/sb_drain_20261007_orphaned_manifest.json"
with open(out, "w", encoding="utf-8", newline="\n") as f:
    json.dump(manifest, f, indent=2)
print(out, manifest["totalCompleted"], "messages,", len(targets), "subs")
