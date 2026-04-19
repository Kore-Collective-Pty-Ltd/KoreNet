"""
Per-module Security & Compliance blocks: threat model (STRIDE bands),
crypto primitives, and regulatory anchors.
"""

from __future__ import annotations

# Each entry: {threats: [(category, scenario, mitigation)], crypto: [str],
#              regulatory: [(framework, applicability)]}

SECURITY: dict[str, dict] = {
    "korenet-api": {
        "threats": [
            (
                "Spoofing",
                "Forged ingress request without valid LICK signature",
                "LickSignatureMiddleware refuses unsigned or invalidly-signed requests "
                "at the edge; replay cache on HMAC + timestamp + UETR.",
            ),
            (
                "Tampering",
                "In-flight payload modification between client and gateway",
                "TLS 1.3 termination + body-hash canonicalisation inside the HMAC "
                "signed string; any modification invalidates the HMAC.",
            ),
            (
                "Repudiation",
                "Signer denies having issued an accepted instruction",
                "Every accepted request produces a forward-chained audit record in "
                "KoreChain, binding the LICK signature to the canonical envelope hash.",
            ),
            (
                "Information Disclosure",
                "Sensitive payload logged in clear",
                "Structured logging redacts PII, PANs, signer keys and amounts above "
                "the sovereign threshold; debug-level logs disabled in production.",
            ),
            (
                "Denial of Service",
                "Ingress saturation from a misbehaving caller",
                "Token-bucket rate limits per identity and per corridor; KRPT "
                "tripwire opens on sustained breach; automatic back-pressure to the "
                "ingress-nginx controller.",
            ),
            (
                "Elevation of Privilege",
                "Entitlement bypass via stale token",
                "Short-lived (15-minute) signer certificates; OCSP refresh ≤5s; "
                "entitlement decision re-evaluated on every request, not cached "
                "beyond the shortest input TTL.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 (RFC 2104) for ingress signatures",
            "TLS 1.3 with ECDHE-ECDSA-AES128-GCM-SHA256 preferred cipher",
            "X.509 signer certificates issued by KoreID PKI, 15-minute validity",
            "OCSP stapling with ≤5s cache refresh",
            "Forward-chained SHA-256 audit stream to KoreChain",
        ],
        "regulatory": [
            ("ISO 20022 (CBPR+)", "pacs.008 / pacs.009 / pacs.002 ingress format"),
            ("SWIFT Customer Security Programme", "CSP controls at the ingress"),
            ("NIST SP 800-52 Rev. 2", "TLS configuration guidance"),
            ("FIPS 140-3 Level 3", "LICK HSM-backed key material"),
            ("GDPR / POPIA", "PII redaction and residency controls at ingress"),
        ],
    },
    "korechain": {
        "threats": [
            (
                "Tampering",
                "Post-commit alteration of a committed leaf",
                "Merkle-tree construction with SHA-256 and BLS threshold signatures "
                "across the validator quorum; external Bitcoin and Ethereum anchors "
                "independent of operator control.",
            ),
            (
                "Repudiation",
                "Validator denies having signed a batch",
                "Threshold signatures are collectively verifiable and every "
                "validator's contribution is logged in the governance registry.",
            ),
            (
                "Information Disclosure",
                "Leaf content exposed in proofs",
                "Proofs are hashes only; full leaf content is served only to "
                "authenticated Merkle-proof consumers under KoreID entitlement.",
            ),
            (
                "Denial of Service",
                "Validator quorum withholding signatures",
                "Governance registry encodes the rotation policy; quorum health is "
                "monitored by KorePulse; persistent withholding triggers Sentinel.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised validator join",
                "Validator joins require a governance-signed attestation from the "
                "sovereign operator quorum; membership changes are themselves "
                "committed leaves on the chain.",
            ),
            (
                "Anchor Censorship",
                "External anchor transactions suppressed",
                "Double-anchor discipline: BTC and ETH in parallel; cadence "
                "is bounded at 60 minutes; AnchorVerifier raises CRIT-1 on gap.",
            ),
        ],
        "crypto": [
            "SHA-256 Merkle tree per committed epoch",
            "BLS threshold signatures (≥2f+1 of 21/35/48 validators)",
            "Bitcoin OP_RETURN anchor transactions",
            "Ethereum contract anchor calls",
            "Forward-chained audit across epochs",
        ],
        "regulatory": [
            ("NIST FIPS 180-4", "SHA-256 hash function"),
            ("IETF RFC 9380", "BLS threshold signature scheme"),
            ("ISO 19005-3 (PDF/A-3)", "Long-term archival of proof artefacts"),
            ("FATF Recommendation 16", "Verifiable audit trail for transfers"),
            ("MiCA (for EU corridors)", "Proof-of-reserves anchoring path"),
        ],
    },
    "koreid": {
        "threats": [
            (
                "Spoofing",
                "Impersonation using a stolen certificate",
                "Certificates are short-lived (15 minutes for signer certs) and bound "
                "to device, geography, velocity, and Hummingbird behavioural score. "
                "A drift beyond the binding revokes the certificate live.",
            ),
            (
                "Tampering",
                "Rogue CA issuance outside the governance path",
                "Root CA held in Azure Dedicated HSM; issuance requires a tri-party "
                "ceremony; every issuance is logged to KoreChain.",
            ),
            (
                "Repudiation",
                "Signer denies having signed a presented assertion",
                "Every certificate issuance and every signing operation writes to "
                "the LICK ReceiptChain anchored on KoreChain.",
            ),
            (
                "Information Disclosure",
                "OCSP leak of private certificate metadata",
                "OCSP responses expose revocation status only; no PII, no envelope "
                "content; responders are geographically isolated.",
            ),
            (
                "Denial of Service",
                "OCSP responder saturation",
                "Three geographically-distributed responders; stapled OCSP at the "
                "edge; mandatory ≤5s cache refresh is a soft target, hard cap 30s.",
            ),
            (
                "Elevation of Privilege",
                "Entitlement decision cache poisoning",
                "Cache is in-process with short TTL; every decision is signed by "
                "the EntitlementResolver; cache lookups validate signature.",
            ),
        ],
        "crypto": [
            "X.509 PKI rooted in Azure Dedicated HSM (FIPS 140-3 Level 3)",
            "RSA-4096 for root; ECDSA P-384 for intermediates and signer certs",
            "Dilithium-5 signatures on sovereign attestations (PQC path)",
            "W3C Verifiable Credentials for the KorePassport",
            "SPIFFE/SPIRE-compatible identity model for service mesh",
        ],
        "regulatory": [
            ("eIDAS (EU)", "Qualified certificate path for operator identities"),
            ("FIDO2/WebAuthn", "Device binding for operator persona certs"),
            ("W3C DID + VC", "KorePassport interchange with allied sovereigns"),
            ("ISO/IEC 27001", "Identity governance controls"),
            ("NIST SP 800-63-3", "AAL3 for sovereign-tier persona authentication"),
        ],
    },
    "korevault": {
        "threats": [
            (
                "Tampering",
                "Out-of-band ledger mutation",
                "Every posting is double-entry, signed by LICK, anchored on KoreChain; "
                "a mutation not matching the chain triggers an OmniView halt.",
            ),
            (
                "Repudiation",
                "Operator denies having authorised an extraction",
                "EXTRACTED transitions require PayLockX multi-sig quorum, "
                "KoreChain inclusion, and KoreTreasury sign-off — all anchored.",
            ),
            (
                "Information Disclosure",
                "Pool-level balance leakage",
                "Pool balances are surfaced only to entitled personas via OmniView; "
                "raw ledger access is restricted to the service mesh.",
            ),
            (
                "Denial of Service",
                "PayLockX lock contention causing starvation",
                "Fair-queue scheduling on the PayLockXLock; lock timeouts after the "
                "declared transaction envelope; starvation raises a KorePulse alert.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised encumbrance placement",
                "EncumbranceController enforces source-authority: only the declared "
                "source (Escrow, Sentinel, KoreNation, KoreTreasury) can place a hold "
                "in that category.",
            ),
            (
                "Reconciliation Drift",
                "Vault ledger diverges from chain or rail",
                "FiveLayerDriftAgent computes drift continuously; non-zero halts the "
                "corridor; NostroReconciler produces daily signed attestation.",
            ),
        ],
        "crypto": [
            "SHA-256 double-entry posting hashes",
            "LICK-signed transitions (HMAC floor + RSA-4096 ceiling)",
            "KoreChain anchor on every transition",
            "Per-pool encryption-at-rest key in Azure Key Vault",
            "Dilithium-5 hybrid signatures on S2S IBAN transitions",
        ],
        "regulatory": [
            ("Basel III Liquidity Coverage Ratio", "High-quality liquid asset pool"),
            ("IFRS 9", "Instrument classification and measurement"),
            ("SARB / PRA / OCC", "Correspondent custody governance"),
            ("FATF Recommendation 10", "Customer Due Diligence at pool level"),
            ("ISO 20022 camt.053", "End-of-day reconciliation statement format"),
        ],
    },
    "korepulse": {
        "threats": [
            (
                "Spoofing",
                "Fabricated signal injection",
                "Every signal ingress is authenticated with a LICK signature bound "
                "to the emitting service identity.",
            ),
            (
                "Tampering",
                "Altered signal en route to subscribers",
                "Azure Service Bus messages carry end-to-end content signatures; "
                "SignalR streams are over mTLS in the service mesh.",
            ),
            (
                "Information Disclosure",
                "Persona-scoped stream leakage",
                "SignalR subscription scope enforced by EntitlementResolver at "
                "subscription time and re-validated per-event at the hub.",
            ),
            (
                "Denial of Service",
                "Signal flood from misbehaving module",
                "Per-module ingress rate limits; signal rate KRPT tripwire; "
                "golden-signal self-monitoring triggers KoreDoctor remediation.",
            ),
            (
                "Repudiation",
                "Module denies having emitted a breach signal",
                "Every signal is signed by the emitting service and retained in "
                "the TelemetryStore for the regulatory retention window.",
            ),
            (
                "Drift",
                "Signal clocks diverge across modules",
                "PTP time discipline across AKS node pools; Prometheus cross-probe "
                "verifies clock convergence.",
            ),
        ],
        "crypto": [
            "LICK-signed service identities on every signal",
            "mTLS in the service mesh (ECDHE-ECDSA-AES128-GCM)",
            "Azure Service Bus content signing",
            "OpenTelemetry OTLP over TLS 1.3",
            "Prometheus scrape targets with mTLS",
        ],
        "regulatory": [
            ("ISO/IEC 27037", "Evidence preservation for telemetry artefacts"),
            ("NIST SP 800-92", "Log management guidance"),
            ("SOC 2 Type II", "Continuous monitoring control"),
            ("PCI-DSS Req. 10", "Logging and monitoring controls"),
            ("GDPR Art. 30", "Records of processing activities"),
        ],
    },
    "sentinel": {
        "threats": [
            (
                "Tampering",
                "Rule-engine bypass to permit a blocked transition",
                "KRPT rules are loaded from the signed governance registry and "
                "cryptographically versioned; every decision produces an audit leaf.",
            ),
            (
                "Repudiation",
                "Operator denies having lifted a freeze",
                "FreezeCoordinator requires a signed lift envelope; `FROZEN`-with-external-authority "
                "lifts require the Governor + external authority attestation.",
            ),
            (
                "Information Disclosure",
                "Dossier leakage via debug channels",
                "Evidence dossiers carry mandatory persona-scope masking; debug "
                "channels do not carry PII, amount, or counterparty details.",
            ),
            (
                "Denial of Service",
                "Rule-engine overload on high-volume corridors",
                "KRPT rules are pre-compiled; rule evaluation is bounded and "
                "budgeted per corridor; engine back-pressure escalates to KoreDoctor.",
            ),
            (
                "Elevation of Privilege",
                "Shadow-mode promotion without sign-off",
                "ShadowModeHarness blocks promotion without the signed operator-"
                "quorum attestation; attempts are logged as CRIT events.",
            ),
            (
                "Shadow Drift",
                "Shadow vs live divergence undetected",
                "Shadow-vs-live delta is continuously computed; divergence beyond "
                "the declared band blocks further shadow-to-live promotions.",
            ),
        ],
        "crypto": [
            "Signed KRPT rule governance registry",
            "Forward-chained Sentinel audit leaves on KoreChain",
            "LICK-signed enforcement decisions",
            "Dossier-level Merkle roots for dossier integrity",
            "Shadow/live run separation with cryptographic namespace",
        ],
        "regulatory": [
            ("FATF Recommendations 10-16", "AML monitoring and enforcement"),
            ("EU AMLD6", "Criminal-sanctions-aligned monitoring"),
            ("OFAC 31 CFR", "Sanctions enforcement perimeter"),
            ("UK MLR 2017", "Monitoring controls and evidence retention"),
            ("ISO 37301", "Compliance management system alignment"),
        ],
    },
    "gbcc": {
        "threats": [
            (
                "Spoofing",
                "Forged correspondent acknowledgement",
                "Every inbound ACK is matched on UETR and signature; untrusted ACK "
                "sources are rejected at the AcknowledgementMatcher.",
            ),
            (
                "Tampering",
                "MT↔MX translation carrying semantic drift",
                "MxMtEquivalenceAttestor produces a cryptographic equivalence "
                "attestation; any drift is detectable on audit replay.",
            ),
            (
                "Repudiation",
                "Bank denies having received a dispatched instruction",
                "Dispatch produces a signed dispatch envelope; network-level "
                "delivery receipts are collected and persisted.",
            ),
            (
                "Information Disclosure",
                "Cleartext payload in rail transit",
                "SWIFT traffic over Alliance Gateway encrypted per SWIFT CSP; "
                "RTGS host interfaces over dedicated IPsec tunnels; ACH files "
                "encrypted with counterparty public keys.",
            ),
            (
                "Denial of Service",
                "Sanctions-perimeter evaluation latency",
                "Pre-computed Bloom filters over the sanctions lists for fast "
                "path; exact-match verification on positive hit; latency budgeted.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised playbook mutation",
                "Playbook registry is signed by the governance quorum; mutations "
                "outside the ceremony are rejected and logged.",
            ),
        ],
        "crypto": [
            "SWIFT CSP mandatory controls (CSCF 2025)",
            "Dedicated IPsec tunnels for RTGS hosts",
            "Counterparty public-key encryption for ACH files",
            "LICK-signed dispatch envelopes",
            "Sanctions Bloom filter with exact-match verification",
        ],
        "regulatory": [
            ("SWIFT CSCF 2025", "Mandatory and advisory security controls"),
            ("ISO 20022 CBPR+", "Cross-border payment migration"),
            ("OFAC / EU / UN / UK sanctions", "Continuous screening"),
            ("BCBS 239", "Risk data aggregation"),
            ("Wolfsberg Principles", "Correspondent banking due diligence"),
        ],
    },
    "koreorchestrator": {
        "threats": [
            (
                "Tampering",
                "Saga plan mutation in-flight",
                "Plans are immutable once composed; any mutation creates a new plan "
                "with a new evidence envelope; old plan is marked superseded.",
            ),
            (
                "Repudiation",
                "Operator denies approval on a human-in-loop step",
                "Approval is a signed envelope with KoreID binding; timestamped "
                "and anchored on KoreChain.",
            ),
            (
                "Information Disclosure",
                "AI advisory leakage to unentitled persona",
                "Advisory records are persona-scoped; only the composition persona "
                "and supervisor quorum see the full advisory record.",
            ),
            (
                "Denial of Service",
                "Compensation-chain starvation",
                "Compensations are persisted and resumed on coordinator restart; "
                "long-running compensations escalate to the supervisor quorum.",
            ),
            (
                "Elevation of Privilege",
                "Policy override via AI advisory",
                "Policy-engine deny always prevails over AI-advisory approve; "
                "the override is architecturally impossible, not merely disallowed.",
            ),
            (
                "Saga Half-state",
                "Forward commit without compensation on failure",
                "Every forward action declares its compensation at composition; "
                "saga invariant is enforced by the SagaCoordinator.",
            ),
        ],
        "crypto": [
            "Signed composition envelope per plan",
            "LICK-signed approval envelopes",
            "KoreChain anchor on saga terminal states",
            "Persona-scoped advisory record encryption",
            "Forward-chained saga audit trail",
        ],
        "regulatory": [
            ("ISO 20022 CBPR+", "Instruction decomposition fidelity"),
            ("BCBS 239 Principle 3", "Consistent data across the orchestration"),
            ("EU AI Act (high-risk)", "AI advisory governance and logging"),
            ("FINRA Regulatory Notice 11-11", "Supervision of algorithmic execution"),
            ("IOSCO PMI Principles", "Payments-market-infrastructure obligations"),
        ],
    },
    "lick": {
        "threats": [
            (
                "Spoofing",
                "Signing request without valid policy binding",
                "PolicyBinder rejects; LICK has no code path to sign without a "
                "valid binding; attempts logged as floor breaches.",
            ),
            (
                "Tampering",
                "Unauthorised key export",
                "HSM-sealed keys are non-exportable; key material never leaves the "
                "HSM boundary; ceremonies are attested.",
            ),
            (
                "Repudiation",
                "Signer denies the signing operation",
                "Every sign operation writes to the ReceiptChain anchored on "
                "KoreChain with signer identity and timestamp.",
            ),
            (
                "Information Disclosure",
                "Side-channel key leakage",
                "Azure Dedicated HSM (FIPS 140-3 Level 3) side-channel protections; "
                "operations are ratelimited to prevent side-channel harvesting.",
            ),
            (
                "Denial of Service",
                "HSM saturation under load",
                "HMAC floor handles the high-volume path; HSM ceiling only for "
                "sovereign-tier; HSM queue depth is a golden signal.",
            ),
            (
                "Elevation of Privilege",
                "Quorum bypass in key ceremony",
                "Three-way attestation protocol requires physical or "
                "cryptographic co-presence of the three ceremony parties.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 (RFC 2104) signing floor",
            "RSA-4096 HSM signing ceiling (FIPS 140-3 L3)",
            "ECDSA P-384 + Dilithium-5 hybrid signatures for PQC paths",
            "BLS threshold signatures for validator-mesh operations",
            "Tri-party key-ceremony receipts",
        ],
        "regulatory": [
            ("FIPS 140-3 Level 3", "HSM-protected key material"),
            ("NIST SP 800-57", "Key management guidance"),
            ("NIST PQC Round 4", "Dilithium-5 and Kyber-1024 alignment"),
            ("eIDAS QSCD", "Qualified Signature Creation Device for sovereign signing"),
            ("ISO/IEC 19790", "Security requirements for cryptographic modules"),
        ],
    },
    "koremesh": {
        "threats": [
            (
                "Tampering",
                "Hop envelope alteration in relay",
                "Per-hop Dilithium-5 signatures; cumulative hop chain verified on "
                "delivery; broken chain quarantines the envelope.",
            ),
            (
                "Information Disclosure",
                "Uplink session key harvesting",
                "PQC channels with Kyber-1024 KEM; session keys rotate every 15 "
                "minutes or on volumetric threshold.",
            ),
            (
                "Denial of Service",
                "Single-uplink saturation",
                "Multi-uplink pool with automatic failover; uplink selection "
                "considers health and latency budgets.",
            ),
            (
                "Repudiation",
                "Relay denies having forwarded an envelope",
                "Per-hop attestation binds the relay's station identity to the "
                "forwarded envelope; KoreChain-anchored audit of hop chains.",
            ),
            (
                "Elevation of Privilege",
                "Rogue uplink station join",
                "Station membership attested by the sovereign operator quorum; "
                "new-station joins blocked without ceremonial attestation.",
            ),
            (
                "Jurisdictional Leak",
                "Envelope routed through sanctioned hop",
                "JurisdictionRouter queries KoreNation policy on every route "
                "decision; sanctioned hops excluded.",
            ),
        ],
        "crypto": [
            "CRYSTALS-Kyber-1024 KEM (NIST PQC Level 5)",
            "CRYSTALS-Dilithium-5 signatures (NIST PQC Level 5)",
            "Per-hop station-bound signing",
            "Sovereign-public-key encryption on store-and-forward queue",
            "Session-key rotation 15-minute or volumetric",
        ],
        "regulatory": [
            ("NIST PQC FIPS 203 (ML-KEM)", "Kyber standardisation alignment"),
            ("NIST PQC FIPS 204 (ML-DSA)", "Dilithium standardisation alignment"),
            ("ITU-R Radio Regulations", "Satellite uplink compliance"),
            ("UN COPUOS", "Space-based communication governance"),
            ("KoreNation bilateral treaties", "Per-corridor satellite rights"),
        ],
    },
    "korebridge": {
        "threats": [
            (
                "Tampering",
                "HTLC preimage extraction outside release",
                "Preimage held in LICK HSM; release requires both legs' signed "
                "ready state; exfiltration path architecturally absent.",
            ),
            (
                "Repudiation",
                "Swap-venue denies having executed the crypto leg",
                "Venue adapter records order lifecycle signed attestations; "
                "chain observers confirm inclusion independently.",
            ),
            (
                "Information Disclosure",
                "Position leak via public-chain observation",
                "On-chain HTLC contracts use CoinJoin-compatible patterns where "
                "permitted; internal hedging smooths public-visible position.",
            ),
            (
                "Denial of Service",
                "Venue liquidity exhaustion on one side",
                "Multi-venue adapter pool; failover to alternate venue; "
                "KoreTreasury position-keeping arms the alternate pool.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised corridor-register mutation",
                "Register mutations require KoreTreasury quorum signature; "
                "governance-anchored.",
            ),
            (
                "Atomic-Swap Timing",
                "Preimage disclosed before both legs ready",
                "PreimageCustodian blocks disclosure until both-legs-ready signed "
                "attestation is held; no alternative path exists.",
            ),
        ],
        "crypto": [
            "Hash-Time-Locked Contracts (HTLC) on Bitcoin and Ethereum",
            "SHA-256 preimage commitment",
            "LICK-held preimage with quorum release",
            "Chain-observer confirmation at target depth",
            "BIP-340 Schnorr signatures where applicable",
        ],
        "regulatory": [
            ("MiCA (EU)", "Crypto-asset service provider governance"),
            ("FATF Travel Rule", "Originator/beneficiary data on crypto transfers"),
            (
                "OFAC Virtual Currency Guidance",
                "Sanctions-screened on-chain counterparties",
            ),
            ("SEC Custody Rule", "Sovereign custody of bridged assets"),
            ("Basel Cryptoasset Framework", "Prudential treatment"),
        ],
    },
    "korecard": {
        "threats": [
            (
                "Spoofing",
                "Forged authorisation request",
                "All authorisation messages carry cryptographic MACs per scheme; "
                "MAC validation is the first gate.",
            ),
            (
                "Tampering",
                "PAN compromise at rest",
                "DUKPT tokenisation with per-card unique keys; PANs never stored "
                "in clear; cardholder data environment network-isolated.",
            ),
            (
                "Repudiation",
                "Cardholder disputes a clearing transaction",
                "Every authorisation is persisted with full context (3DS record, "
                "behavioural trace, velocity); dispute response built from "
                "cryptographically-linked evidence.",
            ),
            (
                "Information Disclosure",
                "CHD leak via log surface",
                "PAN redaction pipeline at log ingest; CHD environment masked; "
                "PCI-DSS Req. 3 controls enforced.",
            ),
            (
                "Denial of Service",
                "Scheme connectivity interruption",
                "Stand-in authorisation rules engage during issuer-connection "
                "impairment; velocity controls tighten automatically.",
            ),
            (
                "Elevation of Privilege",
                "Rogue issuance to fraudulent persona",
                "Issuance requires KoreID persona certificate plus KoreNation "
                "jurisdictional eligibility; four-eyes for KoreOne Black.",
            ),
        ],
        "crypto": [
            "DUKPT (Derived Unique Key Per Transaction) for PAN tokenisation",
            "EMV Integrated Circuit Card Specifications v4.4",
            "3-D Secure 2.x cardholder authentication",
            "PSD2 SCA for European corridors",
            "Azure Dedicated HSM-backed scheme keys",
        ],
        "regulatory": [
            ("PCI-DSS Level 1", "Cardholder data environment governance"),
            ("EMVCo Specifications v4.4", "Chip-and-PIN transaction protocol"),
            ("PSD2 RTS-SCA", "European strong customer authentication"),
            ("3-D Secure 2.x", "Cardholder authentication protocol"),
            ("Scheme rules (Visa, MC, Amex)", "Per-scheme operational rules"),
        ],
    },
    "kors-golive": {
        "threats": [
            (
                "Elevation of Privilege",
                "Unauthorised section advancement",
                "Every section requires quorum signature from its declared arming "
                "authority; attempts without quorum are rejected and logged.",
            ),
            (
                "Tampering",
                "Readiness-evaluator output mutation",
                "Evaluator outputs are signed by the evaluator service; "
                "mutation in transit is detectable and rejected.",
            ),
            (
                "Repudiation",
                "Operator denies having signed an arming",
                "Every arming envelope is LICK-signed with KoreID binding; "
                "permanent KoreChain record.",
            ),
            (
                "Denial of Service",
                "Pipeline hang at a section boundary",
                "Timeout per section with escalation to supervisor quorum; "
                "rollback path always available.",
            ),
            (
                "Autonomy-State Flip",
                "Unauthorised GlobalAutonomyState transition",
                "Transition requires the canonical three-module-ACTIVE condition; "
                "bypass architecturally impossible.",
            ),
            (
                "Handover Spoof",
                "Fraudulent steady-state operator claim",
                "Handover requires activation-operator signature and steady-state "
                "quorum countersignature; both anchored.",
            ),
        ],
        "crypto": [
            "LICK-signed arming envelopes per section",
            "KoreChain-anchored readiness evidence",
            "Signed rollback envelopes",
            "Signed operator-handover pack",
            "BLS quorum signatures for section arming",
        ],
        "regulatory": [
            ("ISO 22301", "Business continuity — activation posture"),
            ("NIST SP 800-34", "Contingency planning guidance"),
            ("SOC 2 Type II", "Change-management and deployment controls"),
            ("COBIT 2019", "Governance over platform activation"),
            ("KoreNation bilateral MLATs", "Sovereign operator handover"),
        ],
    },
    "hummingbird": {
        "threats": [
            (
                "Tampering",
                "Training-set poisoning",
                "Training-set writes require compliance quorum signature; "
                "training runs are reproducible with versioned data manifests.",
            ),
            (
                "Information Disclosure",
                "Model-feature leakage via scoring API",
                "Scoring API returns a scalar score and bounded contribution "
                "vector; raw features never leak.",
            ),
            (
                "Denial of Service",
                "Scoring latency exceeds budget",
                "Hard latency budget (<1s) with graceful degradation to baseline "
                "score; degraded mode escalates to operator review.",
            ),
            (
                "Repudiation",
                "Supervisor denies feedback outcome",
                "Every feedback outcome is a signed envelope with KoreID binding.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised model promotion",
                "Promotion follows Sentinel shadow-mode discipline; signed "
                "promotion attestation; bypass architecturally impossible.",
            ),
            (
                "Model Drift",
                "Undetected distributional shift",
                "DriftDetector monitors input and output distributions; breach "
                "triggers operator review and retrain cycle.",
            ),
        ],
        "crypto": [
            "Signed training-data manifests",
            "Versioned model artefacts with SHA-256 identifiers",
            "LICK-signed feedback outcomes",
            "KoreChain-anchored promotion attestations",
            "Encrypted at-rest feature vectors (customer PII redacted)",
        ],
        "regulatory": [
            ("EU AI Act (high-risk)", "AI model governance and logging"),
            ("GDPR Art. 22", "Rights in automated decision-making"),
            ("NIST AI RMF 1.0", "Risk management framework"),
            ("FATF Recommendation 10", "CDD on AI-driven anomaly surfaces"),
            ("OECD AI Principles", "Transparency and accountability"),
        ],
    },
    "omniview": {
        "threats": [
            (
                "Tampering",
                "Canonical union divergence from ground truth",
                "Each tier collector is authenticated; union process is "
                "deterministic and replayable from signed snapshots.",
            ),
            (
                "Information Disclosure",
                "Persona scope bypass in dashboards",
                "Dashboards enforce KoreID persona-scope at every query; "
                "bypass requires entitlement-graph rewrite.",
            ),
            (
                "Denial of Service",
                "Collector saturation during spike",
                "Collectors are KEDA-scaled on queue depth; cold tiers have "
                "longer cadences; degraded mode raises a KorePulse alert.",
            ),
            (
                "Repudiation",
                "Supervisor denies having acknowledged an exception",
                "Exception ack is a LICK-signed envelope; KoreChain-anchored.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised dashboard subscription",
                "Subscription requires the persona's signed entitlement decision; "
                "bypass architecturally impossible.",
            ),
            (
                "Drift Masking",
                "Non-zero drift not surfaced",
                "Drift publication is mandatory and non-suppressible; the "
                "DriftScoreComputer emits on every cycle including zero.",
            ),
        ],
        "crypto": [
            "LICK-signed tier-collector output",
            "Canonical union hashing (SHA-256)",
            "Daily signed reconciliation attestation",
            "Exception-acknowledgement envelopes",
            "KoreChain-anchored drift baselines",
        ],
        "regulatory": [
            ("BCBS 239", "Risk data aggregation principles"),
            ("SOC 2 Type II", "Continuous monitoring"),
            ("ISO/IEC 27035", "Information security incident management"),
            ("MiFID II Art. 16", "Record-keeping and reconciliation"),
            ("Basel III Pillar 2", "Supervisory review of consistency"),
        ],
    },
    "quest": {
        "threats": [
            (
                "Tampering",
                "Campaign plan mutation post-sign-off",
                "Plans are immutable once signed; new sign-off required for any "
                "change; version chain persisted.",
            ),
            (
                "Repudiation",
                "Operator denies having authorised a campaign",
                "Every decision is a LICK-signed intent envelope; KoreChain-anchored.",
            ),
            (
                "Information Disclosure",
                "Campaign plan leakage to adversary",
                "Plans are persona-scoped; supervisor review is behind KoreID AAL3.",
            ),
            (
                "Denial of Service",
                "Console unavailable during campaign",
                "Console is active-active across regions; fallback to CLI path; "
                "degraded mode raises KorePulse alert.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised live-fire arming",
                "Live-fire requires the signed shadow-mode rehearsal attestation; "
                "bypass architecturally impossible.",
            ),
            (
                "Playbook Drift",
                "Library mutated outside governance",
                "Library entries signed by governance quorum; mutations outside "
                "the signing ceremony rejected.",
            ),
        ],
        "crypto": [
            "LICK-signed intent envelopes",
            "Governance-signed playbook library",
            "Signed rehearsal attestations",
            "KoreChain-anchored after-action packs",
            "mTLS with AAL3 binding to the console",
        ],
        "regulatory": [
            ("NIST SP 800-61", "Incident handling guidance for response playbooks"),
            ("ISO 22301", "Business continuity command and control"),
            ("FFIEC Cybersecurity Assessment Tool", "Supervisor-level readiness"),
            ("SOC 2 Type II", "Strategic-ops change management"),
            ("COBIT 2019", "Governance of strategic operations"),
        ],
    },
    "koretreasury": {
        "threats": [
            (
                "Tampering",
                "Position-book mutation outside the authoritative path",
                "Every position entry traces back to a source commit (KoreVault, "
                "PayLockX, KoreBridge, KoreCard); reconciliation invariant.",
            ),
            (
                "Repudiation",
                "Treasury quorum denies approval of a hedge",
                "Hedge approval is LICK-signed envelope; KoreChain-anchored.",
            ),
            (
                "Information Disclosure",
                "Position leak to market participants",
                "Position aggregates are persona-scoped; external hedge execution "
                "uses order-shredding where appropriate.",
            ),
            (
                "Denial of Service",
                "Exposure-limit engine lag on high-volume",
                "Limit evaluation is budgeted; lag raises KorePulse alert; "
                "degraded mode tightens limits.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised envelope mutation",
                "Envelope mutations require treasury quorum plus KoreNation "
                "constitutional authority sign-off.",
            ),
            (
                "Stress-test Manipulation",
                "Scenario suppression",
                "Stress-test outcomes are mandatory reports; suppression "
                "architecturally absent.",
            ),
        ],
        "crypto": [
            "LICK-signed hedge-approval envelopes",
            "Signed position-book snapshots",
            "KoreChain-anchored envelope definitions",
            "Signed monthly stress-test outcome pack",
            "Persona-scoped position encryption",
        ],
        "regulatory": [
            ("Basel III LCR / NSFR", "Liquidity coverage and net stable funding"),
            ("IFRS 9", "Expected credit loss and hedge accounting"),
            ("EMIR", "Derivative reporting for EU corridors"),
            ("Dodd-Frank Title VII", "Swap reporting for US corridors"),
            ("FATF Recommendation 10", "Treasury counterparty due diligence"),
        ],
    },
    "paylockx": {
        "threats": [
            (
                "Spoofing",
                "Forged initiation without valid signer certificate",
                "InvisibleForceValidator refuses invalid certs; 15-minute lifetime; "
                "chain walked to KoreID intermediate.",
            ),
            (
                "Tampering",
                "Schema-drift payload injection",
                "Strict JSON-schema with unknown-field rejection; PoW requirement "
                "for rejection votes; hybrid ECDSA+Dilithium-3 signatures.",
            ),
            (
                "Repudiation",
                "Signer denies approval",
                "Every approval is LICK-signed; 300s transaction envelope; "
                "four-signatory notarisation for release notes.",
            ),
            (
                "Information Disclosure",
                "Trace-pack leakage outside persona",
                "Trace packs are persona-scoped; PDF delivery behind KoreID; "
                "release codes required for consumption.",
            ),
            (
                "Denial of Service",
                "Rate-limit exhaustion by malicious vault",
                "10 × required_signers per hour cap; 24-hour freeze on breach; "
                "per-vault quota architectural.",
            ),
            (
                "Elevation of Privilege",
                "Quorum bypass via certificate reuse",
                "InvisibleForceValidator replay-cache on (cert-serial, envelope-"
                "hash); bypass architecturally impossible.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 + RSA-4096 dual-floor",
            "ECDSA + Dilithium-3 hybrid signatures",
            "SHA3-256 PoW (0000 difficulty) for rejection",
            "LICK HSM for all signing keys",
            "KoreChain double-anchor on every terminal state",
        ],
        "regulatory": [
            ("ISO 20022 pacs.008", "High-value payment instruction format"),
            ("SWIFT MT103 / MT202COV", "Legacy high-value formats"),
            ("FIPS 140-3 Level 3", "LICK HSM backing"),
            ("FATF Recommendation 16", "Travel rule for cross-border transfers"),
            ("OFAC / EU / UN / UK", "Continuous sanctions screening"),
        ],
    },
    "korenation": {
        "threats": [
            (
                "Tampering",
                "Policy-engine rule mutation outside governance",
                "Rules are signed and versioned; mutations outside the ceremony "
                "are rejected and logged as sovereign breaches.",
            ),
            (
                "Repudiation",
                "Sovereign operator denies having signed a jurisdiction",
                "Jurisdiction entries are signed envelopes; KoreChain-anchored.",
            ),
            (
                "Information Disclosure",
                "Regulatory reporting pack leakage",
                "Packs are persona-scoped to the destination regulator; "
                "encryption at rest with per-regulator keys.",
            ),
            (
                "Denial of Service",
                "Sanctions-ingest feed outage",
                "Multi-feed redundancy; fail-closed behaviour on sustained gap; "
                "Sentinel CRIT on prolonged gap.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised S2S IBAN registration",
                "S2S IBAN requires bilateral operating agreement + signed "
                "attestation; bypass architecturally impossible.",
            ),
            (
                "Jurisdictional Drift",
                "Policy version divergence across instances",
                "Policy is canonicalised and hash-anchored; divergence triggers "
                "a KoreNation CRIT event.",
            ),
        ],
        "crypto": [
            "Sovereign-quorum-signed jurisdictional policy",
            "Signed sanctions-ingest feed outputs",
            "Per-regulator encrypted reporting packs",
            "S2S IBAN bilateral-agreement attestations",
            "KoreChain-anchored policy versions",
        ],
        "regulatory": [
            ("FATF Recommendations 1-40", "Sovereign regulatory framework"),
            ("OECD CRS", "Tax transparency reporting"),
            ("FATCA", "US tax information reporting"),
            ("EU DAC6 / DAC7 / DAC8", "Cross-border reporting obligations"),
            ("UN Security Council Resolutions", "Mandatory sanctions alignment"),
        ],
    },
    "koresettlement": {
        "threats": [
            (
                "Tampering",
                "MX↔MT equivalence drift on fallback",
                "MxMtEquivalenceAttestor produces signed equivalence; drift "
                "detectable on audit replay.",
            ),
            (
                "Repudiation",
                "Counterparty denies having acknowledged",
                "ACK intake records signed ACK envelopes; UETR-correlated.",
            ),
            (
                "Information Disclosure",
                "Payment detail leakage on wire",
                "SWIFT Alliance Gateway encryption; dedicated IPsec for RTGS; "
                "counterparty pubkey for ACH.",
            ),
            (
                "Denial of Service",
                "Counterparty non-response past cutoff",
                "Cutoff scheduler enforces corridor clock; escalation path to "
                "GBCC playbook for bilateral follow-up.",
            ),
            (
                "Elevation of Privilege",
                "Finality declaration without full evidence",
                "Seven-artefact rule architecturally enforced; bypass impossible.",
            ),
            (
                "S2S Compromise",
                "Sovereign-to-sovereign IBAN channel breach",
                "PQC hybrid signatures; KoreMesh transport; dual-anchor on "
                "KoreChain.",
            ),
        ],
        "crypto": [
            "SWIFT CSP-compliant SWIFT traffic",
            "IPsec tunnels for RTGS hosts",
            "ISO 20022 XSD-validated MX format",
            "Dilithium-5 + ECDSA P-384 hybrid for S2S IBAN",
            "Seven-artefact signed finality attestation",
        ],
        "regulatory": [
            ("ISO 20022 CBPR+", "Cross-border payment migration"),
            ("SWIFT MT/MX migration timeline", "Bank-by-bank migration posture"),
            ("T2 / TARGET2 / CHAPS", "Per-corridor RTGS governance"),
            ("ECB PMIM", "Payments-market-infrastructure requirements"),
            ("PFMI (CPMI-IOSCO)", "Principles for Financial Market Infrastructure"),
        ],
    },
    "escrow": {
        "threats": [
            (
                "Tampering",
                "Arming-envelope mutation",
                "Arming envelopes are signed and versioned; mutations rejected.",
            ),
            (
                "Repudiation",
                "Release authority denies ruling",
                "All rulings are LICK-signed envelopes; KoreChain-anchored.",
            ),
            (
                "Information Disclosure",
                "Held-value leakage during escrow term",
                "Escrow balances are persona-scoped; counterparty sees only "
                "their entitled view.",
            ),
            (
                "Denial of Service",
                "Oracle feed unavailability",
                "Multi-source oracle redundancy; fail-closed on sustained gap; "
                "Sentinel CRIT.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised release path invocation",
                "ReleaseAuthorityGate enforces the arming-declared authority; "
                "bypass architecturally impossible.",
            ),
            (
                "Condition Spoofing",
                "Fabricated condition satisfaction",
                "Every satisfaction carries its source attestation (KorePulse, "
                "KoreChain, oracle, arbitration ruling); signature mandatory.",
            ),
        ],
        "crypto": [
            "LICK-signed arming and release envelopes",
            "Signed condition-satisfaction attestations",
            "Signed oracle feed outputs",
            "KoreChain double-anchor on release",
            "Release-code triplet (Cert Hash, KESF id, CC number)",
        ],
        "regulatory": [
            ("UCC Article 8 / 9", "Escrow custody in US corridors"),
            ("UNCITRAL Model Law on Electronic Transferable Records", "E-escrow"),
            ("ICC Uniform Rules for Demand Guarantees", "Guarantee patterns"),
            ("LCIA / ICC Arbitration Rules", "Dispute resolution framework"),
            ("Hague Principles", "Choice of law for cross-border escrow"),
        ],
    },
}
