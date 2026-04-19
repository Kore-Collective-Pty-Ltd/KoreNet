"""
Per-module Operations blocks: SLA/SLO, runbooks, observability, evidence.
"""

from __future__ import annotations


# Each entry: {
#   "slo": [(metric, target, scope)],
#   "runbooks": [(trigger, action)],
#   "observability": [str],
#   "evidence": [(artefact, anchoring)],
# }
OPERATIONS: dict[str, dict] = {
    "korenet-api": {
        "slo": [
            ("Edge availability", "99.99% per quarter", "per AKS region"),
            ("p95 ingress latency (accepted)", "≤ 180ms", "cold-path, edge-to-accept"),
            ("p99 ingress latency (accepted)", "≤ 450ms", "cold-path, edge-to-accept"),
            ("Accepted throughput", "≥ 18,000 req/s sustained", "per region"),
            ("Signature verification error rate", "≤ 0.1%", "rolling 5-min"),
            ("Time to revocation propagation", "≤ 5s", "edge-to-reject"),
        ],
        "runbooks": [
            (
                "p95 latency breach",
                "Drain to second region via Traffic Manager, "
                "scale out Kestrel pool, capture OTLP span sample, open KorePulse "
                "incident P2, engage KoreDoctor remediation playbook `api-latency-drain`.",
            ),
            (
                "Signature verification error rate breach",
                "Halt affected corridor, "
                "run LICK key-material attestation check, review OCSP responder health, "
                "engage LICK floor supervisor, open Sentinel CRIT-2.",
            ),
            (
                "Revocation gap",
                "Force OCSP cache refresh, verify EntitlementResolver "
                "live path, revoke affected cert class, escalate KoreID supervisor.",
            ),
            (
                "Ingress saturation (KRPT)",
                "Tighten per-identity rate buckets, "
                "drain malicious source IP ranges, open KorePulse P2, assemble "
                "OmniView evidence for sanctions review.",
            ),
        ],
        "observability": [
            "Prometheus scrape on `/metrics` every 15s (req_rate, "
            "lick_verify_ms, ocsp_refresh_ms, entitlement_eval_ms).",
            "OTLP spans exported to Azure Monitor, federated in Grafana.",
            "SignalR stream `korenet.api.ingress.*` for live operator view.",
            "Synthetic probes every 30s from 5 geographic points.",
            "Alertmanager routes by severity → KorePulse / QU.E.S.T. console.",
        ],
        "evidence": [
            ("Ingress attestation", "KoreChain stream `korenet-api.ingress-log`"),
            ("Rejection record", "KorePulse signal + Sentinel evidence pack"),
            ("Revocation propagation", "KoreID revocation ledger + KoreChain"),
            ("SLO breach incident", "Signed incident pack to KoreChain"),
            ("Daily operational attestation", "Signed daily ingress summary"),
        ],
    },
    "korechain": {
        "slo": [
            ("Epoch commit cadence", "250 ms", "validator mesh"),
            ("Merkle-proof serve p95", "≤ 80 ms", "per inclusion proof"),
            ("External anchor cadence", "≤ 60 min", "BTC + ETH"),
            ("Replay divergence rate", "0 per epoch", "nightly replay"),
            (
                "Validator quorum health",
                "≥ 17 of 21 BTC / 28 of 35 ETH / 38 of 48 TRON",
                "continuous",
            ),
        ],
        "runbooks": [
            (
                "Validator quorum below threshold",
                "Activate validator rotation "
                "playbook, engage governance quorum, open KorePulse P1, halt "
                "non-critical commits until quorum restored.",
            ),
            (
                "External anchor gap > 60 min",
                "Verify BTC / ETH client health, "
                "engage AnchorPublisher supervisor, open Sentinel CRIT-1 if gap "
                "exceeds 90 min, halt outbound on affected corridors.",
            ),
            (
                "Replay divergence detected",
                "Halt affected corridor, isolate "
                "divergent epoch, engage ChainStore operator + Sentinel, convene "
                "governance quorum for forensic investigation.",
            ),
            (
                "Anchor verifier mismatch",
                "Halt all outbound traffic, convene "
                "governance quorum, preserve evidence, publish incident attestation.",
            ),
        ],
        "observability": [
            "Per-validator Prometheus scrape (signature-latency, batch-depth).",
            "OTLP spans on every commit, inclusion, anchor and replay.",
            "Grafana dashboard `korechain/operational` + `korechain/governance`.",
            "External chain explorer integration (BTC / ETH / TRON) for anchor verification.",
            "KorePulse stream `korechain.commit.*` and `korechain.anchor.*`.",
        ],
        "evidence": [
            ("Committed epoch", "ChainStore + external BTC/ETH anchor"),
            ("Merkle-proof response", "Signed by proof-service"),
            ("Replay divergence", "Signed divergence envelope to governance"),
            (
                "Validator rotation",
                "Signed governance envelope committed as chain leaf",
            ),
            ("Daily anchor attestation", "Signed daily summary"),
        ],
    },
    "koreid": {
        "slo": [
            ("Certificate issuance p95", "≤ 600 ms", "signer cert path"),
            ("OCSP response p95", "≤ 120 ms", "global"),
            ("Revocation propagation", "≤ 5 s", "edge-to-reject"),
            ("Entitlement decision p95", "≤ 40 ms", "cache hit"),
            ("PKI availability", "99.99% per quarter", "per region"),
        ],
        "runbooks": [
            (
                "Responder latency breach",
                "Scale responder replicas, refresh "
                "stapled OCSP caches, escalate to PKI supervisor, open KorePulse P2.",
            ),
            (
                "Revocation gap",
                "Force global cache invalidation, verify "
                "RevocationCoordinator health, engage LICK for re-attestation.",
            ),
            (
                "PKI ceremony required",
                "Convene tri-party ceremony (operator, "
                "compliance, external notary), follow signed ceremony script, "
                "commit receipts to KoreChain.",
            ),
            (
                "Entitlement-graph inconsistency",
                "Halt entitlement-sensitive "
                "operations, engage graph-store supervisor, reconcile from "
                "KoreChain anchor.",
            ),
        ],
        "observability": [
            "Prometheus scrape on `/metrics` (issue_latency, ocsp_latency, "
            "entitlement_eval_latency, cache_hit_rate).",
            "OTLP spans on every issuance, revocation and entitlement eval.",
            "Grafana dashboard `koreid/pki` + `koreid/entitlement`.",
            "Alertmanager routes by severity → KorePulse / QU.E.S.T. console.",
            "External monitoring of OCSP responder endpoints.",
        ],
        "evidence": [
            ("Certificate issuance", "LICK ReceiptChain + KoreChain anchor"),
            ("Revocation event", "KoreID revocation ledger + KoreChain"),
            ("Entitlement decision", "Signed decision with persona + corridor binding"),
            ("Ceremony receipt", "Tri-party signed pack committed to KoreChain"),
            ("Daily PKI attestation", "Signed daily summary"),
        ],
    },
    "korevault": {
        "slo": [
            ("Posting latency p95", "≤ 50 ms", "double-entry write"),
            ("APO transition latency p95", "≤ 220 ms", "VISIBLE → DEPENDABLE"),
            ("PayLockXLock acquire p95", "≤ 90 ms", "uncontended"),
            ("Reconciliation cadence", "Daily 23:00 UTC", "per nostro"),
            ("Drift score", "0", "per corridor continuous"),
        ],
        "runbooks": [
            (
                "Posting invariant breach",
                "Halt affected pool, engage KoreVault "
                "supervisor + Sentinel, reconcile from KoreChain, open CRIT-1.",
            ),
            (
                "Lock contention",
                "Tighten fair-queue policy, scale lock manager "
                "replicas, open KorePulse P2, engage KoreDoctor playbook.",
            ),
            (
                "Reconciliation divergence",
                "Open OmniView drift event, halt "
                "corridor outbound, engage nostro-counterparty operations, "
                "archive divergence evidence.",
            ),
            (
                "Extraction gate failure",
                "Halt EXTRACTED transitions, verify "
                "PayLockX quorum, KoreChain anchor, KoreTreasury sign-off; "
                "open Sentinel CRIT if any missing.",
            ),
        ],
        "observability": [
            "Prometheus scrape (post_latency, apo_transition_ms, "
            "lock_queue_depth, drift_score).",
            "OTLP spans on every posting, transition, hold, release.",
            "Grafana dashboard `korevault/<pool>` and `korevault/audit`.",
            "OmniView drift-score feed cross-referenced per corridor.",
            "Daily nostro reconciliation dashboard.",
        ],
        "evidence": [
            ("Posting", "LICK-signed; KoreChain anchor"),
            ("APO transition", "KoreChain anchor per transition"),
            ("Encumbrance", "Signed hold + release envelope"),
            ("Daily reconciliation", "Signed reconciliation attestation"),
            ("Extraction", "Multi-signature + treasury sign-off + double-anchor"),
        ],
    },
    "korepulse": {
        "slo": [
            ("Signal ingest p95", "≤ 20 ms", "edge to enrichment"),
            ("SignalR fan-out p95", "≤ 150 ms", "edge to subscriber"),
            ("Golden-signal alert latency", "≤ 10 s", "breach to alert"),
            ("Remediation playbook success rate", "≥ 97%", "rolling 7-day"),
            ("Drift-score publish cadence", "1 Hz", "per corridor"),
        ],
        "runbooks": [
            (
                "Ingest lag",
                "Scale enrichment workers, open KorePulse P2, "
                "verify time-discipline, engage KoreDoctor playbook.",
            ),
            (
                "Fan-out starvation",
                "Tighten subscription scope, scale hub " "replicas, open KorePulse P2.",
            ),
            (
                "Remediation failure",
                "Halt automated remediation for the "
                "affected playbook, escalate to QU.E.S.T., open Sentinel review.",
            ),
            (
                "Drift-score stuck",
                "Verify tier collectors, force "
                "DriftScoreComputer restart, open OmniView CRIT if persists.",
            ),
        ],
        "observability": [
            "Prometheus scrape (signal_ingress_rate, fanout_latency, "
            "remediation_success_rate, drift_publish_cadence).",
            "OTLP spans on every signal ingest and fan-out.",
            "Grafana dashboard `korepulse/signals`.",
            "Self-monitoring dashboard for KorePulse itself.",
            "KoreDoctor execution trace fed back into telemetry.",
        ],
        "evidence": [
            ("Signal ingest", "LICK-signed by emitting service"),
            ("Remediation execution", "Signed remediation receipt"),
            ("Golden-signal baseline", "Weekly signed baseline attestation"),
            ("Drift attestation", "Daily signed drift summary"),
            ("Incident timeline", "Signed incident pack"),
        ],
    },
    "sentinel": {
        "slo": [
            ("State-transition evaluation p95", "≤ 80 ms", "KRPT engine"),
            ("Dossier assembly p95", "≤ 1.5 s", "terminal state"),
            ("Shadow-mode latency", "≤ 2× live-fire", "dry-run environment"),
            ("Shadow-vs-live delta", "≤ 0.5% per KRPT", "rolling 24h"),
            ("FROZEN clearance SLA", "≤ 4 h", "supervisor quorum"),
        ],
        "runbooks": [
            (
                "KRPT regression",
                "Halt rule, revert to prior signed version, "
                "engage governance quorum, open Sentinel CRIT.",
            ),
            (
                "Shadow delta breach",
                "Block rule promotion, extend shadow-mode "
                "to ≥72h, engage operator review.",
            ),
            (
                "FROZEN state overload",
                "Engage supervisor quorum, triage by "
                "corridor risk, escalate legal-hold candidates.",
            ),
            (
                "External-authority freeze request",
                "Verify bilateral MLAT, engage "
                "Governor, preserve evidence, coordinate with external authority; record "
                "as `FROZEN` with external-authority witness.",
            ),
        ],
        "observability": [
            "Prometheus scrape (krpt_eval_latency, dossier_assembly_ms, "
            "shadow_live_delta, frozen_count).",
            "OTLP spans on every state transition.",
            "Grafana dashboard `sentinel/<corridor>` + `sentinel/shadow`.",
            "KorePulse signal stream `sentinel.state.changed`.",
            "Daily dossier-summary export to KoreChain.",
        ],
        "evidence": [
            ("State transition", "Signed KRPT evaluation + KoreChain leaf"),
            ("Terminal dossier", "Signed composite dossier committed to KoreChain"),
            ("Shadow-mode promotion", "Signed promotion attestation"),
            ("FROZEN clearance", "Signed supervisor-quorum envelope"),
            (
                "External-authority `FROZEN` lift",
                "Governor-signed + external-authority envelope",
            ),
        ],
    },
    "gbcc": {
        "slo": [
            ("SWIFT dispatch p95", "≤ 800 ms", "gateway submit"),
            ("ACK match latency p95", "≤ 2 s", "post-ACK receive"),
            ("Sanctions screening p95", "≤ 60 ms", "pre-dispatch"),
            ("Cutoff adherence", "100%", "per corridor"),
            ("Reconciliation cadence", "Daily per corridor", "EOD"),
        ],
        "runbooks": [
            (
                "SWIFT Alliance gateway outage",
                "Engage CSP incident process, "
                "switch to standby gateway, open KorePulse P1, notify counterparties.",
            ),
            (
                "Sanctions feed gap",
                "Fail closed, halt outbound, engage sanctions "
                "supervisor, open Sentinel CRIT.",
            ),
            (
                "ACK timeout",
                "Engage bilateral operations with counterparty, "
                "open KorePulse P2, preserve evidence.",
            ),
            (
                "Playbook mutation required",
                "Convene governance signing "
                "ceremony, publish new version, commit to KoreChain.",
            ),
        ],
        "observability": [
            "Prometheus scrape (dispatch_latency, ack_match_latency, "
            "sanctions_eval_latency, cutoff_adherence).",
            "OTLP spans on every dispatch and ACK receive.",
            "Grafana dashboard `gbcc/<correspondent>`.",
            "SWIFT gateway health probe every 30s.",
            "Daily reconciliation attestation dashboard.",
        ],
        "evidence": [
            ("Dispatch", "LICK-signed dispatch envelope + SWIFT receipt"),
            ("ACK match", "Signed match record + counterparty ACK"),
            ("Sanctions screening", "Signed screening envelope"),
            ("Reconciliation", "Signed reconciliation attestation"),
            ("Playbook update", "Governance-signed envelope + KoreChain"),
        ],
    },
    "koreorchestrator": {
        "slo": [
            ("Plan composition p95", "≤ 250 ms", "single-rail plan"),
            ("Saga step latency p95", "≤ 1.2 s", "non-human step"),
            ("Compensation unwind p95", "≤ 3 s", "3-step saga"),
            ("Approval-ladder SLA", "Variable by plan class", "human-in-loop"),
            ("AI-advisory latency p95", "≤ 800 ms", "advisory only"),
        ],
        "runbooks": [
            (
                "Saga hang",
                "Resume from durable state, engage orchestrator "
                "supervisor, open KorePulse P2, consider compensation.",
            ),
            (
                "Policy deny",
                "Halt composition, return denial with reason, "
                "record advisory, preserve evidence for review.",
            ),
            (
                "Approval-ladder breach",
                "Escalate to next rung, notify "
                "supervisor quorum, preserve plan context.",
            ),
            (
                "Compensation failure",
                "Halt further forward action, engage "
                "supervisor quorum, preserve evidence, open Sentinel CRIT.",
            ),
        ],
        "observability": [
            "Prometheus scrape (compose_latency, saga_step_latency, "
            "compensation_unwind_latency, approval_ladder_wait).",
            "OTLP spans on every saga step and compensation.",
            "Grafana dashboard `koreorchestrator/sagas`.",
            "KorePulse signal stream `orchestrator.saga.*`.",
            "Advisory-log export to Sentinel evidence pack.",
        ],
        "evidence": [
            ("Composed plan", "Signed composition envelope"),
            ("Saga step", "Signed per-step evidence artefact"),
            ("Approval", "LICK-signed approval envelope"),
            ("Compensation", "Signed compensation envelope"),
            ("Terminal dossier", "Aggregated signed saga dossier"),
        ],
    },
    "lick": {
        "slo": [
            ("HMAC sign p95", "≤ 3 ms", "floor"),
            ("HSM sign p95", "≤ 180 ms", "ceiling"),
            ("Policy-binder validation p95", "≤ 8 ms", "per request"),
            ("Ceremony duration", "Variable by class", "bounded by script"),
            ("Receipt-chain append p95", "≤ 12 ms", "per receipt"),
        ],
        "runbooks": [
            (
                "HSM saturation",
                "Route to floor, escalate ceiling operations "
                "to supervisor quorum, open KorePulse P1.",
            ),
            (
                "Policy binder denial spike",
                "Engage platform supervisor, "
                "review binding sources, open Sentinel CRIT if malicious.",
            ),
            (
                "Ceremony abort",
                "Preserve partial evidence, engage "
                "compliance supervisor, commit abort attestation.",
            ),
            (
                "Receipt-chain gap",
                "Halt signing, engage LICK supervisor, " "open Sentinel CRIT-1.",
            ),
        ],
        "observability": [
            "Prometheus scrape (sign_latency, hsm_queue_depth, "
            "policy_binder_reject_rate, receipt_append_latency).",
            "OTLP spans on every signing operation.",
            "Grafana dashboard `lick/floor` + `lick/ceiling` + `lick/ceremonies`.",
            "HSM health scrape (FIPS state, tamper count).",
            "Receipt-chain tail monitored against KoreChain anchor cadence.",
        ],
        "evidence": [
            ("Sign operation", "ReceiptChain leaf + KoreChain anchor"),
            ("Policy binding", "Signed binding envelope"),
            ("Ceremony", "Tri-party signed ceremony pack"),
            ("Quad-signatory collection", "Signed collection envelope"),
            ("Daily floor/ceiling attestation", "Signed daily summary"),
        ],
    },
    "koremesh": {
        "slo": [
            ("Uplink selection p95", "≤ 400 ms", "pool evaluation"),
            ("PQC session establishment p95", "≤ 1.2 s", "Kyber-1024 handshake"),
            ("Store-and-forward delivery p95", "≤ 90 s", "authorised corridor"),
            ("Hop-chain verification p95", "≤ 60 ms", "per delivery"),
            ("Availability", "99.9% per quarter", "authorised corridors"),
        ],
        "runbooks": [
            (
                "Uplink pool degraded",
                "Engage mesh supervisor, prioritise "
                "allied-sovereign traffic, open KorePulse P2.",
            ),
            (
                "PQC handshake failure spike",
                "Rotate session keys, verify " "station keys, engage LICK PQC path.",
            ),
            (
                "Hop chain broken",
                "Quarantine envelope, engage mesh supervisor, " "open Sentinel CRIT.",
            ),
            (
                "Sanctioned-hop alert",
                "Halt corridor, engage KoreNation "
                "supervisor, preserve routing evidence.",
            ),
        ],
        "observability": [
            "Prometheus scrape (uplink_health, pqc_handshake_latency, "
            "forward_queue_depth, hop_chain_failure_rate).",
            "OTLP spans on every uplink event and envelope delivery.",
            "Grafana dashboard `koremesh/<corridor>`.",
            "Per-station tamper-evidence audit feed.",
            "KorePulse signal stream `koremesh.*`.",
        ],
        "evidence": [
            ("PQC session establishment", "Signed handshake record"),
            ("Envelope delivery", "Signed hop chain + delivery receipt"),
            ("Tamper detection", "Signed anomaly record to Sentinel"),
            ("Daily mesh attestation", "Signed daily summary"),
            ("Station membership change", "Sovereign-quorum-signed envelope"),
        ],
    },
    "korebridge": {
        "slo": [
            ("Corridor-register lookup p95", "≤ 50 ms", "per pair"),
            ("HTLC pair establish p95", "≤ 4 s", "fiat + crypto leg"),
            ("Chain confirmation wait", "6 BTC blocks / 15 ETH / 19 TRON", "per asset"),
            ("Preimage release atomicity", "100%", "both legs or neither"),
            ("Venue-swap success rate", "≥ 99.8%", "rolling 7-day"),
        ],
        "runbooks": [
            (
                "Venue outage",
                "Failover to alternate venue, engage bridge "
                "supervisor, open KorePulse P1 if sustained.",
            ),
            (
                "Chain confirmation stall",
                "Verify chain observer, engage "
                "bridge supervisor, extend timeout per KoreTreasury risk envelope.",
            ),
            (
                "HTLC pair abort",
                "Release preimage only to return-path, "
                "preserve evidence, engage Sentinel for forensic review.",
            ),
            (
                "Corridor-register mutation required",
                "Convene KoreTreasury "
                "quorum, sign new register version, commit to KoreChain.",
            ),
        ],
        "observability": [
            "Prometheus scrape (corridor_lookup_latency, htlc_establish_latency, "
            "chain_confirmation_wait, venue_success_rate).",
            "OTLP spans on every swap event.",
            "Grafana dashboard `korebridge/<corridor>`.",
            "Per-venue health probes every 30s.",
            "KorePulse signal stream `korebridge.*`.",
        ],
        "evidence": [
            ("HTLC pair", "Signed pair-commit envelope"),
            ("Chain confirmation", "Signed confirmation record"),
            (
                "Preimage release",
                "LICK-released preimage with both-legs-ready evidence",
            ),
            ("Swap execution", "Signed venue-execution record + chain txid"),
            ("Daily bridge attestation", "Signed daily summary"),
        ],
    },
    "korecard": {
        "slo": [
            ("Authorisation p95", "≤ 180 ms", "issuer approval"),
            ("Scheme availability", "99.99% per quarter", "per scheme"),
            ("Clearing file import SLA", "100% within scheme window", "daily"),
            ("Settlement reconciliation cadence", "Daily", "per scheme"),
            (
                "Dispute response SLA",
                "100% within scheme-defined window",
                "per dispute",
            ),
        ],
        "runbooks": [
            (
                "Authorisation latency breach",
                "Engage scheme connectivity "
                "supervisor, verify tokenisation vault health, open KorePulse P2.",
            ),
            (
                "Stand-in activation",
                "Tighten velocity rules, engage KoreCard "
                "supervisor, open KorePulse P1 if prolonged.",
            ),
            (
                "Clearing file gap",
                "Engage scheme operations, preserve "
                "evidence, re-import on recovery, open Sentinel review.",
            ),
            (
                "Dispute escalation",
                "Engage disputes supervisor, assemble "
                "evidence pack, submit per scheme timetable.",
            ),
        ],
        "observability": [
            "Prometheus scrape (auth_latency, stand_in_rate, "
            "clearing_success_rate, dispute_count).",
            "OTLP spans on every authorisation and clearing event.",
            "Grafana dashboard `korecard/<scheme>`.",
            "PCI-DSS log streams with mandatory retention (≥12 months).",
            "KorePulse signal stream `korecard.*`.",
        ],
        "evidence": [
            ("Authorisation", "MAC-signed + 3DS record + behavioural trace"),
            ("Clearing transaction", "Signed clearing record + scheme file"),
            ("Settlement reconciliation", "Signed reconciliation attestation"),
            ("Dispute resolution", "Signed dispute-response envelope"),
            ("Quarterly ASV scan", "Signed scan outcome"),
        ],
    },
    "kors-golive": {
        "slo": [
            ("Section readiness evaluation p95", "≤ 5 s", "per section"),
            ("Section arming p95", "≤ 30 s", "quorum collection"),
            (
                "Full pipeline arming duration",
                "Variable — bounded 6 h",
                "sovereign declaration",
            ),
            ("Rollback p95", "≤ 2× arming", "per section"),
            ("Autonomy-state transition p95", "≤ 300 s", "evacuation window"),
        ],
        "runbooks": [
            (
                "Section readiness fail",
                "Review evaluator output, engage "
                "activation supervisor, open KorePulse P2 if sustained.",
            ),
            (
                "Section arming block",
                "Engage arming authority, preserve "
                "context, escalate to governance quorum if quorum absent.",
            ),
            (
                "Rollback required",
                "Halt activation, execute rollback from "
                "declared path, preserve evidence, engage supervisor quorum.",
            ),
            (
                "Autonomy-state flip",
                "Execute evacuation window, halt all "
                "outbound traffic, engage sovereign operator quorum.",
            ),
        ],
        "observability": [
            "Prometheus scrape per section (readiness_latency, arming_latency, "
            "rollback_latency).",
            "OTLP spans on every section boundary.",
            "Grafana dashboard `kors-golive/activation`.",
            "Per-section evidence archive (KoreChain-anchored).",
            "QU.E.S.T. live campaign stream.",
        ],
        "evidence": [
            ("Section readiness", "Signed readiness envelope"),
            ("Section arming", "Quorum-signed arming envelope"),
            ("Rollback", "Signed rollback envelope"),
            ("Sovereign declaration", "Full operator-quorum signed pack"),
            ("Handover", "Activation + steady-state co-signed pack"),
        ],
    },
    "hummingbird": {
        "slo": [
            ("Scoring latency p95", "≤ 800 ms", "per transaction"),
            ("Degraded-mode fallback", "≤ 50 ms", "baseline score"),
            ("Retraining cadence", "Weekly in shadow", "base model"),
            ("Promotion cadence", "Bi-weekly with operator sign-off", "live model"),
            ("Drift detector cadence", "Continuous on input + output", "24/7"),
        ],
        "runbooks": [
            (
                "Scoring latency breach",
                "Engage scoring supervisor, scale "
                "inference pool, fall back to baseline, open KorePulse P2.",
            ),
            (
                "Drift detector alert",
                "Engage data-science supervisor, "
                "initiate shadow retrain, halt promotion until drift resolved.",
            ),
            (
                "Training-set mutation request",
                "Compliance quorum sign-off, "
                "version data manifest, preserve prior manifest.",
            ),
            (
                "Hard-block threshold breach",
                "Engage enforcement hook, "
                "notify Sentinel + KoreID + KoreVault, open Sentinel CRIT.",
            ),
        ],
        "observability": [
            "Prometheus scrape (score_latency, drift_input_stat, "
            "drift_output_stat, retrain_cadence).",
            "OTLP spans on every scoring request.",
            "Grafana dashboard `hummingbird/<persona>`.",
            "Model-promotion pipeline with signed attestations.",
            "Sniff-trace stream federated to Sentinel.",
        ],
        "evidence": [
            ("Scoring operation", "Signed sniff-trace entry"),
            ("Retraining run", "Signed training-data manifest + model SHA"),
            ("Promotion", "Signed promotion attestation to KoreChain"),
            ("Feedback outcome", "Signed feedback envelope"),
            ("Drift alert", "Signed drift envelope to supervisors"),
        ],
    },
    "omniview": {
        "slo": [
            ("Tier collector cadence", "Corridor-specific (sec-min-hr)", "per tier"),
            ("Canonical union latency p95", "≤ 1.5 s", "per union cycle"),
            ("Drift-score publish cadence", "1 Hz", "per corridor"),
            ("Exception acknowledgement SLA", "≤ 10 min", "per exception"),
            ("Daily attestation cadence", "23:59 UTC", "per day"),
        ],
        "runbooks": [
            (
                "Collector lag",
                "Engage collector supervisor, scale KEDA pool, " "open KorePulse P2.",
            ),
            (
                "Canonical union divergence",
                "Engage OmniView supervisor, "
                "rebuild from signed snapshot, open Sentinel CRIT-2.",
            ),
            (
                "Exception queue backlog",
                "Engage supervisor quorum, prioritise "
                "by corridor risk, open KorePulse P2 if sustained.",
            ),
            (
                "Daily attestation fail",
                "Engage compliance supervisor, preserve "
                "evidence, open Sentinel review.",
            ),
        ],
        "observability": [
            "Prometheus scrape (collector_latency, union_latency, "
            "drift_publish_cadence, exception_queue_depth).",
            "OTLP spans on every collector run and union cycle.",
            "Grafana dashboard `omniview/<corridor>`.",
            "Per-persona dashboard subscription stream.",
            "Daily reconciliation attestation feed.",
        ],
        "evidence": [
            ("Tier snapshot", "Signed tier-collector output"),
            ("Canonical union", "Signed union envelope"),
            ("Drift publication", "Signed drift envelope"),
            ("Exception acknowledgement", "LICK-signed envelope"),
            ("Daily attestation", "Signed daily reconciliation attestation"),
        ],
    },
    "quest": {
        "slo": [
            ("Console availability", "99.95% per quarter", "active-active"),
            ("Campaign composition p95", "≤ 5 s", "single-rail plan"),
            ("Decision-log append p95", "≤ 40 ms", "per decision"),
            ("Drill-to-live-fire SLA", "≥ 24 h shadow window", "per campaign"),
            ("Readiness scoreboard update cadence", "1 Hz", "composite"),
        ],
        "runbooks": [
            (
                "Console outage",
                "Failover to CLI path, engage QU.E.S.T. "
                "supervisor, open KorePulse P1.",
            ),
            (
                "Campaign composition fail",
                "Engage campaign supervisor, " "preserve context, review advisory.",
            ),
            (
                "Drill aborted",
                "Preserve evidence, engage after-action review, "
                "block live-fire until re-drilled.",
            ),
            (
                "Playbook mutation required",
                "Convene governance quorum, " "sign new version, commit to KoreChain.",
            ),
        ],
        "observability": [
            "Prometheus scrape (console_availability, compose_latency, "
            "decision_append_latency, scoreboard_update_cadence).",
            "OTLP spans on every console event and decision append.",
            "Grafana dashboard `quest/console` + `quest/campaigns`.",
            "Decision-log stream federated to KoreChain.",
            "After-action pack archive.",
        ],
        "evidence": [
            ("Decision", "LICK-signed intent envelope"),
            ("Campaign plan", "Signed campaign envelope"),
            ("Drill outcome", "Signed drill attestation"),
            ("Live-fire arming", "Signed arming envelope (following drill)"),
            ("After-action pack", "Signed after-action envelope"),
        ],
    },
    "koretreasury": {
        "slo": [
            ("Position-book update p95", "≤ 30 ms", "per event"),
            ("Exposure-limit eval p95", "≤ 15 ms", "per proposed action"),
            ("Ladder refresh cadence", "15-min bucket", "intraday"),
            ("Stress-test run cadence", "Continuous rolling", "adverse scenarios"),
            ("Reporting-pack cadence", "Daily / Monthly / Quarterly", "per pack class"),
        ],
        "runbooks": [
            (
                "Limit breach",
                "Halt breaching action, engage treasury "
                "supervisor, consider hedge, open OmniView exception.",
            ),
            (
                "Ladder projection anomaly",
                "Engage treasury supervisor, "
                "reconcile source inputs, refresh forecast.",
            ),
            (
                "Stress-test CRIT outcome",
                "Engage treasury + sovereign "
                "operator quorum, tighten envelope, open Sentinel CRIT.",
            ),
            (
                "Reporting-pack generation fail",
                "Engage compliance supervisor, "
                "regenerate from snapshot, commit signed pack.",
            ),
        ],
        "observability": [
            "Prometheus scrape (position_update_latency, limit_eval_latency, "
            "ladder_refresh_cadence, stress_test_runtime).",
            "OTLP spans on every position update and limit eval.",
            "Grafana dashboard `koretreasury/position` + `koretreasury/ladder`.",
            "Stress-test outcome dashboard.",
            "Reporting-pack delivery tracking.",
        ],
        "evidence": [
            ("Position entry", "Signed entry with source commit"),
            ("Hedge approval", "Treasury-quorum-signed envelope"),
            ("Envelope definition", "Sovereign-quorum-signed envelope"),
            ("Stress-test outcome", "Signed stress-test pack"),
            ("Regulatory reporting pack", "Signed per-period pack"),
        ],
    },
    "paylockx": {
        "slo": [
            ("Initiation to first signature p95", "≤ 5 s", "cold path"),
            ("Quorum collection p95", "≤ 60 s", "two-signer quorum"),
            ("Execution p95", "≤ 300 s", "transaction envelope cap"),
            ("Trace-pack assembly p95", "≤ 3 s", "composite traces"),
            ("PDF pack delivery p95", "≤ 8 s", "post-execution"),
        ],
        "runbooks": [
            (
                "Initiation rate-limit breach",
                "Apply 24h freeze, engage " "PayLockX supervisor, open Sentinel CRIT.",
            ),
            (
                "Quorum timeout",
                "Auto-expire transaction, preserve envelope, "
                "engage operator for re-initiation.",
            ),
            (
                "Trace-pack failure",
                "Engage trace supervisor, preserve "
                "transaction state, regenerate from signed source.",
            ),
            (
                "Forced-credit dual-control",
                "Require secondary operator + "
                "Governor signature; preserve evidence; commit to KoreChain.",
            ),
        ],
        "observability": [
            "Prometheus scrape (initiate_latency, quorum_latency, "
            "execute_latency, trace_assembly_latency).",
            "OTLP spans on every lifecycle event.",
            "Grafana dashboard `paylockx/transactions`.",
            "Rate-limit breach monitor.",
            "Release-code emission trace.",
        ],
        "evidence": [
            ("Initiation", "Signed initiation envelope"),
            ("Approval", "LICK-signed approval per signer"),
            ("Execution", "Signed execution envelope + rail dispatch receipt"),
            ("Trace pack", "Four-trace composite + release codes"),
            ("PDF pack", "Kore Collective template pack with stamp"),
        ],
    },
    "korenation": {
        "slo": [
            ("Jurisdiction policy eval p95", "≤ 20 ms", "per instruction"),
            ("Sanctions feed refresh", "≤ 60 min", "per authoritative source"),
            ("Reporting pack cadence", "Daily / per-regulator", "per jurisdiction"),
            ("S2S IBAN establish SLA", "Variable by bilateral treaty", "per corridor"),
            ("Policy update cadence", "Quorum ceremony", "per version"),
        ],
        "runbooks": [
            (
                "Sanctions feed gap",
                "Fail closed per corridor, engage sovereign "
                "supervisor, open Sentinel CRIT-1.",
            ),
            (
                "Policy eval latency breach",
                "Engage policy supervisor, scale " "evaluator, open KorePulse P2.",
            ),
            (
                "Reporting pack gap",
                "Engage compliance supervisor, regenerate "
                "from signed sources, commit late pack with attestation.",
            ),
            (
                "S2S IBAN channel breach",
                "Halt corridor, engage Governor + "
                "allied-sovereign operator, preserve evidence, open Sentinel CRIT-1.",
            ),
        ],
        "observability": [
            "Prometheus scrape (policy_eval_latency, sanctions_refresh_gap, "
            "reporting_pack_gen_success, s2s_iban_channel_health).",
            "OTLP spans on every policy evaluation.",
            "Grafana dashboard `korenation/policy` + `korenation/sanctions`.",
            "Per-regulator pack delivery tracking.",
            "S2S IBAN channel health feed.",
        ],
        "evidence": [
            ("Policy evaluation", "Signed decision envelope"),
            ("Sanctions ingest", "Signed feed output"),
            ("Reporting pack", "Signed per-regulator pack"),
            ("S2S IBAN registration", "Bilateral-quorum-signed envelope"),
            ("Policy version", "Sovereign-quorum-signed policy envelope"),
        ],
    },
    "koresettlement": {
        "slo": [
            ("Canonical build p95", "≤ 40 ms", "per instruction"),
            ("MT/MX format p95", "≤ 80 ms", "per format"),
            ("Dispatch p95", "≤ 900 ms", "rail-specific"),
            ("ACK match p95", "≤ 2 s", "post-receipt"),
            ("Finality declare p95", "≤ 5 s", "seven-artefact complete"),
        ],
        "runbooks": [
            (
                "Format validation fail",
                "Engage settlement supervisor, "
                "verify rail-specific validator, open KorePulse P2.",
            ),
            (
                "Dispatch fail",
                "Retry per rail playbook, escalate to GBCC "
                "counterparty operations on persistent fail.",
            ),
            (
                "ACK timeout",
                "Engage bilateral operations, preserve evidence, "
                "open Sentinel review.",
            ),
            (
                "Finality artefact gap",
                "Halt declaration, engage OmniView "
                "+ Sentinel, open CRIT-2 if sustained.",
            ),
        ],
        "observability": [
            "Prometheus scrape (canonical_build_latency, format_latency, "
            "dispatch_latency, ack_match_latency, finality_declare_latency).",
            "OTLP spans on every lifecycle event.",
            "Grafana dashboard `koresettlement/<rail>`.",
            "Per-rail format-validator health probe.",
            "ACK match stream monitored.",
        ],
        "evidence": [
            ("Canonical instruction", "Signed canonical envelope"),
            ("Format emission", "Signed per-format envelope"),
            ("Dispatch", "Signed dispatch envelope + rail receipt"),
            ("ACK match", "Signed match record + counterparty ACK"),
            ("Finality declaration", "Seven-artefact signed finality envelope"),
        ],
    },
    "escrow": {
        "slo": [
            ("Arming p95", "≤ 400 ms", "per envelope"),
            ("Condition eval cadence", "Corridor-specific (sec-min-hr)", "per source"),
            ("Release dispatch p95", "≤ 1.2 s", "atomic dispatch"),
            ("Dispute open-to-ruling SLA", "Variable by panel", "per case"),
            ("Release-code emission p95", "≤ 200 ms", "per triplet"),
        ],
        "runbooks": [
            (
                "Oracle feed gap",
                "Fail closed, engage oracle supervisor, " "open Sentinel CRIT.",
            ),
            (
                "Dispute escalation",
                "Engage sovereign arbitration panel, "
                "assemble evidence, preserve timer.",
            ),
            (
                "Release dispatch fail",
                "Preserve escrow state, engage rail " "operator, open Sentinel CRIT-2.",
            ),
            (
                "Arming mutation request",
                "Require counterparty + originator "
                "co-signature; preserve prior envelope.",
            ),
        ],
        "observability": [
            "Prometheus scrape (arm_latency, condition_eval_cadence, "
            "release_dispatch_latency, release_code_emission_latency).",
            "OTLP spans on every lifecycle event.",
            "Grafana dashboard `escrow/<corridor>`.",
            "Per-oracle health probe.",
            "Dispute-case timeline feed.",
        ],
        "evidence": [
            ("Arming", "Signed arming envelope"),
            ("Condition satisfaction", "Per-source signed attestation"),
            ("Release ruling", "Signed release-authority envelope"),
            ("Release dispatch", "Signed dispatch + rail receipt"),
            ("Release-code triplet", "Cert Hash + KESF id + CC number"),
        ],
    },
}
