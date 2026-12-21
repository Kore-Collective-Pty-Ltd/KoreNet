"""KoreAcademy certification course catalogue.

Pure-data definition of every KoreNet system certification course. Each course
belongs to a track, carries lessons (server-rendered learning content) and a
graded exam. Passing the exam at or above ``pass_mark`` issues a verifiable
KoreNet certification credential.

No business state lives here - this is the static curriculum. Learner progress,
enrollments and issued credentials are held by the app layer.
"""

from __future__ import annotations

from typing import Dict, List, Optional

# --------------------------------------------------------------------------- #
# Tracks: top-level certification programmes across the KoreNet sovereign stack #
# --------------------------------------------------------------------------- #

TRACKS: List[Dict] = [
    {
        "key": "settlement",
        "name": "Sovereign Settlement & Payments",
        "abbr": "SSP",
        "blurb": "Multi-rail settlement, corridor routing, SWIFT/ISO 20022, and "
        "the KoreNet payment lifecycle end to end.",
    },
    {
        "key": "ledger",
        "name": "KoreLedger & KoreChain (DLT)",
        "abbr": "DLT",
        "blurb": "Universal ledger anchoring, LICK signatures, immutable audit "
        "proofs, and cross-chain bridge settlement.",
    },
    {
        "key": "compliance",
        "name": "Compliance, Risk & AML",
        "abbr": "CRA",
        "blurb": "PCI-DSS 4.0, GDPR, Basel III, sanctions screening, KYC/AML and "
        "the KoreNet evidence-pack discipline.",
    },
    {
        "key": "banking",
        "name": "Banking & Treasury Operations",
        "abbr": "BTO",
        "blurb": "Nostro/vostro management, treasury liquidity, reconciliation, "
        "SLA observability and exception handling.",
    },
    {
        "key": "platform",
        "name": "Platform Engineering & DevOps",
        "abbr": "PED",
        "blurb": "AKS, ingress + TLS, zero-downtime rollout, Service Bus event "
        "routing and the KoreNet deploy pipeline.",
    },
    {
        "key": "ai",
        "name": "AI Fleet & Agent Operations",
        "abbr": "AFO",
        "blurb": "The agent fleet, MCP tool boundaries, confirmation gates, "
        "heartbeats and PNR preflight safety.",
    },
    {
        "key": "security",
        "name": "Security & Zero-Trust",
        "abbr": "SEC",
        "blurb": "Workload Identity, Key Vault, mTLS, least privilege and the "
        "KoreNet zero-trust gateway posture.",
    },
    {
        "key": "suite",
        "name": "Business Suite Operations",
        "abbr": "BSO",
        "blurb": "BPM, HR, Finance, Accounting, PMO, Ticketing, Fleet and the "
        "unified API that powers every business module.",
    },
]

_TRACK_NAMES = {t["key"]: t["name"] for t in TRACKS}


def _course(
    cid: str,
    track: str,
    title: str,
    level: str,
    minutes: int,
    summary: str,
    lessons: List[Dict],
    exam: List[Dict],
    pass_mark: int = 70,
) -> Dict:
    return {
        "id": cid,
        "track": track,
        "track_name": _TRACK_NAMES[track],
        "title": title,
        "level": level,
        "minutes": minutes,
        "summary": summary,
        "lessons": lessons,
        "exam": exam,
        "pass_mark": pass_mark,
        "credential": f"KoreNet Certified - {title}",
    }


# --------------------------------------------------------------------------- #
# Course catalogue                                                            #
# --------------------------------------------------------------------------- #

