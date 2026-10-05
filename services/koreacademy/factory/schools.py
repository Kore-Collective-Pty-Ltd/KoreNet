"""Kore Academy governed taxonomy: schools, levels, certification framework.

Pure data. Everything the Curriculum Factory generates is mapped onto this
taxonomy so that MODULE -> COMPETENCY -> COURSE -> LESSON -> ASSESSMENT ->
CERTIFICATION is traceable and the certification pathway is a graph (stored
as edges here, never hard-coded in UI logic).

Keyword lists drive domain classification in :mod:`factory.classify`. They
describe how discovered estate artefacts are *routed* to a school; they do not
assert facts about any module.
"""

from __future__ import annotations

from typing import Dict, List

# --------------------------------------------------------------------------- #
# Levels 0-7                                                                   #
# --------------------------------------------------------------------------- #
LEVELS: List[Dict] = [
    {"level": 0, "key": "awareness", "name": "Awareness", "blurb": "Basic orientation.", "minutes_per_lesson": 10, "pass_mark": 60, "validity_months": None},
    {"level": 1, "key": "foundation", "name": "Foundation", "blurb": "Conceptual competency.", "minutes_per_lesson": 20, "pass_mark": 65, "validity_months": 36},
    {"level": 2, "key": "practitioner", "name": "Practitioner", "blurb": "Working operational competency.", "minutes_per_lesson": 30, "pass_mark": 70, "validity_months": 36},
    {"level": 3, "key": "professional", "name": "Professional", "blurb": "Independent implementation and operation.", "minutes_per_lesson": 40, "pass_mark": 72, "validity_months": 24},
    {"level": 4, "key": "advanced-professional", "name": "Advanced Professional", "blurb": "Advanced architecture and troubleshooting.", "minutes_per_lesson": 45, "pass_mark": 75, "validity_months": 24},
    {"level": 5, "key": "architect", "name": "Architect", "blurb": "Cross-system design capability.", "minutes_per_lesson": 50, "pass_mark": 75, "validity_months": 24},
    {"level": 6, "key": "master-architect", "name": "Master Architect", "blurb": "System-of-systems architecture.", "minutes_per_lesson": 60, "pass_mark": 78, "validity_months": 24},
    {"level": 7, "key": "sovereign-architect", "name": "Sovereign / Global Architecture", "blurb": "Enterprise, sovereign, central-bank, multinational and KoreNet-wide architecture.", "minutes_per_lesson": 60, "pass_mark": 80, "validity_months": 24},
]
LEVEL_BY_KEY = {lvl["key"]: lvl for lvl in LEVELS}
LEVEL_BY_NUM = {lvl["level"]: lvl for lvl in LEVELS}

