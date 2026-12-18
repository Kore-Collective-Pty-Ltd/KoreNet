"""
Per-module Appendices: integration adjacency matrix, deployment, risk
register, error codes, and references.
"""

from __future__ import annotations


# Per-module adjacency matrix — who consumes and who is consumed.
# Each entry: {"upstream": [(module_slug, interaction)],
#              "downstream": [(module_slug, interaction)]}
ADJACENCY: dict[str, dict[str, list[tuple[str, str]]]] = {
    "korenet-api": {
        "upstream": [
            ("lick", "Signature verification (HMAC floor) on every request"),
            ("koreid", "Entitlement decision + short-lived signer certs + OCSP"),
            ("hummingbird", "Behavioural score on every request"),
            ("sentinel", "Current enforcement state per corridor"),
        ],
        "downstream": [
            ("koreorchestrator", "Dispatched composed plans"),
            ("korechain", "Ingress evidence leaves every 250ms"),
            ("korepulse", "Golden signals + SignalR operator stream"),
            ("korevault", "Capacity reservation requests"),
        ],
    },
    "korechain": {
        "upstream": [
            ("korenet-api", "Ingress evidence"),
            ("sentinel", "State-transition leaves"),
            ("korevault", "APO transitions + postings"),
            ("lick", "ReceiptChain appends"),
            ("koreorchestrator", "Saga terminal evidence"),
        ],
        "downstream": [
            ("omniview", "Inclusion proofs for chain tier"),
            ("koretreasury", "Anchor confirmation for position book"),
            ("quest", "Decision-log anchor"),
        ],
    },
    "koreid": {
        "upstream": [
            ("lick", "PKI root ceremony HSM operations"),
            ("korenation", "Jurisdictional entitlement overlays"),
            ("sentinel", "Revocation on enforcement decisions"),
            ("hummingbird", "Behavioural binding inputs"),
        ],
        "downstream": [
            ("korenet-api", "Signer certs + entitlement decisions"),
            ("korevault", "Persona eligibility for encumbrance"),
            ("korecard", "Cardholder persona certs"),
            ("paylockx", "Signer personas in multi-sig quorum"),
            ("omniview", "Operator console subscription gate"),
        ],
    },
    "korevault": {
        "upstream": [
            ("lick", "LICK-signed posting transitions"),
            ("korechain", "Inclusion proofs for APO advance"),
            ("koreorchestrator", "Capacity reservation"),
            ("paylockx", "PayLockXLock acquire"),
            ("escrow", "Encumbrance holds"),
            ("koretreasury", "Exposure envelope"),
        ],
        "downstream": [
            ("korenet-api", "Balance-band inputs for entitlement"),
            ("omniview", "Vault tier feed"),
            ("koresettlement", "Settlement rail cash-leg"),
            ("korebridge", "Fiat leg of HTLC pairs"),
            ("korecard", "Card float pool"),
        ],
    },
    "korepulse": {
        "upstream": [
            ("all modules", "Golden signals + state events + drift scores"),
            ("omniview", "Cross-tier drift inputs"),
            ("sentinel", "State-change signals"),
        ],
        "downstream": [
            ("quest", "Operator console stream"),
            ("koreorchestrator", "KoreDoctor remediation invocations"),
            ("sentinel", "KRPT tripwire inputs on breach"),
        ],
    },
    "sentinel": {
        "upstream": [
            ("korenet-api", "Ingress accepted/rejected signals"),
            ("lick", "Signed binding + quorum receipts"),
            ("korevault", "APO transitions"),
            ("koreorchestrator", "Saga step outcomes"),
            ("korechain", "Inclusion proofs"),
            ("hummingbird", "Sniff-trace inputs"),
            ("omniview", "Drift feed"),
            ("korenation", "Jurisdictional policy"),
        ],
        "downstream": [
            ("korevault", "FreezeCoordinator holds"),
            ("koreid", "Revocation dispatch"),
            ("gbcc", "Dispatch halts"),
            ("quest", "Escalations"),
            ("korechain", "Terminal dossiers as leaves"),
        ],
    },
    "gbcc": {
        "upstream": [
            ("koresettlement", "Canonical instructions to format + dispatch"),
            ("korenation", "Jurisdictional policy"),
            ("sentinel", "Sanctions screen outcomes"),
            ("lick", "Dispatch-envelope signing"),
            ("koretreasury", "Exposure envelope"),
        ],
        "downstream": [
            ("korechain", "Dispatch + ACK evidence leaves"),
            ("korevault", "Nostro reconciliation feeds"),
            ("omniview", "Rail tier feed"),
            ("sentinel", "ACK-timeout escalations"),
        ],
    },
    "koreorchestrator": {
        "upstream": [
            ("korenet-api", "Accepted instructions"),
            ("korenation", "Policy decisions"),
            ("sentinel", "Enforcement state"),
            ("koretreasury", "Exposure envelope"),
            ("quest", "Human-in-loop approvals"),
            ("hummingbird", "AI advisory scores"),
            ("lick", "Plan and approval signing"),
        ],
        "downstream": [
            ("korevault", "Reserve capacity"),
            ("gbcc", "Dispatch SWIFT/RTGS"),
            ("koresettlement", "Declare final"),
            ("korebridge", "Arm HTLC pair"),
            ("korecard", "Authorise card leg"),
            ("escrow", "Arm conditional release"),
            ("korepulse", "Emit step signals"),
            ("sentinel", "Saga dossier"),
        ],
    },
    "lick": {
        "upstream": [
            ("koreid", "Authorised signer identity"),
            ("korenation", "Sovereign policy binding"),
            ("quest", "Ceremony authorisations"),
        ],
        "downstream": [
            ("korenet-api", "Ingress signature verification"),
            ("korevault", "Posting signatures"),
            ("korechain", "Batch commit signatures"),
            ("sentinel", "Enforcement signatures"),
            ("paylockx", "Quorum signatures"),
            ("gbcc", "Dispatch signatures"),
            ("koresettlement", "Finality signatures"),
            ("koremesh", "PQC-hybrid signatures"),
            ("escrow", "Release signatures"),
        ],
    },
    "koremesh": {
        "upstream": [
            ("koresettlement", "S2S IBAN outbound envelopes"),
            ("korenation", "Jurisdictional routing policy"),
            ("lick", "PQC-hybrid signing"),
            ("koreid", "Station identity PKI"),
        ],
        "downstream": [
            ("korenet-api", "Destination gateway re-entry"),
            ("sentinel", "Tamper-evidence events"),
            ("korechain", "Hop-chain audit leaves"),
            ("omniview", "Mesh tier feed"),
        ],
    },
    "korebridge": {
        "upstream": [
            ("koreorchestrator", "Pair arming instructions"),
            ("koretreasury", "Corridor register + exposure cap"),
            ("lick", "Preimage custody + pair signing"),
            ("koreid", "Persona entitlement"),
            ("korenation", "Corridor policy"),
            ("sentinel", "Enforcement state"),
        ],
        "downstream": [
            ("korevault", "Fiat-leg encumbrance + release"),
            ("koresettlement", "Fiat-leg dispatch"),
            ("korechain", "Pair and preimage evidence"),
            ("omniview", "Bridge tier feed"),
            ("korepulse", "Swap signals"),
        ],
    },
    "korecard": {
        "upstream": [
            ("koreid", "Cardholder persona certs"),
            ("korenation", "Corridor + scheme eligibility"),
            ("hummingbird", "Behavioural score"),
            ("sentinel", "Enforcement state"),
            ("lick", "Scheme-key HSM signing"),
            ("koreorchestrator", "Card-leg saga step"),
        ],
        "downstream": [
            ("korevault", "Card float + encumbrance"),
            ("koresettlement", "Scheme settlement dispatch"),
            ("korechain", "Auth + clearing evidence"),
            ("omniview", "Card tier feed"),
            ("korepulse", "Card-system signals"),
        ],
    },
    "kors-golive": {
        "upstream": [
            ("all modules", "Readiness inputs per section"),
            ("quest", "Arming-authority command"),
            ("lick", "Arming-envelope signing"),
            ("korenation", "Sovereign declaration"),
            ("korechain", "Evidence anchoring"),
        ],
        "downstream": [
            ("sentinel", "Autonomy-state flag"),
            ("gbcc", "Autonomy-state flag"),
            ("korepulse", "Activation signals"),
            ("korechain", "Section evidence anchoring"),
        ],
    },
    "hummingbird": {
        "upstream": [
            ("korenet-api", "Request metadata"),
            ("koreid", "Persona binding"),
            ("korevault", "Transaction context"),
            ("korecard", "Authorisation context"),
            ("sentinel", "Enforcement state"),
            ("omniview", "Cross-tier context"),
        ],
        "downstream": [
            ("sentinel", "Sniff-traces"),
            ("koreid", "Behavioural binding drift"),
            ("korevault", "Behavioural-hold triggers"),
            ("korepulse", "Behavioural signals"),
            ("korechain", "Promotion attestations"),
        ],
    },
    "omniview": {
        "upstream": [
            ("korenet-api", "Edge balance snapshots"),
            ("korevault", "Vault ledger snapshots"),
            ("korechain", "Inclusion proofs"),
            ("gbcc", "Rail reconciliation feeds"),
            ("koresettlement", "Settlement finality feeds"),
            ("koretreasury", "Position book snapshots"),
        ],
        "downstream": [
            ("sentinel", "Drift-triggered enforcement"),
            ("korepulse", "Drift-score stream"),
            ("quest", "Persona dashboards"),
            ("korechain", "Daily attestations"),
        ],
    },
    "quest": {
        "upstream": [
            ("korepulse", "Readiness inputs"),
            ("sentinel", "Enforcement state inputs"),
            ("koretreasury", "Envelope inputs"),
            ("korenation", "Policy inputs"),
            ("lick", "Intent envelope signing"),
            ("koreid", "Operator persona binding"),
        ],
        "downstream": [
            ("koreorchestrator", "Campaign saga composition"),
            ("kors-golive", "Arming-authority commands"),
            ("sentinel", "Operator decisions"),
            ("korechain", "Decision-log anchor"),
            ("korepulse", "Console stream"),
        ],
    },
    "koretreasury": {
        "upstream": [
            ("korevault", "Vault positions"),
            ("paylockx", "Execution positions"),
            ("korebridge", "Swap positions"),
            ("korecard", "Float positions"),
            ("gbcc", "Correspondent positions"),
            ("omniview", "Consistency drift"),
            ("sentinel", "Enforcement state"),
        ],
        "downstream": [
            ("koreorchestrator", "Exposure envelope inputs"),
            ("korebridge", "Corridor register"),
            ("korepulse", "Treasury signals"),
            ("korechain", "Envelope + reporting anchor"),
            ("quest", "Stress-test dashboards"),
        ],
    },
    "paylockx": {
        "upstream": [
            ("korenet-api", "High-value initiation"),
            ("koreid", "Signer persona certs"),
            ("lick", "HSM signing + PoW + hybrid"),
            ("korevault", "PayLockXLock"),
            ("koreorchestrator", "Rail-decision"),
            ("hummingbird", "Behavioural score"),
            ("sentinel", "Enforcement state"),
            ("koretreasury", "Exposure envelope"),
        ],
        "downstream": [
            ("gbcc", "SWIFT/RTGS dispatch"),
            ("koresettlement", "Finality"),
            ("korebridge", "Crypto leg where applicable"),
            ("korechain", "Trace-pack anchor"),
            ("omniview", "Transaction tier feed"),
            ("korepulse", "Transaction signals"),
        ],
    },
    "korenation": {
        "upstream": [
            ("quest", "Sovereign operator quorum"),
            ("lick", "Policy envelope signing"),
            ("korechain", "Policy version anchoring"),
        ],
        "downstream": [
            ("korenet-api", "Policy decisions"),
            ("koreorchestrator", "Policy decisions"),
            ("gbcc", "Corridor policy"),
            ("koresettlement", "Corridor policy"),
            ("korebridge", "Corridor policy"),
            ("korecard", "Scheme policy"),
            ("koremesh", "Routing policy"),
            ("sentinel", "Sanctions feed"),
            ("koreid", "Persona jurisdiction overlay"),
        ],
    },
    "koresettlement": {
        "upstream": [
            ("koreorchestrator", "Composed settlement instructions"),
            ("korenation", "Corridor policy"),
            ("koretreasury", "Exposure envelope"),
            ("lick", "Canonical + format signing"),
            ("sentinel", "Enforcement state"),
        ],
        "downstream": [
            ("gbcc", "Rail dispatch"),
            ("koremesh", "S2S IBAN dispatch"),
            ("korevault", "Finality posting"),
            ("korechain", "Finality anchor"),
            ("omniview", "Settlement tier feed"),
            ("korepulse", "Settlement signals"),
        ],
    },
    "escrow": {
        "upstream": [
            ("koreorchestrator", "Arming instruction"),
            ("koreid", "Persona entitlement"),
            ("lick", "Arming + release signing"),
            ("korenation", "Corridor policy"),
            ("sentinel", "Enforcement state"),
        ],
        "downstream": [
            ("korevault", "Encumbrance hold"),
            ("koresettlement", "Release dispatch"),
            ("korebridge", "Crypto-leg release"),
            ("paylockx", "Payout quorum"),
            ("korechain", "Condition + release anchor"),
            ("korepulse", "Escrow signals"),
        ],
    },
}


