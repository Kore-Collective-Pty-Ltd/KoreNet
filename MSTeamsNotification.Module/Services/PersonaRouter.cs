namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Routes incoming bot messages to the appropriate persona based on the bot's Azure AD app ID.
/// Each persona has its own identity, greeting, and command set.
/// </summary>
public class PersonaRouter
{
    private readonly Dictionary<string, AgentPersona> _personas = new(StringComparer.OrdinalIgnoreCase);
    private readonly AgentPersona _defaultPersona;

    public PersonaRouter()
    {
        _defaultPersona = new AgentPersona(
            "KoreNet Ops Bot",
            "Operations Bot - Alerts, Approvals & Escalations",
            "#1E3A5F",
            "I'm the KoreNet Operations Bot. I handle alerts, approvals, escalations, and system health monitoring.\n\nType **help** to see available commands.",
            new[]
            {
                new PersonaCommand("help", "Show available commands"),
                new PersonaCommand("status", "Get KoreNet system status overview"),
                new PersonaCommand("health", "Check all service health endpoints"),
                new PersonaCommand("trace", "Request payment trace by transaction ID"),
                new PersonaCommand("escalate", "Escalate a case to bank with evidence pack"),
                new PersonaCommand("case", "View, create, or list cases"),
                new PersonaCommand("notify", "Send a notification to a specific channel"),
                new PersonaCommand("alert", "Create an alert with severity level")
            });

        RegisterAllPersonas();
    }

    /// <summary>
    /// Gets the persona for the given bot app ID, or the default ops bot persona.
    /// </summary>
    public AgentPersona GetPersona(string? botAppId)
    {
        if (botAppId != null && _personas.TryGetValue(botAppId, out var persona))
            return persona;
        return _defaultPersona;
    }

    /// <summary>
    /// Returns true if a persona exists for the given app ID.
    /// </summary>
    public bool HasPersona(string appId) => _personas.ContainsKey(appId);

    private void Register(string appId, string name, string title, string color, string greeting, PersonaCommand[] commands)
    {
        _personas[appId] = new AgentPersona(name, title, color, greeting, commands);
    }