# --------------------------------------------------------------------------- #
# Schools                                                                      #
# --------------------------------------------------------------------------- #
# ``keywords`` are lower-case substrings matched against a module's name,
# aliases, path and description.  ``default_for`` lists discovery categories
# that fall back to this school when no keyword matches.
SCHOOLS: List[Dict] = [
    {
        "key": "foundations",
        "code": "FND",
        "name": "School of KoreNet Foundations",
        "scope": ["KoreNet fundamentals", "Architecture", "System-of-systems", "Platform orientation", "KoreNation ecosystem", "Kore Collective", "Kore Society Sovereign DAO Co-operative", "Governance architecture"],
        "keywords": ["korenation", "kore-collective", "korecollective", "dao", "co-operative", "cooperative", "governance", "korenet-prime", "koreone", "onekore", "korehq", "omniview", "apex", "life-os", "lifeos", "citizen"],
        "default_for": [],
    },
    {
        "key": "banking-payments",
        "code": "BNK",
        "name": "School of Banking & Payments",
        "scope": ["Core banking integration", "Correspondent banking", "Nostro / vostro", "Liquidity", "Payments", "Settlement", "Reconciliation", "Payment confirmation", "Bank posting", "Payment operations", "Payment lifecycle", "Cross-border payments"],
        "keywords": ["bank", "payment", "korepay", "nostro", "vostro", "corebanking", "core-banking", "correspondent", "swift", "capitec", "fnb", "absa", "nedbank", "investec", "barclays", "hsbc", "citibank", "jpmorgan", "csob", "emirates", "fundstracker", "funds-tracker", "card", "payroll", "pnr", "pos", "merchant"],
        "default_for": [],
    },
    {
        "key": "iso20022",
        "code": "ISO",
        "name": "School of ISO 20022",
        "scope": ["ISO foundations", "pacs", "pain", "camt", "admi", "head", "Business application headers", "UETR", "Message validation", "Routing", "Translation", "Orchestration", "Settlement flows"],
        "keywords": ["iso20022", "iso-20022", "iso_20022", "koreiso", "superpak", "pacs", "pain.", "camt", "uetr", "mt103", "koremessages", "schema-registry", "message-registry", "dqs"],
        "default_for": [],
    },
    {
        "key": "treasury",
        "code": "TRS",
        "name": "School of Treasury",
        "scope": ["Treasury operations", "Liquidity management", "Reserve management", "Cash management", "Funding", "Collateral", "Asset management", "Treasury control systems"],
        "keywords": ["treasury", "liquidity", "reserve", "collateral", "funding", "cash-management", "ull", "forex", "fx-", "rates", "koreoracle", "oracle"],
        "default_for": [],
    },
    {
        "key": "ledgers",
        "code": "LDG",
        "name": "School of Ledgers",
        "scope": ["Core ledger", "Common ledger", "Shadow ledger", "Bank ledger", "DLT ledger", "Suspense ledger", "Four-column ledger", "Ledger convergence", "Ledger reconciliation", "Ledger truth", "Ledger watchers", "Event sourcing", "Double-entry principles"],
        "keywords": ["ledger", "balkc", "recon", "reconcil", "suspense", "double-entry", "event-sourc", "railsync", "koreaudit", "truth"],
        "default_for": [],
    },
    {
        "key": "universal-settlement",
        "code": "USL",
        "name": "School of Universal Settlement",
        "scope": ["Universal settlement", "Finality", "Settlement orchestration", "Bank-to-bank settlement", "DLT integration", "Asset-backed settlement", "Settlement confirmation", "Exceptions", "Reconciliation"],
        "keywords": ["settlement", "atomic", "finality", "escrow", "atomicswap", "koreorchestrator", "kore-orchestrator", "corridor", "getback", "rrr"],
        "default_for": [],
    },
    {
        "key": "korechain",
        "code": "KCH",
        "name": "School of KoreChain",
        "scope": ["Blockchain architecture", "Smart contracts", "Validator architecture", "KoreChain operations", "Consensus", "Security", "Interoperability", "Token systems", "Settlement integration"],
        "keywords": ["korechain", "chain", "blockchain", "smartcontract", "smart-contract", "contracts", "validator", "token", "genesis", "block07", "block-07", "bitcoin", "btc", "ethereum", "explorer", "stablecoin", "kusd", "ksov", "afri", "dex", "exchange", "binance", "flashloan", "crypto", "chaincode", "chainlink", "web3", "nft", "mint", "satoshi"],
        "default_for": [],
    },
    {
        "key": "isdo",
        "code": "ISD",
        "name": "School of ISDO",
        "scope": ["Interoperable Smart Dissolution Offering protocol", "Architecture", "Validators", "Contracts", "Multichain registration", "Risk controls", "Settlement", "Verification", "KoreID integration", "Operational use cases"],
        "keywords": ["isdo", "dissolution", "lickfund", "lick-fund"],
        "default_for": [],
    },
    {
        "key": "korevault",
        "code": "VLT",
        "name": "School of KoreVault",
        "scope": ["Vault architecture", "Liquidity vaults", "Reserve vaults", "Institutional vaults", "Custody models", "Permissions", "Vault-to-ledger integration", "Vault-to-bank workflows"],
        "keywords": ["vault", "custody", "korevault", "tokenvault", "keyvault-csi"],
        "default_for": [],
    },
    {
        "key": "bridges",
        "code": "BRG",
        "name": "School of Bridges",
        "scope": ["Banking Bridge", "Continental Bridge", "Kore Bridge", "DLT Bridge", "Liquidity Bridge", "Asset Bridge", "Identity Bridge", "Settlement Bridge", "API Bridge", "Cross-chain Bridge"],
        "keywords": ["bridge", "korebridge", "connector", "adapter", "interop", "gateway"],
        "default_for": [],
    },
    {
        "key": "nodes",
        "code": "NOD",
        "name": "School of Nodes",
        "scope": ["Bank Node", "Edge Node", "Supernode", "Agent Node", "Treasury Node", "Validator Node", "Settlement Node", "Jurisdiction Node", "Regional node architectures"],
        "keywords": ["node", "edge-node", "edgenode", "supernode", "jurisdiction", "regional", "satellite", "koremesh", "mesh"],
        "default_for": [],
    },
    {
        "key": "agent-systems",
        "code": "AGT",
        "name": "School of Agent Systems",
        "scope": ["Kore AI agent architecture", "Agent fleet", "Agent orchestration", "Multi-agent systems", "Agent permissions", "Agent security", "Agent memory", "Tools", "Workflow automation", "Agent supervision", "AI/ML feedback loops"],
        "keywords": ["agent", "fleet", "mcp", "benjii", "copilot", "devin", "coordinator", "presence", "intent", "memory-", "dream", "orchestrator", "swarm", "tokoloshe", "sentinel", "hachiko", "korerouter"],
        "default_for": ["agent", "mcp-server", "skill"],
    },
    {
        "key": "omega",
        "code": "OMG",
        "name": "School of Omega",
        "scope": ["Omega architecture", "Omega families", "Omega Full", "Omega Final", "Omega 777", "Orchestration", "Convergence", "System integration", "Production operations"],
        "keywords": ["omega", "omegafinal", "omega777", "omega-777", "v777", "omega40", "omega30", "omega20", "omega10", "celestial"],
        "default_for": [],
    },
    {
        "key": "quantum",
        "code": "QNT",
        "name": "School of Quantum Architecture",
        "scope": ["Quantum fabric", "Quantum mesh", "Global Quantum Mesh", "Quantum Global Mesh", "Quantum-ready systems", "Post-quantum security concepts", "Distributed orchestration"],
        "keywords": ["quantum", "quest", "q.u.e.s.t", "post-quantum", "pqc", "infinity-mesh", "infinity", "nexus"],
        "default_for": [],
    },
    {
        "key": "sovereign",
        "code": "SOV",
        "name": "School of Sovereign Systems",
        "scope": ["Sovereign architecture", "Sovereign control plane", "Jurisdiction isolation", "Sovereign data architecture", "Sovereign infrastructure", "Policy enforcement", "Central-bank implementations", "Government implementations"],
        "keywords": ["sovereign", "control-plane", "controlplane", "gbcc", "kors", "koreops", "central-bank", "cbdc", "afra", "acb", "ifich", "asabacq", "gru", "government", "policy", "superadmin", "onboarding", "tenant", "korenation"],
        "default_for": ["fleet-config"],
    },
    {
        "key": "security",
        "code": "SEC",
        "name": "School of Security",
        "scope": ["Identity", "RBAC", "ABAC", "Zero trust", "Key management", "Secrets", "Certificates", "PKI", "HSM", "Encryption", "Network security", "API security", "Container security", "Kubernetes security", "Cloud security", "Secure software engineering", "Incident response"],
        "keywords": ["security", "auth", "identity", "koreid", "kore-id", "rbac", "zero-trust", "secret", "certificate", "pki", "hsm", "encrypt", "mtls", "signing", "lick", "credential", "passport", "sentinel", "aegis", "praetor", "deadman", "dead-man", "kill-switch", "firewall", "waf", "access"],
        "default_for": [],
    },
    {
        "key": "compliance",
        "code": "CMP",
        "name": "School of Compliance",
        "scope": ["KYC", "KYB", "AML", "Sanctions", "Transaction monitoring", "Fraud", "Regulatory controls", "Audit evidence", "Policy management", "Jurisdiction controls", "Data governance"],
        "keywords": ["compliance", "kyc", "kyb", "aml", "sanction", "fraud", "regulat", "surveillance", "monitoring", "fatf", "pci", "gdpr", "mifid", "basel", "dominatrix", "jurist", "lex", "veritas", "diplomat"],
        "default_for": [],
    },
    {
        "key": "audit",
        "code": "AUD",
        "name": "School of Audit",
        "scope": ["Technology audit", "Financial systems audit", "Security audit", "Model audit", "Ledger audit", "Settlement audit", "Configuration audit", "Deployment audit", "Evidence collection", "Control testing"],
        "keywords": ["audit", "evidence", "scribe", "inspector", "gadget", "attest", "certification", "verification", "lineage", "provenance", "config-drift", "drift"],
        "default_for": [],
    },
    {
        "key": "cloud-infrastructure",
        "code": "CLD",
        "name": "School of Cloud & Infrastructure",
        "scope": ["Azure", "AKS", "Kubernetes", "Containers", "Networking", "Storage", "Identity", "Service Bus", "Event Grid", "Event Hub", "Functions", "Logic Apps", "API Management", "Monitoring", "Observability"],
        "keywords": ["azure", "aks", "kubernetes", "k8s", "helm", "chart", "ingress", "tls", "dns", "bicep", "terraform", "servicebus", "service-bus", "eventgrid", "event-grid", "eventhub", "functions", "logicapp", "logic-app", "apim", "storage", "redis", "postgres", "database", "statefulset", "watchdog", "autoheal", "capacity", "network", "infra"],
        "default_for": ["helm-chart", "k8s-manifest", "infrastructure"],
    },
    {
        "key": "software-engineering",
        "code": "SWE",
        "name": "School of Software Engineering",
        "scope": ["Repository architecture", "APIs", "Microservices", "Event-driven systems", "DevSecOps", "CI/CD", "Testing", "Release management", "Observability", "Reliability engineering"],
        "keywords": ["api", "sdk", "cli", "service", "module", "library", "build", "deploy", "pipeline", "ci", "release", "test", "contract", "schema", "webhook", "proxy", "suite"],
        "default_for": ["service", "dotnet-module", "package"],
    },
    {
        "key": "data",
        "code": "DAT",
        "name": "School of Data",
        "scope": ["SQL", "NoSQL", "Data architecture", "Event stores", "Data pipelines", "Analytics", "Data governance", "Data lineage", "Data quality"],
        "keywords": ["data", "sql", "fabric", "analytics", "korenow", "korevalues", "korepulse", "telemetry", "report", "dashboard", "metrics", "insight", "intel", "knowledge-graph", "vectormesh", "vector", "search"],
        "default_for": [],
    },
    {
        "key": "ai-ml",
        "code": "AIM",
        "name": "School of AI & Machine Learning",
        "scope": ["AI architecture", "Machine learning", "LLMs", "RAG", "Agents", "Model governance", "Evaluation", "Prompt engineering", "Training systems", "AI security"],
        "keywords": ["ai", "ml", "llm", "foundry", "model", "mlflow", "gpu", "nvidia", "livinci", "africanai", "african-ai", "tutor", "embedding", "rag", "prompt", "inference", "training"],
        "default_for": [],
    },
    {
        "key": "operations",
        "code": "OPS",
        "name": "School of Operations",
        "scope": ["NOC", "SOC", "Treasury operations", "Payment operations", "Bank operations", "Incident management", "Change management", "Problem management", "Release management", "Business continuity"],
        "keywords": ["runbook", "playbook", "ops", "operations", "incident", "golive", "go-live", "rollout", "rollback", "recovery", "dr-", "disaster", "resilience", "continuity", "chaos", "self-heal", "doctor", "koredoctor", "commander"],
        "default_for": ["runbook"],
    },
    {
        "key": "support",
        "code": "SUP",
        "name": "School of Support",
        "scope": ["Level 1 support", "Level 2 support", "Level 3 support", "Escalation", "Diagnostics", "Ticketing", "Customer support", "Technical support"],
        "keywords": ["support", "ticket", "helpdesk", "escalation", "frontline", "bunny", "triage", "faq", "troubleshoot", "diagnos", "crm"],
        "default_for": [],
    },
]
SCHOOL_BY_KEY = {s["key"]: s for s in SCHOOLS}

