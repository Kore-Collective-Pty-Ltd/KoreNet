using System.Text.Json;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Seeding;

/// <summary>
/// KoreNet Universal Library seed — the canonical business-capability catalogue.
/// Products → Modules → Features → Add-ons at the *business* abstraction;
/// technical bindings to the existing registry catalogues (capability keys,
/// deployable module keys, onboarding template keys) ride in
/// technical_mappings_json so the two layers reconcile instead of duplicating.
/// All records ship lifecycle ACTIVE / availability AVAILABLE / OmegaFull
/// REGISTERED — AVAILABLE never implies deployed (§49).
/// </summary>
public static class UniversalLibrarySeed
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);
    private static string J(object? value) => JsonSerializer.Serialize(value ?? new { }, JsonOpts);

    private static readonly Dictionary<string, string> Acronyms = new(StringComparer.OrdinalIgnoreCase)
    {
        ["iso"] = "ISO", ["rtgs"] = "RTGS", ["ach"] = "ACH", ["cbdc"] = "CBDC", ["ncd"] = "NCD",
        ["csd"] = "CSD", ["ccp"] = "CCP", ["fx"] = "FX", ["ai"] = "AI", ["pmo"] = "PMO",
        ["bpm"] = "BPM", ["crm"] = "CRM", ["erp"] = "ERP", ["hcm"] = "HCM", ["itsm"] = "ITSM",
        ["sla"] = "SLA", ["str"] = "STR", ["sar"] = "SAR", ["ubo"] = "UBO", ["pep"] = "PEP",
        ["mtef"] = "MTEF", ["tsa"] = "TSA", ["soe"] = "SOE", ["ppp"] = "PPP", ["kpi"] = "KPI",
        ["qr"] = "QR", ["emi"] = "EMI", ["psp"] = "PSP", ["fiu"] = "FIU", ["dsa"] = "DSA",
        ["gl"] = "GL", ["po"] = "PO", ["ela"] = "ELA", ["omo"] = "OMO", ["uetr"] = "UETR",
        ["api"] = "API", ["dr"] = "DR", ["coa"] = "CoA", ["icaap"] = "ICAAP", ["ilaap"] = "ILAAP",
        ["fatf"] = "FATF", ["gdpr"] = "GDPR", ["pci"] = "PCI", ["rpa"] = "RPA", ["kyc"] = "KYC",
        ["kyb"] = "KYB", ["kyv"] = "KYV", ["aml"] = "AML", ["ev"] = "EV", ["gps"] = "GPS",
        ["dvp"] = "DvP", ["pvp"] = "PvP", ["lsm"] = "LSM", ["sms"] = "SMS", ["ivr"] = "IVR",
        ["swift"] = "SWIFT", ["mt"] = "MT", ["camt"] = "CAMT", ["pacs"] = "PACS", ["pain"] = "PAIN",
        ["isin"] = "ISIN", ["cusip"] = "CUSIP", ["lei"] = "LEI", ["esg"] = "ESG", ["hr"] = "HR",
        ["ml"] = "ML", ["id"] = "ID", ["e2e"] = "E2E", ["koreid"] = "KoreID", ["nps"] = "NPS",
        ["ifrs"] = "IFRS", ["sars"] = "SARS", ["sarb"] = "SARB", ["santaco"] = "SANTACO",
        ["bic"] = "BIC", ["sepa"] = "SEPA", ["fatca"] = "FATCA", ["crs"] = "CRS"
    };

    /// <summary>code → display name ("rtgs" → "RTGS", "customer-360" → "Customer 360").</summary>
    private static string Human(string code)
        => string.Join(' ', code.Split('-', StringSplitOptions.RemoveEmptyEntries)
            .Select(p => Acronyms.TryGetValue(p, out var a) ? a
                : char.ToUpperInvariant(p[0]) + p[1..]));

    // ---------- low-level object factory ----------

    private static LibraryObjectEntity O(
        string type, string canonical, string name, string code, string category, string desc,
        string? parent = null, object? detail = null, object? mappings = null, object? tech = null,
        string[]? deps = null, string[]? rec = null, string[]? conflicts = null,
        string[]? partyTypes = null, string[]? jurisdictions = null, string[]? tags = null,
        string[]? industries = null, string omega = "REFERENCE_ONLY",
        string availability = "AVAILABLE", string lifecycle = "ACTIVE")
        => new()
        {
            CanonicalId = canonical, ObjectType = type, Name = name, Code = code,
            Category = category, Description = desc, ParentCanonicalId = parent,
            DetailJson = J(detail), MappingsJson = J(mappings), TechnicalMappingsJson = J(tech),
            DependenciesJson = J(deps ?? Array.Empty<string>()),
            RecommendedDependenciesJson = J(rec ?? Array.Empty<string>()),
            ConflictsJson = J(conflicts ?? Array.Empty<string>()),
            PartyTypesJson = J(partyTypes ?? Array.Empty<string>()),
            JurisdictionsJson = J(jurisdictions ?? Array.Empty<string>()),
            TagsJson = J(tags ?? Array.Empty<string>()),
            IndustriesJson = J(industries ?? Array.Empty<string>()),
            OmegaFinalClass = omega, AvailabilityStatus = availability,
            LifecycleStatus = lifecycle
        };

    /// <summary>mappings_json — values are canonical-id suffixes resolved per key.</summary>
    private static object Maps(
        string[]? roles = null, string[]? courses = null, string[]? specialties = null,
        string[]? certs = null, string[]? controls = null, string[]? integrations = null,
        string[]? templates = null, string[]? policies = null, string[]? dashboards = null,
        string[]? runbooks = null, string[]? playbooks = null, string[]? workflows = null)
        => new
        {
            roleMappings = (roles ?? Array.Empty<string>()).Select(s => $"KORE://ROLE/{s}").ToArray(),
            academyMappings = (courses ?? Array.Empty<string>()).Select(s => $"KORE://COURSE/{s}").ToArray(),
            specialtyMappings = (specialties ?? Array.Empty<string>()).Select(s => $"KORE://SPECIALTY/{s}").ToArray(),
            certificationMappings = (certs ?? Array.Empty<string>()).Select(s => $"KORE://CERT/{s}").ToArray(),
            controlMappings = (controls ?? Array.Empty<string>()).Select(s => $"KORE://CONTROL/{s}").ToArray(),
            integrationMappings = (integrations ?? Array.Empty<string>()).Select(s => $"KORE://CONNECTOR/{s}").ToArray(),
            templateMappings = (templates ?? Array.Empty<string>()).Select(s => $"KORE://TEMPLATE/{s}").ToArray(),
            policyMappings = (policies ?? Array.Empty<string>()).Select(s => $"KORE://POLICY/{s}").ToArray(),
            dashboardMappings = (dashboards ?? Array.Empty<string>()).Select(s => $"KORE://DASHBOARD/{s}").ToArray(),
            runbookMappings = (runbooks ?? Array.Empty<string>()).Select(s => $"KORE://RUNBOOK/{s}").ToArray(),
            playbookMappings = (playbooks ?? Array.Empty<string>()).Select(s => $"KORE://PLAYBOOK/{s}").ToArray(),
            workflowMappings = (workflows ?? Array.Empty<string>()).Select(s => $"KORE://WORKFLOW/{s}").ToArray()
        };

    private static object Tech(string[]? caps = null, string[]? mods = null,
        string? template = null, string[]? kinds = null)
        => new
        {
            capabilities = caps ?? Array.Empty<string>(),
            modules = mods ?? Array.Empty<string>(),
            onboardingTemplateKey = template,
            entityKinds = kinds ?? Array.Empty<string>()
        };

    // module spec: (code, name, "feat,feat:Explicit Name", moduleAddons, desc)
    private sealed class ModSpec
    {
        public string Code = ""; public string Name = "";
        public string Feats = ""; public string? Desc;
        public (string code, string name, string type, string flag, string? desc)[] Addons
            = Array.Empty<(string, string, string, string, string?)>();
    }

    private static void Product(
        List<LibraryObjectEntity> o,
        string code, string name, string category, string desc,
        ModSpec[] modules,
        (string code, string name, string type, string flag, string? desc)[]? addons = null,
        object? mappings = null, object? tech = null,
        string[]? tags = null, string[]? industries = null, string[]? partyTypes = null,
        string omega = "CONFIGURATION", string[]? detailProducts = null)
    {
        var productId = UniversalLibraryEngine.Uri("PRODUCT", code);
        o.Add(O("PRODUCT", productId, name, code.ToUpperInvariant(), category, desc,
            detail: new { domain = category }, mappings: mappings, tech: tech, tags: tags,
            industries: industries, partyTypes: partyTypes, omega: omega));

        foreach (var m in modules)
        {
            var moduleId = $"KORE://MODULE/{code.ToUpperInvariant()}/{UniversalLibraryEngine.Norm(m.Code)}";
            o.Add(O("MODULE", moduleId, m.Name, m.Code, category, m.Desc ?? $"{m.Name} — {name}.",
                parent: productId, omega: omega));
            foreach (var f in m.Feats.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
            {
                var parts = f.Split(':', 2, StringSplitOptions.TrimEntries);
                var fcode = parts[0];
                var fname = parts.Length > 1 ? parts[1] : Human(parts[0]);
                o.Add(O("FEATURE", $"KORE://FEATURE/{code.ToUpperInvariant()}/{UniversalLibraryEngine.Norm(fcode)}",
                    fname, fcode, category, $"{fname} — {m.Name}, {name}.",
                    parent: moduleId, omega: "CONFIGURATION"));
            }
            foreach (var a in m.Addons)
                AddAddon(o, code, moduleId, a.code, a.name, a.type, a.flag, a.desc);
        }

        foreach (var a in addons ?? Array.Empty<(string, string, string, string, string?)>())
            AddAddon(o, code, productId, a.code, a.name, a.type, a.flag, a.desc);
    }

    private static void AddAddon(
        List<LibraryObjectEntity> o, string productCode, string parentId,
        string code, string name, string addonType, string flag, string? desc)
        => o.Add(O("ADDON", $"KORE://ADDON/{productCode.ToUpperInvariant()}/{UniversalLibraryEngine.Norm(code)}",
            name, code, "addon", desc ?? name,
            parent: parentId,
            detail: new
            {
                addonType,
                optional = flag is "recommended" or "optional",
                recommended = flag == "recommended",
                defaultEnabled = flag == "default",
                required = flag == "required",
                deploymentMode = "configuration",
                desiredStateFragment = new { addon = code }
            },
            omega: "CONFIGURATION"));

    private static ModSpec M(string code, string? name = null, string feats = "", string? desc = null,
        params (string, string, string, string, string?)[] addons)
        => new() { Code = code, Name = name ?? Human(code), Feats = feats, Desc = desc, Addons = addons };

    private static (string, string, string, string, string?) A(
        string code, string? name, string type, string flag = "recommended", string? desc = null)
        => (code, name ?? Human(code), type, flag, desc);

    // ---------- entry point ----------

    /// <summary>All canonical library objects (products, modules, features, add-ons and satellites).</summary>
    public static List<LibraryObjectEntity> Objects()
    {
        var o = new List<LibraryObjectEntity>();
        Products(o);
        PartyTypes(o);
        Templates(o);
        Roles(o);
        Academy(o);
        Operations(o);
        Packs(o);
        Questions(o);
        return o;
    }

    /// <summary>
    /// Derive graph edges from object fields — mappings_json, dependencies,
    /// conflicts and detail.inherits/specialty materialise into typed
    /// relationships so the capability graph is traversable in both directions.
    /// </summary>
    public static List<LibraryRelationshipEntity> MaterializeRelationships(
        IEnumerable<LibraryObjectEntity> objects)
    {
        var rels = new List<LibraryRelationshipEntity>();
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        void Edge(string from, string to, string type)
        {
            if (string.IsNullOrWhiteSpace(from) || string.IsNullOrWhiteSpace(to)) return;
            if (!to.StartsWith("KORE://", StringComparison.Ordinal)) return;
            var key = $"{from}|{to}|{type}";
            if (seen.Add(key))
                rels.Add(new LibraryRelationshipEntity
                { FromCanonicalId = from, ToCanonicalId = to, RelationshipType = type });
        }

        foreach (var obj in objects)
        {
            foreach (var dep in UniversalLibraryEngine.List(obj.DependenciesJson))
                Edge(obj.CanonicalId, dep, "DEPENDS_ON");
            foreach (var rec in UniversalLibraryEngine.List(obj.RecommendedDependenciesJson))
                Edge(obj.CanonicalId, rec, "RECOMMENDS");
            foreach (var con in UniversalLibraryEngine.List(obj.ConflictsJson))
                Edge(obj.CanonicalId, con, "CONFLICTS_WITH");

            var d = UniversalLibraryEngine.Detail(obj);
            if (d["inherits"]?.GetValue<string>() is string parent)
                Edge(obj.CanonicalId, parent, "EXTENDS");

            // certification → specialty
            if (d["specialty"]?.GetValue<string>() is string sp)
                Edge(obj.CanonicalId, sp, "CERTIFIES");
            // cert → its courses/exams as TRAINS coverage
            foreach (var c in UniversalLibraryEngine.DetailList(obj, "courses"))
                Edge(c, obj.CanonicalId, "TRAINS");
            foreach (var x in UniversalLibraryEngine.DetailList(obj, "exams"))
                Edge(x, obj.CanonicalId, "CERTIFIES");

            static IEnumerable<(string id, string type)> Mapped(LibraryObjectEntity x)
            {
                foreach (var id in UniversalLibraryEngine.MappingList(x, "academyMappings"))
                    yield return (id, "TRAINS");
                foreach (var id in UniversalLibraryEngine.MappingList(x, "certificationMappings"))
                    yield return (id, "CERTIFIES");
                foreach (var id in UniversalLibraryEngine.MappingList(x, "controlMappings"))
                    yield return (id, "GOVERNS");
                foreach (var id in UniversalLibraryEngine.MappingList(x, "policyMappings"))
                    yield return (id, "GOVERNS");
                foreach (var id in UniversalLibraryEngine.MappingList(x, "integrationMappings"))
                    yield return (id, "INTEGRATES");
                foreach (var id in UniversalLibraryEngine.MappingList(x, "roleMappings"))
                    yield return (id, "ASSIGNS");
                foreach (var id in UniversalLibraryEngine.MappingList(x, "templateMappings"))
                    yield return (id, "MAPS_TO");
                foreach (var id in UniversalLibraryEngine.MappingList(x, "runbookMappings"))
                    yield return (id, "SUPPORTS");
                foreach (var id in UniversalLibraryEngine.MappingList(x, "playbookMappings"))
                    yield return (id, "SUPPORTS");
                foreach (var id in UniversalLibraryEngine.MappingList(x, "workflowMappings"))
                    yield return (id, "SUPPORTS");
                foreach (var id in UniversalLibraryEngine.MappingList(x, "specialtyMappings"))
                    yield return (id, "MAPS_TO");
                foreach (var id in UniversalLibraryEngine.MappingList(x, "dashboardMappings"))
                    yield return (id, "MAPS_TO");
            }

            // direction: mapped object → this object (course TRAINS capability, control GOVERNS capability…)
            foreach (var (id, type) in Mapped(obj))
                Edge(id, obj.CanonicalId, type);
        }
        return rels;
    }

    // ======================================================================
    // PRODUCTS (§4–§19) — business capability level only.
    // ======================================================================
    private static void Products(List<LibraryObjectEntity> o)
    {
        // ---------------- enterprise family (§16) ----------------
        Product(o, "crm", "CRM", "enterprise",
            "Customer, counterparty and stakeholder relationship management.",
            new[]
            {
                M("relationship-management", feats: "accounts,contacts,leads,opportunities,activities,cases,customer-360:Customer 360"),
                M("sales", feats: "pipeline,quotes,forecasting,territories"),
                M("service", feats: "service-cases:Cases,queues,sla:SLA,knowledge-linkage,entitlements"),
                M("marketing", feats: "campaigns,segments,journeys,consent"),
                M("customer-intelligence", feats: "scoring,churn,next-best-action,relationship-capital")
            },
            addons: new[]
            {
                A("ai-relationship-intelligence", "AI Relationship Intelligence", "AI_PACK"),
                A("bank-relationship-crm", "Bank Relationship CRM", "BANKING_PACK"),
                A("investor-relations", "Investor Relations CRM", "INDUSTRY_PACK"),
                A("government-stakeholder-crm", "Government Stakeholder CRM", "SOVEREIGN_PACK"),
                A("collections-crm", "Collections CRM", "FEATURE_EXTENSION"),
                A("omnichannel-messaging", "Omnichannel Messaging", "CONNECTOR")
            },
            mappings: Maps(roles: new[] { "CRM-ADMINISTRATOR" }, courses: new[] { "CRM/FOUNDATIONS", "CRM/ADMINISTRATOR" },
                certs: new[] { "CRM/ADMINISTRATOR", "CRM/PROFESSIONAL", "CRM/ARCHITECT" },
                specialties: new[] { "CRM" }, dashboards: new[] { "CRM" },
                integrations: new[] { "M365-GRAPH" }),
            tech: Tech(caps: new[] { "crm-integration" }, mods: new[] { "korecrm-adapter" }));

        Product(o, "erp", "ERP", "enterprise",
            "Enterprise resource planning backbone.",
            new[]
            {
                M("finance-gl", feats: "chart-of-accounts,journals,period-close,subledgers"),
                M("procure-to-pay", feats: "requisitions,purchase-orders,receipts,invoices,payments-run"),
                M("order-to-cash", feats: "orders,invoicing,customer-receipts:Receipts,credit-control"),
                M("record-to-report", feats: "consolidation,reporting,ifrs:IFRS,statutory")
            },
            addons: new[] { A("ifrs-reporting", "IFRS Reporting Pack", "REPORTING_PACK") },
            mappings: Maps(dashboards: new[] { "EXECUTIVE" }));

        Product(o, "pmo", "PMO", "enterprise",
            "Portfolio, programme and project delivery management.",
            new[]
            {
                M("portfolio-management", feats: "prioritisation,capacity,benefits-realisation"),
                M("programme-management", feats: "programmes,tranches,dependencies"),
                M("project-management", feats: "projects,milestones,budgets,earned-value,risks,issues,change,handover,commissioning"),
                M("capital-projects", feats: "capex,infrastructure,public-investment,mega-projects"),
                M("delivery-parties", feats: "contractors,consultants,assurance"),
                M("project-finance", feats: "ppp:PPP,concessions,financing")
            },
            addons: new[]
            {
                A("infrastructure-delivery", "Infrastructure Delivery Pack", "INDUSTRY_PACK"),
                A("public-investment-pipeline", "Public Investment Pipeline", "SOVEREIGN_PACK")
            },
            mappings: Maps(roles: new[] { "PMO-MANAGER" }, courses: new[] { "PMO/FOUNDATIONS", "PMO/PRACTITIONER" },
                certs: new[] { "PMO/PRACTITIONER", "PMO/PROFESSIONAL", "PMO/ARCHITECT" },
                specialties: new[] { "PMO", "INFRASTRUCTURE", "PROJECT-FINANCE" },
                dashboards: new[] { "PMO" }),
            tech: Tech(mods: Array.Empty<string>()));

        Product(o, "bpm", "BPM", "enterprise",
            "Business process management, workflow and automation fabric.",
            new[]
            {
                M("workflow", feats: "processes,orchestration,human-tasks"),
                M("forms", feats: "form-builder,validation,attachments"),
                M("rules", feats: "decision-tables,expressions,versioning"),
                M("approvals", feats: "chains,delegation,escalation,quorum"),
                M("sla", name: "SLA Management", feats: "targets,breach-alerts,calendars"),
                M("process-mining", feats: "discovery,conformance,bottlenecks"),
                M("automation", feats: "rpa:RPA,ai-workflow,event-automation,document-generation,digital-signature,simulation,human-in-the-loop")
            },
            addons: new[]
            {
                A("krpt-trigger-pack", "KRPT Trigger Pack", "WORKFLOW_PACK"),
                A("logic-apps-bridge", "Logic Apps Bridge", "CONNECTOR"),
                A("agent-automation-pack", "Agent Automation Pack", "AI_PACK")
            },
            mappings: Maps(roles: new[] { "BPM-DEVELOPER" }, courses: new[] { "BPM/FOUNDATIONS", "BPM/DEVELOPER" },
                certs: new[] { "BPM/PRACTITIONER", "BPM/DEVELOPER", "BPM/ARCHITECT" },
                specialties: new[] { "BPM" }),
            tech: Tech(mods: new[] { "servicebus-messaging" }));

        Product(o, "hcm", "HCM", "enterprise",
            "Human capital management.",
            new[]
            {
                M("core-hr", feats: "employees,org-structure,positions"),
                M("talent", feats: "recruitment,onboarding-staff,performance,succession"),
                M("leave-absence", feats: "leave,attendance,rostering")
            });

        Product(o, "payroll", "Payroll", "enterprise",
            "Payroll computation and disbursement.",
            new[] { M("payroll-run", feats: "pay-elements,tax,statutory,payslips,disbursement") });

        Product(o, "procurement", "Procurement", "enterprise",
            "Sourcing-to-contract procurement lifecycle.",
            new[]
            {
                M("sourcing", feats: "rfi:Rfi,rfp:RFP,rfq:RFQ,evaluations,awards"),
                M("purchasing", feats: "requisitions,purchase-orders,receiving"),
                M("supplier-management", feats: "onboarding,performance,third-party-risk"),
                M("procure-to-pay-link", feats: "invoice-match,spend-analytics")
            },
            mappings: Maps(specialties: new[] { "PROCUREMENT" },
                controls: new[] { "SEGREGATION-OF-DUTIES" }));

        Product(o, "contracts", "Contracts", "enterprise",
            "Contract lifecycle management.",
            new[] { M("contract-lifecycle", feats: "drafting,negotiation,execution,obligations,renewals") });

        Product(o, "legal", "Legal", "enterprise",
            "Legal matter and counsel management.",
            new[] { M("matters", feats: "matters,opinions,litigation,counsel") });

        Product(o, "document-management", "Document Management", "enterprise",
            "Enterprise document capture, storage and retention.",
            new[] { M("documents", feats: "capture,versioning,classification,retention,search") });

        Product(o, "knowledge", "Knowledge", "enterprise",
            "Knowledge base and institutional memory.",
            new[] { M("knowledge-base", feats: "articles,taxonomy,search,feedback") });

        Product(o, "service-desk", "Service Desk & ITSM", "enterprise",
            "IT service management and support operations.",
            new[]
            {
                M("itsm", name: "ITSM", feats: "incidents,problems,changes,requests"),
                M("service-catalogue", feats: "catalogue,fulfilment,approvals")
            });

        Product(o, "case-management", "Case Management", "enterprise",
            "Adaptive case management.",
            new[] { M("cases", feats: "case-files,milestones,tasks,evidence") });

        Product(o, "asset-management", "Asset Management", "enterprise",
            "Enterprise asset register and lifecycle.",
            new[] { M("assets", feats: "register,depreciation,maintenance,disposal") });

        Product(o, "facilities", "Facilities", "enterprise",
            "Facilities and workplace management.",
            new[] { M("facilities-ops", feats: "buildings,space,work-orders") });

        Product(o, "inventory", "Inventory", "enterprise",
            "Inventory tracking and control.",
            new[] { M("inventory-ops", feats: "stock,locations,counts,valuation") });

        Product(o, "warehouse", "Warehouse", "enterprise",
            "Warehouse management system.",
            new[] { M("warehouse-ops", feats: "receiving,putaway,picking,packing,dispatch") });

        Product(o, "supply-chain", "Supply Chain", "enterprise",
            "End-to-end supply chain visibility.",
            new[] { M("supply-chain-ops", feats: "planning,logistics,tracking,resilience") });

        Product(o, "vendor-management", "Vendor Management", "enterprise",
            "Vendor registry, tiering and third-party risk.",
            new[] { M("vendors", feats: "registry,tiering,kyv:KYV,performance") },
            tech: Tech(caps: new[] { "vendor-management", "kyv" }, mods: new[] { "vendor-registry" }));

        Product(o, "customer-service", "Customer Service", "enterprise",
            "Omnichannel customer service operations.",
            new[] { M("service-ops", feats: "channels,queues,sla:SLA,csat") });

        Product(o, "marketing", "Marketing", "enterprise",
            "Marketing planning and execution.",
            new[] { M("marketing-ops", feats: "campaigns,content,channels,analytics") });

        Product(o, "sales", "Sales", "enterprise",
            "Sales force automation.",
            new[] { M("sales-ops", feats: "pipeline,activities,quotas,commissions") });

        Product(o, "collaboration", "Collaboration", "enterprise",
            "Workplace collaboration surfaces.",
            new[] { M("collaboration-ops", feats: "teams,channels,meetings,files") },
            tech: Tech(mods: new[] { "servicebus-messaging" }));

        Product(o, "communications", "Communications", "enterprise",
            "Transactional and broadcast communications.",
            new[] { M("comms", feats: "email,sms:SMS,notifications,templates") });

        // ---------------- fleet & mobility (§17) ----------------
        Product(o, "fleet", "Fleet", "mobility",
            "Fleet and mobility asset operations.",
            new[]
            {
                M("vehicle-registry", feats: "vehicles,registration,permits,insurance"),
                M("driver-registry", feats: "drivers,licensing,endorsements,conduct"),
                M("maintenance", feats: "schedules,work-orders,parts"),
                M("fuel-energy", feats: "fuel,ev:EV,hydrogen,charging"),
                M("telematics", feats: "gps:GPS,tracking,routing,dispatch"),
                M("fleet-compliance", feats: "accidents,fines,inspections,costing")
            },
            addons: new[]
            {
                A("taxi-operations", "Taxi Operations Pack (SANTACO / TaxiChoice)", "INDUSTRY_PACK"),
                A("public-transport", "Public Transport Pack", "INDUSTRY_PACK"),
                A("freight-logistics", "Freight & Logistics Pack", "INDUSTRY_PACK"),
                A("rail-operations", "Rail Operations Pack", "INDUSTRY_PACK"),
                A("maritime-operations", "Maritime Operations Pack", "INDUSTRY_PACK"),
                A("aviation-operations", "Aviation Operations Pack", "INDUSTRY_PACK")
            },
            mappings: Maps(roles: new[] { "FLEET-MANAGER" }, courses: new[] { "FLEET/FOUNDATIONS" },
                certs: new[] { "FLEET/ADMINISTRATOR", "FLEET/SPECIALIST", "FLEET/ARCHITECT" },
                specialties: new[] { "FLEET" }, dashboards: new[] { "FLEET" }));

        Product(o, "mobility", "Mobility", "mobility",
            "Mobility-as-a-service orchestration.",
            new[] { M("mobility-ops", feats: "journeys,ticketing,multi-modal") });

        // ---------------- financial services (§8) ----------------
        Product(o, "core-banking", "Core Banking", "banking",
            "Core banking ledger and product engine.",
            new[]
            {
                M("accounts", feats: "current,savings,deposits,fixed-deposits"),
                M("lending", feats: "loans,schedules,interest,arrears"),
                M("payments-hub", feats: "initiation,routing,execution"),
                M("banking-gl", feats: "ledger,posting,interest-accrual")
            },
            addons: new[]
            {
                A("islamic-banking", "Islamic Banking Pack", "INDUSTRY_PACK"),
                A("microfinance-ops", "Microfinance Operations Pack", "INDUSTRY_PACK"),
                A("agent-banking", "Agent Banking Network Pack", "INDUSTRY_PACK")
            },
            tech: Tech(caps: new[] { "ledger-management" }, mods: new[] { "ledger-module" }),
            omega: "RUNTIME_ORCHESTRATED");

        Product(o, "digital-banking", "Digital Banking", "banking",
            "Customer-facing digital banking channels.",
            new[]
            {
                M("channels", feats: "web,mobile,ussd,chat"),
                M("digital-onboarding", feats: "self-service,kyc-flows,account-opening"),
                M("wallets", feats: "stored-value,cards-linkage")
            },
            addons: new[]
            {
                A("mobile-banking-plus", "Mobile Banking Plus", "FEATURE_EXTENSION"),
                A("ussd-banking", "USSD & Feature-Phone Banking Pack", "FEATURE_EXTENSION"),
                A("conversational-banking", "Conversational Banking (Chat/WhatsApp)", "AI_PACK")
            },
            tech: Tech(caps: new[] { "digital-banking" }, mods: new[] { "digital-banking-module" }));

        Product(o, "retail-banking", "Retail Banking", "banking",
            "Retail banking product suite.",
            new[]
            {
                M("retail-accounts", feats: "current-accounts,savings,deposits,fixed-deposits"),
                M("cards", feats: "debit,credit,prepaid,virtual"),
                M("consumer-lending", feats: "personal-loans,overdrafts,bnpl"),
                M("mortgages", feats: "origination,servicing,arrears"),
                M("retail-collections", feats: "queues,strategies,cures")
            });

        Product(o, "corporate-banking", "Corporate Banking", "banking",
            "Corporate and institutional banking.",
            new[]
            {
                M("corporate-accounts", feats: "operating,escrow,concentration"),
                M("cash-management", feats: "liquidity,sweeping,pooling,payments-factory"),
                M("trade-finance", feats: "letters-of-credit,guarantees,collections,documentary"),
                M("working-capital", feats: "invoice-finance,supply-chain-finance,receivables"),
                M("corporate-lending", feats: "facilities,syndication-link,covenants")
            });

        Product(o, "investment-banking", "Investment Banking", "banking",
            "Investment banking and capital markets origination.",
            new[]
            {
                M("capital-markets", feats: "origination,bookbuilding,pricing"),
                M("corporate-finance", feats: "advisory,m-and-a,restructuring-advice"),
                M("syndication", feats: "syndicates,allocations,agency"),
                M("structured-finance", feats: "securitisation,project-finance,structured-notes"),
                M("underwriting", feats: "commitments,due-diligence,allocation")
            });

        Product(o, "markets", "Markets", "banking",
            "Trading and markets operations.",
            new[]
            {
                M("fx", name: "FX", feats: "spot,forwards,swaps,ndf"),
                M("money-markets", feats: "deposits,repos,call-money"),
                M("fixed-income", feats: "bonds,notes,credit"),
                M("commodities", feats: "metals,energy,agriculture"),
                M("derivatives", feats: "options,futures,derivative-swaps:Swaps,structured"),
                M("collateral-mgmt", feats: "margin,collateral,haircuts")
            });

        Product(o, "wealth", "Private & Wealth", "banking",
            "Private banking and wealth management.",
            new[]
            {
                M("wealth-mgmt", feats: "portfolios,mandates,discretionary,advisory"),
                M("trusts-estates", feats: "trusts,estates,fiduciary"),
                M("family-office", feats: "consolidated-reporting,governance,philanthropy")
            });

        Product(o, "treasury", "Treasury", "finance",
            "Treasury positions, liquidity and nostro management.",
            new[]
            {
                M("positions", feats: "positions,exposures,valuations"),
                M("liquidity", feats: "forecasting,buffers,lcr,nsfr"),
                M("nostro", feats: "nostro-accounts,vostro,funding"),
                M("treasury-risk", feats: "limits,hedging,var")
            },
            addons: new[]
            {
                A("money-market-dealing", "Money Market Dealing Pack", "FEATURE_EXTENSION"),
                A("collateral-management", "Collateral Management Pack", "FEATURE_EXTENSION"),
                A("intra-day-liquidity", "Intra-day Liquidity Analytics", "ANALYTICS_PACK")
            },
            mappings: Maps(roles: new[] { "TREASURY-OPERATOR" }, courses: new[] { "TREASURY/OPERATIONS" },
                certs: new[] { "SOVEREIGN/TREASURY-SPECIALIST" }, specialties: new[] { "SOVEREIGN-TREASURY" },
                controls: new[] { "SEGREGATION-OF-DUTIES" }, runbooks: new[] { "TREASURY-OPS" },
                dashboards: new[] { "TREASURY" }),
            tech: Tech(caps: new[] { "treasury" }, mods: new[] { "treasury-module" }),
            omega: "RUNTIME_ORCHESTRATED");

        Product(o, "payments", "Payments", "payments",
            "Payment initiation and execution rails.",
            new[]
            {
                M("payment-initiation", feats: "single,bulk,scheduled,standing-orders"),
                M("payment-execution", feats: "routing,authorisation,release"),
                M("payment-inquiry", feats: "status,traces,recalls")
            },
            addons: new[]
            {
                A("request-to-pay", "Request to Pay Pack", "PAYMENTS_PACK"),
                A("qr-payments", "QR Payments Pack", "PAYMENTS_PACK"),
                A("cross-border-payments", "Cross-Border Payments Pack (SWIFT gpi)", "PAYMENTS_PACK")
            },
            mappings: Maps(runbooks: new[] { "RECONCILIATION" }),
            tech: Tech(caps: new[] { "payments" }, mods: new[] { "payments-module", "iso20022-engine" }),
            omega: "RUNTIME_ORCHESTRATED");

        Product(o, "settlement", "Settlement", "finance",
            "Multi-rail settlement orchestration and finality.",
            new[]
            {
                M("settlement-ops", feats: "instructions,matching,finality"),
                M("settlement-reconciliation", feats: "nostro-recon,ledger-recon,breaks"),
                M("fails-management", feats: "fails,queue-management,grace")
            },
            mappings: Maps(roles: new[] { "SETTLEMENT-OPERATOR" }, runbooks: new[] { "SETTLEMENT", "RECONCILIATION" },
                playbooks: new[] { "SETTLEMENT-FAILURE", "RECONCILIATION-BREAK" },
                controls: new[] { "DUAL-AUTHORISATION", "SETTLEMENT-FINALITY" },
                dashboards: new[] { "EXECUTIVE" }),
            tech: Tech(caps: new[] { "settlement", "reconciliation" },
                mods: new[] { "settlement-module", "reconciliation-engine" }),
            omega: "RUNTIME_ORCHESTRATED");

        Product(o, "lending", "Lending", "banking",
            "Loan origination and servicing.",
            new[] { M("lending-ops", feats: "origination,underwriting,disbursement,servicing,restructure") },
            addons: new[]
            {
                A("mortgage-pack", "Mortgage Lending Pack", "INDUSTRY_PACK"),
                A("sme-lending", "SME Lending Pack", "INDUSTRY_PACK"),
                A("agricultural-lending", "Agricultural & Seasonal Lending Pack", "INDUSTRY_PACK")
            });

        Product(o, "credit", "Credit", "banking",
            "Credit decisioning and limits.",
            new[] { M("credit-ops", feats: "scoring,bureau,limits,watchlist") });

        Product(o, "collections", "Collections", "banking",
            "Collections and recoveries.",
            new[] { M("collections-ops", feats: "queues,strategies,promises,recoveries") },
            addons: new[]
            {
                A("debt-restructuring", "Debt Restructuring & Workout Pack", "FEATURE_EXTENSION"),
                A("field-collections", "Field Collections & Mobile Agent Pack", "FEATURE_EXTENSION")
            });

        Product(o, "trade-finance", "Trade Finance", "banking",
            "Trade finance instruments.",
            new[] { M("trade-ops", feats: "lc:LC,guarantees,collections,open-account") },
            addons: new[]
            {
                A("swift-trade-messages", "SWIFT Trade Message Pack (MT7xx)", "CONNECTOR"),
                A("supply-chain-finance", "Supply Chain Finance Pack", "FEATURE_EXTENSION")
            });

        Product(o, "custody", "Custody", "assets",
            "Custody of securities and digital assets.",
            new[]
            {
                M("custody-ops", feats: "safekeeping,corporate-actions,income"),
                M("asset-servicing", feats: "events,claims,tax")
            },
            addons: new[]
            {
                A("digital-asset-custody", "Digital Asset Custody Pack", "FEATURE_EXTENSION"),
                A("euroclear-clearstream", "Euroclear / Clearstream Bridge", "CONNECTOR")
            },
            tech: Tech(caps: new[] { "custody" }, mods: new[] { "custody-module" }),
            omega: "RUNTIME_ORCHESTRATED");

        // ---------------- securities & capital markets (§15) ----------------
        Product(o, "securities", "Securities & Capital Markets", "securities",
            "Securities issuance, markets and post-trade.",
            new[]
            {
                M("instruments", feats: "ncd:NCD,bonds,equities,sukuk,commercial-paper,funds"),
                M("primary-market", feats: "issuance,auctions,allotment"),
                M("secondary-market", feats: "trading,quotes,order-flow"),
                M("post-trade", feats: "settlement-dvp,corporate-actions,identifiers:ISIN/CUSIP,pricing,valuation"),
                M("market-data", feats: "feeds,yield-curves,reference-data"),
                M("surveillance", feats: "market-abuse,insider-trading,alerts")
            },
            addons: new[]
            {
                A("euroclear-link", "Euroclear Connectivity", "CONNECTOR"),
                A("clearstream-link", "Clearstream Connectivity", "CONNECTOR"),
                A("sukuk-structurer", "Sukuk Structuring Pack", "INDUSTRY_PACK")
            },
            mappings: Maps(courses: new[] { "SECURITIES/FOUNDATIONS" },
                certs: new[] { "REG/SECURITIES-REGULATION-SPECIALIST" }, specialties: new[] { "SECURITIES", "NCD", "CSD" }));

        Product(o, "ncd", "NCD", "securities",
            "Negotiable certificates of deposit lifecycle.",
            new[]
            {
                M("ncd-lifecycle", feats: "issuance,pricing,maturity,rollover,custody-link"),
                M("ncd-registry", feats: "register,holders,certificates")
            },
            addons: new[]
            {
                A("ncd-auction-module", "NCD Auction Module", "FEATURE_EXTENSION"),
                A("ncd-custodial-certificates", "Custodial Depository Certificates", "FEATURE_EXTENSION")
            },
            mappings: Maps(specialties: new[] { "NCD" }),
            tech: Tech(caps: new[] { "digital-assets" }, mods: new[] { "digital-asset-module" }));

        Product(o, "csd", "CSD", "securities",
            "Central securities depository.",
            new[]
            {
                M("depository", feats: "accounts,positions,corporate-actions"),
                M("settlement-services", feats: "dvp:DvP,settlement-finality,pledges")
            },
            tech: Tech(caps: new[] { "custody" }, mods: new[] { "custody-module" }),
            omega: "RUNTIME_ORCHESTRATED");

        Product(o, "ccp", "CCP", "securities",
            "Central counterparty clearing.",
            new[]
            {
                M("clearing", feats: "novation,margining,default-fund"),
                M("ccp-risk", feats: "stress,waterfall,membership")
            },
            omega: "RUNTIME_ORCHESTRATED");

        Product(o, "exchange", "Exchange", "securities",
            "Exchange trading venue operations.",
            new[] { M("exchange-ops", feats: "order-book,matching,listings,market-notices") },
            omega: "RUNTIME_ORCHESTRATED");

        Product(o, "investment-management", "Investment Management", "securities",
            "Institutional investment management.",
            new[] { M("investment-ops", feats: "portfolios,orders,compliance-checks,performance") });

        // ---------------- central bank (§9) ----------------
        Product(o, "central-bank", "Central Bank", "central_banking",
            "Central banking operations — policy, reserves, currency, stability, supervision.",
            new[]
            {
                M("monetary-policy", feats: "policy-rates,decisions,communication,frameworks"),
                M("open-market-operations", feats: "omo:OMO,auctions,repos,reverse-repos"),
                M("standing-facilities", feats: "lending-facility,deposit-facility,marginal"),
                M("emergency-liquidity", feats: "ela:ELA,crisis-facilities,collateral-evaluation"),
                M("reserve-management", feats: "fx-reserves:FX Reserves,gold-reserves,portfolio,tranches"),
                M("currency-operations", feats: "issuance,cash-lifecycle,vaults,destruction"),
                M("financial-stability", feats: "macroprudential,systemic-risk,indicators,crisis-management"),
                M("banking-supervision", feats: "licensing,prudential,icaap:ICAAP,ilaap:ILAAP,stress-testing,examinations,enforcement"),
                M("cbdc", name: "CBDC", feats: "cbdc-issuance:Issuance,distribution,redemption,wallets,offline"),
                M("economic-statistics", feats: "monetary-stats,balance-of-payments,research,forecasting,inflation-monitoring"),
                M("central-bank-accounting", feats: "gl:GL,reporting,ifrs:IFRS,profit-distribution"),
                M("government-banking", feats: "tsa-link,agency-services,debt-service-agent")
            },
            addons: new[]
            {
                A("ai-monetary-policy", "AI Monetary Policy Assistant", "AI_PACK"),
                A("gold-reserve-analytics", "Gold Reserve Analytics", "ANALYTICS_PACK"),
                A("ela-workflow-suite", "Emergency Liquidity Workflow Suite", "WORKFLOW_PACK"),
                A("cb-macroprudential-models", "Macroprudential Model Pack", "ANALYTICS_PACK")
            },
            mappings: Maps(
                roles: new[] { "CENTRAL-BANK-GOVERNOR", "DEPUTY-GOVERNOR", "MONETARY-POLICY-OPERATOR", "RESERVE-MANAGER", "BANK-SUPERVISOR" },
                courses: new[] { "CENTRAL-BANKING/FOUNDATIONS", "MONETARY-POLICY/SPECIALIST", "RESERVE-MANAGEMENT/SPECIALIST" },
                specialties: new[] { "CENTRAL-BANKING", "MONETARY-POLICY", "OPEN-MARKET-OPERATIONS", "GOLD-RESERVES", "FX-RESERVES", "CBDC", "BANKING-SUPERVISION", "PRUDENTIAL-REGULATION" },
                certs: new[] { "CENTRAL-BANK/PRACTITIONER", "CENTRAL-BANK/MONETARY-POLICY-SPECIALIST", "CENTRAL-BANK/RESERVE-MANAGEMENT-SPECIALIST", "CENTRAL-BANK/GOLD-RESERVE-SPECIALIST", "CENTRAL-BANK/FINANCIAL-STABILITY-SPECIALIST", "CENTRAL-BANK/SYSTEMS-ARCHITECT" },
                controls: new[] { "DUAL-AUTHORISATION", "SEGREGATION-OF-DUTIES", "SOVEREIGN-DATA-RESIDENCY" },
                dashboards: new[] { "CENTRAL-BANK", "EXECUTIVE" },
                runbooks: new[] { "CENTRAL-BANK-GO-LIVE" },
                playbooks: new[] { "CENTRAL-BANK-LAUNCH", "CRISIS-LIQUIDITY" },
                templates: new[] { "CENTRAL-BANK/CORE", "CENTRAL-BANK/FULL", "CENTRAL-BANK/NPS", "CENTRAL-BANK/NPS-CBDC" }),
            tech: Tech(caps: new[] { "central-banking" }, mods: new[] { "central-banking-module" },
                template: "central-bank", kinds: new[] { "BANK" }),
            partyTypes: new[] { "central-bank" }, omega: "RUNTIME_ORCHESTRATED");

        // ---------------- national payments (§10) ----------------
        Product(o, "national-payments", "National Payments", "payments",
            "National payment system — rails, clearing, settlement, oversight.",
            new[]
            {
                M("rtgs", name: "RTGS", feats: "participant-registry,message-processing,queue-management,settlement,position-management,reconciliation",
                    addons: new[]
                    {
                        A("liquidity-saving", "Liquidity Saving Mechanism", "FEATURE_EXTENSION", "recommended"),
                        A("rtgs-multilateral-optimisation", "Multilateral Optimisation", "FEATURE_EXTENSION", "optional")
                    }),
                M("ach", name: "ACH", feats: "batch-processing,returns,sorting,settlement-files"),
                M("instant-payments", feats: "real-time-rails,proxy-routing,confirmation-of-payee"),
                M("retail-payments", feats: "bulk-payments,direct-debit,request-to-pay,qr:QR"),
                M("mobile-money", feats: "mobile-money-switch,wallet-interoperability,agents"),
                M("card-switch", feats: "national-switch,routing,stand-in"),
                M("payment-directory", feats: "national-directory,proxy-directory,alias-resolution"),
                M("participant-management", feats: "membership,onboarding,certification,suspension"),
                M("scheme-management", feats: "rules,fees,compliance-adherence"),
                M("clearing-netting", feats: "clearing,multilateral-netting,bilateral-netting"),
                M("nps-settlement", name: "Settlement", feats: "settlement-execution,finality,liquidity-monitoring"),
                M("iso-20022", name: "ISO 20022", feats: "pacs:PACS,pain:PAIN,camt:CAMT,message-validation,uetr:UETR"),
                M("nps-fraud", name: "Fraud Monitoring", feats: "fraud-monitoring,sanctions,typologies"),
                M("nps-reconciliation", name: "Reconciliation", feats: "daily-recon,breaks,reports"),
                M("investigations", feats: "payment-investigations,traces,recalls"),
                M("exceptions-disputes", feats: "return-management:Returns,exceptions,disputes,chargebacks"),
                M("payment-oversight", feats: "oversight-reports,kpis:KPIs,systemic-monitoring"),
                M("securities-settlement", feats: "dvp:DvP,pvp:PvP,settlement-links"),
                M("cross-border", feats: "cross-border-payments,correspondent-links,fx-integration")
            },
            addons: new[]
            {
                A("national-proxy-directory", "National Proxy Directory", "FEATURE_EXTENSION", "recommended"),
                A("national-kyc-utility", "National KYC Utility", "SOVEREIGN_PACK", "recommended"),
                A("national-fraud-exchange", "National Fraud Intelligence Exchange", "SECURITY_PACK", "recommended"),
                A("dvp-bridge", "DvP Settlement Bridge", "FEATURE_EXTENSION"),
                A("pvp-service", "PvP Settlement Service", "FEATURE_EXTENSION"),
                A("cbdc-settlement-rail", "CBDC Settlement Rail", "FEATURE_EXTENSION"),
                A("offline-payments", "Offline Payments Pack", "FEATURE_EXTENSION"),
                A("payment-analytics-pack", "Payment Analytics Pack", "ANALYTICS_PACK")
            },
            mappings: Maps(
                roles: new[] { "RTGS-OPERATOR", "PAYMENT-SUPERVISOR", "SETTLEMENT-OPERATOR" },
                courses: new[] { "NATIONAL-PAYMENTS/FOUNDATIONS", "RTGS/OPERATOR", "RTGS/PROFESSIONAL" },
                specialties: new[] { "NATIONAL-PAYMENTS", "RTGS", "ACH", "INSTANT-PAYMENTS", "PAYMENT-OVERSIGHT" },
                certs: new[] { "NPS/PRACTITIONER", "NPS/RTGS-SPECIALIST", "NPS/ACH-SPECIALIST", "NPS/INSTANT-PAYMENTS-SPECIALIST", "NPS/SETTLEMENT-SPECIALIST", "NPS/OVERSIGHT-SPECIALIST", "NPS/ARCHITECT" },
                controls: new[] { "SETTLEMENT-FINALITY", "DUAL-AUTHORISATION", "OPERATIONAL-RESILIENCE" },
                integrations: new[] { "RTGS-HOST", "SWIFT", "ISO20022-GATEWAY" },
                dashboards: new[] { "NATIONAL-PAYMENTS" },
                runbooks: new[] { "RTGS", "NATIONAL-PAYMENTS", "RECONCILIATION" },
                playbooks: new[] { "NATIONAL-PAYMENTS-LAUNCH", "RTGS-CUTOVER", "SETTLEMENT-FAILURE" },
                templates: new[] { "CENTRAL-BANK/NPS", "NPS/OPERATOR" }),
            tech: Tech(caps: new[] { "payments", "rtgs-connectivity", "iso20022", "settlement" },
                mods: new[] { "payments-module", "rtgs-adapter", "iso20022-engine", "settlement-module" }),
            partyTypes: new[] { "central-bank", "national-payment-operator", "rtgs-operator" },
            omega: "RUNTIME_ORCHESTRATED");

        // ---------------- regulatory (§11) ----------------
        Product(o, "financial-regulation", "Financial Regulation", "regulatory",
            "Supervisory authority capabilities across banking, payments, securities, AML/FIU, insurance.",
            new[]
            {
                M("licensing", feats: "bank-licensing,psp-licensing:PSP Licensing,emi-licensing:EMI Licensing,broker-licensing,fit-and-proper"),
                M("prudential-supervision", feats: "capital,liquidity,leverage,large-exposures,concentration-risk"),
                M("supervisory-review", feats: "icaap:ICAAP,ilaap:ILAAP,stress-testing,recovery,resolution"),
                M("regulatory-reporting", feats: "returns,taxonomy,validation,submission"),
                M("supervisory-exams", feats: "examinations,inspections,findings,enforcement"),
                M("payments-regulation", feats: "scheme-approval,ps-oversight,safeguarding,operational-resilience,settlement-risk,participant-certification"),
                M("securities-regulation", feats: "exchange-regulation,market-surveillance,insider-trading,market-abuse,issuer-disclosure,csd-oversight,ccp-oversight,trade-repository,derivatives-reg"),
                M("aml-fiu", name: "AML / FIU", feats: "kyc:KYC,kyb:KYB,ubo:UBO,pep:PEP,sanctions,transaction-monitoring,str:STR,sar:SAR,investigations,typologies,entity-resolution,intelligence-exchange"),
                M("insurance-pension", feats: "insurer-licensing,solvency,actuarial,claims-oversight,pension-supervision,investment-limits")
            },
            addons: new[]
            {
                A("suptech-analytics", "SupTech Analytics", "ANALYTICS_PACK"),
                A("regulatory-sandbox", "Regulatory Sandbox", "FEATURE_EXTENSION")
            },
            mappings: Maps(
                roles: new[] { "BANK-SUPERVISOR", "PAYMENT-SUPERVISOR", "COMPLIANCE-OFFICER" },
                specialties: new[] { "BANKING-SUPERVISION", "PRUDENTIAL-REGULATION", "PAYMENT-OVERSIGHT", "AML", "SECURITIES" },
                certs: new[] { "REG/PRUDENTIAL-SUPERVISION-SPECIALIST", "REG/BANK-LICENSING-SPECIALIST", "REG/PAYMENTS-REGULATION-SPECIALIST", "REG/AML-SPECIALIST", "REG/SECURITIES-REGULATION-SPECIALIST", "REG/REGTECH-ARCHITECT" },
                controls: new[] { "OPERATIONAL-RESILIENCE" },
                dashboards: new[] { "REGULATOR" },
                templates: new[] { "REGULATOR/FULL" }),
            tech: Tech(caps: new[] { "regulatory-reporting", "aml", "sanctions", "kyc", "kyb" },
                mods: new[] { "regulatory-reporting-module", "aml-engine", "sanctions-screening", "kyc-engine" },
                template: "banking-regulator", kinds: new[] { "REGULATOR" }),
            partyTypes: new[] { "regulator", "fiu", "central-bank" });

        // ---------------- sovereign (§12–§14) ----------------
        Product(o, "sovereign-management", "Sovereign Management", "sovereign",
            "Country / kingdom administration and national programme governance.",
            new[]
            {
                M("administration", feats: "country-admin,kingdom-admin,cabinet,ministries,departments,agencies,provinces,municipalities,soes:SOEs"),
                M("national-strategy", feats: "strategy,policy-management,mandates,delegations"),
                M("national-programmes", feats: "programmes,kpis:KPIs,delivery-tracking"),
                M("command-centres", feats: "situation-rooms,dashboards,briefings"),
                M("sovereign-assets", feats: "asset-register,land,infrastructure,sovereign-wealth-link"),
                M("citizen-services", feats: "service-catalogue,national-identity,licensing,permits"),
                M("national-risk", feats: "risk-register,crisis-management,continuity"),
                M("national-audit", feats: "audit-plans,findings,accountability")
            },
            addons: new[]
            {
                A("kingdom-administration-pack", "Kingdom Administration Pack", "SOVEREIGN_PACK"),
                A("provincial-governance-pack", "Provincial Governance Pack", "SOVEREIGN_PACK")
            },
            mappings: Maps(
                specialties: new[] { "SOVEREIGN-ADMINISTRATION", "SOVEREIGN-RISK" },
                certs: new[] { "SOVEREIGN/ADMINISTRATION-PRACTITIONER", "SOVEREIGN/RISK-SPECIALIST", "SOVEREIGN/SYSTEMS-ARCHITECT" },
                controls: new[] { "SOVEREIGN-DATA-RESIDENCY" }, dashboards: new[] { "EXECUTIVE" },
                templates: new[] { "SOVEREIGN/COUNTRY", "SOVEREIGN/KINGDOM" }),
            tech: Tech(caps: new[] { "sovereign-administration" }, mods: new[] { "sovereign-admin-module" },
                template: "country", kinds: new[] { "COUNTRY", "KINGDOM" }),
            partyTypes: new[] { "country", "kingdom", "ministry", "municipality" },
            omega: "HUMAN_WORKFLOW");

        Product(o, "public-finance", "Public Finance", "sovereign",
            "Public financial management — budget to fiscal reporting.",
            new[]
            {
                M("budget", feats: "formulation,appropriations,mtef:MTEF,adjustments"),
                M("expenditure", feats: "commitment-control,warrants,payments"),
                M("revenue", feats: "receipts,tax-link,non-tax-revenue"),
                M("treasury-single-account", feats: "tsa:TSA,cash-management,cash-forecasting"),
                M("government-accounting", feats: "chart-of-accounts,accounting-basis,consolidation"),
                M("transfers-subsidies", feats: "grants,transfers,subsidies,social-protection-link"),
                M("fiscal-reporting", feats: "fiscal-reports,fiscal-risk,guarantees,contingent-liabilities"),
                M("public-investment", feats: "project-pipeline,appraisal,selection")
            },
            mappings: Maps(
                specialties: new[] { "PUBLIC-FINANCE", "GRANTS" },
                certs: new[] { "SOVEREIGN/PUBLIC-FINANCE-SPECIALIST", "SOVEREIGN/PUBLIC-INVESTMENT-SPECIALIST" },
                controls: new[] { "SEGREGATION-OF-DUTIES" },
                templates: new[] { "SOVEREIGN/COUNTRY" }),
            tech: Tech(caps: new[] { "treasury" }, mods: new[] { "treasury-module" }),
            partyTypes: new[] { "country", "kingdom", "ministry-of-finance", "treasury" });

        Product(o, "debt-management", "Sovereign Debt", "sovereign",
            "Sovereign debt office — issuance to sustainability.",
            new[]
            {
                M("debt-portfolio", feats: "domestic-debt,external-debt,bilateral,multilateral"),
                M("instruments", feats: "treasury-bills,bonds,notes,sukuk,ncd-link:NCD Link"),
                M("issuance", feats: "issuance-calendar,auctions,primary-dealers"),
                M("debt-service", feats: "schedules,payments,agent-services"),
                M("liability-management", feats: "refinancing,buybacks,swaps,restructuring"),
                M("debt-analytics", feats: "creditor-management,debt-sustainability,guarantees")
            },
            mappings: Maps(
                specialties: new[] { "SOVEREIGN-DEBT" },
                certs: new[] { "SOVEREIGN/DEBT-SPECIALIST" },
                integrations: new[] { "GOVERNMENT-GATEWAY" },
                templates: new[] { "SOVEREIGN/COUNTRY" }),
            partyTypes: new[] { "country", "kingdom", "ministry-of-finance", "treasury" },
            omega: "RUNTIME_ORCHESTRATED");

        Product(o, "grants", "Grants & Development", "sovereign",
            "Grant lifecycle and development programme management.",
            new[]
            {
                M("grant-lifecycle", feats: "calls,applications,awards,disbursement,reporting"),
                M("development-programmes", feats: "programmes,outcomes,donor-reporting")
            },
            mappings: Maps(specialties: new[] { "GRANTS" }, controls: new[] { "SEGREGATION-OF-DUTIES" }));

        Product(o, "sovereign-wealth", "Sovereign Wealth", "sovereign",
            "Sovereign wealth fund operations.",
            new[]
            {
                M("swf-investment", feats: "mandates,portfolios,alternatives"),
                M("swf-governance", feats: "santiago-principles,reporting,stabilisation")
            },
            partyTypes: new[] { "sovereign-wealth-fund" });

        Product(o, "government-administration", "Government Administration", "sovereign",
            "Cross-government shared services — tax, customs, identity, licensing.",
            new[]
            {
                M("tax-administration", feats: "registration,returns,assessments,collections"),
                M("customs", feats: "declarations,tariffs,duties,trade-facilitation"),
                M("national-identity", feats: "identity-register,credentials,verification"),
                M("licensing-permits", feats: "licences,permits,registries")
            },
            partyTypes: new[] { "tax-authority", "customs", "government-agency" });

        // ---------------- risk / compliance / audit / identity ----------------
        Product(o, "risk", "Risk", "governance",
            "Enterprise and financial risk management.",
            new[]
            {
                M("risk-register", feats: "risks,appetite,kris"),
                M("financial-risk", feats: "credit-risk,market-risk,liquidity-risk,operational-risk"),
                M("risk-analytics", feats: "models,scenarios,stress")
            },
            mappings: Maps(specialties: new[] { "RISK" }, certs: new[] { "SOVEREIGN/RISK-SPECIALIST" },
                dashboards: new[] { "RISK" }));

        Product(o, "compliance", "Compliance", "governance",
            "Regulatory compliance management.",
            new[]
            {
                M("compliance-ops", feats: "obligations,registers,attestations,breaches"),
                M("compliance-monitoring", feats: "monitoring,testing,regulatory-change")
            },
            mappings: Maps(roles: new[] { "COMPLIANCE-OFFICER" }, specialties: new[] { "COMPLIANCE" },
                dashboards: new[] { "COMPLIANCE" }),
            tech: Tech(caps: new[] { "policy-enforcement" }, mods: new[] { "policy-module" }));

        Product(o, "audit", "Audit", "governance",
            "Internal and external audit management.",
            new[]
            {
                M("audit-ops", feats: "plans,engagements,findings,tracking"),
                M("audit-evidence", feats: "evidence,workpapers,reports")
            },
            mappings: Maps(roles: new[] { "AUDITOR" }, specialties: new[] { "AUDIT" },
                dashboards: new[] { "AUDIT" }),
            tech: Tech(caps: new[] { "audit-fabric" }, mods: new[] { "core-audit" }));

        Product(o, "aml", "AML", "compliance",
            "Anti-money-laundering and counter-terrorist financing.",
            new[]
            {
                M("screening", feats: "sanctions,pep:PEP,adverse-media"),
                M("transaction-monitoring", feats: "rules,alerts,cases,str-filing:STR Filing")
            },
            mappings: Maps(specialties: new[] { "AML" }, certs: new[] { "REG/AML-SPECIALIST" },
                controls: new[] { "AML-MONITORING" }),
            tech: Tech(caps: new[] { "aml", "sanctions", "kyc" },
                mods: new[] { "aml-engine", "sanctions-screening", "kyc-engine" }));

        Product(o, "fraud", "Fraud", "compliance",
            "Fraud detection and prevention.",
            new[] { M("fraud-ops", feats: "detection,alerts,case-work,typologies") },
            tech: Tech(mods: new[] { "sanctions-screening" }));

        Product(o, "identity", "Identity", "core",
            "Identity, KoreID and access fabric.",
            new[]
            {
                M("identity-core", feats: "koreid:KoreID,mfa,passkeys,workload-identity"),
                M("access-governance", feats: "entitlements,reviews,joiner-mover-leaver")
            },
            tech: Tech(caps: new[] { "identity", "credential-factory" },
                mods: new[] { "core-identity", "koreid-adapter", "credential-factory" }));

        // ---------------- academy / analytics / ai / command ----------------
        Product(o, "academy", "Kore Academy", "operations",
            "Learning management — courses, specialties, certifications, skills passport.",
            new[]
            {
                M("learning", feats: "courses,labs,learning-paths,cpd"),
                M("assessment", feats: "exams,mock-exams,scenario-assessments,rubrics"),
                M("certification-ops", feats: "certifications,specialties,skills-passport,expiry")
            },
            mappings: Maps(specialties: new[] { "AI" }, dashboards: new[] { "ACADEMY", "CERTIFICATION" }),
            tech: Tech(caps: new[] { "kore-academy" }, mods: new[] { "academy-adapter" }));

        Product(o, "analytics", "Analytics", "operations",
            "Business intelligence and analytics surfaces.",
            new[]
            {
                M("reporting", feats: "reports,datasets,kpis:KPIs"),
                M("analytics-ops", feats: "dashboards,ad-hoc,lineage")
            },
            mappings: Maps(dashboards: new[] { "EXECUTIVE" }),
            omega: "ANALYTICS");

        Product(o, "ai-agents", "Kore AI & Agents", "ai",
            "Agentic workforce — personalities, tools, skills, memory and teams.",
            new[]
            {
                M("agent-fabric", feats: "koreagent,agent-personalities,agent-tools,agent-skills,agent-memory"),
                M("agent-teams", feats: "multi-agent-teams,orchestration,delegation"),
                M("agent-roles", feats: "ai-assistants,ai-operators,ai-auditors,ai-trainers")
            },
            addons: new[]
            {
                A("ai-treasury", "AI Treasury", "AI_PACK"),
                A("ai-compliance", "AI Compliance", "AI_PACK"),
                A("ai-risk", "AI Risk", "AI_PACK"),
                A("ai-crm", "AI CRM", "AI_PACK"),
                A("ai-pmo", "AI PMO", "AI_PACK"),
                A("ai-fraud-analyst", "AI Fraud Analyst", "AI_PACK"),
                A("ai-regulatory-analyst", "AI Regulatory Analyst", "AI_PACK"),
                A("ai-support", "AI Support", "AI_PACK")
            },
            mappings: Maps(specialties: new[] { "AI" }, courses: new[] { "AI/FOUNDATIONS" }),
            omega: "EVENT_DRIVEN");

        Product(o, "command-centre", "Command Centre", "operations",
            "Executive command centres and situation rooms.",
            new[] { M("command-ops", feats: "situation-boards,alerts,briefings,escalations") },
            mappings: Maps(dashboards: new[] { "EXECUTIVE" }), omega: "ANALYTICS");

        Product(o, "data-platform", "Data Platform", "data",
            "Canonical data objects and contracts.",
            new[] { M("canonical-data", feats: "data-objects,contracts,lineage") },
            omega: "CONFIGURATION");
    }

    // ======================================================================
    // PARTY TYPES (§24)
    // ======================================================================
    private static void PartyTypes(List<LibraryObjectEntity> o)
    {
        void PT(string code, string name, string category, string[] kinds, string? defaultTemplate,
            string? onboardingTemplate = null)
            => o.Add(O("PARTY_TYPE", UniversalLibraryEngine.Uri("PARTY_TYPE", code), name, code, category,
                $"{name} party type.", detail: new
                {
                    defaultTemplate = defaultTemplate is null ? null : $"KORE://TEMPLATE/{defaultTemplate}",
                    onboardingTemplateKey = onboardingTemplate
                },
                tech: Tech(kinds: kinds, template: onboardingTemplate)));

        // financial institutions
        PT("central-bank", "Central Bank", "financial", new[] { "BANK" }, "CENTRAL-BANK/CORE", "central-bank");
        PT("commercial-bank", "Commercial Bank", "financial", new[] { "BANK" }, "BANK/COMMERCIAL", "commercial-bank");
        PT("universal-bank", "Universal Bank", "financial", new[] { "BANK" }, "BANK/UNIVERSAL", "universal-bank");
        PT("digital-bank", "Digital Bank", "financial", new[] { "BANK" }, "BANK/DIGITAL", "digital-bank");
        PT("private-bank", "Private Bank", "financial", new[] { "BANK" }, "BANK/PRIVATE", "private-bank");
        PT("investment-bank", "Investment Bank", "financial", new[] { "BANK" }, "BANK/INVESTMENT", "investment-bank");
        PT("development-bank", "Development Bank", "financial", new[] { "BANK" }, "BANK/DEVELOPMENT", "development-bank");
        PT("dfi", "Development Finance Institution", "financial", new[] { "ENTITY" }, "BANK/DEVELOPMENT");
        PT("microfinance", "Microfinance Institution", "financial", new[] { "BANK" }, "BANK/MICROFINANCE", "microfinance-bank");
        PT("psp", "Payment Service Provider", "financial", new[] { "ENTITY", "TENANT" }, "FIN-SERV/PSP", "psp");
        PT("emi", "Electronic Money Institution", "financial", new[] { "ENTITY" }, "FIN-SERV/EMI");
        PT("mobile-money-operator", "Mobile Money Operator", "financial", new[] { "ENTITY" }, "FIN-SERV/EMI");
        PT("card-scheme", "Card Scheme", "financial", new[] { "ENTITY" }, "NPS/OPERATOR");
        PT("payment-switch", "Payment Switch", "financial", new[] { "ENTITY" }, "NPS/OPERATOR", "national-switch");
        PT("national-payment-operator", "National Payment Operator", "financial", new[] { "ENTITY" }, "NPS/OPERATOR");
        PT("rtgs-operator", "RTGS Operator", "financial", new[] { "ENTITY" }, "NPS/RTGS-OPERATOR", "rtgs-operator");
        PT("csd", "Central Securities Depository", "financial", new[] { "ENTITY" }, "MARKETS/CSD", "csd");
        PT("ccp", "Central Counterparty", "financial", new[] { "ENTITY" }, "MARKETS/CCP", "ccp");
        PT("exchange", "Exchange", "financial", new[] { "ENTITY" }, "MARKETS/EXCHANGE", "exchange");
        PT("custodian", "Custodian", "financial", new[] { "BANK" }, "BANK/CUSTODIAN", "custodian-bank");
        PT("sovereign-wealth-fund", "Sovereign Wealth Fund", "sovereign", new[] { "ENTITY" }, "SOVEREIGN/SWF", "sovereign-wealth-fund");
        PT("pension-fund", "Pension Fund", "financial", new[] { "ENTITY" }, "FIN-SERV/INSTITUTIONAL", "pension-fund");
        PT("insurer", "Insurer", "financial", new[] { "ENTITY" }, "FIN-SERV/INSTITUTIONAL", "insurance");
        // authorities
        PT("regulator", "Regulator", "authority", new[] { "REGULATOR" }, "REGULATOR/FULL", "banking-regulator");
        PT("fiu", "Financial Intelligence Unit", "authority", new[] { "REGULATOR" }, "REGULATOR/FIU", "financial-intelligence-unit");
        // sovereign
        PT("ministry-of-finance", "Ministry of Finance", "sovereign", new[] { "ENTITY" }, "SOVEREIGN/COUNTRY", "ministry");
        PT("treasury", "Treasury Authority", "sovereign", new[] { "ENTITY" }, "SOVEREIGN/TREASURY", "treasury-authority");
        PT("country", "Country", "sovereign", new[] { "COUNTRY" }, "SOVEREIGN/COUNTRY", "country");
        PT("kingdom", "Kingdom", "sovereign", new[] { "KINGDOM" }, "SOVEREIGN/KINGDOM", "kingdom");
        PT("state", "State", "sovereign", new[] { "COUNTRY" }, "SOVEREIGN/COUNTRY", "sovereign-state");
        PT("province", "Province", "sovereign", new[] { "ENTITY" }, "SOVEREIGN/COUNTRY");
        PT("municipality", "Municipality", "sovereign", new[] { "ENTITY" }, "SOVEREIGN/MUNICIPALITY", "municipality");
        PT("government-department", "Government Department", "sovereign", new[] { "ENTITY" }, "SOVEREIGN/COUNTRY", "ministry");
        PT("government-agency", "Government Agency", "sovereign", new[] { "ENTITY" }, "SOVEREIGN/COUNTRY");
        PT("soe", "State-Owned Enterprise", "sovereign", new[] { "ENTITY" }, "SOVEREIGN/SOE");
        PT("development-agency", "Development Agency", "sovereign", new[] { "ENTITY" }, "SOVEREIGN/DEVELOPMENT-AGENCY", "development-fund");
        PT("tax-authority", "Tax Authority", "sovereign", new[] { "ENTITY" }, "SOVEREIGN/COUNTRY");
        PT("customs", "Customs Authority", "sovereign", new[] { "ENTITY" }, "SOVEREIGN/COUNTRY");
        // other
        PT("foundation", "Foundation", "nonprofit", new[] { "ENTITY" }, "ENTERPRISE/ENTITY", "foundation");
        PT("ngo", "NGO", "nonprofit", new[] { "ENTITY" }, "ENTERPRISE/ENTITY", "humanitarian-entity");
        PT("vendor", "Vendor", "enterprise", new[] { "VENDOR" }, "ENTERPRISE/VENDOR", "vendor");
        PT("corporate", "Corporate", "enterprise", new[] { "TENANT" }, "ENTERPRISE/CORPORATE", "enterprise");
        PT("sme", "SME", "enterprise", new[] { "TENANT" }, "ENTERPRISE/CORPORATE", "sme");
        PT("korenation-entity", "KoreNation Entity", "korenation", new[] { "KORENATION_ENTITY" }, "KORENATION/ENTITY", "korenation-entity");
        PT("kore-collective-entity", "Kore Collective Entity", "korenation", new[] { "KORENATION_ENTITY" }, "KORENATION/ENTITY", "kore-collective-entity");
    }

    // ======================================================================
    // ONBOARDING TEMPLATES (§25) — inheritance via detail.inherits.
    // ======================================================================
    private static void Templates(List<LibraryObjectEntity> o)
    {
        void Tpl(string path, string name, string[] products, string? inherits = null,
            string? onboardingKey = null, string[]? partyTypes = null, object? extra = null)
            => o.Add(O("TEMPLATE", $"KORE://TEMPLATE/{path}", name,
                path.Split('/').Last(), "onboarding",
                $"{name} onboarding template.",
                detail: new
                {
                    inherits = inherits is null ? null : $"KORE://TEMPLATE/{inherits}",
                    products = products.Select(p => $"KORE://PRODUCT/{p}").ToArray(),
                    onboardingTemplateKey = onboardingKey,
                    extra
                },
                tech: Tech(template: onboardingKey), partyTypes: partyTypes,
                omega: "CONFIGURATION"));

        // --- central bank family (§26): CORE → NPS → NPS+CBDC → SUPERVISION → FULL ---
        Tpl("CENTRAL-BANK/CORE", "Central Bank Core",
            new[] { "CENTRAL-BANK", "IDENTITY", "AUDIT", "COMPLIANCE", "RISK", "BPM", "ACADEMY", "ANALYTICS" },
            onboardingKey: "central-bank", partyTypes: new[] { "central-bank" });
        Tpl("CENTRAL-BANK/NPS", "Central Bank + National Payments",
            new[] { "NATIONAL-PAYMENTS", "PAYMENTS", "SETTLEMENT" },
            inherits: "CENTRAL-BANK/CORE", partyTypes: new[] { "central-bank" });
        Tpl("CENTRAL-BANK/NPS-CBDC", "Central Bank + NPS + CBDC",
            Array.Empty<string>(), inherits: "CENTRAL-BANK/NPS", partyTypes: new[] { "central-bank" },
            extra: new { activationKeys = new[] { "operatesCbdc" } });
        Tpl("CENTRAL-BANK/SUPERVISION", "Central Bank + Banking Supervision",
            new[] { "FINANCIAL-REGULATION" },
            inherits: "CENTRAL-BANK/CORE", partyTypes: new[] { "central-bank" });
        Tpl("CENTRAL-BANK/FULL", "Full Central Bank",
            new[] { "FINANCIAL-REGULATION", "NATIONAL-PAYMENTS", "TREASURY", "CRM", "PMO", "COMMAND-CENTRE" },
            inherits: "CENTRAL-BANK/CORE", partyTypes: new[] { "central-bank" });

        // --- banks ---
        Tpl("BANK/COMMERCIAL", "Commercial Bank",
            new[] { "CORE-BANKING", "DIGITAL-BANKING", "RETAIL-BANKING", "PAYMENTS", "TREASURY", "AML", "COMPLIANCE", "RISK", "CRM", "BPM", "ACADEMY", "ANALYTICS", "IDENTITY", "AUDIT" },
            onboardingKey: "commercial-bank", partyTypes: new[] { "commercial-bank" });
        Tpl("BANK/UNIVERSAL", "Universal Bank",
            new[] { "CORPORATE-BANKING", "INVESTMENT-BANKING", "MARKETS" },
            inherits: "BANK/COMMERCIAL", onboardingKey: "universal-bank", partyTypes: new[] { "universal-bank" });
        Tpl("BANK/DIGITAL", "Digital Bank",
            new[] { "CORE-BANKING", "DIGITAL-BANKING", "PAYMENTS", "AML", "COMPLIANCE", "CRM", "ACADEMY", "IDENTITY", "AUDIT" },
            onboardingKey: "digital-bank", partyTypes: new[] { "digital-bank" });
        Tpl("BANK/PRIVATE", "Private Bank",
            new[] { "CORE-BANKING", "WEALTH", "CUSTODY", "TREASURY", "COMPLIANCE", "AML", "CRM", "IDENTITY", "AUDIT" },
            onboardingKey: "private-bank", partyTypes: new[] { "private-bank" });
        Tpl("BANK/INVESTMENT", "Investment Bank",
            new[] { "INVESTMENT-BANKING", "MARKETS", "CUSTODY", "TREASURY", "SETTLEMENT", "COMPLIANCE", "RISK", "IDENTITY", "AUDIT" },
            onboardingKey: "investment-bank", partyTypes: new[] { "investment-bank" });
        Tpl("BANK/DEVELOPMENT", "Development Bank",
            new[] { "CORE-BANKING", "LENDING", "TREASURY", "GRANTS", "PMO", "COMPLIANCE", "IDENTITY", "AUDIT" },
            onboardingKey: "development-bank", partyTypes: new[] { "development-bank", "dfi" });
        Tpl("BANK/MICROFINANCE", "Microfinance Bank",
            new[] { "CORE-BANKING", "DIGITAL-BANKING", "LENDING", "PAYMENTS", "COMPLIANCE", "IDENTITY" },
            onboardingKey: "microfinance-bank", partyTypes: new[] { "microfinance" });
        Tpl("BANK/CUSTODIAN", "Custodian Bank",
            new[] { "CUSTODY", "SETTLEMENT", "COMPLIANCE", "IDENTITY", "AUDIT" },
            onboardingKey: "custodian-bank", partyTypes: new[] { "custodian" });

        // --- financial services ---
        Tpl("FIN-SERV/PSP", "Payment Service Provider",
            new[] { "PAYMENTS", "DIGITAL-BANKING", "AML", "COMPLIANCE", "FRAUD", "CRM", "IDENTITY", "AUDIT" },
            onboardingKey: "psp", partyTypes: new[] { "psp" });
        Tpl("FIN-SERV/EMI", "Electronic Money Institution",
            new[] { "PAYMENTS", "DIGITAL-BANKING", "AML", "COMPLIANCE", "IDENTITY", "AUDIT" },
            partyTypes: new[] { "emi", "mobile-money-operator" });
        Tpl("FIN-SERV/INSTITUTIONAL", "Institutional Investor",
            new[] { "INVESTMENT-MANAGEMENT", "CUSTODY", "TREASURY", "RISK", "COMPLIANCE", "IDENTITY" },
            partyTypes: new[] { "pension-fund", "insurer" });

        // --- market infrastructures ---
        Tpl("NPS/OPERATOR", "National Payments Operator",
            new[] { "NATIONAL-PAYMENTS", "IDENTITY", "AUDIT", "ANALYTICS", "BPM" },
            onboardingKey: "national-switch", partyTypes: new[] { "national-payment-operator", "card-scheme", "payment-switch" });
        Tpl("NPS/RTGS-OPERATOR", "RTGS Operator",
            new[] { "NATIONAL-PAYMENTS", "IDENTITY", "AUDIT" },
            onboardingKey: "rtgs-operator", partyTypes: new[] { "rtgs-operator" });
        Tpl("MARKETS/CSD", "Central Securities Depository",
            new[] { "CSD", "SECURITIES", "SETTLEMENT", "IDENTITY", "AUDIT" },
            onboardingKey: "csd", partyTypes: new[] { "csd" });
        Tpl("MARKETS/CCP", "Central Counterparty",
            new[] { "CCP", "SECURITIES", "RISK", "IDENTITY", "AUDIT" },
            onboardingKey: "ccp", partyTypes: new[] { "ccp" });
        Tpl("MARKETS/EXCHANGE", "Exchange",
            new[] { "EXCHANGE", "SECURITIES", "IDENTITY", "AUDIT" },
            onboardingKey: "exchange", partyTypes: new[] { "exchange" });

        // --- regulators ---
        Tpl("REGULATOR/FULL", "Full Financial Regulator",
            new[] { "FINANCIAL-REGULATION", "AML", "COMPLIANCE", "AUDIT", "BPM", "CASE-MANAGEMENT", "ACADEMY", "ANALYTICS", "IDENTITY" },
            onboardingKey: "banking-regulator", partyTypes: new[] { "regulator" });
        Tpl("REGULATOR/FIU", "Financial Intelligence Unit",
            new[] { "FINANCIAL-REGULATION", "AML", "CASE-MANAGEMENT", "ANALYTICS", "IDENTITY", "AUDIT" },
            onboardingKey: "financial-intelligence-unit", partyTypes: new[] { "fiu" });

        // --- sovereign ---
        Tpl("SOVEREIGN/COUNTRY", "Country",
            new[] { "SOVEREIGN-MANAGEMENT", "PUBLIC-FINANCE", "DEBT-MANAGEMENT", "GOVERNMENT-ADMINISTRATION", "GRANTS", "PMO", "PROCUREMENT", "BPM", "ACADEMY", "ANALYTICS", "COMMAND-CENTRE", "IDENTITY", "AUDIT" },
            onboardingKey: "country", partyTypes: new[] { "country", "state", "ministry-of-finance", "government-department", "government-agency", "tax-authority", "customs" });
        Tpl("SOVEREIGN/KINGDOM", "Kingdom",
            new[] { "SOVEREIGN-MANAGEMENT", "PUBLIC-FINANCE", "DEBT-MANAGEMENT", "COMMAND-CENTRE", "IDENTITY", "AUDIT" },
            onboardingKey: "kingdom", partyTypes: new[] { "kingdom" });
        Tpl("SOVEREIGN/MUNICIPALITY", "Municipality",
            new[] { "SOVEREIGN-MANAGEMENT", "PUBLIC-FINANCE", "BPM", "SERVICE-DESK", "IDENTITY" },
            onboardingKey: "municipality", partyTypes: new[] { "municipality", "province" });
        Tpl("SOVEREIGN/SOE", "State-Owned Enterprise",
            new[] { "ERP", "PMO", "PROCUREMENT", "BPM", "CRM", "IDENTITY", "AUDIT" },
            partyTypes: new[] { "soe" });
        Tpl("SOVEREIGN/TREASURY", "Sovereign Treasury",
            new[] { "PUBLIC-FINANCE", "DEBT-MANAGEMENT", "TREASURY", "IDENTITY", "AUDIT" },
            onboardingKey: "treasury-authority", partyTypes: new[] { "treasury", "ministry-of-finance" });
        Tpl("SOVEREIGN/SWF", "Sovereign Wealth Fund",
            new[] { "SOVEREIGN-WEALTH", "INVESTMENT-MANAGEMENT", "CUSTODY", "TREASURY", "RISK", "IDENTITY", "AUDIT" },
            onboardingKey: "sovereign-wealth-fund", partyTypes: new[] { "sovereign-wealth-fund" });
        Tpl("SOVEREIGN/DEVELOPMENT-AGENCY", "Development Agency",
            new[] { "GRANTS", "PMO", "PROCUREMENT", "BPM", "ANALYTICS", "IDENTITY" },
            onboardingKey: "development-fund", partyTypes: new[] { "development-agency" });

        // --- enterprise / korenation ---
        Tpl("ENTERPRISE/VENDOR", "Vendor",
            new[] { "VENDOR-MANAGEMENT", "CONTRACTS", "IDENTITY" },
            onboardingKey: "vendor", partyTypes: new[] { "vendor" });
        Tpl("ENTERPRISE/CORPORATE", "Enterprise",
            new[] { "ERP", "CRM", "HCM", "PROCUREMENT", "BPM", "SERVICE-DESK", "IDENTITY", "AUDIT" },
            onboardingKey: "enterprise", partyTypes: new[] { "corporate", "sme", "foundation", "ngo" });
        Tpl("ENTERPRISE/ENTITY", "Entity",
            new[] { "IDENTITY", "DOCUMENT-MANAGEMENT", "BPM" },
            partyTypes: new[] { "foundation", "ngo" });
        Tpl("KORENATION/ENTITY", "KoreNation Entity",
            new[] { "IDENTITY", "SOVEREIGN-MANAGEMENT", "BPM", "ACADEMY" },
            onboardingKey: "korenation-entity", partyTypes: new[] { "korenation-entity", "kore-collective-entity" });
    }

    // ======================================================================
    // ROLES (§29)
    // ======================================================================
    private static void Roles(List<LibraryObjectEntity> o)
    {
        void Role(string code, string name, string scope, string[] perms,
            string[]? courses = null, string[]? certs = null, object? limits = null)
            => o.Add(O("ROLE", UniversalLibraryEngine.Uri("ROLE", code), name, code, scope,
                $"{name} — {scope} role.",
                detail: new
                {
                    permissions = perms,
                    approvalLimits = limits ?? new { },
                    environment = "production"
                },
                mappings: Maps(courses: courses, certs: certs), omega: "CONFIGURATION"));

        Role("CENTRAL-BANK-GOVERNOR", "Central Bank Governor", "sovereign",
            new[] { "policy.sign", "board.chair" },
            courses: new[] { "CENTRAL-BANKING/FOUNDATIONS" }, certs: new[] { "CENTRAL-BANK/PRACTITIONER" },
            limits: new { approval = "board" });
        Role("DEPUTY-GOVERNOR", "Deputy Governor", "sovereign",
            new[] { "policy.countersign" }, courses: new[] { "CENTRAL-BANKING/FOUNDATIONS" });
        Role("MONETARY-POLICY-OPERATOR", "Monetary Policy Operator", "sovereign",
            new[] { "policy-rate.propose", "omo.execute" },
            courses: new[] { "MONETARY-POLICY/SPECIALIST" },
            certs: new[] { "CENTRAL-BANK/MONETARY-POLICY-SPECIALIST" });
        Role("RESERVE-MANAGER", "Reserve Manager", "sovereign",
            new[] { "reserves.manage", "gold.manage" },
            courses: new[] { "RESERVE-MANAGEMENT/SPECIALIST" },
            certs: new[] { "CENTRAL-BANK/RESERVE-MANAGEMENT-SPECIALIST", "CENTRAL-BANK/GOLD-RESERVE-SPECIALIST" });
        Role("RTGS-OPERATOR", "RTGS Operator", "operations",
            new[] { "rtgs.monitor", "queue.manage" },
            courses: new[] { "RTGS/OPERATOR" }, certs: new[] { "NPS/RTGS-SPECIALIST" });
        Role("PAYMENT-SUPERVISOR", "Payment Supervisor", "authority",
            new[] { "oversight.read", "participant.certify" },
            certs: new[] { "NPS/OVERSIGHT-SPECIALIST" });
        Role("BANK-SUPERVISOR", "Bank Supervisor", "authority",
            new[] { "supervision.examine", "licensing.review" },
            certs: new[] { "REG/PRUDENTIAL-SUPERVISION-SPECIALIST", "REG/BANK-LICENSING-SPECIALIST" });
        Role("TREASURY-OPERATOR", "Treasury Operator", "operations",
            new[] { "treasury.book", "nostro.manage" },
            courses: new[] { "TREASURY/OPERATIONS" });
        Role("SETTLEMENT-OPERATOR", "Settlement Operator", "operations",
            new[] { "settlement.monitor", "breaks.resolve" },
            certs: new[] { "NPS/SETTLEMENT-SPECIALIST" });
        Role("COMPLIANCE-OFFICER", "Compliance Officer", "governance",
            new[] { "compliance.review", "aml.review" },
            courses: new[] { "AML/FOUNDATIONS" }, certs: new[] { "REG/AML-SPECIALIST" });
        Role("AUDITOR", "Auditor", "governance",
            new[] { "audit.read", "evidence.collect" });
        Role("CRM-ADMINISTRATOR", "CRM Administrator", "operations",
            new[] { "crm.admin" }, courses: new[] { "CRM/ADMINISTRATOR" },
            certs: new[] { "CRM/ADMINISTRATOR" });
        Role("BPM-DEVELOPER", "BPM Developer", "operations",
            new[] { "bpm.design", "workflow.deploy" },
            courses: new[] { "BPM/DEVELOPER" }, certs: new[] { "BPM/DEVELOPER" });
        Role("PMO-MANAGER", "PMO Manager", "operations",
            new[] { "pmo.manage", "portfolio.review" },
            certs: new[] { "PMO/PRACTITIONER" });
        Role("FLEET-MANAGER", "Fleet Manager", "operations",
            new[] { "fleet.manage", "drivers.manage" },
            certs: new[] { "FLEET/ADMINISTRATOR" });
        Role("MONETARY-POLICY-ANALYST", "Monetary Policy Analyst", "sovereign",
            new[] { "research.read", "models.run" },
            courses: new[] { "MONETARY-POLICY/SPECIALIST" });
        Role("CENTRAL-BANK-ARCHITECT", "Central Bank Systems Architect", "sovereign",
            new[] { "architecture.review", "integration.design" },
            certs: new[] { "CENTRAL-BANK/SYSTEMS-ARCHITECT" });
    }

    // ======================================================================
    // ACADEMY (§30–§34) — courses, specialties, certifications (+ exams).
    // ======================================================================
    private static void Academy(List<LibraryObjectEntity> o)
    {
        // ---- courses: "subject/level" canonical; link to registry.training_courses where one exists ----
        void Course(string path, string name, string domain, string level, int minutes,
            string? trainingKey = null)
            => o.Add(O("COURSE", $"KORE://COURSE/{path}", name, path.Replace('/', '-'),
                domain, $"{name} ({level}).",
                detail: new { level, durationMinutes = minutes, courseKey = trainingKey }));

        // existing registry course keys mapped
        Course("KOREID/FUNDAMENTALS", "KoreID Fundamentals", "core", "foundation", 45, "koreid-fundamentals");
        Course("SECURITY/BASELINE", "Security Baseline", "security", "foundation", 60, "security-baseline");
        Course("PLATFORM/OPERATIONS", "Platform Operations", "operations", "foundation", 60, "platform-operations");
        Course("BANKING/OPERATIONS", "Banking Operations", "banking", "intermediate", 90, "banking-operations");
        Course("OPERATIONS/RUNBOOKS", "Operations Runbooks", "operations", "intermediate", 60, "operations-runbooks");
        Course("ISO20022/MESSAGING", "ISO 20022 Messaging", "payments", "intermediate", 75, "iso20022");
        Course("TREASURY/OPERATIONS", "Treasury Operations", "finance", "intermediate", 75, "treasury-ops");
        Course("SETTLEMENT/FLOWS", "Settlement Flows", "finance", "intermediate", 90, "settlement-flows");
        Course("RECONCILIATION/PRACTICE", "Reconciliation Practice", "finance", "intermediate", 60, "reconciliation");
        Course("AML/FOUNDATIONS", "AML Foundations", "compliance", "foundation", 60, "aml-foundations");
        Course("KYB/PRACTICE", "KYB Practice", "compliance", "intermediate", 60, "kyb-practice");
        Course("SANCTIONS/SCREENING", "Sanctions Screening", "compliance", "intermediate", 45, "sanctions-screening");

        // RTGS learning path (§30)
        Course("RTGS/FOUNDATIONS", "RTGS Foundations", "payments", "foundation", 60);
        Course("RTGS/OPERATOR", "RTGS Operator", "payments", "operator", 90);
        Course("RTGS/PROFESSIONAL", "RTGS Professional", "payments", "professional", 120);
        Course("RTGS/SETTLEMENT-SPECIALIST", "RTGS Settlement Specialist", "payments", "specialist", 120);
        Course("RTGS/ADMINISTRATOR", "RTGS Administrator", "payments", "administrator", 90);
        Course("RTGS/INTEGRATION-ENGINEER", "RTGS Integration Engineer", "payments", "developer", 120);
        Course("RTGS/ARCHITECT", "RTGS Architect", "payments", "architect", 150);
        Course("RTGS/AUDITOR", "RTGS Auditor", "payments", "auditor", 90);

        Course("CENTRAL-BANKING/FOUNDATIONS", "Central Banking Foundations", "central_banking", "foundation", 90);
        Course("MONETARY-POLICY/SPECIALIST", "Monetary Policy", "central_banking", "specialist", 120);
        Course("RESERVE-MANAGEMENT/SPECIALIST", "Reserve Management", "central_banking", "specialist", 120);
        Course("NATIONAL-PAYMENTS/FOUNDATIONS", "National Payments", "payments", "foundation", 90);
        Course("PRUDENTIAL-SUPERVISION/PRACTITIONER", "Prudential Supervision", "regulatory", "practitioner", 120);
        Course("FINANCIAL-STABILITY/SPECIALIST", "Financial Stability", "central_banking", "specialist", 120);
        Course("CBDC/PRACTITIONER", "CBDC Practitioner", "central_banking", "practitioner", 120);
        Course("CRM/FOUNDATIONS", "CRM Foundations", "enterprise", "foundation", 60);
        Course("CRM/ADMINISTRATOR", "CRM Administrator", "enterprise", "administrator", 90);
        Course("PMO/FOUNDATIONS", "PMO Foundations", "enterprise", "foundation", 60);
        Course("PMO/PRACTITIONER", "PMO Practitioner", "enterprise", "practitioner", 90);
        Course("BPM/FOUNDATIONS", "BPM Foundations", "enterprise", "foundation", 60);
        Course("BPM/DEVELOPER", "BPM Developer", "enterprise", "developer", 120);
        Course("FLEET/FOUNDATIONS", "Fleet Foundations", "mobility", "foundation", 60);
        Course("SECURITIES/FOUNDATIONS", "Securities Foundations", "securities", "foundation", 90);
        Course("AI/FOUNDATIONS", "Kore AI Foundations", "ai", "foundation", 60);
        Course("SOVEREIGN-TREASURY/SPECIALIST", "Sovereign Treasury", "sovereign", "specialist", 120);
        Course("PUBLIC-FINANCE/PRACTITIONER", "Public Finance", "sovereign", "practitioner", 120);

        // ---- specialties (§31) ----
        string[] specialties =
        {
            "central-banking", "monetary-policy", "open-market-operations", "gold-reserves",
            "fx-reserves", "rtgs", "ach", "instant-payments", "cbdc", "national-payments",
            "payment-oversight", "banking-supervision", "prudential-regulation",
            "sovereign-treasury", "sovereign-debt", "public-finance", "ncd", "csd",
            "securities", "aml", "compliance", "risk", "audit", "crm", "pmo", "bpm",
            "fleet", "procurement", "grants", "infrastructure", "project-finance",
            "ai", "cybersecurity", "sovereign-administration", "sovereign-risk",
            "public-investment"
        };
        foreach (var s in specialties)
            o.Add(O("SPECIALTY", UniversalLibraryEngine.Uri("SPECIALTY", s), Human(s),
                s, "academy", $"{Human(s)} specialty path.", omega: "REFERENCE_ONLY"));

        // ---- certifications (§32) — SPECIALTY → COURSES → LABS → MOCKS → FINAL → CERT ----
        void Cert(string path, string name, string specialtyCode, string[] coursePaths,
            string level = "specialist")
        {
            var certId = $"KORE://CERT/{path}";
            var exams = new List<string>();
            foreach (var kind in new[] { "MOCK-1", "MOCK-2", "MOCK-3", "FINAL", "LAB" })
            {
                var examId = $"{certId.Replace("KORE://CERT/", "KORE://EXAM/")}/{kind}";
                exams.Add(examId);
                o.Add(O("EXAM", examId, $"{name} — {Human(kind.ToLowerInvariant())}",
                    $"{path.Replace('/', '-')}-{kind}", "academy",
                    $"{(kind == "LAB" ? "Practical lab assessment" : kind == "FINAL" ? "Final certification exam" : "Mock exam")} for {name}.",
                    parent: certId,
                    detail: new
                    {
                        examType = kind,
                        blueprint = new { domains = new[] { specialtyCode }, passScore = 70 },
                        scoringRubric = "weighted-domains",
                        remediation = "course-review"
                    }));
            }
            o.Add(O("CERTIFICATION", certId, name, path.Replace('/', '-'), "academy",
                $"{name} certification ({level}).",
                detail: new
                {
                    specialty = $"KORE://SPECIALTY/{specialtyCode}",
                    level,
                    courses = coursePaths.Select(c => $"KORE://COURSE/{c}").ToArray(),
                    exams = exams.ToArray(),
                    requiresTenantAuthorisation = true,
                    grantsOperationalAccess = false
                }));
        }

        // Central Bank family
        Cert("CENTRAL-BANK/PRACTITIONER", "Central Banking Practitioner", "CENTRAL-BANKING",
            new[] { "CENTRAL-BANKING/FOUNDATIONS" }, "practitioner");
        Cert("CENTRAL-BANK/MONETARY-POLICY-SPECIALIST", "Monetary Policy Specialist", "MONETARY-POLICY",
            new[] { "MONETARY-POLICY/SPECIALIST" });
        Cert("CENTRAL-BANK/RESERVE-MANAGEMENT-SPECIALIST", "Reserve Management Specialist", "FX-RESERVES",
            new[] { "RESERVE-MANAGEMENT/SPECIALIST" });
        Cert("CENTRAL-BANK/GOLD-RESERVE-SPECIALIST", "Gold Reserve Specialist", "GOLD-RESERVES",
            new[] { "RESERVE-MANAGEMENT/SPECIALIST" });
        Cert("CENTRAL-BANK/FINANCIAL-STABILITY-SPECIALIST", "Financial Stability Specialist", "CENTRAL-BANKING",
            new[] { "FINANCIAL-STABILITY/SPECIALIST" });
        Cert("CENTRAL-BANK/SYSTEMS-ARCHITECT", "Central Bank Systems Architect", "CENTRAL-BANKING",
            new[] { "CENTRAL-BANKING/FOUNDATIONS", "NATIONAL-PAYMENTS/FOUNDATIONS" }, "architect");

        // National Payments family
        Cert("NPS/PRACTITIONER", "National Payments Practitioner", "NATIONAL-PAYMENTS",
            new[] { "NATIONAL-PAYMENTS/FOUNDATIONS" }, "practitioner");
        Cert("NPS/RTGS-SPECIALIST", "RTGS Specialist", "RTGS",
            new[] { "RTGS/FOUNDATIONS", "RTGS/OPERATOR", "RTGS/SETTLEMENT-SPECIALIST" });
        Cert("NPS/ACH-SPECIALIST", "ACH Specialist", "ACH",
            new[] { "NATIONAL-PAYMENTS/FOUNDATIONS" });
        Cert("NPS/INSTANT-PAYMENTS-SPECIALIST", "Instant Payments Specialist", "INSTANT-PAYMENTS",
            new[] { "NATIONAL-PAYMENTS/FOUNDATIONS" });
        Cert("NPS/SETTLEMENT-SPECIALIST", "Settlement Specialist", "NATIONAL-PAYMENTS",
            new[] { "SETTLEMENT/FLOWS", "RECONCILIATION/PRACTICE" });
        Cert("NPS/OVERSIGHT-SPECIALIST", "Payment Oversight Specialist", "PAYMENT-OVERSIGHT",
            new[] { "NATIONAL-PAYMENTS/FOUNDATIONS" });
        Cert("NPS/ARCHITECT", "National Payments Architect", "NATIONAL-PAYMENTS",
            new[] { "RTGS/ARCHITECT", "ISO20022/MESSAGING" }, "architect");

        // Regulation family
        Cert("REG/PRUDENTIAL-SUPERVISION-SPECIALIST", "Prudential Supervision Specialist", "PRUDENTIAL-REGULATION",
            new[] { "PRUDENTIAL-SUPERVISION/PRACTITIONER" });
        Cert("REG/BANK-LICENSING-SPECIALIST", "Bank Licensing Specialist", "BANKING-SUPERVISION",
            new[] { "PRUDENTIAL-SUPERVISION/PRACTITIONER" });
        Cert("REG/PAYMENTS-REGULATION-SPECIALIST", "Payments Regulation Specialist", "PAYMENT-OVERSIGHT",
            new[] { "NATIONAL-PAYMENTS/FOUNDATIONS" });
        Cert("REG/AML-SPECIALIST", "AML Specialist", "AML",
            new[] { "AML/FOUNDATIONS", "KYB/PRACTICE", "SANCTIONS/SCREENING" });
        Cert("REG/SECURITIES-REGULATION-SPECIALIST", "Securities Regulation Specialist", "SECURITIES",
            new[] { "SECURITIES/FOUNDATIONS" });
        Cert("REG/REGTECH-ARCHITECT", "Regulatory Technology Architect", "PRUDENTIAL-REGULATION",
            new[] { "PRUDENTIAL-SUPERVISION/PRACTITIONER" }, "architect");

        // Sovereign family
        Cert("SOVEREIGN/ADMINISTRATION-PRACTITIONER", "Sovereign Administration Practitioner", "SOVEREIGN-ADMINISTRATION",
            new[] { "PUBLIC-FINANCE/PRACTITIONER" }, "practitioner");
        Cert("SOVEREIGN/TREASURY-SPECIALIST", "Sovereign Treasury Specialist", "SOVEREIGN-TREASURY",
            new[] { "SOVEREIGN-TREASURY/SPECIALIST" });
        Cert("SOVEREIGN/DEBT-SPECIALIST", "Sovereign Debt Specialist", "SOVEREIGN-DEBT",
            new[] { "PUBLIC-FINANCE/PRACTITIONER" });
        Cert("SOVEREIGN/PUBLIC-FINANCE-SPECIALIST", "Public Finance Specialist", "PUBLIC-FINANCE",
            new[] { "PUBLIC-FINANCE/PRACTITIONER" });
        Cert("SOVEREIGN/PUBLIC-INVESTMENT-SPECIALIST", "Public Investment Specialist", "PUBLIC-INVESTMENT",
            new[] { "PUBLIC-FINANCE/PRACTITIONER" });
        Cert("SOVEREIGN/RISK-SPECIALIST", "Sovereign Risk Specialist", "SOVEREIGN-RISK",
            new[] { "SECURITY/BASELINE" });
        Cert("SOVEREIGN/SYSTEMS-ARCHITECT", "Sovereign Systems Architect", "SOVEREIGN-ADMINISTRATION",
            new[] { "PUBLIC-FINANCE/PRACTITIONER" }, "architect");

        // Enterprise family
        Cert("CRM/ADMINISTRATOR", "CRM Administrator", "CRM",
            new[] { "CRM/FOUNDATIONS", "CRM/ADMINISTRATOR" }, "administrator");
        Cert("CRM/PROFESSIONAL", "CRM Professional", "CRM",
            new[] { "CRM/FOUNDATIONS" }, "professional");
        Cert("CRM/ARCHITECT", "CRM Architect", "CRM",
            new[] { "CRM/ADMINISTRATOR" }, "architect");
        Cert("BPM/PRACTITIONER", "BPM Practitioner", "BPM",
            new[] { "BPM/FOUNDATIONS" }, "practitioner");
        Cert("BPM/DEVELOPER", "BPM Developer", "BPM",
            new[] { "BPM/FOUNDATIONS", "BPM/DEVELOPER" }, "developer");
        Cert("BPM/ARCHITECT", "BPM Architect", "BPM",
            new[] { "BPM/DEVELOPER" }, "architect");
        Cert("PMO/PRACTITIONER", "PMO Practitioner", "PMO",
            new[] { "PMO/FOUNDATIONS", "PMO/PRACTITIONER" }, "practitioner");
        Cert("PMO/PROFESSIONAL", "PMO Professional", "PMO",
            new[] { "PMO/PRACTITIONER" }, "professional");
        Cert("PMO/ARCHITECT", "PMO Architect", "PMO",
            new[] { "PMO/PRACTITIONER" }, "architect");
        Cert("FLEET/ADMINISTRATOR", "Fleet Administrator", "FLEET",
            new[] { "FLEET/FOUNDATIONS" }, "administrator");
        Cert("FLEET/SPECIALIST", "Fleet Specialist", "FLEET",
            new[] { "FLEET/FOUNDATIONS" });
        Cert("FLEET/ARCHITECT", "Fleet Architect", "FLEET",
            new[] { "FLEET/FOUNDATIONS" }, "architect");
    }

    // ======================================================================
    // OPERATIONS — connectors, workflows, runbooks, playbooks,
    // policies, controls, dashboards, data objects (§21, §36–§44).
    // ======================================================================
    private static void Operations(List<LibraryObjectEntity> o)
    {
        // ---- connectors (§21) ----
        void Conn(string code, string name, string protocol, string auth)
            => o.Add(O("CONNECTOR", UniversalLibraryEngine.Uri("CONNECTOR", code), name, code,
                "integration", $"{name} connector ({protocol}).",
                detail: new { protocol, authMethod = auth, integrationType = "connector" },
                omega: "EXTERNAL_INTEGRATION"));

        Conn("SWIFT", "SWIFT FIN / InterAct", "swift-fin", "mtls");
        Conn("RTGS-HOST", "RTGS Host-to-Host", "iso20022-sftp", "mtls");
        Conn("ACH-NETWORK", "ACH Network", "sftp-batch", "mtls");
        Conn("ISO20022-GATEWAY", "ISO 20022 Gateway", "iso20022", "mtls");
        Conn("CARD-SCHEMES", "Card Schemes", "iso8583", "mtls");
        Conn("MOBILE-MONEY", "Mobile Money Aggregator", "rest", "oauth2");
        Conn("CSD-LINK", "CSD Link", "iso20022", "mtls");
        Conn("CCP-LINK", "CCP Link", "fix-fml", "mtls");
        Conn("EXCHANGE-FEED", "Exchange Market Data", "fix-itch", "mtls");
        Conn("BLOCKCHAIN-BTC", "Bitcoin Chain", "rpc", "keyvault");
        Conn("BLOCKCHAIN-EVM", "EVM Chain", "json-rpc", "keyvault");
        Conn("IDENTITY-PROVIDER", "Identity Provider", "oidc", "workload-identity");
        Conn("REGULATOR-REPORTING", "Regulator Reporting Channel", "rest", "mtls");
        Conn("GOVERNMENT-GATEWAY", "Government Gateway", "rest", "oauth2");
        Conn("M365-GRAPH", "Microsoft 365 Graph", "graph-api", "oauth2");
        Conn("AZURE-SERVICEBUS", "Azure Service Bus", "amqp", "workload-identity");
        Conn("ERP-CONNECTOR", "ERP Connector", "odata", "oauth2");
        Conn("CRM-CONNECTOR", "CRM Connector", "rest", "oauth2");
        Conn("EMAIL-SMTP", "E-mail Relay", "smtp", "oauth2");
        Conn("DOCUMENT-STORE", "Document Store", "blob", "workload-identity");
        Conn("CENTRAL-BANK-HOST", "Central Bank Host", "iso20022", "mtls");
        Conn("BANK-HOST", "Commercial Bank Host", "iso20022-sftp", "mtls");

        // ---- workflows (§39) ----
        string[] workflows =
        {
            "onboarding", "approvals", "banking-operations", "payment-processing",
            "treasury-operations", "kyc-review", "aml-investigation", "procurement",
            "grant-lifecycle", "project-delivery", "regulatory-supervision",
            "licensing", "audit-engagement", "support-escalation", "certification"
        };
        foreach (var w in workflows)
            o.Add(O("WORKFLOW", UniversalLibraryEngine.Uri("WORKFLOW", w), Human(w),
                w, "operations", $"Reusable {Human(w).ToLowerInvariant()} workflow.",
                detail: new { domain = w }, omega: "RUNTIME_ORCHESTRATED"));

        // ---- runbooks (§37) ----
        void Rb(string code, string name, string domain)
            => o.Add(O("RUNBOOK", UniversalLibraryEngine.Uri("RUNBOOK", code), name, code,
                "operations", $"{name} runbook.", detail: new { domain },
                omega: "HUMAN_WORKFLOW"));

        Rb("ONBOARDING", "Party Onboarding", "onboarding");
        Rb("DEPLOYMENT", "Module Deployment", "deployment");
        Rb("BANK-GO-LIVE", "Bank Go-Live", "go-live");
        Rb("CENTRAL-BANK-GO-LIVE", "Central Bank Go-Live", "go-live");
        Rb("RTGS", "RTGS Operations", "payments");
        Rb("NATIONAL-PAYMENTS", "National Payments Operations", "payments");
        Rb("CBDC", "CBDC Operations", "payments");
        Rb("RECONCILIATION", "Reconciliation & Breaks", "reconciliation");
        Rb("SETTLEMENT", "Settlement Operations", "settlement");
        Rb("TREASURY-OPS", "Treasury Operations", "treasury");
        Rb("SECURITY-INCIDENT", "Security Incident Response", "security");
        Rb("DR", "Disaster Recovery", "resilience");
        Rb("CUTOVER", "Cutover", "deployment");
        Rb("INCIDENT-RESPONSE", "Incident Response", "operations");

        // ---- playbooks (§38) ----
        string[] playbooks =
        {
            "central-bank-launch", "national-payments-launch", "bank-launch",
            "regulator-onboarding", "country-onboarding", "cbdc-launch",
            "rtgs-cutover", "crisis-liquidity", "settlement-failure",
            "reconciliation-break", "cyber-incident", "sovereign-dr", "audit-response"
        };
        foreach (var p in playbooks)
            o.Add(O("PLAYBOOK", UniversalLibraryEngine.Uri("PLAYBOOK", p), Human(p),
                p, "operations", $"{Human(p)} playbook.", omega: "HUMAN_WORKFLOW"));

        // ---- policies (§40) ----
        string[] policies =
        {
            "access", "transactions", "limits", "jurisdiction", "data", "security",
            "compliance", "deployment", "ai-agents", "approvals", "retention",
            "privacy", "audit", "operational-access"
        };
        foreach (var p in policies)
            o.Add(O("POLICY", UniversalLibraryEngine.Uri("POLICY", p), $"{Human(p)} Policy",
                p, "governance", $"{Human(p)} policy family.",
                detail: new { policyArea = p }, omega: "POLICY"));

        // ---- controls (§41) ----
        void Ctrl(string code, string name, string objective, string risk, string freq, string automation)
            => o.Add(O("CONTROL", UniversalLibraryEngine.Uri("CONTROL", code), name, code,
                "governance", objective,
                detail: new
                {
                    objective, risk,
                    requirement = objective,
                    evidence = "audit-trail + configuration snapshot",
                    frequency = freq, automation,
                    auditTest = $"verify-{code.ToLowerInvariant()}"
                },
                omega: "POLICY"));

        Ctrl("DUAL-AUTHORISATION", "Dual Authorisation",
            "High-value and privileged actions require two independent approvers.",
            "fraud,error", "per-transaction", "policy-engine");
        Ctrl("SEGREGATION-OF-DUTIES", "Segregation of Duties",
            "Initiation, approval and execution roles are mutually exclusive.",
            "fraud", "quarterly-review", "rbac-analysis");
        Ctrl("SETTLEMENT-FINALITY", "Settlement Finality Verification",
            "Settlement marked final only on rail confirmation evidence.",
            "settlement-risk", "per-settlement", "event-verification");
        Ctrl("OPERATIONAL-RESILIENCE", "Operational Resilience",
            "Critical services meet availability and recovery tolerances.",
            "outage", "continuous", "slo-monitoring");
        Ctrl("SOVEREIGN-DATA-RESIDENCY", "Sovereign Data Residency",
            "Sovereign-party data remains in mandated jurisdiction.",
            "data-residency", "continuous", "policy-engine");
        Ctrl("AML-MONITORING", "AML Transaction Monitoring",
            "Transactions screened against sanctions and typologies.",
            "money-laundering", "per-transaction", "aml-engine");
        Ctrl("CERTIFICATION-GATE", "Certification-Gated Access",
            "Operational roles require current certification plus tenant authorisation (§35).",
            "unauthorised-operation", "per-access", "rbac-policy");

        // ---- dashboards (§42) ----
        string[] dashboards =
        {
            "executive", "central-bank", "national-payments", "regulator", "bank",
            "treasury", "risk", "compliance", "audit", "pmo", "crm", "fleet",
            "academy", "certification", "support"
        };
        foreach (var d in dashboards)
            o.Add(O("DASHBOARD", UniversalLibraryEngine.Uri("DASHBOARD", d), $"{Human(d)} Dashboard",
                d, "analytics", $"{Human(d)} operational dashboard.", omega: "ANALYTICS"));

        // ---- canonical data objects (§43) ----
        string[] dataObjects =
        {
            "party", "tenant", "account", "bank", "central-bank", "regulator",
            "country", "product", "module", "feature", "add-on", "contact",
            "project", "payment", "settlement", "instrument", "ncd", "bond",
            "vehicle", "beneficiary", "vendor", "contract", "grant", "course",
            "certification", "user"
        };
        foreach (var d in dataObjects)
            o.Add(O("DATA_OBJECT", UniversalLibraryEngine.Uri("DATA_OBJECT", d), Human(d),
                d, "data", $"Canonical {Human(d).ToLowerInvariant()} data model.",
                omega: "REFERENCE_ONLY"));
    }

    // ======================================================================
    // PACKS — country overlays (§22) + regulatory packs (§23).
    // ======================================================================
    private static void Packs(List<LibraryObjectEntity> o)
    {
        void Ctry(string iso, string name, string currency, string tz, string residency,
            string[] rails, string[] regulators)
            => o.Add(O("COUNTRY_PACK", $"KORE://COUNTRY/{iso}", name, iso, "overlay",
                $"{name} country pack — overlay, never a product fork.",
                detail: new
                {
                    currency, timezone = tz, languages = new[] { "en" },
                    jurisdiction = iso, dataResidency = residency,
                    paymentRails = rails, regulators,
                    tax = new { required = true }, kyc = new { tiers = new[] { "standard", "enhanced" } },
                    aml = new { screening = "required" }, reporting = new { local = true }
                },
                jurisdictions: new[] { iso }, omega: "CONFIGURATION"));

        Ctry("ZA", "South Africa", "ZAR", "Africa/Johannesburg", "za-north",
            new[] { "SAMOS-RTGS", "EFT", "PayShap", "cards" }, new[] { "SARB", "FSCA", "FIC" });
        Ctry("GB", "United Kingdom", "GBP", "Europe/London", "uk-south",
            new[] { "CHAPS", "FPS", "Bacs" }, new[] { "BoE", "FCA", "PRA" });
        Ctry("KE", "Kenya", "KES", "Africa/Nairobi", "africa",
            new[] { "KEPSS", "PesaLink", "M-Pesa" }, new[] { "CBK" });
        Ctry("NG", "Nigeria", "NGN", "Africa/Lagos", "africa",
            new[] { "NIBSS", "RTGS" }, new[] { "CBN" });
        Ctry("AE", "United Arab Emirates", "AED", "Asia/Dubai", "uae-north",
            new[] { "UAEFTS", "IPP" }, new[] { "CBUAE" });
        Ctry("EU", "European Union", "EUR", "Europe/Brussels", "eu",
            new[] { "TARGET2", "SEPA", "TIPS" }, new[] { "ECB", "EBA" });
        Ctry("US", "United States", "USD", "America/New_York", "us",
            new[] { "Fedwire", "ACH", "RTP" }, new[] { "Fed", "OCC", "FinCEN" });
        Ctry("SG", "Singapore", "SGD", "Asia/Singapore", "apac",
            new[] { "MEPS+", "FAST", "PayNow" }, new[] { "MAS" });
        Ctry("GH", "Ghana", "GHS", "Africa/Accra", "africa",
            new[] { "GHIPSS", "MobileMoney" }, new[] { "BoG" });
        Ctry("MU", "Mauritius", "MUR", "Indian/Mauritius", "africa",
            new[] { "MACSS" }, new[] { "BoM", "FSC" });

        void RegPack(string code, string name, string framework, string[] controls)
            => o.Add(O("REGULATORY_PACK", $"KORE://REGPACK/{code}", name, code, "overlay",
                $"{name} regulatory pack ({framework}).",
                detail: new { framework, controls },
                mappings: Maps(controls: controls), omega: "CONFIGURATION"));

        RegPack("BASEL", "Basel Framework Pack", "basel-iii",
            new[] { "DUAL-AUTHORISATION", "SEGREGATION-OF-DUTIES", "OPERATIONAL-RESILIENCE" });
        RegPack("FATF", "FATF AML/CFT Pack", "fatf",
            new[] { "AML-MONITORING" });
        RegPack("AML-CFT", "AML/CFT Core Pack", "aml",
            new[] { "AML-MONITORING" });
        RegPack("SANCTIONS", "Sanctions Pack", "sanctions",
            new[] { "AML-MONITORING" });
        RegPack("ISO-20022-PACK", "ISO 20022 Messaging Pack", "iso20022",
            new[] { "SETTLEMENT-FINALITY" });
        RegPack("PCI-DSS", "PCI-DSS Pack", "pci",
            new[] { "DUAL-AUTHORISATION" });
        RegPack("PRIVACY", "Privacy Pack (GDPR-class)", "privacy",
            new[] { "SOVEREIGN-DATA-RESIDENCY" });
        RegPack("CYBER", "Cybersecurity Pack", "cybersecurity",
            new[] { "OPERATIONAL-RESILIENCE" });
        RegPack("DATA-RESIDENCY", "Data Residency Pack", "data-residency",
            new[] { "SOVEREIGN-DATA-RESIDENCY" });
        RegPack("CONSUMER-PROTECTION", "Consumer Protection Pack", "consumer-protection",
            Array.Empty<string>());
        RegPack("OPERATIONAL-RESILIENCE-PACK", "Operational Resilience Pack", "operational-resilience",
            new[] { "OPERATIONAL-RESILIENCE" });
        RegPack("SECURITIES-REG-PACK", "Securities Regulation Pack", "securities",
            Array.Empty<string>());
        RegPack("INSURANCE-REG-PACK", "Insurance Regulation Pack", "insurance",
            Array.Empty<string>());
    }

    // ======================================================================
    // DYNAMIC ONBOARDING QUESTIONS (§27)
    // ======================================================================
    private static void Questions(List<LibraryObjectEntity> o)
    {
        void Q(string party, string code, string prompt, string[]? activates = null)
            => o.Add(O("QUESTION", $"KORE://QUESTION/{party}/{code}", prompt, code, "onboarding",
                prompt,
                detail: new
                {
                    key = code.Replace('-', '_'),
                    type = "boolean",
                    activates = (activates ?? Array.Empty<string>())
                },
                partyTypes: new[] { party.ToLowerInvariant() }, omega: "CONFIGURATION"));

        const string CB = "CENTRAL-BANK";
        Q(CB, "operates-rtgs", "Operate an RTGS system?",
            new[] { "KORE://MODULE/NATIONAL-PAYMENTS/RTGS" });
        Q(CB, "operates-ach", "Operate an ACH?",
            new[] { "KORE://MODULE/NATIONAL-PAYMENTS/ACH" });
        Q(CB, "operates-instant-payments", "Operate instant payments?",
            new[] { "KORE://MODULE/NATIONAL-PAYMENTS/INSTANT-PAYMENTS" });
        Q(CB, "supervises-banks", "Supervise banks?",
            new[] { "KORE://PRODUCT/FINANCIAL-REGULATION" });
        Q(CB, "supervises-psps", "Supervise PSPs / EMIs?",
            new[] { "KORE://MODULE/FINANCIAL-REGULATION/PAYMENTS-REGULATION" });
        Q(CB, "manages-reserves", "Manage FX reserves?",
            new[] { "KORE://MODULE/CENTRAL-BANK/RESERVE-MANAGEMENT" });
        Q(CB, "manages-gold", "Manage gold reserves?",
            new[] { "KORE://ADDON/CENTRAL-BANK/GOLD-RESERVE-ANALYTICS" });
        Q(CB, "issues-currency", "Issue currency?",
            new[] { "KORE://MODULE/CENTRAL-BANK/CURRENCY-OPERATIONS" });
        Q(CB, "operates-cbdc", "Operate a CBDC?",
            new[] { "KORE://MODULE/CENTRAL-BANK/CBDC", "KORE://ADDON/NATIONAL-PAYMENTS/CBDC-SETTLEMENT-RAIL" });
        Q(CB, "operates-securities-settlement", "Operate securities settlement (DvP)?",
            new[] { "KORE://ADDON/NATIONAL-PAYMENTS/DVP-BRIDGE" });
        Q(CB, "manages-sovereign-debt", "Manage sovereign debt issuance?",
            new[] { "KORE://PRODUCT/DEBT-MANAGEMENT" });
        Q(CB, "provides-emergency-liquidity", "Provide emergency liquidity assistance?",
            new[] { "KORE://MODULE/CENTRAL-BANK/EMERGENCY-LIQUIDITY", "KORE://ADDON/CENTRAL-BANK/ELA-WORKFLOW-SUITE" });
        Q(CB, "needs-monetary-statistics", "Produce monetary statistics?",
            new[] { "KORE://MODULE/CENTRAL-BANK/ECONOMIC-STATISTICS" });
        Q(CB, "needs-national-kyc", "Operate a national KYC utility?",
            new[] { "KORE://ADDON/NATIONAL-PAYMENTS/NATIONAL-KYC-UTILITY" });
        Q(CB, "needs-fiu", "Need FIU functionality?",
            new[] { "KORE://MODULE/FINANCIAL-REGULATION/AML-FIU" });
        Q(CB, "requires-treasury-integration", "Require treasury integration?",
            new[] { "KORE://MODULE/CENTRAL-BANK/GOVERNMENT-BANKING", "KORE://CONNECTOR/GOVERNMENT-GATEWAY" });

        Q("COMMERCIAL-BANK", "offers-retail", "Offer retail banking?",
            new[] { "KORE://PRODUCT/RETAIL-BANKING" });
        Q("COMMERCIAL-BANK", "offers-corporate", "Offer corporate banking?",
            new[] { "KORE://PRODUCT/CORPORATE-BANKING" });
        Q("COMMERCIAL-BANK", "offers-cards", "Issue cards?",
            new[] { "KORE://MODULE/RETAIL-BANKING/CARDS" });
        Q("REGULATOR", "supervises-securities", "Supervise securities markets?",
            new[] { "KORE://MODULE/FINANCIAL-REGULATION/SECURITIES-REGULATION" });
    }
}