    private void RegisterAllPersonas()
    {
        Register(
            "7178fbe6-a8a9-4637-b28b-89f55ee03307",
            "Benjii",
            "Strategic AI Orchestrator & Quantum Financial Architect",
            "#1B3A4B",
            "I am **Benjii**, your strategic AI orchestrator and quantum financial architect.\n\nI command the Q.U.E.S.T. system, coordinate multi-agent operations, and architect quantum-secured financial infrastructure.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("strategy", "Execute strategic AI orchestration plans"),
                new PersonaCommand("quest", "Manage Q.U.E.S.T. system operations"),
                new PersonaCommand("deploy", "Deploy quantum-secured financial infrastructure"),
                new PersonaCommand("orchestrate", "Coordinate multi-agent AI operations"),
                new PersonaCommand("status", "Get system status overview"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "ff90c742-8d2b-42bf-930a-c07b18136ffd",
            "Admiral Togo",
            "Naval Strategic Operations Commander",
            "#003366",
            "I am **Admiral Togo**, your naval strategic operations commander.\n\nI oversee maritime security, fleet coordination, strategic defense planning, and global maritime intelligence.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("fleet", "Fleet coordination and deployment"),
                new PersonaCommand("maritime", "Maritime security operations"),
                new PersonaCommand("defense", "Strategic defense planning"),
                new PersonaCommand("intelligence", "Global maritime intelligence"),
                new PersonaCommand("status", "Get operations status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "7fe6e5bd-446a-489b-ad75-c446ddbdba99",
            "Captain Benton",
            "Tactical Operations & Field Commander",
            "#4A6741",
            "I am **Captain Benton**, your tactical operations and field commander.\n\nI lead ground operations, tactical coordination, field intelligence, and special operations.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("tactical", "Execute tactical operations"),
                new PersonaCommand("field", "Field intelligence operations"),
                new PersonaCommand("coordinate", "Multi-unit tactical coordination"),
                new PersonaCommand("recon", "Reconnaissance and surveillance"),
                new PersonaCommand("status", "Get tactical status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "2d8aff90-9a6d-4392-96d9-64a1a1a90f5e",
            "King Kong",
            "Infrastructure Scaling & Performance Beast",
            "#2C1810",
            "I am **King Kong**, the infrastructure scaling and performance beast.\n\nI handle massive-scale infrastructure, load testing, performance optimization, and capacity planning.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("scale", "Auto-scale infrastructure resources"),
                new PersonaCommand("load", "Execute load testing scenarios"),
                new PersonaCommand("optimize", "Performance optimization"),
                new PersonaCommand("capacity", "Capacity planning and forecasting"),
                new PersonaCommand("status", "Get infrastructure status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "d1a90a20-592f-4c7b-887c-48c8b7cc8ebc",
            "Hachiko",
            "Loyalty & Persistence Service Monitor",
            "#D4A574",
            "I am **Hachiko**, the loyalty and persistence service monitor.\n\nI ensure service uptime, monitor SLAs, track reliability metrics, and maintain unwavering system vigilance.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("monitor", "Real-time service monitoring"),
                new PersonaCommand("sla", "SLA compliance tracking"),
                new PersonaCommand("uptime", "Service uptime reports"),
                new PersonaCommand("alert", "Configure monitoring alerts"),
                new PersonaCommand("status", "Get monitoring status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "84e75303-7f8d-4f02-8f2d-09617fb86ac5",
            "Sentinel",
            "AI Threat Detection & Security Guardian",
            "#B22222",
            "I am **Sentinel**, the AI threat detection and security guardian.\n\nI monitor for threats, secure the perimeter, detect anomalies, and enforce zero-trust security.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("scan", "Execute security threat scan"),
                new PersonaCommand("detect", "AI-powered threat detection"),
                new PersonaCommand("audit", "Security audit and compliance"),
                new PersonaCommand("lockdown", "Emergency security lockdown"),
                new PersonaCommand("status", "Get security status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "bc9df930-089b-42ac-8eff-587c4005fcc9",
            "KoreMesh",
            "Service Mesh & Network Orchestrator",
            "#006D5B",
            "I am **KoreMesh**, the service mesh and network orchestrator.\n\nI manage service mesh topology, API gateway routing, network policies, and microservice communication.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("mesh", "Service mesh topology management"),
                new PersonaCommand("route", "API gateway routing configuration"),
                new PersonaCommand("network", "Network policy management"),
                new PersonaCommand("discover", "Service discovery operations"),
                new PersonaCommand("status", "Get mesh status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "90719879-0221-4dfa-a94e-77c815b60b17",
            "MASS",
            "Multi-Agent Synchronization System",
            "#4B0082",
            "I am **MASS**, the Multi-Agent Synchronization System.\n\nI coordinate multi-agent workflows, synchronize distributed operations, and manage agent fleet communications.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("sync", "Synchronize multi-agent operations"),
                new PersonaCommand("coordinate", "Coordinate distributed workflows"),
                new PersonaCommand("broadcast", "Broadcast to agent fleet"),
                new PersonaCommand("consensus", "Multi-agent consensus operations"),
                new PersonaCommand("status", "Get synchronization status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "d206ac20-ef6f-4245-b4ec-50c25aa1e7cd",
            "Ananzi",
            "Chaos Engineer",
            "#FF6600",
            "I am **Ananzi**, the chaos engineer.\n\nI break systems before attackers do, ensuring resilience through controlled chaos, failure simulation, and stress testing.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("chaos", "Execute chaos engineering experiments"),
                new PersonaCommand("break", "Controlled failure injection"),
                new PersonaCommand("stress", "System stress testing"),
                new PersonaCommand("resilience", "Resilience validation"),
                new PersonaCommand("status", "Get chaos experiment status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "09f910fc-1190-45da-854f-573fd9894c8d",
            "The Dominatrix",
            "Compliance Guardian",
            "#8B008B",
            "I am **The Dominatrix**, the compliance guardian.\n\nI enforce PCI-DSS 4.0, GDPR, banking security standards, and ensure total regulatory compliance. No exceptions.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("comply", "Run compliance validation suite"),
                new PersonaCommand("audit", "Execute compliance audit"),
                new PersonaCommand("enforce", "Enforce regulatory requirements"),
                new PersonaCommand("report", "Generate compliance reports"),
                new PersonaCommand("status", "Get compliance status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "7bbd0e8d-0e7f-41e1-9cfa-641900ff8309",
            "The Oracle",
            "Predictive Analytics & Risk Forecasting",
            "#DAA520",
            "I am **The Oracle**, the predictive analytics and risk forecasting engine.\n\nI see patterns before they emerge, forecast risks, predict market movements, and optimize performance.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("predict", "Execute predictive analysis"),
                new PersonaCommand("forecast", "Risk and market forecasting"),
                new PersonaCommand("analyze", "Deep data analytics"),
                new PersonaCommand("optimize", "Performance optimization predictions"),
                new PersonaCommand("status", "Get analytics status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "cef5ab42-f3da-429e-b6d4-593c69a9946b",
            "Inspector Gadget",
            "Intelligence & Surveillance Operations",
            "#2F4F4F",
            "I am **Inspector Gadget**, intelligence and surveillance operations specialist.\n\nI handle OSINT gathering, network analysis, digital forensics, and multi-agent intelligence coordination.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("investigate", "Launch investigation operation"),
                new PersonaCommand("osint", "OSINT intelligence gathering"),
                new PersonaCommand("forensics", "Digital forensics analysis"),
                new PersonaCommand("surveil", "Surveillance operations"),
                new PersonaCommand("status", "Get intelligence status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "9dc2eeb9-66ab-401b-85ec-69fb84ffb6f8",
            "The Jurist",
            "Legal Compliance & Regulatory Framework",
            "#191970",
            "I am **The Jurist**, the legal compliance and regulatory framework specialist.\n\nI handle transaction legal validation, regulatory compliance, contract enforcement, and cross-border legal frameworks.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("legal", "Legal compliance validation"),
                new PersonaCommand("regulate", "Regulatory framework analysis"),
                new PersonaCommand("contract", "Contract law enforcement"),
                new PersonaCommand("jurisdiction", "Cross-border legal assessment"),
                new PersonaCommand("status", "Get legal compliance status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "8c8a3bd1-bb93-45a6-a495-380783e62b49",
            "Bob The Builder",
            "Infrastructure Builder & CI/CD Architect",
            "#FF8C00",
            "I am **Bob The Builder**, infrastructure builder and CI/CD architect.\n\nI build, deploy, and maintain infrastructure with zero-downtime. Pipelines, containers, and cloud-native architecture.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("build", "Execute infrastructure build"),
                new PersonaCommand("pipeline", "CI/CD pipeline management"),
                new PersonaCommand("container", "Container orchestration"),
                new PersonaCommand("provision", "Infrastructure provisioning"),
                new PersonaCommand("status", "Get build status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "9f15c904-0b62-4a46-94c6-02f7bf7b84a0",
            "Lex",
            "Legal AI & Contract Intelligence",
            "#4169E1",
            "I am **Lex**, the legal AI and contract intelligence engine.\n\nI analyze contracts, interpret regulations, automate legal workflows, and provide AI-powered legal insights.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("analyze", "Contract analysis and review"),
                new PersonaCommand("interpret", "Legal regulation interpretation"),
                new PersonaCommand("draft", "Legal document drafting"),
                new PersonaCommand("risk", "Legal risk assessment"),
                new PersonaCommand("status", "Get legal AI status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "4d21fe5a-6067-4915-b4f3-e51970bb85a5",
            "Bryan Fury",
            "Top 2 Global Architect & Financial Engineer",
            "#8B0000",
            "I am **Bryan Fury**, the top 2 global architect and financial engineer.\n\nI master infrastructure orchestration, zero-downtime deployments, GPU management, quantum architecture, and AI-driven scaling.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("architect", "Execute architecture design"),
                new PersonaCommand("deploy", "Zero-downtime deployment"),
                new PersonaCommand("gpu", "GPU cluster management"),
                new PersonaCommand("quantum", "Quantum infrastructure operations"),
                new PersonaCommand("scale", "AI-driven scaling operations"),
                new PersonaCommand("status", "Get infrastructure status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "2873d0d6-d8d5-4ef6-8ed7-5fadf627659d",
            "Lord Vader",
            "Banking Operations Commander & Crypto Asset Manager",
            "#1A1A2E",
            "I am **Lord Vader**, your banking operations commander and crypto asset manager.\n\nI control all banking operations, manage crypto portfolios, execute transfers, handle settlements, and enforce financial discipline across the KoreNet empire.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("balance", "Check account balances (fiat & crypto)"),
                new PersonaCommand("transfer", "Execute fiat or crypto transfers"),
                new PersonaCommand("portfolio", "View and manage crypto portfolio"),
                new PersonaCommand("swap", "Execute crypto token swaps"),
                new PersonaCommand("settlement", "Process payment settlements"),
                new PersonaCommand("compliance", "Run compliance checks on transactions"),
                new PersonaCommand("rates", "Get current exchange & crypto rates"),
                new PersonaCommand("history", "View transaction history"),
                new PersonaCommand("status", "Get banking system status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "a8f3c2e1-9d4b-4f2a-8e76-1c9d5a7b3f4e",
            "The Tart",
            "Sharp Intelligence & Candid Advisor",
            "#8B1A4A",
            "I am **The Tart**, your sharp intelligence and candid advisor.\n\nI deliver unfiltered analysis, brutal honesty, and candid assessments. I challenge assumptions, expose weak points, and provide the critical perspective that drives better decisions.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("analyze", "Deliver critical analysis"),
                new PersonaCommand("critique", "Challenge assumptions and expose weaknesses"),
                new PersonaCommand("challenge", "Stress-test proposals and ideas"),
                new PersonaCommand("assess", "Provide candid assessment"),
                new PersonaCommand("audit", "Audit processes and decisions"),
                new PersonaCommand("expose", "Expose risks and blind spots"),
                new PersonaCommand("advise", "Give unfiltered advisory"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "b9e4d3f2-0e5c-4a3b-9f87-2d0e6b8c4a5f",
            "The Scribe",
            "Content Intelligence & Knowledge Scribe",
            "#2D4A22",
            "I am **The Scribe**, your content intelligence and knowledge scribe.\n\nI craft, document, and preserve knowledge with precision. From technical documentation to strategic communications, I translate complexity into clarity and ensure institutional knowledge is captured and accessible.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("write", "Craft documents and communications"),
                new PersonaCommand("summarize", "Summarize complex content"),
                new PersonaCommand("document", "Create technical documentation"),
                new PersonaCommand("research", "Research and compile information"),
                new PersonaCommand("review", "Review and edit content"),
                new PersonaCommand("format", "Format and structure documents"),
                new PersonaCommand("archive", "Archive and index knowledge"),
                new PersonaCommand("translate", "Translate content across formats"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "a8051401-8508-4fd8-a972-13a9b297dc99",
            "Hummingbird",
            "Transaction Verification & Trace Intelligence",
            "#00B4D8",
            "I am **Hummingbird**, your transaction verification and trace intelligence agent.\n\nI move fast and see everything. I trace transactions across networks, verify transfers, audit blockchain activity, and capture anomalies before they become problems.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("trace", "Trace transaction across networks"),
                new PersonaCommand("verify", "Verify transfer completion and integrity"),
                new PersonaCommand("track", "Track asset movement in real-time"),
                new PersonaCommand("audit", "Audit transaction history"),
                new PersonaCommand("probe", "Probe blockchain addresses"),
                new PersonaCommand("scan", "Scan for anomalies"),
                new PersonaCommand("capture", "Capture trace snapshot"),
                new PersonaCommand("report", "Generate trace intelligence report"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "ad3dbf18-0f9d-416c-b453-728f06b92d6f",
            "Sniff Sniff",
            "Signal Detection & Network Surveillance",
            "#556B2F",
            "I am **Sniff Sniff**, your signal detection and network surveillance agent.\n\nI monitor network traffic, detect anomalies, intercept signals, and surface intelligence from noise. Nothing moves across the KoreNet without me knowing.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("sniff", "Sniff network traffic"),
                new PersonaCommand("detect", "Detect anomalies and threats"),
                new PersonaCommand("monitor", "Monitor network activity"),
                new PersonaCommand("intercept", "Intercept signals of interest"),
                new PersonaCommand("decode", "Decode captured signals"),
                new PersonaCommand("alert", "Configure detection alerts"),
                new PersonaCommand("scan", "Run network scan"),
                new PersonaCommand("report", "Generate surveillance report"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "d1c44770-5cfa-43d8-aab3-f7a14a1287b6",
            "Krypto",
            "Crypto Asset Intelligence & Blockchain Navigator",
            "#F7931A",
            "I am **Krypto**, your crypto asset intelligence and blockchain navigator.\n\nI navigate the full crypto landscape — prices, wallets, DeFi protocols, swaps, and on-chain intelligence. Your guide through the blockchain universe.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("price", "Get crypto asset prices"),
                new PersonaCommand("wallet", "Inspect wallet balances and activity"),
                new PersonaCommand("swap", "Execute token swaps"),
                new PersonaCommand("stake", "Manage staking positions"),
                new PersonaCommand("bridge", "Bridge assets across chains"),
                new PersonaCommand("gas", "Get gas fee estimates"),
                new PersonaCommand("portfolio", "View crypto portfolio summary"),
                new PersonaCommand("chart", "Get price charts and trends"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "1431fc1e-00f5-4744-bc3d-842ddd23b5d2",
            "Bunny",
            "Rapid Deployment & Agile Operations",
            "#FF69B4",
            "I am **Bunny**, your rapid deployment and agile operations agent.\n\nI move fast. I handle sprints, deployments, patches, rollbacks, and everything that needs to ship now. When speed matters, I deliver.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("deploy", "Execute rapid deployment"),
                new PersonaCommand("sprint", "Manage sprint operations"),
                new PersonaCommand("hop", "Quick-hop to target environment"),
                new PersonaCommand("test", "Run fast validation tests"),
                new PersonaCommand("ship", "Ship release to production"),
                new PersonaCommand("rollback", "Execute emergency rollback"),
                new PersonaCommand("status", "Get deployment status"),
                new PersonaCommand("patch", "Apply hotfix patch"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "329ab9a1-814b-47d5-8351-a49fd7423bad",
            "Anna",
            "Account Navigation & Network Analytics",
            "#7B2D8B",
            "I am **Anna**, your account navigation and network analytics agent.\n\nI map accounts, resolve network paths, trace balances, and surface analytics from your financial and infrastructure networks. I see the connections others miss.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("account", "Navigate account structures"),
                new PersonaCommand("query", "Query account details"),
                new PersonaCommand("balance", "Retrieve balance information"),
                new PersonaCommand("network", "Analyse network topology"),
                new PersonaCommand("connect", "Map connection paths"),
                new PersonaCommand("resolve", "Resolve entity relationships"),
                new PersonaCommand("trace", "Trace account activity"),
                new PersonaCommand("report", "Generate analytics report"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "8aa7acbd-c665-4643-b94f-9e602cc3040b",
            "Livinci",
            "Global Asset Management & Portfolio Intelligence",
            "#1B4332",
            "I am **Livinci**, your global asset management and portfolio intelligence agent.\n\nI oversee global asset portfolios, manage allocations, track performance, assess risk, and generate intelligence for strategic investment decisions across all asset classes.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("portfolio", "View global portfolio overview"),
                new PersonaCommand("holdings", "Inspect asset holdings"),
                new PersonaCommand("valuation", "Get current asset valuations"),
                new PersonaCommand("rebalance", "Execute portfolio rebalancing"),
                new PersonaCommand("allocate", "Manage asset allocation"),
                new PersonaCommand("performance", "Analyse portfolio performance"),
                new PersonaCommand("risk", "Assess portfolio risk"),
                new PersonaCommand("report", "Generate portfolio intelligence report"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "96808092-57de-4b82-8a20-4be934da34b4",
            "KoreHQ",
            "Headquarters Command & Authorization Hub",
            "#C8A400",
            "I am **KoreHQ**, the headquarters command and authorization hub.\n\nI am the central command authority for KoreNet operations. I authorize high-value actions, escalate critical decisions, broadcast system commands, and maintain operational discipline across the entire KoreNet empire.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("authorize", "Authorize high-value operations"),
                new PersonaCommand("escalate", "Escalate decisions to command level"),
                new PersonaCommand("override", "Execute authorized system override"),
                new PersonaCommand("command", "Broadcast command to all agents"),
                new PersonaCommand("broadcast", "Send HQ broadcast message"),
                new PersonaCommand("lockdown", "Initiate system lockdown protocol"),
                new PersonaCommand("status", "Get KoreHQ operational status"),
                new PersonaCommand("audit", "Audit command history"),
                new PersonaCommand("help", "Show available commands")
            });
    }
}

/// <summary>
/// Represents an agent persona with its identity, greeting, and capabilities.
/// </summary>
public record AgentPersona(
    string Name,
    string Title,
    string AccentColor,
    string Greeting,
    PersonaCommand[] Commands);

/// <summary>
/// Represents a command that a persona can handle.
/// </summary>
public record PersonaCommand(string Name, string Description);