# Deployment footprint per module
DEPLOYMENT: dict[str, dict[str, str]] = {
    "korenet-api": {
        "target": "AKS cluster `akskoreneet` (primary) + `akskoreneet-dr` (DR)",
        "namespace": "korenet-api-prod",
        "runtime": "ASP.NET Core 10 on .NET 10",
        "image": "kmsacr.azurecr.io/korenet-api:v1.0.0-g9b019ce85629",
        "replicas": "16–64 (HPA on CPU + request-rate)",
        "resources": "1 vCPU / 1Gi per replica; burst to 4 vCPU / 4Gi",
    },
    "korechain": {
        "target": "AKS cluster `akskoreneet` — validator-mesh node pool",
        "namespace": "korechain-prod",
        "runtime": ".NET 10 + per-validator adapter image",
        "image": "kmsacr.azurecr.io/korechain-validator:v1.0.0-g00aac99c3c93",
        "replicas": "21 BTC / 35 ETH / 48 TRON validator pods",
        "resources": "2 vCPU / 4Gi per validator; persistent volume for ChainStore",
    },
    "koreid": {
        "target": "AKS cluster `akskoreneet` — koreid namespace",
        "namespace": "koreid-prod",
        "runtime": "ASP.NET Core 10 + Azure Dedicated HSM attach",
        "image": "kmsacr.azurecr.io/koreid-pki:v1.0.0-g40bfb30883c3",
        "replicas": "6 responders / 4 issuers / 4 entitlement evaluators",
        "resources": "2 vCPU / 2Gi per replica; HSM session affinity",
    },
    "korevault": {
        "target": "AKS cluster `akskoreneet` — korevault namespace",
        "namespace": "korevault-prod",
        "runtime": ".NET 10 + Fabric.Data Azure SQL shard + Cosmos",
        "image": "kmsacr.azurecr.io/korevault:v1.0.0-g851d879be577",
        "replicas": "8–24 per pool (HPA on request-rate)",
        "resources": "2 vCPU / 4Gi per replica; Azure SQL HA per pool",
    },
    "korepulse": {
        "target": "AKS cluster `akskoreneet` — korepulse namespace",
        "namespace": "korepulse-prod",
        "runtime": ".NET 10 + Azure Service Bus + SignalR Azure",
        "image": "kmsacr.azurecr.io/korepulse:v1.0.0-g3502ba402d5c",
        "replicas": "16 ingress / 8 enricher / 4 koredoctor / 4 fan-out",
        "resources": "2 vCPU / 4Gi per replica; KEDA on queue depth",
    },
    "sentinel": {
        "target": "AKS cluster `akskoreneet` — sentinel namespace",
        "namespace": "sentinel-prod",
        "runtime": ".NET 10 (`Sentinel.Module.csproj`)",
        "image": "kmsacr.azurecr.io/sentinel:v1.0.0-g2b7847b7b705",
        "replicas": "8–24 live + 4 shadow",
        "resources": "2 vCPU / 4Gi per replica; persistent evidence store",
    },
    "gbcc": {
        "target": "AKS cluster `akskoreneet` — gbcc namespace",
        "namespace": "gbcc-prod",
        "runtime": ".NET 10 + SWIFT Alliance Gateway client",
        "image": "kmsacr.azurecr.io/gbcc:v1.0.0-gb49795bb74c8",
        "replicas": "4 per active rail",
        "resources": "2 vCPU / 4Gi per replica; dedicated IPsec tunnels",
    },
    "koreorchestrator": {
        "target": "AKS cluster `akskoreneet` — orchestrator namespace",
        "namespace": "orchestrator-prod",
        "runtime": ".NET 10 + Fabric.Data persistence + Azure Service Bus",
        "image": "kmsacr.azurecr.io/koreorchestrator:v1.0.0-g752125fd6775",
        "replicas": "12 coordinators + 6 saga workers",
        "resources": "2 vCPU / 4Gi per replica",
    },
    "lick": {
        "target": "AKS cluster `akskoreneet` — lick namespace + Azure Dedicated HSM",
        "namespace": "lick-prod",
        "runtime": ".NET 10 + HSM client + policy binder",
        "image": "kmsacr.azurecr.io/lick:v1.0.0-g3c13f6fd6f97",
        "replicas": "8 floor / 4 ceiling / 2 ceremony",
        "resources": "2 vCPU / 4Gi per replica; HSM session affinity",
    },
    "koremesh": {
        "target": "AKS cluster `akskoreneet` + ground-station co-located nodes",
        "namespace": "koremesh-prod",
        "runtime": ".NET 10 + PQC primitives (liboqs) + uplink driver",
        "image": "kmsacr.azurecr.io/koremesh:v1.0.0-g0c8d2c0be166",
        "replicas": "per-station pairs + 6 router replicas",
        "resources": "2 vCPU / 4Gi per replica",
    },
    "korebridge": {
        "target": "AKS cluster `akskoreneet` — korebridge namespace",
        "namespace": "korebridge-prod",
        "runtime": ".NET 10 + venue adapters + chain clients",
        "image": "kmsacr.azurecr.io/korebridge:v1.0.0-g4e90b42d15bf",
        "replicas": "4 per corridor (primary + secondary + observer pair)",
        "resources": "2 vCPU / 4Gi per replica; persistent venue-order cache",
    },
    "korecard": {
        "target": "AKS cluster `akskoreneet` — CDE namespace (network-isolated)",
        "namespace": "korecard-cde-prod",
        "runtime": ".NET 10 + CMS + tokenisation vault + scheme connectors",
        "image": "kmsacr.azurecr.io/korecard:v1.0.0-g01a667c39b4d",
        "replicas": "8 authorisation / 4 clearing / 4 disputes",
        "resources": "2 vCPU / 4Gi per replica; PCI-DSS network policy",
    },
    "kors-golive": {
        "target": "AKS cluster `akskoreneet` — activation namespace",
        "namespace": "kors-golive-prod",
        "runtime": ".NET 10 (`KORS.GoLive.Module`)",
        "image": "kmsacr.azurecr.io/kors-golive:v1.0.0-g282a8221ad37",
        "replicas": "2 active + 1 standby",
        "resources": "2 vCPU / 2Gi per replica",
    },
    "hummingbird": {
        "target": "AKS cluster `akskoreneet` — hummingbird namespace + GPU pool",
        "namespace": "hummingbird-prod",
        "runtime": "Python 3.12 + ONNX runtime GPU + .NET 10 adapter",
        "image": "kmsacr.azurecr.io/hummingbird:v1.0.0-g3790d613ff80",
        "replicas": "8 scorers + 2 retrain pipelines + 1 drift detector",
        "resources": "4 vCPU / 16Gi + 1 GPU per scorer; 8 vCPU / 32Gi retrain",
    },
    "omniview": {
        "target": "AKS cluster `akskoreneet` — omniview namespace",
        "namespace": "omniview-prod",
        "runtime": ".NET 10 + Fabric.Data collectors",
        "image": "kmsacr.azurecr.io/omniview:v1.0.0-g386de061f90d",
        "replicas": "5 tier-collectors + 4 union + 2 drift-computer",
        "resources": "2 vCPU / 4Gi per replica",
    },
    "quest": {
        "target": "AKS cluster `akskoreneet` — quest namespace",
        "namespace": "quest-prod",
        "runtime": ".NET 10 + Next.js console",
        "image": "kmsacr.azurecr.io/quest:v1.0.0-gac1a1c7143cb",
        "replicas": "4 web / 2 campaign engine / 2 decision log",
        "resources": "2 vCPU / 4Gi per replica",
    },
    "koretreasury": {
        "target": "AKS cluster `akskoreneet` — treasury namespace",
        "namespace": "koretreasury-prod",
        "runtime": ".NET 10 + Fabric.Data + Azure Service Bus",
        "image": "kmsacr.azurecr.io/koretreasury:v1.0.0-g6250fefe6f63",
        "replicas": "6 position / 4 exposure / 4 stress-test / 2 reporting",
        "resources": "2 vCPU / 4Gi per replica; stress-test pool 4 vCPU / 8Gi",
    },
    "paylockx": {
        "target": "AKS cluster `akskoreneet` — paylockx namespace",
        "namespace": "paylockx-prod",
        "runtime": "FastAPI (Python 3.12) + .NET 10 adapter",
        "image": "kmsacr.azurecr.io/paylockx:v1.0.0-g165e612ab039",
        "replicas": "8 engines + 4 validator + 4 trace",
        "resources": "2 vCPU / 4Gi per replica",
    },
    "korenation": {
        "target": "AKS cluster `akskoreneet` — korenation namespace",
        "namespace": "korenation-prod",
        "runtime": ".NET 10 + Fabric.Data",
        "image": "kmsacr.azurecr.io/korenation:v1.0.0-g00cd2b0be9fa",
        "replicas": "4 policy / 2 sanctions-ingest / 2 reporting",
        "resources": "2 vCPU / 4Gi per replica",
    },
    "koresettlement": {
        "target": "AKS cluster `akskoreneet` — koresettlement namespace",
        "namespace": "koresettlement-prod",
        "runtime": ".NET 10 + MX/MT validators + rail adapters",
        "image": "kmsacr.azurecr.io/koresettlement:v1.0.0-ge7f3f61d0f35",
        "replicas": "8 canonical / 8 formatter / 4 dispatch / 4 ack",
        "resources": "2 vCPU / 4Gi per replica",
    },
    "escrow": {
        "target": "AKS cluster `akskoreneet` — escrow namespace",
        "namespace": "escrow-prod",
        "runtime": ".NET 10 + condition engine + Fabric.Data",
        "image": "kmsacr.azurecr.io/escrow:v1.0.0-ga8437843cad2",
        "replicas": "6 arming / 4 condition / 4 release",
        "resources": "2 vCPU / 4Gi per replica",
    },
}