# --------------------------------------------------------------------------- #
# Certification framework                                                      #
# --------------------------------------------------------------------------- #
# ``schools`` lists the schools whose generated courses feed the certification
# domain; ``level`` is the taxonomy level; ``requires`` are graph edges
# (prerequisite certification codes).  ``practical`` marks certifications that
# require a rubric-graded practical examination in addition to the written one.
CERTIFICATIONS: List[Dict] = [
    # Foundations
    {"code": "KCA", "name": "KoreNet Certified Associate", "family": "Foundations", "level": 1, "schools": ["foundations", "software-engineering", "cloud-infrastructure"], "requires": [], "practical": False},
    {"code": "KCP", "name": "KoreNet Certified Practitioner", "family": "Foundations", "level": 2, "schools": ["foundations", "operations", "support"], "requires": ["KCA"], "practical": False},
    # Engineering
    {"code": "KCD", "name": "KoreNet Certified Developer", "family": "Engineering", "level": 3, "schools": ["software-engineering"], "requires": ["KCP"], "practical": True},
    {"code": "KCIE", "name": "KoreNet Certified Integration Engineer", "family": "Engineering", "level": 3, "schools": ["bridges", "software-engineering", "iso20022"], "requires": ["KCP"], "practical": True},
    {"code": "KCDSE", "name": "KoreNet Certified DevSecOps Engineer", "family": "Engineering", "level": 3, "schools": ["software-engineering", "security", "cloud-infrastructure"], "requires": ["KCP"], "practical": True},
    # Infrastructure
    {"code": "KCCE", "name": "KoreNet Certified Cloud Engineer", "family": "Infrastructure", "level": 3, "schools": ["cloud-infrastructure"], "requires": ["KCP"], "practical": True},
    {"code": "KCPE", "name": "KoreNet Certified Platform Engineer", "family": "Infrastructure", "level": 4, "schools": ["cloud-infrastructure", "nodes", "operations"], "requires": ["KCCE"], "practical": True},
    {"code": "KCKE", "name": "KoreNet Certified Kubernetes Engineer", "family": "Infrastructure", "level": 3, "schools": ["cloud-infrastructure"], "requires": ["KCP"], "practical": True},
    # Banking
    {"code": "KCBIS", "name": "KoreNet Certified Banking Integration Specialist", "family": "Banking", "level": 3, "schools": ["banking-payments", "bridges"], "requires": ["KCP"], "practical": True},
    {"code": "KCPS", "name": "KoreNet Certified Payment Specialist", "family": "Banking", "level": 3, "schools": ["banking-payments", "iso20022"], "requires": ["KCP"], "practical": True},
    {"code": "KCSS", "name": "KoreNet Certified Settlement Specialist", "family": "Banking", "level": 3, "schools": ["universal-settlement", "ledgers"], "requires": ["KCPS"], "practical": True},
    {"code": "KCTS", "name": "KoreNet Certified Treasury Specialist", "family": "Banking", "level": 3, "schools": ["treasury", "korevault"], "requires": ["KCPS"], "practical": True},
    # Ledger
    {"code": "KCLS", "name": "KoreNet Certified Ledger Specialist", "family": "Ledger", "level": 3, "schools": ["ledgers"], "requires": ["KCP"], "practical": True},
    {"code": "KCRS", "name": "KoreNet Certified Reconciliation Specialist", "family": "Ledger", "level": 3, "schools": ["ledgers", "universal-settlement"], "requires": ["KCLS"], "practical": True},
    # ISO 20022
    {"code": "KCIP", "name": "KoreNet Certified ISO 20022 Practitioner", "family": "ISO 20022", "level": 2, "schools": ["iso20022", "banking-payments"], "requires": ["KCA"], "practical": False},
    {"code": "KCIPRO", "name": "KoreNet Certified ISO 20022 Professional", "family": "ISO 20022", "level": 3, "schools": ["iso20022", "banking-payments"], "requires": ["KCIP"], "practical": True},
    {"code": "KCIA", "name": "KoreNet Certified ISO 20022 Architect", "family": "ISO 20022", "level": 5, "schools": ["iso20022", "universal-settlement", "bridges"], "requires": ["KCIPRO"], "practical": True},
    # Security
    {"code": "KCSP", "name": "KoreNet Certified Security Professional", "family": "Security", "level": 3, "schools": ["security"], "requires": ["KCP"], "practical": True},
    {"code": "KCSA", "name": "KoreNet Certified Security Architect", "family": "Security", "level": 5, "schools": ["security", "cloud-infrastructure", "korevault"], "requires": ["KCSP"], "practical": True},
    # Compliance / Audit
    {"code": "KCCP", "name": "KoreNet Certified Compliance Professional", "family": "Compliance", "level": 3, "schools": ["compliance"], "requires": ["KCP"], "practical": False},
    {"code": "KCTA", "name": "KoreNet Certified Technology Auditor", "family": "Audit", "level": 3, "schools": ["audit", "compliance"], "requires": ["KCP"], "practical": True},
    {"code": "KCSSA", "name": "KoreNet Certified Sovereign Systems Auditor", "family": "Audit", "level": 5, "schools": ["audit", "sovereign", "ledgers"], "requires": ["KCTA"], "practical": True},
    # Agentic AI
    {"code": "KCAAE", "name": "KoreNet Certified AI Agent Engineer", "family": "Agentic AI", "level": 3, "schools": ["agent-systems", "ai-ml"], "requires": ["KCP"], "practical": True},
    {"code": "KCMAA", "name": "KoreNet Certified Multi-Agent Architect", "family": "Agentic AI", "level": 5, "schools": ["agent-systems", "ai-ml", "quantum"], "requires": ["KCAAE"], "practical": True},
    # Architecture
    {"code": "KCSOA", "name": "KoreNet Certified Solution Architect", "family": "Architecture", "level": 5, "schools": ["software-engineering", "cloud-infrastructure", "bridges", "data"], "requires": ["KCD", "KCCE"], "practical": True},
    {"code": "KCEA", "name": "KoreNet Certified Enterprise Architect", "family": "Architecture", "level": 6, "schools": ["foundations", "banking-payments", "ledgers", "security", "data"], "requires": ["KCSOA"], "practical": True},
    {"code": "KCSVA", "name": "KoreNet Certified Sovereign Architect", "family": "Architecture", "level": 7, "schools": ["sovereign", "nodes", "korevault", "compliance"], "requires": ["KCEA"], "practical": True},
    {"code": "KCGSA", "name": "KoreNet Certified Global Systems Architect", "family": "Architecture", "level": 7, "schools": ["sovereign", "quantum", "omega", "korechain"], "requires": ["KCEA"], "practical": True},
    # Omega
    {"code": "OCO", "name": "Omega Certified Operator", "family": "Omega", "level": 2, "schools": ["omega", "operations"], "requires": ["KCA"], "practical": False},
    {"code": "OCE", "name": "Omega Certified Engineer", "family": "Omega", "level": 3, "schools": ["omega", "software-engineering"], "requires": ["OCO"], "practical": True},
    {"code": "OCA", "name": "Omega Certified Architect", "family": "Omega", "level": 5, "schools": ["omega", "quantum", "sovereign"], "requires": ["OCE"], "practical": True},
    # KoreChain / ISDO / Vault / Nodes specialists (lateral)
    {"code": "KCCS", "name": "KoreNet Certified KoreChain Specialist", "family": "KoreChain", "level": 3, "schools": ["korechain", "isdo"], "requires": ["KCP"], "practical": True},
    {"code": "KCVS", "name": "KoreNet Certified Vault Specialist", "family": "KoreVault", "level": 3, "schools": ["korevault", "security"], "requires": ["KCP"], "practical": True},
    {"code": "KCNE", "name": "KoreNet Certified Node Engineer", "family": "Nodes", "level": 3, "schools": ["nodes", "cloud-infrastructure"], "requires": ["KCP"], "practical": True},
    {"code": "KCDE", "name": "KoreNet Certified Data Engineer", "family": "Data", "level": 3, "schools": ["data"], "requires": ["KCP"], "practical": True},
    # Master
    {"code": "KMA", "name": "KoreNet Master Architect", "family": "Master", "level": 7, "schools": ["foundations", "sovereign", "universal-settlement", "security", "agent-systems"], "requires": ["KCSVA", "KCGSA"], "practical": True},
    {"code": "KMSE", "name": "KoreNet Master Systems Engineer", "family": "Master", "level": 6, "schools": ["software-engineering", "cloud-infrastructure", "operations", "nodes"], "requires": ["KCPE", "KCDSE"], "practical": True},
    {"code": "KMQSA", "name": "KoreNet Master Quantum Sovereign Architect", "family": "Master", "level": 7, "schools": ["quantum", "sovereign", "omega", "korechain"], "requires": ["KMA", "OCA"], "practical": True},
]
CERT_BY_CODE = {c["code"]: c for c in CERTIFICATIONS}

