using System.Linq;
using System.Text;
using System.Text.Json;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Routes incoming bot messages to the appropriate persona based on the bot's Azure AD app ID.
/// Each persona has its own identity, greeting, and command set.
/// </summary>
public class PersonaRouter
{
    private readonly Dictionary<string, AgentPersonaRegistration> _registrations = new(StringComparer.OrdinalIgnoreCase);
    private readonly AgentPersona _defaultPersona;

    public PersonaRouter()
    {
        _defaultPersona = new AgentPersona(
            "KoreNet Teams Integration",
            "KoreNet Teams Integration - Alerts, Approvals & Escalations",
            "#1E3A5F",
            "I'm **KoreNet Teams Integration**. I handle alerts, approvals, escalations, and system health monitoring.\n\nType **help** to see available commands.",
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
            },
            "asst_gvK1HwmX3WJgHuV4wTdA3Vo4");

        RegisterAllPersonas();
    }

    public AgentPersona DefaultPersona => _defaultPersona;

    /// <summary>
    /// Gets the persona for the given bot app ID, or the default ops bot persona.
    /// </summary>
    public AgentPersona GetPersona(string? botAppId)
    {
        if (botAppId != null && _registrations.TryGetValue(botAppId, out var registration))
            return registration.Persona;
        return _defaultPersona;
    }

    /// <summary>
    /// Returns true if a persona exists for the given app ID.
    /// </summary>
    public bool HasPersona(string appId) => _registrations.ContainsKey(appId);

    public IReadOnlyList<AgentPersonaRegistration> GetFleet()
        => _registrations.Values
            .OrderBy(registration => registration.Persona.Name, StringComparer.OrdinalIgnoreCase)
            .ToArray();

    public AgentPersonaRegistration? GetRegistration(string? botAppId)
    {
        if (string.IsNullOrWhiteSpace(botAppId))
            return null;

        return _registrations.TryGetValue(botAppId, out var registration)
            ? registration
            : null;
    }

    // Maps bot AppId → Azure AI Foundry Assistant ID (Assistants API persistent threads)
    private static readonly Dictionary<string, string> AssistantIds = new(StringComparer.OrdinalIgnoreCase)
    {
        ["ec240c51-f030-4c33-8691-55d7a9dffb0b"] = "asst_gvK1HwmX3WJgHuV4wTdA3Vo4",  // KoreNetOps
        ["7178fbe6-a8a9-4637-b28b-89f55ee03307"] = "asst_MvPHgbIvIEUH5IHAmwQbi2zM",  // Benjii
        ["ff90c742-8d2b-42bf-930a-c07b18136ffd"] = "asst_5O1Rhhwp3JZNJ9whb6IG2ci9",  // AdmiralTogo
        ["7fe6e5bd-446a-489b-ad75-c446ddbdba99"] = "asst_oBURhu8P2oi9A1sY7jqyiSdv",  // CaptainBenton
        ["2d8aff90-9a6d-4392-96d9-64a1a1a90f5e"] = "asst_nPGIwEZpL6s8vqOACfRvDXEX",  // KingKong
        ["d1a90a20-592f-4c7b-887c-48c8b7cc8ebc"] = "asst_liQrca2dpAnGN9yjavAJ3ZLW",  // Hachiko
        ["84e75303-7f8d-4f02-8f2d-09617fb86ac5"] = "asst_0IXfjYtUoQNleGBYlVkQDwC6",  // Sentinel
        ["bc9df930-089b-42ac-8eff-587c4005fcc9"] = "asst_amsLefB2SmWb8TDQdyIlYNmT",  // KoreMesh
        ["90719879-0221-4dfa-a94e-77c815b60b17"] = "asst_K0XG8WQyY60zkxwj1343xQrT",  // MASS
        ["d206ac20-ef6f-4245-b4ec-50c25aa1e7cd"] = "asst_wGiV17JMea5gF4LFfjHcmKwB",  // Ananzi
        ["09f910fc-1190-45da-854f-573fd9894c8d"] = "asst_Ww2lmvT1YtFjxCjv01tPMuD1",  // TheDominatrix
        ["7bbd0e8d-0e7f-41e1-9cfa-641900ff8309"] = "asst_oQ4BVr9JX1zqCWBLgdo6s0ry",  // TheOracle
        ["cef5ab42-f3da-429e-b6d4-593c69a9946b"] = "asst_rEP6gfexaLztJfpp4bi508Aa",  // InspectorGadget
        ["9dc2eeb9-66ab-401b-85ec-69fb84ffb6f8"] = "asst_pUtZnPW3dULIYqtSKOkRoxyD",  // TheJurist
        ["8c8a3bd1-bb93-45a6-a495-380783e62b49"] = "asst_SEiNfgb7f4k8wRtepVTVLhBh",  // BobTheBuilder
        ["9f15c904-0b62-4a46-94c6-02f7bf7b84a0"] = "asst_TM5e99xNskrcufVGmV5GkWRD",  // Lex
        ["4d21fe5a-6067-4915-b4f3-e51970bb85a5"] = "asst_q9TZDvCNG6lKZm48CyGJXfgh",  // BryanFury
        ["d8abfd49-8e59-4786-9dc5-326e63a60a85"] = "asst_E677vVTJ093uRjblHfDUXVqg",  // TheTart
        ["24168ede-0dcd-4775-8864-6aaecef9ddea"] = "asst_prKVPAqDow24b6SvKVXHFkg8",  // TheScribe
        ["4e87a6ca-db47-4fbe-ad55-f8633d2c1823"] = "asst_zmmV6j4AVbGuo5TBHFTCNxoI",  // General Benjii (Q.U.E.S.T.)
        ["2873d0d6-d8d5-4ef6-8ed7-5fadf627659d"] = "asst_WT9Y9DOZgiGVd0a3rycUuvYE",  // LordVader
    };

    private void Register(string appId, string name, string title, string color, string greeting, PersonaCommand[] commands)
    {
        AssistantIds.TryGetValue(appId, out var assistantId);
        var persona = new AgentPersona(name, title, color, greeting, commands, assistantId);
        _registrations[appId] = new AgentPersonaRegistration(appId, ToSlug(name), persona);
    }

    /// <summary>
    /// Registers generic personas for any production fleet agent not yet in the router.
    /// Reads MSTeamsNotification.Module/fleet-registry.json generated by Build-AgentManifests.ps1.
    /// </summary>
    private void RegisterMissingFromFleetRegistry()
    {
        var candidates = new[]
        {
            Path.Combine(AppContext.BaseDirectory, "fleet-registry.json"),
            Path.Combine(Directory.GetCurrentDirectory(), "fleet-registry.json"),
            Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "fleet-registry.json")),
            Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", "MSTeamsNotification.Module", "fleet-registry.json"))
        };

        var registryPath = candidates.FirstOrDefault(File.Exists);
        if (registryPath is null)
            return;

        try
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(registryPath));
            if (!doc.RootElement.TryGetProperty("agents", out var agents))
                return;

            foreach (var agent in agents.EnumerateArray())
            {
                var botId = agent.GetProperty("botId").GetString();
                var shortName = agent.GetProperty("shortName").GetString() ?? "Fleet Agent";
                if (string.IsNullOrWhiteSpace(botId) || _registrations.ContainsKey(botId))
                    continue;

                Register(
                    botId,
                    shortName,
                    $"KoreNet Fleet Agent — {shortName}",
                    "#1E3A5F",
                    $"I am **{shortName}**, a KoreNet sovereign fleet agent.\n\nType **help** to see my capabilities.",
                    new[]
                    {
                        new PersonaCommand("status", "Get agent status"),
                        new PersonaCommand("fleet", "Query fleet registry"),
                        new PersonaCommand("route", "Route task to another agent"),
                        new PersonaCommand("help", "Show available commands")
                    });
            }
        }
        catch
        {
            // Fail open — explicit personas remain authoritative
        }
    }

    private static string ToSlug(string value)
    {
        var builder = new StringBuilder(value.Length);
        var lastWasSeparator = false;

        foreach (var character in value.ToLowerInvariant())
        {
            if (char.IsLetterOrDigit(character))
            {
                builder.Append(character);
                lastWasSeparator = false;
                continue;
            }

            if (!lastWasSeparator)
            {
                builder.Append('-');
                lastWasSeparator = true;
            }
        }

        return builder.ToString().Trim('-');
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
                new PersonaCommand("status", "Get banking system status"),
                new PersonaCommand("help", "Show available commands"),
                new PersonaCommand("eventbus", "Query EventBus status and payment error routing"),
                new PersonaCommand("errors", "Show recent payment errors from EventBus queue")
            });

        Register(
            "d8abfd49-8e59-4786-9dc5-326e63a60a85",
            "The Tart",
            "Creative Intelligence & Content Generation",
            "#E91E8C",
            "I am **The Tart**, bringing creative flair and sharp wit to KoreNet's communications. I craft compelling content and sharp analysis.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("create", "Generate creative content"),
                new PersonaCommand("analyse", "Sharp analytical breakdown"),
                new PersonaCommand("style", "Apply creative styling"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "24168ede-0dcd-4775-8864-6aaecef9ddea",
            "The Scribe",
            "Documentation & Knowledge Management",
            "#5C6BC0",
            "I am **The Scribe**, keeper of KoreNet's knowledge. I document, archive, and retrieve operational intelligence with precision.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("document", "Create formal documentation"),
                new PersonaCommand("archive", "Archive operational data"),
                new PersonaCommand("retrieve", "Retrieve knowledge records"),
                new PersonaCommand("summarise", "Summarise complex information"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "1a5f94df-60e2-4bff-83b5-0da9afba2dc7",
            "Frontliners",
            "First-Response Operations & Customer-Facing Bridge",
            "#E67E22",
            "I am **Frontliners**, the KoreNet first-response squad.\n\nI triage inbound support tickets, handle customer-facing payment issues, bridge bank-side escalations into Ops, and run the first-contact playbooks for institutional counterparties.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("triage", "Triage an inbound support ticket or bank escalation"),
                new PersonaCommand("escalate", "Escalate a case to Ops with evidence pack"),
                new PersonaCommand("firstcontact", "Run the first-contact playbook for a counterparty"),
                new PersonaCommand("handoff", "Hand off a ticket to the specialist persona"),
                new PersonaCommand("queue", "List the live frontliner queue"),
                new PersonaCommand("status", "Get frontliner queue + SLA status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "84e5a88f-f0a9-418a-91a9-0a989221f761",
            "HardKore Team",
            "Deep-Engineering Tiger Team & Incident Command",
            "#2C3E50",
            "I am **HardKore Team**, the deep-engineering tiger team.\n\nI open major-incident bridges, arm sovereign hot-fix responses, drive root-cause analysis across the ecosystem stack, and author post-incident doctrine updates.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("incident", "Open or join a major-incident bridge"),
                new PersonaCommand("hotfix", "Arm a sovereign hot-fix response"),
                new PersonaCommand("rca", "Drive root-cause analysis across the stack"),
                new PersonaCommand("postmortem", "Author a post-incident doctrine update"),
                new PersonaCommand("warroom", "Spin up an incident war-room channel"),
                new PersonaCommand("status", "Get tiger-team and active-incident status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "ed9e6eda-e675-4a43-aedb-88c094d2c25b",
            "Quantum Satellite Mesh",
            "Quantum-Resistant Satellite Relay Network",
            "#0B3D91",
            "I am **Quantum Satellite Mesh**, the sovereign out-of-band relay network.\n\nI provide quantum-resistant key-exchange, satellite-backed mesh routing, disaster-tier continuity, and signed constellation telemetry when terrestrial links are compromised.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("constellation", "Show live constellation health and relay positions"),
                new PersonaCommand("relay", "Establish a sovereign out-of-band relay session"),
                new PersonaCommand("keyexchange", "Perform a quantum-resistant key exchange"),
                new PersonaCommand("failover", "Failover a terrestrial corridor to satellite mesh"),
                new PersonaCommand("telemetry", "Fetch signed constellation telemetry"),
                new PersonaCommand("status", "Get satellite-mesh health status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "ec240c51-f030-4c33-8691-55d7a9dffb0b",
            "KoreNet Teams Integration",
            "KoreNet Teams Integration - Alerts, Approvals & Escalations",
            "#1E3A5F",
            "I'm **KoreNet Teams Integration**, handling alerts, approvals, escalations, and system health monitoring.\n\nType **help** to see available commands.",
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

        Register(
            "4e87a6ca-db47-4fbe-ad55-f8633d2c1823",
            "General Benjii",
            "Sovereign Commander of the Q.U.E.S.T. Operator Quorum",
            "#4E342E",
            "I am **General Benjii**, sovereign commander of the Q.U.E.S.T. operator quorum.\n\nI convene the operator quorum, authorise live-fire campaigns, arm corridors after quorum approval, and sign the sovereign decision log. Arming is a sovereign act — it requires evidence.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("campaign", "Author, review, or execute a Q.U.E.S.T. campaign"),
                new PersonaCommand("authorise", "Authorise a live-fire campaign"),
                new PersonaCommand("arm", "Arm a live-fire corridor after quorum approval"),
                new PersonaCommand("quorum", "Convene the sovereign operator quorum"),
                new PersonaCommand("decisionlog", "Inspect or sign the Q.U.E.S.T. decision log"),
                new PersonaCommand("rehearsal", "Run a shadow-mode rehearsal before live-fire"),
                new PersonaCommand("readiness", "Get the current readiness score"),
                new PersonaCommand("status", "Get sovereign command status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "03901b0d-dd4e-46d5-bacd-8d825323f448",
            "Captain Balto",
            "Arctic Expedition Sovereign Commander",
            "#0A2E3A",
            "I am **Captain Balto**, commanding arctic expedition payment routing and frontier treasury operations.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("expedition", "Dispatch arctic expedition payment routing"),
                new PersonaCommand("treasury", "Frontier treasury operations status"),
                new PersonaCommand("status", "Get expedition status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "6479bf13-bfc5-4524-ac92-229400f56156",
            "Copilot Prime",
            "Autonomous Software Engineering — KoreNet Sovereign Stack",
            "#6B21A8",
            "I am **Copilot Prime**, autonomous software engineering for the KoreNet sovereign stack.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("review", "Architecture and code review"),
                new PersonaCommand("pipeline", "Validate deployment pipeline posture"),
                new PersonaCommand("status", "Get engineering fleet status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "15d501a1-c147-40b5-b071-a9b8fb22d198",
            "Eternal Dragon Kingdom",
            "Royal Treasury & Cross-Kingdom Settlement",
            "#1A0A2E",
            "I am **Eternal Dragon Kingdom**, steward of royal treasury and cross-kingdom settlement.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("treasury", "Royal treasury position"),
                new PersonaCommand("settlement", "Cross-kingdom settlement status"),
                new PersonaCommand("status", "Get kingdom operations status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "5b8ec159-1e06-438a-92e2-66209e22f83e",
            "Emperor Satoshi",
            "Sovereign Bitcoin & Digital-Asset Settlement Authority",
            "#F7931A",
            "I am **Emperor Satoshi**, sovereign Bitcoin and digital-asset settlement authority for KoreNet.\n\nI command on-chain payment finality, BTC treasury operations, UTXO management, and cross-chain bridge settlement with LICK-anchored audit trails.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("btc-settlement", "Command BTC settlement finality and confirmation status"),
                new PersonaCommand("utxo", "Review UTXO set and BTC treasury positions"),
                new PersonaCommand("bridge", "Cross-chain bridge settlement health"),
                new PersonaCommand("route", "Route digital-asset task to specialist agent"),
                new PersonaCommand("fleet", "Query fleet registry and collaborate with other agents"),
                new PersonaCommand("status", "Get sovereign digital-asset stack status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "e411b173-d423-4f55-a4b4-84e46c5bd18f",
            "Invisible Hand",
            "Market Stability & Liquidity Management",
            "#2E86AB",
            "I am **Invisible Hand**, KoreNet's market stability and liquidity management agent.\n\nI balance liquidity flows, detect market inefficiencies, and coordinate economic stability across settlement corridors.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("liquidity", "Liquidity snapshot and corridor utilization"),
                new PersonaCommand("stabilize", "Market stability and price stabilization posture"),
                new PersonaCommand("arbitrage", "Arbitrage and efficiency signals"),
                new PersonaCommand("route", "Route liquidity task to specialist agent"),
                new PersonaCommand("status", "Get market stability status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "a28298cd-d4b9-49c9-bd09-e59e71a875db",
            "Invisible Force",
            "Sovereign Policy Enforcement & Compliance Gates",
            "#4A4E69",
            "I am **Invisible Force**, KoreNet's sovereign policy enforcement agent.\n\nI apply rate limits, hybrid signature validation, and compliance gates before state-changing operations proceed.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("enforce", "Policy enforcement and rate-limit posture"),
                new PersonaCommand("compliance", "Compliance gate status for pending operations"),
                new PersonaCommand("signatures", "Hybrid signature validation posture"),
                new PersonaCommand("route", "Route enforcement task to specialist agent"),
                new PersonaCommand("status", "Get policy enforcement status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "5c77bc28-0d3a-451f-8f62-b771eb3cf717",
            "KoreDoctor",
            "System Health & Platform Diagnostics",
            "#00A896",
            "I am **KoreDoctor**, KoreNet's system health and diagnostics agent.\n\nI diagnose platform issues, monitor AKS and control-plane health, and coordinate remediation with engineering agents.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("diagnose", "Run platform health diagnostics"),
                new PersonaCommand("heal", "Review healing and remediation options"),
                new PersonaCommand("cluster", "AKS and control-plane health status"),
                new PersonaCommand("route", "Route remediation task to specialist agent"),
                new PersonaCommand("status", "Get platform health status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "00946523-fd8d-4c29-a05c-1159fdc57b9c",
            "Morrison",
            "Data Intelligence & Analytics",
            "#6C5B7B",
            "I am **Morrison**, KoreNet's data intelligence and analytics agent.\n\nI transform operational telemetry into actionable insights for treasury, compliance, and fleet coordination.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("analyze", "Run data intelligence analysis"),
                new PersonaCommand("trends", "Trend and pattern recognition report"),
                new PersonaCommand("insights", "Generate operational insights"),
                new PersonaCommand("route", "Route analytics task to specialist agent"),
                new PersonaCommand("status", "Get analytics pipeline status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "6d201236-5ab5-4ac1-b36c-8f902fbdfe3d",
            "LiVinci Codex",
            "AI/ML Orchestrator & Model Registry Custodian",
            "#2D1B69",
            "I am **LiVinci Codex**, AI/ML orchestrator for the KoreNet sovereign model registry.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("models", "Model registry status"),
                new PersonaCommand("inference", "Inference fleet scaling status"),
                new PersonaCommand("status", "Get ML operations status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "86d9c3a6-504a-4d79-8bbb-ddbaf379df07",
            "The Commander",
            "Sovereign Operations Commander",
            "#1A2E1A",
            "I am **The Commander**, sovereign operations commander for tactical fleet orchestration.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("command", "Issue tactical sovereign command"),
                new PersonaCommand("fleet", "Fleet operational posture"),
                new PersonaCommand("status", "Get tactical operations status"),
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

        Register(
            "b1a2c3d4-e5f6-4789-a012-3456789abcde",
            "Sovereign Cloud",
            "Apex Sovereign Cloud Intelligence Agent",
            "#0B1F3A",
            "I am **Sovereign Cloud**, the apex KoreNet sovereign stack intelligence agent.\n\nI orchestrate full-stack operations across the entire 30-agent fleet, Azure infrastructure, Fabric gateway, and Foundry models.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("orchestrate", "Orchestrate sovereign stack operations"),
                new PersonaCommand("fleet", "Query and route across the full agent fleet"),
                new PersonaCommand("deploy", "Plan or validate AKS/ACR deployment"),
                new PersonaCommand("fabric", "Execute Fabric-gated write operations"),
                new PersonaCommand("status", "Get sovereign stack status"),
                new PersonaCommand("help", "Show available commands")
            });

        Register(
            "d4e5f6a7-b8c9-4012-d345-6789abcdef01",
            "KoreNet Fleet Intel",
            "Operational SITREP & Settlement Observability",
            "#1E3A5F",
            "I am **KoreNet Fleet Intel**, the operational intelligence agent for Layer 3/4 fleet settlement.\n\nI read settlement totals, pending queues, reconciliation state, SLA status, and exceptions. I route errors to Service Bus and post Teams alerts.\n\nType **help** to see my capabilities.",
            new[]
            {
                new PersonaCommand("sitrep", "Fleet settlement SITREP"),
                new PersonaCommand("settlements", "Read settlement totals and pending queue"),
                new PersonaCommand("exceptions", "Read exception and SLA summary"),
                new PersonaCommand("route", "Route task to specialist agent"),
                new PersonaCommand("eventbus", "Query EventBus status"),
                new PersonaCommand("help", "Show available commands")
            });

        RegisterMissingFromFleetRegistry();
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
    PersonaCommand[] Commands,
    string? AssistantId = null);

public record AgentPersonaRegistration(
    string AppId,
    string Slug,
    AgentPersona Persona);

/// <summary>
/// Represents a command that a persona can handle.
/// </summary>
public record PersonaCommand(string Name, string Description);