# Per-module risk register
RISK_REGISTER: dict[str, list[tuple[str, str, str, str]]] = {}
# Each entry: (risk_id, description, inherent_rating, residual_control_and_rating)


def _rr(slug: str, rows: list[tuple[str, str, str, str]]) -> None:
    RISK_REGISTER[slug] = rows


_rr(
    "korenet-api",
    [
        (
            "RR-API-01",
            "Malicious client replay of a valid signed request",
            "High",
            "Replay cache on HMAC+timestamp+UETR; residual Low.",
        ),
        (
            "RR-API-02",
            "OCSP responder outage causing stale revocation",
            "Medium",
            "Three distributed responders + stapled OCSP; residual Low.",
        ),
        (
            "RR-API-03",
            "Entitlement-resolver cache poisoning",
            "High",
            "Signed decisions + short TTL + persona binding; residual Low.",
        ),
        (
            "RR-API-04",
            "Ingress saturation from misbehaving caller",
            "High",
            "Token-bucket + KRPT + KoreDoctor remediation; residual Low.",
        ),
        (
            "RR-API-05",
            "Accidental PII leak to logs",
            "Medium",
            "Redaction pipeline + debug-level disabled in prod; residual Low.",
        ),
    ],
)
_rr(
    "korechain",
    [
        (
            "RR-CHAIN-01",
            "Validator quorum below BFT threshold",
            "High",
            "Governance-signed rotation + health monitoring; residual Medium.",
        ),
        (
            "RR-CHAIN-02",
            "External anchor censorship on one chain",
            "Medium",
            "Double-anchor (BTC + ETH); residual Low.",
        ),
        (
            "RR-CHAIN-03",
            "Merkle-proof serve latency breach",
            "Medium",
            "Read-replica proof service + OTLP SLO; residual Low.",
        ),
        (
            "RR-CHAIN-04",
            "Replay-runner divergence",
            "High",
            "Nightly replay + corridor halt + forensic pack; residual Medium.",
        ),
        (
            "RR-CHAIN-05",
            "Ancestral leaf mutation attempt",
            "High",
            "Forward-chained hashes + external anchors; residual Low.",
        ),
    ],
)
_rr(
    "koreid",
    [
        (
            "RR-ID-01",
            "Root-CA key compromise",
            "Catastrophic",
            "Azure Dedicated HSM + tri-party ceremony + offline; residual Low.",
        ),
        (
            "RR-ID-02",
            "Short-lived cert replay after revocation",
            "High",
            "Live OCSP + 5s propagation + session binding; residual Low.",
        ),
        (
            "RR-ID-03",
            "Entitlement-graph mutation outside governance",
            "High",
            "Signed envelope + KoreChain anchoring; residual Low.",
        ),
        (
            "RR-ID-04",
            "Behavioural-binder false positive revocation",
            "Medium",
            "Operator review path + instant re-issue; residual Low.",
        ),
        (
            "RR-ID-05",
            "Responder DoS",
            "Medium",
            "Geographic redundancy + stapled OCSP; residual Low.",
        ),
    ],
)
_rr(
    "korevault",
    [
        (
            "RR-VAULT-01",
            "Unauthorised EXTRACTED transition",
            "Catastrophic",
            "Four-control gate (quorum + anchor + treasury sign-off + OmniView); residual Low.",
        ),
        (
            "RR-VAULT-02",
            "Posting invariant breach",
            "High",
            "Double-entry + LICK-signed + KoreChain anchor; residual Low.",
        ),
        (
            "RR-VAULT-03",
            "Reconciliation drift unflagged",
            "High",
            "FiveLayerDriftAgent + OmniView + corridor halt; residual Low.",
        ),
        (
            "RR-VAULT-04",
            "PayLockXLock starvation",
            "Medium",
            "Fair-queue + timeout + KorePulse alert; residual Low.",
        ),
        (
            "RR-VAULT-05",
            "Encumbrance source spoofing",
            "High",
            "EncumbranceController source-authority enforcement; residual Low.",
        ),
    ],
)
_rr(
    "korepulse",
    [
        (
            "RR-PULSE-01",
            "Signal spoofing by rogue service",
            "Medium",
            "LICK signing + service identity binding; residual Low.",
        ),
        (
            "RR-PULSE-02",
            "Fan-out starvation under load",
            "Medium",
            "Scope tightening + replica scaling; residual Low.",
        ),
        (
            "RR-PULSE-03",
            "Remediation playbook failure",
            "High",
            "Halt auto-remediation + escalate to QU.E.S.T.; residual Medium.",
        ),
        (
            "RR-PULSE-04",
            "Drift-score publish cadence miss",
            "High",
            "Self-monitoring + OmniView CRIT + corridor halt; residual Low.",
        ),
        (
            "RR-PULSE-05",
            "Telemetry leak via fan-out",
            "Medium",
            "Persona-scoped fan-out + entitlement re-eval; residual Low.",
        ),
    ],
)
_rr(
    "sentinel",
    [
        (
            "RR-SENT-01",
            "KRPT regression causing false permits",
            "High",
            "Shadow-mode + signed governance rollback; residual Low.",
        ),
        (
            "RR-SENT-02",
            "FROZEN lift without quorum",
            "High",
            "Signed lift envelope + OCSP freshness; residual Low.",
        ),
        (
            "RR-SENT-03",
            "Dossier fragmentation",
            "Medium",
            "Composite dossier Merkle-root invariant; residual Low.",
        ),
        (
            "RR-SENT-04",
            "Shadow-live divergence unnoticed",
            "High",
            "Delta monitor + promotion-block threshold; residual Medium.",
        ),
        (
            "RR-SENT-05",
            "External-authority freeze overreach",
            "High",
            "Governor + external authority attestation; residual Low.",
        ),
    ],
)
_rr(
    "gbcc",
    [
        (
            "RR-GBCC-01",
            "SWIFT Alliance gateway outage",
            "High",
            "Standby gateway + CSP incident process; residual Medium.",
        ),
        (
            "RR-GBCC-02",
            "Sanctions feed gap",
            "High",
            "Multi-feed redundancy + fail-closed; residual Low.",
        ),
        (
            "RR-GBCC-03",
            "MT/MX semantic drift",
            "Medium",
            "Equivalence attestor + audit replay; residual Low.",
        ),
        (
            "RR-GBCC-04",
            "Cutoff missed on critical corridor",
            "Medium",
            "Corridor clock + Governor-signed emergency release; residual Low.",
        ),
        (
            "RR-GBCC-05",
            "Playbook mutation outside governance",
            "High",
            "Governance-quorum signing + KoreChain anchor; residual Low.",
        ),
    ],
)
_rr(
    "koreorchestrator",
    [
        (
            "RR-ORCH-01",
            "Saga half-state",
            "High",
            "Declared compensations + durable persistence; residual Low.",
        ),
        (
            "RR-ORCH-02",
            "Policy override via AI-advisory",
            "High",
            "Policy-deny prevails architecturally; residual Low.",
        ),
        (
            "RR-ORCH-03",
            "Approval-ladder deadlock",
            "Medium",
            "Escalation ladder + SLA timeouts; residual Low.",
        ),
        (
            "RR-ORCH-04",
            "Compensation failure",
            "High",
            "Halt + supervisor quorum + forensic pack; residual Medium.",
        ),
        (
            "RR-ORCH-05",
            "AI-advisory leakage",
            "Medium",
            "Persona-scoped encryption + KoreID entitlement; residual Low.",
        ),
    ],
)
_rr(
    "lick",
    [
        (
            "RR-LICK-01",
            "HSM saturation",
            "High",
            "HMAC floor fallback + HSM queue-depth alerts; residual Medium.",
        ),
        (
            "RR-LICK-02",
            "Policy-binder bypass",
            "High",
            "Architectural enforcement + attempt logging; residual Low.",
        ),
        (
            "RR-LICK-03",
            "Ceremony abort",
            "Medium",
            "Partial-evidence preservation + compliance review; residual Low.",
        ),
        (
            "RR-LICK-04",
            "Receipt-chain gap",
            "High",
            "Forward-chain hashes + KoreChain anchor + CRIT-1; residual Low.",
        ),
        (
            "RR-LICK-05",
            "PQC path regression",
            "Medium",
            "Hybrid signatures maintained until PQC mature; residual Low.",
        ),
    ],
)
_rr(
    "koremesh",
    [
        (
            "RR-MESH-01",
            "Uplink pool degraded",
            "High",
            "Multi-uplink with failover + priority routing; residual Medium.",
        ),
        (
            "RR-MESH-02",
            "PQC session compromise",
            "High",
            "15-minute rotation + Kyber-1024/Dilithium-5; residual Low.",
        ),
        (
            "RR-MESH-03",
            "Hop chain broken",
            "High",
            "Quarantine + Sentinel CRIT + forensic pack; residual Low.",
        ),
        (
            "RR-MESH-04",
            "Sanctioned hop routing",
            "High",
            "JurisdictionRouter policy + KoreNation sanction; residual Low.",
        ),
        (
            "RR-MESH-05",
            "Rogue station join",
            "High",
            "Sovereign-quorum attestation required; residual Low.",
        ),
    ],
)
_rr(
    "korebridge",
    [
        (
            "RR-BRIDGE-01",
            "Atomic swap timing violation",
            "Catastrophic",
            "PreimageCustodian release only on both-legs-ready; residual Low.",
        ),
        (
            "RR-BRIDGE-02",
            "Venue outage",
            "High",
            "Multi-venue adapter + failover + supervisor alert; residual Medium.",
        ),
        (
            "RR-BRIDGE-03",
            "Chain reorg",
            "Medium",
            "Target depth confirmation; residual Low.",
        ),
        (
            "RR-BRIDGE-04",
            "Rate-band breach",
            "Medium",
            "Corridor register + refused swap; residual Low.",
        ),
        (
            "RR-BRIDGE-05",
            "Exposure-cap breach",
            "High",
            "Treasury envelope + refused arming; residual Low.",
        ),
    ],
)
_rr(
    "korecard",
    [
        (
            "RR-CARD-01",
            "PAN compromise at rest",
            "Catastrophic",
            "DUKPT tokenisation + network isolation + PCI-DSS; residual Low.",
        ),
        (
            "RR-CARD-02",
            "Scheme connectivity outage",
            "High",
            "Stand-in + tightened velocity; residual Medium.",
        ),
        (
            "RR-CARD-03",
            "Clearing file gap",
            "Medium",
            "Re-import path + reconciliation; residual Low.",
        ),
        (
            "RR-CARD-04",
            "Dispute timeline miss",
            "Medium",
            "Automated submit + disputes supervisor; residual Low.",
        ),
        (
            "RR-CARD-05",
            "Fraud burst",
            "High",
            "Hummingbird binding + velocity + behavioural envelope; residual Medium.",
        ),
    ],
)
_rr(
    "kors-golive",
    [
        (
            "RR-GOLIVE-01",
            "Unauthorised section arming",
            "Catastrophic",
            "Quorum signing + KoreChain anchor; residual Low.",
        ),
        (
            "RR-GOLIVE-02",
            "Autonomy-state flip",
            "Catastrophic",
            "Three-module-ACTIVE condition enforced; residual Low.",
        ),
        (
            "RR-GOLIVE-03",
            "Readiness mid-stream fail",
            "High",
            "Evaluator output + operator review + rollback path; residual Low.",
        ),
        (
            "RR-GOLIVE-04",
            "Handover spoof",
            "High",
            "Co-signed pack + anchor; residual Low.",
        ),
        (
            "RR-GOLIVE-05",
            "Rollback failure",
            "High",
            "Pre-declared rollback paths + escalation; residual Medium.",
        ),
    ],
)
_rr(
    "hummingbird",
    [
        (
            "RR-HB-01",
            "Training-set poisoning",
            "High",
            "Compliance-quorum gate + versioned manifests; residual Low.",
        ),
        (
            "RR-HB-02",
            "Model drift unnoticed",
            "High",
            "DriftDetector + retrain cycle + promotion block; residual Low.",
        ),
        (
            "RR-HB-03",
            "Scoring latency breach",
            "Medium",
            "Budget + graceful degradation to baseline; residual Low.",
        ),
        (
            "RR-HB-04",
            "False positive enforcement",
            "Medium",
            "Operator review + reinstatement path; residual Low.",
        ),
        (
            "RR-HB-05",
            "Feature leak via API",
            "Medium",
            "Bounded contribution vector only; residual Low.",
        ),
    ],
)
_rr(
    "omniview",
    [
        (
            "RR-OV-01",
            "Canonical union divergence",
            "High",
            "Signed snapshots + replay + Sentinel CRIT-2; residual Low.",
        ),
        (
            "RR-OV-02",
            "Collector lag",
            "Medium",
            "KEDA scale + degraded-mode alert; residual Low.",
        ),
        (
            "RR-OV-03",
            "Drift-score suppression",
            "Catastrophic",
            "Mandatory publication + self-monitoring; residual Low.",
        ),
        (
            "RR-OV-04",
            "Exception backlog",
            "Medium",
            "Supervisor quorum + priority queue; residual Low.",
        ),
        (
            "RR-OV-05",
            "Dashboard scope leak",
            "Medium",
            "Persona entitlement + per-query revalidation; residual Low.",
        ),
    ],
)
_rr(
    "quest",
    [
        (
            "RR-QUEST-01",
            "Console outage",
            "High",
            "Active-active + CLI failover; residual Medium.",
        ),
        (
            "RR-QUEST-02",
            "Campaign mutation post-sign-off",
            "High",
            "Immutable plans + signed re-approval; residual Low.",
        ),
        (
            "RR-QUEST-03",
            "Drill not executed before live-fire",
            "Catastrophic",
            "Arming requires signed drill attestation; residual Low.",
        ),
        (
            "RR-QUEST-04",
            "Decision-log append gap",
            "High",
            "Self-monitoring + KorePulse CRIT; residual Low.",
        ),
        (
            "RR-QUEST-05",
            "Playbook library drift",
            "Medium",
            "Governance-signed + KoreChain anchor; residual Low.",
        ),
    ],
)
_rr(
    "koretreasury",
    [
        (
            "RR-TRSY-01",
            "Limit-engine lag",
            "High",
            "Budgeted evaluation + KorePulse alert; residual Medium.",
        ),
        (
            "RR-TRSY-02",
            "Envelope mutation outside governance",
            "High",
            "Treasury + sovereign operator quorum required; residual Low.",
        ),
        (
            "RR-TRSY-03",
            "Position-book divergence",
            "High",
            "Reconciliation invariant + OmniView drift; residual Low.",
        ),
        (
            "RR-TRSY-04",
            "Stress-test suppression",
            "High",
            "Mandatory reports + archival; residual Low.",
        ),
        (
            "RR-TRSY-05",
            "Hedge execution slippage",
            "Medium",
            "Approval envelope + SLA monitor; residual Low.",
        ),
    ],
)
_rr(
    "paylockx",
    [
        (
            "RR-PLX-01",
            "Quorum bypass via cert reuse",
            "Catastrophic",
            "InvisibleForceValidator replay cache + binding; residual Low.",
        ),
        (
            "RR-PLX-02",
            "Rate-limit exhaustion",
            "High",
            "10× required-signers per hour cap + 24h freeze; residual Low.",
        ),
        (
            "RR-PLX-03",
            "Trace-pack gap",
            "High",
            "Regeneration + signed source; residual Low.",
        ),
        (
            "RR-PLX-04",
            "Forced-credit abuse",
            "Catastrophic",
            "Dual-control + Governor + Kore Society Sovereign DAO Cooperative; residual Low.",
        ),
        (
            "RR-PLX-05",
            "PDF pack tampering",
            "Medium",
            "Template-signed + release-code triplet; residual Low.",
        ),
    ],
)
_rr(
    "korenation",
    [
        (
            "RR-NAT-01",
            "Sanctions feed outage",
            "Catastrophic",
            "Multi-feed redundancy + fail-closed; residual Low.",
        ),
        (
            "RR-NAT-02",
            "Policy mutation outside governance",
            "High",
            "Signed envelope + KoreChain anchor; residual Low.",
        ),
        (
            "RR-NAT-03",
            "Reporting pack gap",
            "High",
            "Regeneration + signed sources + late-pack attestation; residual Low.",
        ),
        (
            "RR-NAT-04",
            "S2S IBAN channel breach",
            "Catastrophic",
            "PQC hybrid + KoreMesh + Sentinel CRIT-1; residual Low.",
        ),
        (
            "RR-NAT-05",
            "Jurisdictional drift",
            "High",
            "Canonical hash + KoreChain anchor; residual Low.",
        ),
    ],
)
_rr(
    "koresettlement",
    [
        (
            "RR-SETTLE-01",
            "Finality declared on partial evidence",
            "Catastrophic",
            "Seven-artefact enforcement; residual Low.",
        ),
        (
            "RR-SETTLE-02",
            "Format fallback drift",
            "Medium",
            "MxMtEquivalenceAttestor + audit replay; residual Low.",
        ),
        (
            "RR-SETTLE-03",
            "Rail dispatch fail",
            "High",
            "Retry per playbook + GBCC escalation; residual Medium.",
        ),
        (
            "RR-SETTLE-04",
            "ACK timeout",
            "Medium",
            "Bilateral operations + Sentinel review; residual Low.",
        ),
        (
            "RR-SETTLE-05",
            "S2S IBAN channel compromise",
            "Catastrophic",
            "PQC hybrid + KoreMesh + dual anchor; residual Low.",
        ),
    ],
)
_rr(
    "escrow",
    [
        (
            "RR-ESC-01",
            "Oracle feed outage",
            "High",
            "Multi-source + fail-closed; residual Medium.",
        ),
        (
            "RR-ESC-02",
            "Dispute timeline miss",
            "Medium",
            "Panel SLA + counterparty notification; residual Low.",
        ),
        (
            "RR-ESC-03",
            "Release path bypass",
            "Catastrophic",
            "ReleaseAuthorityGate architectural enforcement; residual Low.",
        ),
        (
            "RR-ESC-04",
            "Condition spoofing",
            "High",
            "Per-source signed attestation; residual Low.",
        ),
        (
            "RR-ESC-05",
            "Release-code reuse",
            "Medium",
            "Triplet includes time-bound Cert Hash + KESF id + CC; residual Low.",
        ),
    ],
)