# Minimum governed question-pool sizes (directive §12).
MIN_QUESTIONS_PER_COURSE = 50
MIN_QUESTIONS_PER_CERT_DOMAIN = 100
# Courses with fewer lessons are "compact" and report their pool without a target.
SUBSTANTIAL_COURSE_MIN_LESSONS = 5


def certification_graph() -> Dict:
    """Machine-readable certification pathway graph (nodes + prerequisite edges)."""
    nodes = [
        {
            "code": c["code"],
            "name": c["name"],
            "family": c["family"],
            "level": c["level"],
            "level_name": LEVEL_BY_NUM[c["level"]]["name"],
            "schools": c["schools"],
            "practical": c["practical"],
        }
        for c in CERTIFICATIONS
    ]
    edges = [
        {"from": req, "to": c["code"], "kind": "prerequisite"}
        for c in CERTIFICATIONS
        for req in c["requires"]
    ]
    # Lateral specialisation edges: same family, ascending level.
    by_family: Dict[str, List[Dict]] = {}
    for c in CERTIFICATIONS:
        by_family.setdefault(c["family"], []).append(c)
    for fam, certs in by_family.items():
        certs_sorted = sorted(certs, key=lambda x: x["level"])
        for a, b in zip(certs_sorted, certs_sorted[1:]):
            if a["code"] not in b["requires"]:
                edges.append({"from": a["code"], "to": b["code"], "kind": "lateral"})
    return {"nodes": nodes, "edges": edges}


def certifications_for_school(school_key: str) -> List[Dict]:
    return [c for c in CERTIFICATIONS if school_key in c["schools"]]