COURSES: List[Dict] = [
    # ----------------------------- Settlement ----------------------------- #
    _course(
        "ssp-101",
        "settlement",
        "Sovereign Settlement Fundamentals",
        "Foundation",
        45,
        "How a payment travels through KoreNet: capture, validation, routing, "
        "clearing, settlement and reconciliation.",
        [
            {
                "title": "The payment lifecycle",
                "body": "Every KoreNet payment is event-sourced. An instruction is "
                "captured, validated against the registry, risk-scored, routed to a "
                "rail, cleared, settled, then reconciled. Each transition emits an "
                "immutable event carrying a correlationId so the whole journey is "
                "auditable end to end.",
            },
            {
                "title": "Multi-rail routing",
                "body": "KoreNet abstracts rails (SWIFT, RTGS, instant, on-chain) "
                "behind a routing layer. The router selects a corridor using cost, "
                "speed, FX cross-rates and counterparty posture, and can fail over "
                "to an alternate rail without losing the settlement guarantee.",
            },
            {
                "title": "ISO 20022 & UETR",
                "body": "Messages are normalised to ISO 20022. Every instruction "
                "gets a canonical UETR used to correlate the instruction across "
                "rails, registries and the ledger anchor.",
            },
            {
                "title": "Fail-closed settlement",
                "body": "Settlement is gated: if the PNR preflight is not Armed or "
                "the kill-switch is armed, execution is refused even with a valid "
                "confirmation. Safety beats availability.",
            },
        ],
        [
            {
                "q": "What identifier correlates an instruction across rails, "
                "registries and the ledger?",
                "options": ["UUIDv4", "UETR", "IBAN", "Correlation cookie"],
                "answer": 1,
            },
            {
                "q": "What does the router use to select a corridor?",
                "options": [
                    "Only the cheapest rail",
                    "Random selection",
                    "Cost, speed, FX cross-rates and counterparty posture",
                    "Alphabetical rail name",
                ],
                "answer": 2,
            },
            {
                "q": "When PNR preflight is not Armed, settlement execution is:",
                "options": [
                    "Allowed with a warning",
                    "Refused (fail-closed)",
                    "Queued silently",
                    "Auto-approved",
                ],
                "answer": 1,
            },
            {
                "q": "KoreNet payments are persisted primarily as:",
                "options": [
                    "Mutable rows updated in place",
                    "Immutable events (event-sourced)",
                    "Spreadsheet exports",
                    "Email receipts",
                ],
                "answer": 1,
            },
        ],
    ),
    _course(
        "ssp-201",
        "settlement",
        "Corridor Routing & FX Cross-Rates",
        "Practitioner",
        60,
        "Designing resilient global corridors, applying FX cross-rates and "
        "handling rail failover under load.",
        [
            {
                "title": "Corridors and counterparties",
                "body": "A corridor is an ordered path of rails and counterparties "
                "between a debtor and creditor jurisdiction. Corridors are scored "
                "continuously and rebalanced as liquidity and SLA posture change.",
            },
            {
                "title": "FX cross-rates from KoreOracle",
                "body": "Cross-border legs pull MAD-filtered TWAP rates from "
                "KoreOracle. Feeds older than the staleness cap are rejected rather "
                "than used - never settle on a stale rate.",
            },
            {
                "title": "Failover and idempotency",
                "body": "Rail failover must be idempotent: a retried leg must never "
                "double-spend. The UETR plus an idempotency key guarantee at-most-"
                "once settlement per leg.",
            },
        ],
        [
            {
                "q": "Where do cross-border legs source FX rates?",
                "options": [
                    "A hardcoded table",
                    "KoreOracle",
                    "The debtor bank",
                    "Random",
                ],
                "answer": 1,
            },
            {
                "q": "A price feed older than the staleness cap should be:",
                "options": ["Used anyway", "Averaged", "Rejected", "Cached forever"],
                "answer": 2,
            },
            {
                "q": "What guarantees at-most-once settlement on a retried leg?",
                "options": [
                    "UETR + idempotency key",
                    "A second payment",
                    "Manual review",
                    "A longer timeout",
                ],
                "answer": 0,
            },
            {
                "q": "A corridor is best described as:",
                "options": [
                    "A single bank account",
                    "An ordered path of rails and counterparties between debtor "
                    "and creditor jurisdictions",
                    "A static FX rate table",
                    "A monthly compliance report",
                ],
                "answer": 1,
            },
        ],
    ),
    # ------------------------------- Ledger -------------------------------- #
    _course(
        "dlt-101",
        "ledger",
        "KoreLedger & LICK Anchoring",
        "Foundation",
        50,
        "How the Universal Ledger anchors events, what a LICK signature proves, "
        "and how to verify a provenance chain.",
        [
            {
                "title": "The Universal Ledger (ULL)",
                "body": "Every consequential event is anchored to the ULL, producing "
                "a tamper-evident proof. The anchor links the source data to a "
                "ledger entry and, via KoreChain, to an on-chain identifier.",
            },
            {
                "title": "LICK signatures",
                "body": "LICK is the HMAC signing scheme that authenticates outbound "
                "calls and anchored records (X-Kore-LICK-Signature / Timestamp / "
                "Nonce). A valid LICK signature proves integrity and origin.",
            },
            {
                "title": "Provenance chains",
                "body": "getDataProvenance returns source -> ULL anchor -> ledger "
                "proof. Auditors replay this chain to prove a consumed rate or "
                "record was never altered after anchoring.",
            },
        ],
        [
            {
                "q": "What does a valid LICK signature prove?",
                "options": [
                    "Only the timestamp",
                    "Integrity and origin of the record/call",
                    "The user's password",
                    "Nothing - it is decorative",
                ],
                "answer": 1,
            },
            {
                "q": "A provenance chain links:",
                "options": [
                    "Source -> ULL anchor -> ledger proof",
                    "Only two ledger rows",
                    "Email -> PDF",
                    "Cache -> CDN",
                ],
                "answer": 0,
            },
            {
                "q": "Anchoring an event to the ULL makes it:",
                "options": ["Editable", "Tamper-evident", "Private", "Slower to read"],
                "answer": 1,
            },
            {
                "q": "Which headers carry a LICK signature on an outbound call?",
                "options": [
                    "Authorization only",
                    "X-Kore-LICK-Signature, Timestamp and Nonce",
                    "A session cookie",
                    "User-Agent",
                ],
                "answer": 1,
            },
        ],
    ),
    # ----------------------------- Compliance ------------------------------ #
    _course(
        "cra-101",
        "compliance",
        "PCI-DSS, GDPR & Evidence Discipline",
        "Foundation",
        55,
        "Core regulatory obligations on the platform and how KoreNet produces "
        "defensible evidence packs.",
        [
            {
                "title": "Data you must never store",
                "body": "Agents and services must never store, log or transmit "
                "secrets or PII. Card data falls under PCI-DSS; personal data under "
                "GDPR. Redaction is mandatory in any artifact that leaves the trust "
                "boundary.",
            },
            {
                "title": "Evidence packs",
                "body": "Compliance is proven, not asserted. An evidence pack bundles "
                "the correlationId-linked events, signatures and approvals that show "
                "a control operated as designed.",
            },
            {
                "title": "Error routing",
                "body": "Compliance failures route to korenet-compliance-errors. "
                "Errors are never silently suppressed - a suppressed error is itself "
                "a control failure.",
            },
        ],
        [
            {
                "q": "Which is acceptable to log?",
                "options": [
                    "Full card numbers",
                    "Customer PII in plain text",
                    "A correlationId",
                    "API secrets",
                ],
                "answer": 2,
            },
            {
                "q": "Compliance failures route to which topic?",
                "options": [
                    "korenet-payment-errors",
                    "korenet-compliance-errors",
                    "korenet-vault-errors",
                    "none",
                ],
                "answer": 1,
            },
            {
                "q": "A silently suppressed error is:",
                "options": [
                    "Best practice",
                    "A control failure",
                    "Required by GDPR",
                    "Harmless",
                ],
                "answer": 1,
            },
            {
                "q": "An evidence pack primarily bundles:",
                "options": [
                    "Marketing material",
                    "correlationId-linked events, signatures and approvals",
                    "Customer card numbers",
                    "Plain-text passwords",
                ],
                "answer": 1,
            },
        ],
    ),
    # ------------------------------ Banking -------------------------------- #
    _course(
        "bto-101",
        "banking",
        "Treasury, Nostro & Reconciliation",
        "Practitioner",
        60,
        "Managing nostro positions, reconciling settlement totals and reading SLA "
        "and exception telemetry.",
        [
            {
                "title": "Nostro / vostro positions",
                "body": "A nostro is our account held at another bank; a vostro is "
                "their account held with us. Treasury keeps both funded within "
                "tolerance to guarantee settlement liquidity per corridor.",
            },
            {
                "title": "Reconciliation",
                "body": "Reconciliation matches expected settlement totals against "
                "actuals. Breaks become exceptions routed to the operations queue "
                "with full correlationId context.",
            },
            {
                "title": "SLA observability",
                "body": "getSlaStatus and getExceptionSummary expose live posture. "
                "Operators read these read-only tools to compose a Fleet Settlement "
                "SITREP - never to mutate state.",
            },
        ],
        [
            {
                "q": "A nostro account is:",
                "options": [
                    "Their account held with us",
                    "Our account held at another bank",
                    "A ledger of fees",
                    "A type of FX swap",
                ],
                "answer": 1,
            },
            {
                "q": "A reconciliation break becomes:",
                "options": ["A profit", "An exception", "A new rail", "A refund"],
                "answer": 1,
            },
            {
                "q": "SLA/exception read tools are used to:",
                "options": [
                    "Approve payments",
                    "Reverse settlements",
                    "Compose a SITREP (read-only)",
                    "Delete records",
                ],
                "answer": 2,
            },
            {
                "q": "A vostro account is:",
                "options": [
                    "Our account held at another bank",
                    "Their account held with us",
                    "A type of FX corridor",
                    "A reconciliation break",
                ],
                "answer": 1,
            },
        ],
    ),
    # ------------------------------ Platform ------------------------------- #
    _course(
        "ped-101",
        "platform",
        "AKS, Ingress & TLS on KoreNet",
        "Practitioner",
        65,
        "How services are exposed: nginx ingress, the GoDaddy wildcard full-chain "
        "cert, ingressClassName and 503 hardening.",
        [
            {
                "title": "Ingress and ingressClassName",
                "body": "Public hosts are exposed via networking.k8s.io/v1 Ingress "
                "with ingressClassName: nginx. The nginx controller terminates TLS "
                "and proxies to a ClusterIP service backed by ready pod endpoints.",
            },
            {
                "title": "GoDaddy wildcard full-chain TLS",
                "body": "korenet.cloud hosts must use the secret "
                "wildcardcloudcert-fullchain (GoDaddy *.korenet.cloud leaf + "
                "intermediate). cert-manager per-host issuance is forbidden on these "
                "hosts - it produces wrong-principal TLS failures.",
            },
            {
                "title": "Diagnosing a 503",
                "body": "A 503 from nginx means no healthy upstream endpoint. Check: "
                "is the image in ACR, is the Deployment applied, are pods Ready, are "
                "endpoints registered, and does the container serve its probe paths.",
            },
            {
                "title": "Read-only rootfs gotchas",
                "body": "With readOnlyRootFilesystem the container needs writable "
                "emptyDir mounts for /tmp and any runtime control dir (e.g. a "
                "gunicorn control socket under $HOME) or it returns empty replies.",
            },
        ],
        [
            {
                "q": "Which TLS secret must korenet.cloud hosts use?",
                "options": [
                    "wildcardcloudcert (bare)",
                    "wildcardcloudcert-fullchain",
                    "a per-host Let's Encrypt cert",
                    "no TLS",
                ],
                "answer": 1,
            },
            {
                "q": "A 503 from nginx most directly means:",
                "options": [
                    "TLS expired",
                    "No healthy upstream endpoint",
                    "DNS is wrong",
                    "The client is rate-limited",
                ],
                "answer": 1,
            },
            {
                "q": "Under readOnlyRootFilesystem, runtime write dirs need:",
                "options": [
                    "Nothing",
                    "A writable emptyDir mount",
                    "Root access",
                    "A bigger CPU limit",
                ],
                "answer": 1,
            },
            {
                "q": "Public hosts select the controller via:",
                "options": [
                    "ingressClassName: nginx",
                    "a NodePort",
                    "a hostNetwork pod",
                    "DNS only",
                ],
                "answer": 0,
            },
        ],
    ),
    # -------------------------------- AI ----------------------------------- #
    _course(
        "afo-101",
        "ai",
        "Agent Fleet & MCP Tool Boundaries",
        "Foundation",
        50,
        "How KoreNet agents operate safely: MCP tools only, correlationId on every "
        "call, confirmation gates and PNR preflight.",
        [
            {
                "title": "MCP tool boundaries",
                "body": "Agents call only the MCP tools declared in their authorized "
                "list. Calling undeclared APIs or bypassing the tool boundary is "
                "prohibited. Read tools never change state.",
            },
            {
                "title": "Confirmation gate",
                "body": "State-changing runbooks require the exact phrase "
                "'CONFIRM RUNBOOK EXECUTION: <runbookId>'. A mismatch is rejected, "
                "logged and published to korenet-infrastructure-errors.",
            },
            {
                "title": "PNR preflight",
                "body": "Before the confirmation check, runbooks.execute calls the "
                "PNR preflight. Execution is refused if state != Armed, the kill-"
                "switch is armed, or the PNR module is unreachable (fail-closed).",
            },
            {
                "title": "Peek-lock discipline",
                "body": "eventbus.receive is peek-lock: every received message must "
                "be completed, abandoned or dead-lettered within the lock duration. "
                "Letting a lock expire is silent error suppression.",
            },
        ],
        [
            {
                "q": "An agent may call:",
                "options": [
                    "Any API it can reach",
                    "Only its declared MCP tools",
                    "kubectl exec",
                    "Production deploy workflows",
                ],
                "answer": 1,
            },
            {
                "q": "The runbook confirmation phrase must be:",
                "options": [
                    "Any 'yes'",
                    "Exactly 'CONFIRM RUNBOOK EXECUTION: <runbookId>'",
                    "An emoji",
                    "A JWT",
                ],
                "answer": 1,
            },
            {
                "q": "If PNR state != Armed, runbooks.execute will:",
                "options": [
                    "Proceed",
                    "Refuse (fail-closed)",
                    "Retry forever",
                    "Email ops",
                ],
                "answer": 1,
            },
            {
                "q": "A received peek-lock message must be:",
                "options": [
                    "Ignored",
                    "Completed/abandoned/dead-lettered before lock expiry",
                    "Deleted from disk",
                    "Forwarded to email",
                ],
                "answer": 1,
            },
        ],
    ),
    # ------------------------------ Security ------------------------------- #
    _course(
        "sec-101",
        "security",
        "Zero-Trust, Workload Identity & Key Vault",
        "Practitioner",
        60,
        "Least-privilege identity, secret handling via Key Vault, mTLS and the "
        "KoreNet zero-trust gateway.",
        [
            {
                "title": "Workload Identity",
                "body": "Every MCP tool call is authenticated via Workload Identity - "
                "no static credentials in manifests. Each managed identity is scoped "
                "to the minimum permissions required.",
            },
            {
                "title": "Secrets via Key Vault",
                "body": "Secrets are never embedded in manifests or logs. They are "
                "sourced from Key Vault via OIDC token exchange and surfaced to pods "
                "as references (e.g. korenet-secrets), never inline.",
            },
            {
                "title": "mTLS & the zero-trust gateway",
                "body": "The korenet-nginx gateway can require mTLS and forwards "
                "client-cert identity headers. Portals layer this with M365 OAuth, "
                "JWT and service keys to authenticate every request.",
            },
        ],
        [
            {
                "q": "How are MCP tool calls authenticated?",
                "options": [
                    "Static keys in YAML",
                    "Workload Identity",
                    "Anonymous",
                    "Basic auth",
                ],
                "answer": 1,
            },
            {
                "q": "Secrets should be sourced from:",
                "options": [
                    "Inline manifest values",
                    "Key Vault via OIDC",
                    "Git history",
                    "Container logs",
                ],
                "answer": 1,
            },
            {
                "q": "Managed identities should be scoped to:",
                "options": [
                    "Owner on everything",
                    "Minimum required permissions",
                    "No permissions",
                    "Whatever is easiest",
                ],
                "answer": 1,
            },
            {
                "q": "The korenet-nginx zero-trust gateway can:",
                "options": [
                    "Disable all authentication",
                    "Require mTLS and forward client-cert identity headers",
                    "Store secrets in container logs",
                    "Bypass Workload Identity",
                ],
                "answer": 1,
            },
        ],
    ),
    # ------------------------------- Suite --------------------------------- #
    _course(
        "bso-101",
        "suite",
        "Business Suite & the Unified API",
        "Foundation",
        45,
        "The business modules (BPM, HR, Finance, Accounting, PMO, Ticketing, "
        "Fleet) and how the unified API powers them.",
        [
            {
                "title": "One unified API",
                "body": "Every business module reads and writes through a single "
                "unified KoreNet API. The Business Suite portal is a thin "
                "presentation layer - no business state lives in the portal.",
            },
            {
                "title": "Module catalogue",
                "body": "Modules include BPM, Workspace, Intranet, Neobank, PMO, "
                "Ticketing, HR, Accounting, Finance, Fleet and Drivers. Each exposes "
                "a dashboard and a health endpoint under /api/v1.",
            },
            {
                "title": "Event-sourced and observable",
                "body": "Module actions are event-sourced onto the sovereign fabric, "
                "fanned out to Service Bus, cached in Redis and alerted via Teams.",
            },
        ],
        [
            {
                "q": "Where does business state live?",
                "options": [
                    "In each portal",
                    "In the unified API (portal is presentation only)",
                    "In the browser",
                    "In email",
                ],
                "answer": 1,
            },
            {
                "q": "Each module exposes, under /api/v1:",
                "options": [
                    "A dashboard and health endpoint",
                    "An SSH server",
                    "A mail server",
                    "Nothing",
                ],
                "answer": 0,
            },
            {
                "q": "Module actions are fanned out to:",
                "options": ["A spreadsheet", "Azure Service Bus", "FTP", "A fax"],
                "answer": 1,
            },
            {
                "q": "Which of these is a Business Suite module?",
                "options": ["kubectl", "PMO", "A TLS certificate", "A nostro account"],
                "answer": 1,
            },
        ],
    ),
]

COURSES_BY_ID: Dict[str, Dict] = {c["id"]: c for c in COURSES}


def course(cid: str) -> Optional[Dict]:
    return COURSES_BY_ID.get(cid)


def courses_in_track(track_key: str) -> List[Dict]:
    return [c for c in COURSES if c["track"] == track_key]


CATALOGUE_VERSION = "1.0.0"