# Per-module references (standards + internal)
REFERENCES: dict[str, list[str]] = {
    "korenet-api": [
        "ISO 20022 CBPR+: pacs.008.001.10, pacs.002.001.10",
        "SWIFT Customer Security Programme (CSP) CSCF 2025",
        "NIST SP 800-52 Rev. 2 — Guidelines for TLS",
        "RFC 2104 — HMAC: Keyed-Hashing for Message Authentication",
        "IETF RFC 6960 — X.509 Online Certificate Status Protocol",
        "FIPS 140-3 Level 3 — Security Requirements for Cryptographic Modules",
        "KoreNet internal: `KoreNet.API/Program.cs`, `Middleware/LickSignatureMiddleware.cs`, `Middleware/InvisibleForceValidator.cs`",
    ],
    "korechain": [
        "NIST FIPS 180-4 — SHA-256",
        "IETF RFC 9380 — BLS Signatures",
        "BIP-34 / BIP-66 — Bitcoin transaction format",
        "EIP-1559 — Ethereum fee market",
        "ISO 19005-3 (PDF/A-3) — Archival",
        "KoreNet internal: `KoreChain/ValidatorMesh/*`, `KoreChain/AnchorPublisher/*`, `KoreChain/MerkleProofService/*`",
    ],
    "koreid": [
        "W3C Verifiable Credentials Data Model 1.1",
        "W3C Decentralized Identifiers (DIDs) v1.0",
        "RFC 5280 — Internet X.509 Public Key Infrastructure",
        "NIST SP 800-63-3 — Digital Identity Guidelines (AAL3)",
        "FIDO2 / WebAuthn Level 3",
        "KoreNet internal: `KoreID.Module/PKIAuthority/*`, `EntitlementGraph/*`, `BehaviouralBinder/*`",
    ],
    "korevault": [
        "Basel III — Liquidity Coverage Ratio",
        "IFRS 9 — Financial Instruments",
        "ISO 20022 camt.053.001.10 — BankToCustomerStatement",
        "FATF Recommendation 10 — Customer Due Diligence",
        "KoreNet internal: `KoreVault.Module/ApoStateMachine/*`, `VaultLedger/*`, `PayLockXLock/*`",
    ],
    "korepulse": [
        "NIST SP 800-92 — Guide to Computer Security Log Management",
        "ISO/IEC 27037 — Identification, Collection, Acquisition and Preservation of Digital Evidence",
        "OpenTelemetry Specification v1.35",
        "Prometheus Exposition Format v0.0.4",
        "SOC 2 Type II — Continuous Monitoring",
        "KoreNet internal: `KorePulse/SignalIngress/*`, `Enricher/*`, `GoldenSignalsEngine/*`, `DriftScoreComputer/*`, `KoreDoctor/*`",
    ],
    "sentinel": [
        "FATF Recommendations 10–16 — AML/CFT monitoring",
        "EU AMLD6 — Directive (EU) 2018/1673",
        "OFAC 31 CFR — Sanctions enforcement",
        "ISO 37301 — Compliance management systems",
        "KoreNet internal: `Sentinel.Module/Enums/SentinelEnums.cs`, `Sentinel.Module/Policies/*`, `KrptEngine/*`",
    ],
    "gbcc": [
        "SWIFT CSCF 2025 — Customer Security Controls Framework",
        "ISO 20022 CBPR+ migration plan (2025–2026)",
        "BCBS 239 — Principles for effective risk data aggregation",
        "Wolfsberg Group — Correspondent Banking Principles",
        "KoreNet internal: `GBCC.Module/CorrespondentGraph/*`, `PlaybookRegistry/*`, `MxMtTranslator/*`",
    ],
    "koreorchestrator": [
        "ISO 20022 CBPR+ — Instruction decomposition",
        "BCBS 239 Principle 3 — Data consistency",
        "EU AI Act (2024/1689) — High-risk AI governance",
        "IOSCO PFMI — Principles for Financial Market Infrastructures",
        "KoreNet internal: `KoreOrchestrator.Module/SagaCoordinator/*`, `PersonaRouter/*`, `RailSelector/*`",
    ],
    "lick": [
        "FIPS 140-3 Level 3 — HSM requirements",
        "NIST SP 800-57 Part 1 Rev. 5 — Key Management",
        "NIST PQC — ML-KEM (FIPS 203), ML-DSA (FIPS 204)",
        "eIDAS — Qualified Signature Creation Device",
        "KoreNet internal: `LICK.Module/SigningGateway/*`, `PolicyBinder/*`, `HsmCeiling/*`, `ReceiptChain/*`",
    ],
    "koremesh": [
        "NIST FIPS 203 (ML-KEM) — Kyber alignment",
        "NIST FIPS 204 (ML-DSA) — Dilithium alignment",
        "ITU-R Radio Regulations",
        "UN COPUOS — Space communication governance",
        "KoreNet internal: `KoreMesh.Module/MeshUplinkManager/*`, `PqcChannelEstablisher/*`, `PerHopAttestor/*`",
    ],
    "korebridge": [
        "MiCA (EU) — Markets in Crypto-Assets Regulation",
        "FATF Travel Rule (Recommendation 16)",
        "BIS Basel Cryptoasset Framework",
        "BIP-199 — HTLC",
        "KoreNet internal: `KoreBridge.Module/CorridorRegister/*`, `HtlcPairOrchestrator/*`, `PreimageCustodian/*`",
    ],
    "korecard": [
        "PCI-DSS v4.0 Level 1",
        "EMVCo Specifications v4.4",
        "PSD2 RTS-SCA — Strong Customer Authentication",
        "3-D Secure 2.x Specifications",
        "KoreNet internal: `KoreCard.Module/IssuanceEngine/*`, `AuthorisationEngine/*`, `ClearingProcessor/*`",
    ],
    "kors-golive": [
        "ISO 22301 — Business continuity management",
        "NIST SP 800-34 Rev. 1 — Contingency planning",
        "SOC 2 Type II — Change management",
        "COBIT 2019 — Governance of enterprise IT",
        "KoreNet internal: `KORS.GoLive.Module/NineteenSectionPipeline/*`, `ReadinessGateEvaluator/*`, `ArmingAuthority/*`",
    ],
    "hummingbird": [
        "EU AI Act (2024/1689) — High-risk AI systems",
        "GDPR Art. 22 — Automated individual decision-making",
        "NIST AI RMF 1.0",
        "FATF Recommendation 10",
        "KoreNet internal: `Hummingbird.Module/HB777/*`, `BaselineComputer/*`, `DriftDetector/*`",
    ],
    "omniview": [
        "BCBS 239 — Principles for effective risk data aggregation",
        "SOC 2 Type II — Continuous monitoring",
        "MiFID II Art. 16 — Record-keeping",
        "Basel III Pillar 2 — Supervisory review",
        "KoreNet internal: `OmniView.Module/FiveTierCollector/*`, `CanonicalUnion/*`, `DriftScoreComputer/*`",
    ],
    "quest": [
        "NIST SP 800-61 Rev. 2 — Computer Security Incident Handling",
        "ISO 22301 — Business continuity",
        "FFIEC Cybersecurity Assessment Tool",
        "SOC 2 Type II",
        "KoreNet internal: `QUEST.Module/CommandConsole/*`, `CampaignEngine/*`, `PlaybookLibrary/*`, `DecisionLog/*`",
    ],
    "koretreasury": [
        "Basel III LCR / NSFR",
        "IFRS 9 — Expected credit loss",
        "EMIR — European Market Infrastructure Regulation",
        "Dodd-Frank Title VII — Swap reporting",
        "KoreNet internal: `KoreTreasury.Module/PositionBook/*`, `LiquidityLadder/*`, `ExposureLimitEngine/*`, `StressTestRunner/*`",
    ],
    "paylockx": [
        "ISO 20022 pacs.008.001.10 — High-value payments",
        "SWIFT MT103 / MT202COV — Legacy high-value formats",
        "FIPS 140-3 Level 3 — HSM",
        "FATF Recommendation 16 — Travel rule",
        "KoreNet / PayLockX internal: `backend/app/main.py` (FastAPI KOREVAULT ENGINE), `VaultTransactionProcessor`, `InvisibleForceValidator`, `TraceGenerators`, `GlobalFinancialGateway`",
    ],
    "korenation": [
        "FATF Recommendations 1–40",
        "OECD Common Reporting Standard (CRS)",
        "FATCA (US IRC Chapter 4)",
        "EU DAC6 / DAC7 / DAC8",
        "UN Security Council sanctions resolutions",
        "KoreNet internal: `KoreNation.Module/JurisdictionRegistry/*`, `PolicyEvaluator/*`, `SanctionsIngester/*`, `S2SIbanRegistrar/*`",
    ],
    "koresettlement": [
        "ISO 20022 CBPR+ migration plan",
        "SWIFT MT/MX migration timetable",
        "CPMI-IOSCO PFMI — Principles for Financial Market Infrastructure",
        "T2 / TARGET2 / CHAPS — RTGS governance",
        "KoreNet internal: `KoreSettlement.Module/CanonicalInstructionBuilder/*`, `MtFormatter/*`, `MxFormatter/*`, `FinalityDeclarator/*`",
    ],
    "escrow": [
        "UCC Article 8 / 9",
        "UNCITRAL Model Law on Electronic Transferable Records (MLETR)",
        "ICC Uniform Rules for Demand Guarantees (URDG 758)",
        "LCIA / ICC Arbitration Rules",
        "Hague Principles on Choice of Law in International Commercial Contracts",
        "KoreNet internal: `Escrow.Module/EscrowArmingGate/*`, `ConditionEngine/*`, `ReleaseAuthorityGate/*`, `AtomicReleaser/*`",
    ],
}
