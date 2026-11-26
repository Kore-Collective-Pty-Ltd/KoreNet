using System.Text.Json;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Seeding;

/// <summary>
/// Catalogue seed data — Template Library (§11), Capability Registry (§12),
/// Module Registry (§13), Jurisdiction packs (§32), Policy pack (§31).
/// Golden templates (§37) are flagged; all ship CERTIFIED.
/// </summary>
public static class CatalogueSeed
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);
    private static string J(object value) => JsonSerializer.Serialize(value, JsonOpts);

    // ---------- CAPABILITIES (§12) ----------
    public static IEnumerable<CapabilityEntity> Capabilities()
    {
        CapabilityEntity Cap(string key, string name, string domain, string desc, string[] modules, string maturity = "stable")
            => new() { CapabilityKey = key, Name = name, Domain = domain, Description = desc,
                       ModuleKeysJson = J(modules), Maturity = maturity };

        yield return Cap("identity", "Identity & KoreID", "core", "KoreID issuance, MFA, passkeys, workload identity",
            new[] { "core-identity", "koreid-adapter" });
        yield return Cap("audit-fabric", "Master Audit Fabric", "core", "Append-only hash-chained audit across all actions",
            new[] { "core-audit" });
        yield return Cap("observability", "Observability", "core", "OpenTelemetry traces, metrics, health, SLOs",
            new[] { "core-observability" });
        yield return Cap("messaging", "Eventing Backbone", "core", "Service Bus topics, Event Grid, Event Hubs",
            new[] { "servicebus-messaging" });
        yield return Cap("digital-banking", "Digital Banking", "banking", "Customer-facing digital banking channels",
            new[] { "digital-banking-module" });
        yield return Cap("central-banking", "Central Banking", "banking", "Central bank operations, issuance, policy ops",
            new[] { "central-banking-module", "rtgs-adapter" });
        yield return Cap("treasury", "Treasury", "finance", "Treasury positions, liquidity, nostro management",
            new[] { "treasury-module" });
        yield return Cap("settlement", "Settlement", "finance", "Multi-rail settlement orchestration",
            new[] { "settlement-module" });
        yield return Cap("rtgs-connectivity", "RTGS Connectivity", "payments", "RTGS membership and message flows",
            new[] { "rtgs-adapter", "iso20022-engine" });
        yield return Cap("payments", "Payments", "payments", "Payment initiation and execution rails",
            new[] { "payments-module", "iso20022-engine" });
        yield return Cap("iso20022", "ISO 20022", "payments", "PACS/PAIN/CAMT message handling",
            new[] { "iso20022-engine" });
        yield return Cap("swift-messaging", "SWIFT Messaging", "payments", "MT940/942/950/199/799 and FIN connectivity",
            new[] { "swift-adapter", "iso20022-engine" });
        yield return Cap("kyc", "KYC", "compliance", "Know-your-customer verification",
            new[] { "kyc-engine" });
        yield return Cap("kyb", "KYB", "compliance", "Know-your-business verification",
            new[] { "kyc-engine", "sanctions-screening" });
        yield return Cap("kyv", "KYV", "compliance", "Know-your-vendor verification",
            new[] { "kyc-engine", "sanctions-screening", "vendor-registry" });
        yield return Cap("aml", "AML", "compliance", "Anti-money-laundering monitoring",
            new[] { "aml-engine", "sanctions-screening" });
        yield return Cap("sanctions", "Sanctions Screening", "compliance", "Sanctions, PEP, adverse-media screening",
            new[] { "sanctions-screening" });
        yield return Cap("beneficiary-management", "Beneficiary Management", "banking", "Beneficiary registry, verification, limits",
            new[] { "beneficiary-registry", "kyc-engine" });
        yield return Cap("vendor-management", "Vendor Management", "operations", "Vendor registry, tiering, third-party risk",
            new[] { "vendor-registry" });
        yield return Cap("reconciliation", "Reconciliation", "finance", "Nostro/ledger/statement reconciliation",
            new[] { "reconciliation-engine" });
        yield return Cap("ledger-management", "Ledger Management", "finance", "Common, shadow and settlement ledgers",
            new[] { "ledger-module" });
        yield return Cap("digital-assets", "Digital Assets", "assets", "Digital-asset treasury and bridge flows",
            new[] { "digital-asset-module" });
        yield return Cap("custody", "Custody", "assets", "Custodian vaults and wallet custody",
            new[] { "custody-module", "digital-asset-module" });
        yield return Cap("regulatory-reporting", "Regulatory Reporting", "compliance", "Regulator-mandated reporting pipelines",
            new[] { "regulatory-reporting-module" });
        yield return Cap("sovereign-administration", "Sovereign Administration", "sovereign", "Country/kingdom/ministry administration surfaces",
            new[] { "sovereign-admin-module" });
        yield return Cap("document-factory", "Document Factory", "operations", "Contracts, mandates, evidence packs, certificates",
            new[] { "document-factory" });
        yield return Cap("credential-factory", "Credential Factory", "core", "KoreID, managed identities, certificates issuance",
            new[] { "credential-factory", "koreid-adapter" });
        yield return Cap("kore-academy", "Kore Academy", "operations", "Training assignment, exams, certification",
            new[] { "academy-adapter" });
        yield return Cap("crm-integration", "CRM Integration", "operations", "Organisation, contact, opportunity, case linkage",
            new[] { "korecrm-adapter" });
        yield return Cap("policy-enforcement", "Policy Enforcement", "core", "Policy-as-code evaluation and enforcement",
            new[] { "policy-module" });
    }

    // ---------- MODULES (§13) ----------
    public static IEnumerable<ModuleCatalogEntity> Modules()
    {
        ModuleCatalogEntity Mod(string key, string name, string category, string[] deps,
            bool mssql = true, string status = "production", string maturity = "stable",
            string[]? incompat = null, string security = "standard")
            => new()
            {
                ModuleKey = key, Name = name, Category = category, Owner = "korenet-platform",
                Version = "1.0.0", RequiresMssql = mssql,
                DependenciesJson = J(deps),
                OptionalDependenciesJson = "[]",
                IncompatibleModulesJson = J(incompat ?? Array.Empty<string>()),
                ApisJson = J(new[] { $"/api/{key}" }),
                EventsJson = J(new[] { $"{key}.lifecycle.v1" }),
                RolesJson = J(new[] { $"{key}.admin", $"{key}.operator", $"{key}.viewer" }),
                InfrastructureJson = J(new[] { "aks", "azure-sql" }),
                SecurityLevel = security,
                ComplianceJson = J(Array.Empty<string>()),
                TrainingJson = J(new[] { $"{key}-fundamentals" }),
                Maturity = maturity, ProductionStatus = status
            };

        // Core platform
        yield return Mod("mssql-persistence", "MSSQL Persistence Core", "core", Array.Empty<string>(), security: "high");
        yield return Mod("core-audit", "Master Audit Fabric", "core", new[] { "mssql-persistence" }, security: "high");
        yield return Mod("core-identity", "Identity Core", "core", new[] { "core-audit" }, security: "high");
        yield return Mod("koreid-adapter", "KoreID Adapter", "core", new[] { "core-identity" }, mssql: false, security: "high");
        yield return Mod("core-observability", "Observability Core", "core", Array.Empty<string>(), mssql: false);
        yield return Mod("servicebus-messaging", "Service Bus Messaging", "core", new[] { "core-audit" }, mssql: false);
        yield return Mod("policy-module", "Policy Module", "core", new[] { "core-audit" }, security: "high");
        yield return Mod("credential-factory", "Credential Factory", "core", new[] { "core-identity", "core-audit" }, security: "high");
        yield return Mod("document-factory", "Document Factory", "operations", new[] { "core-audit" });

        // Compliance
        yield return Mod("kyc-engine", "KYC/KYB/KYV Engine", "compliance", new[] { "core-identity", "core-audit" }, security: "high");
        yield return Mod("sanctions-screening", "Sanctions Screening", "compliance", new[] { "kyc-engine" }, security: "high");
        yield return Mod("aml-engine", "AML Engine", "compliance", new[] { "sanctions-screening" }, security: "high");
        yield return Mod("regulatory-reporting-module", "Regulatory Reporting", "compliance", new[] { "core-audit", "ledger-module" }, security: "high");

        // Finance
        yield return Mod("ledger-module", "Ledger Module", "finance", new[] { "mssql-persistence", "core-audit" }, security: "high");
        yield return Mod("treasury-module", "Treasury Module", "finance", new[] { "ledger-module" }, security: "high");
        yield return Mod("reconciliation-engine", "Reconciliation Engine", "finance", new[] { "ledger-module" });
        yield return Mod("payments-module", "Payments Module", "payments", new[] { "ledger-module", "servicebus-messaging" }, security: "high");
        yield return Mod("iso20022-engine", "ISO 20022 Engine", "payments", new[] { "servicebus-messaging" }, security: "high");
        yield return Mod("settlement-module", "Settlement Module", "finance",
            new[] { "payments-module", "reconciliation-engine", "iso20022-engine" }, security: "high");
        yield return Mod("rtgs-adapter", "RTGS Adapter", "payments", new[] { "iso20022-engine", "settlement-module" }, mssql: false, security: "high");
        yield return Mod("swift-adapter", "SWIFT Adapter", "payments", new[] { "iso20022-engine" }, mssql: false, security: "high");

        // Banking
        yield return Mod("digital-banking-module", "Digital Banking", "banking",
            new[] { "payments-module", "beneficiary-registry", "core-identity" });
        yield return Mod("beneficiary-registry", "Beneficiary Registry", "banking", new[] { "kyc-engine" });
        yield return Mod("vendor-registry", "Vendor Registry", "operations", new[] { "kyc-engine" });
        yield return Mod("central-banking-module", "Central Banking", "banking",
            new[] { "settlement-module", "rtgs-adapter", "ledger-module" }, security: "sovereign");

        // Assets
        yield return Mod("digital-asset-module", "Digital Asset Module", "assets", new[] { "ledger-module" }, security: "high");
        yield return Mod("custody-module", "Custody Module", "assets", new[] { "digital-asset-module", "core-identity" }, security: "high");

        // Sovereign / operations
        yield return Mod("sovereign-admin-module", "Sovereign Administration", "sovereign",
            new[] { "core-identity", "document-factory", "policy-module" }, security: "sovereign");
        yield return Mod("academy-adapter", "Kore Academy Adapter", "operations", new[] { "core-identity" }, mssql: false);
        yield return Mod("korecrm-adapter", "KoreCRM Adapter", "operations", Array.Empty<string>(), mssql: false);

        // Enrichment-queue example (§13): declared capability, incomplete module.
        yield return Mod("quantum-routing-lab", "Quantum Routing Lab", "experimental",
            new[] { "servicebus-messaging" }, status: "enrichment_queue", maturity: "alpha");
    }

    // ---------- TEMPLATES (§10–§11) ----------
    public static IEnumerable<TemplateEntity> Templates()
    {
        var t = new List<TemplateEntity>();

        void Add(string key, string name, string category, string layer, string? parent,
            string[] kinds, string[] caps, string topology = "shared",
            string tier = "standard", string[]? approvals = null,
            bool golden = false, string[]? training = null, string? jurisdiction = null,
            object? definition = null)
            => t.Add(new TemplateEntity
            {
                TemplateKey = key, Name = name, Category = category, Layer = layer,
                ParentTemplateKey = parent, EntityKindsJson = J(kinds),
                CapabilitiesJson = J(caps), DatabaseTopology = topology,
                SecurityTier = tier, JurisdictionKey = jurisdiction,
                ApprovalChainJson = J(approvals ?? new[] { "final" }),
                TrainingJson = J(training?.ToDictionary(r => r, r => (object)new[] { $"{r}-onboarding", $"{r}-operations" })
                                   ?? new Dictionary<string, object>()),
                DefinitionJson = J(definition ?? new { }),
                IsGolden = golden, Status = "CERTIFIED",
                ContentHash = "" // set by seeder
            });

        // --- Layer 1: global base ---
        Add("global-base", "KoreNet Global Base", "base", "global_base", null,
            new[] { "USER", "TENANT", "KINGDOM", "COUNTRY", "BANK", "VENDOR", "ENTITY", "BENEFICIARY", "REGULATOR", "KORENATION_ENTITY", "USETTL" },
            new[] { "identity", "audit-fabric", "observability", "messaging", "crm-integration", "document-factory", "credential-factory", "kore-academy", "policy-enforcement" },
            approvals: new[] { "operations", "final" },
            training: new[] { "admin" },
            definition: new
            {
                security = new[] { new { name = "zero-trust", type = "control" }, new { name = "mtls-1.3", type = "control" }, new { name = "lick-signature", type = "control" } },
                observability = new[] { new { name = "otel-tracing", type = "pipeline" }, new { name = "slo-dashboard", type = "dashboard" } },
                policies = new[] { new { name = "payments-require-audit", type = "policy" } },
                compliance = new[] { new { name = "master-audit", type = "framework" } }
            });

        // --- Layer 2: industry bases ---
        Add("industry-banking", "Banking Industry Base", "banking", "industry", "global-base",
            new[] { "BANK" },
            new[] { "kyc", "kyb", "aml", "sanctions", "ledger-management", "reconciliation", "beneficiary-management" },
            approvals: new[] { "compliance", "risk", "security", "operations", "final" },
            training: new[] { "admin", "compliance", "treasury", "operations" },
            definition: new
            {
                riskControls = new[] { new { name = "segregation-of-duties", type = "control" }, new { name = "dual-authorisation", type = "control" } },
                compliance = new[] { new { name = "basel-iii", type = "framework" }, new { name = "aml-framework", type = "framework" } }
            });

        Add("industry-central-banking", "Central Banking Base", "central_banking", "industry", "global-base",
            new[] { "BANK", "REGULATOR" },
            new[] { "central-banking", "rtgs-connectivity", "iso20022", "ledger-management", "regulatory-reporting", "settlement" },
            topology: "dedicated", tier: "sovereign",
            approvals: new[] { "compliance", "risk", "security", "architecture", "treasury", "operations", "final" },
            training: new[] { "admin", "compliance", "treasury", "operations", "architecture" });

        Add("industry-sovereign", "Sovereign Base", "sovereign", "industry", "global-base",
            new[] { "COUNTRY", "KINGDOM", "REGULATOR", "KORENATION_ENTITY" },
            new[] { "sovereign-administration", "regulatory-reporting", "document-factory" },
            topology: "dedicated", tier: "sovereign",
            approvals: new[] { "compliance", "security", "architecture", "final" });

        Add("industry-financial-services", "Financial Services Base", "financial_services", "industry", "global-base",
            new[] { "ENTITY", "TENANT" },
            new[] { "kyc", "aml", "payments", "ledger-management" },
            approvals: new[] { "compliance", "risk", "final" });

        Add("industry-enterprise", "Enterprise Base", "enterprise", "industry", "global-base",
            new[] { "TENANT", "VENDOR", "ENTITY", "USER", "BENEFICIARY" },
            new[] { "vendor-management", "beneficiary-management" },
            approvals: new[] { "operations", "final" });

        // --- Layer 3/4: entity-type templates (§11 catalogue) ---
        // Sovereign
        Add("country", "Country", "sovereign", "entity_type", "industry-sovereign",
            new[] { "COUNTRY" }, Array.Empty<string>(), golden: true,
            approvals: new[] { "compliance", "security", "architecture", "treasury", "final" });
        Add("kingdom", "Kingdom", "sovereign", "entity_type", "industry-sovereign",
            new[] { "KINGDOM" }, Array.Empty<string>(), golden: true,
            approvals: new[] { "compliance", "security", "architecture", "treasury", "final" });
        Add("sovereign-state", "Sovereign State", "sovereign", "entity_type", "industry-sovereign",
            new[] { "COUNTRY" }, Array.Empty<string>());
        Add("royal-household", "Royal Household", "sovereign", "entity_type", "industry-sovereign", new[] { "ENTITY" }, new[] { "treasury" });
        Add("presidency", "Presidency", "sovereign", "entity_type", "industry-sovereign", new[] { "ENTITY" }, Array.Empty<string>());
        Add("royal-office", "Royal Office", "sovereign", "entity_type", "industry-sovereign", new[] { "ENTITY" }, Array.Empty<string>());
        Add("ministry", "Ministry", "sovereign", "entity_type", "industry-sovereign", new[] { "ENTITY" }, Array.Empty<string>());
        Add("treasury-authority", "Treasury Authority", "sovereign", "entity_type", "industry-sovereign", new[] { "ENTITY" }, new[] { "treasury", "settlement" });
        Add("municipality", "Municipality", "sovereign", "entity_type", "industry-sovereign", new[] { "ENTITY" }, Array.Empty<string>(), topology: "tenant_schema", tier: "standard");
        Add("sovereign-wealth-fund", "Sovereign Wealth Fund", "sovereign", "entity_type", "industry-sovereign", new[] { "ENTITY" }, new[] { "treasury", "custody", "digital-assets" });
        Add("development-fund", "Development Fund", "sovereign", "entity_type", "industry-sovereign", new[] { "ENTITY" }, new[] { "treasury" });
        Add("infrastructure-authority", "Infrastructure Authority", "sovereign", "entity_type", "industry-sovereign", new[] { "ENTITY" }, new[] { "vendor-management" });

        // Central banking / regulation
        Add("central-bank", "Central Bank", "central_banking", "entity_type", "industry-central-banking",
            new[] { "BANK" }, Array.Empty<string>(), golden: true);
        Add("reserve-bank", "Reserve Bank", "central_banking", "entity_type", "industry-central-banking", new[] { "BANK" }, Array.Empty<string>());
        Add("monetary-authority", "Monetary Authority", "central_banking", "entity_type", "industry-central-banking", new[] { "REGULATOR" }, Array.Empty<string>());
        Add("banking-regulator", "Banking Regulator", "central_banking", "entity_type", "industry-sovereign", new[] { "REGULATOR" }, new[] { "regulatory-reporting" }, golden: true);
        Add("securities-regulator", "Securities Regulator", "central_banking", "entity_type", "industry-sovereign", new[] { "REGULATOR" }, new[] { "regulatory-reporting" });
        Add("insurance-regulator", "Insurance Regulator", "central_banking", "entity_type", "industry-sovereign", new[] { "REGULATOR" }, new[] { "regulatory-reporting" });
        Add("financial-intelligence-unit", "Financial Intelligence Unit", "central_banking", "entity_type", "industry-sovereign", new[] { "REGULATOR" }, new[] { "aml", "sanctions", "regulatory-reporting" });
        Add("payments-authority", "Payments Authority", "central_banking", "entity_type", "industry-central-banking", new[] { "REGULATOR" }, Array.Empty<string>());
        Add("digital-asset-regulator", "Digital Asset Regulator", "central_banking", "entity_type", "industry-sovereign", new[] { "REGULATOR" }, new[] { "regulatory-reporting", "digital-assets" });
        Add("csd", "Central Securities Depository", "central_banking", "entity_type", "industry-central-banking", new[] { "ENTITY" }, new[] { "custody" });
        Add("ccp", "Central Counterparty", "central_banking", "entity_type", "industry-central-banking", new[] { "ENTITY" }, Array.Empty<string>());
        Add("clearing-house", "Clearing House", "central_banking", "entity_type", "industry-central-banking", new[] { "ENTITY" }, Array.Empty<string>());
        Add("rtgs-operator", "RTGS Operator", "central_banking", "entity_type", "industry-central-banking", new[] { "ENTITY" }, Array.Empty<string>());
        Add("national-switch", "National Switch", "central_banking", "entity_type", "industry-central-banking", new[] { "ENTITY" }, Array.Empty<string>());

        // USETTL consortium settlement
        Add("industry-usettl-consortium", "USETTL Consortium Settlement Base", "consortium_settlement", "industry", "global-base",
            new[] { "USETTL", "BANK", "REGULATOR" },
            new[] { "settlement", "payments", "swift-messaging", "iso20022", "rtgs-connectivity",
                    "ledger-management", "reconciliation", "beneficiary-management", "aml", "sanctions" },
            topology: "dedicated", tier: "sovereign",
            approvals: new[] { "compliance", "risk", "security", "treasury", "operations", "final" },
            training: new[] { "admin", "treasury", "operations" },
            definition: new
            {
                membership = new[] { new { name = "signed-pairing-manifest", type = "control" }, new { name = "member-only-crossings", type = "control" } },
                nodeDesk = new { transport = "mcp-http", routes = new[] { "/tools/*", "/mcp" }, state = "pvc-durable" },
                externalWizard = "https://usettl.korenet.cloud/wizard/"
            });
        Add("usettl-consortium", "USETTL Consortium", "consortium_settlement", "entity_type", "industry-usettl-consortium",
            new[] { "USETTL" }, Array.Empty<string>(), golden: true,
            definition: new { site = "https://usettl.korenet.cloud/", wizard = "https://usettl.korenet.cloud/wizard/", resources = "https://usettl.korenet.cloud/resources/" });
        Add("usettl-member-bank", "USETTL Member Bank", "consortium_settlement", "entity_type", "industry-usettl-consortium",
            new[] { "BANK", "USETTL" },
            new[] { "node-desk-crossing" },
            definition: new { requiresSignedManifest = true, admitPhrase = "CONFIRM USETTL ADMISSION: <bankNodeId>", crossingPhrase = "CONFIRM NODE DESK CROSSING: <reference>" });
        Add("usettl-central-bank", "USETTL Central Bank", "consortium_settlement", "entity_type", "industry-usettl-consortium",
            new[] { "REGULATOR", "USETTL" },
            new[] { "rtgs-connectivity", "regulatory-reporting" });

        // Banking
        Add("universal-bank", "Universal Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "digital-banking", "payments", "iso20022", "treasury", "settlement", "swift-messaging" },
            topology: "database_per_tenant");
        Add("commercial-bank", "Commercial Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "digital-banking", "payments", "iso20022", "treasury", "settlement" },
            topology: "database_per_tenant", golden: true);
        Add("retail-bank", "Retail Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "digital-banking", "payments", "beneficiary-management" }, topology: "database_per_tenant");
        Add("corporate-bank", "Corporate Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "payments", "treasury", "settlement", "iso20022" }, topology: "database_per_tenant");
        Add("private-bank", "Private Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "treasury", "custody" }, topology: "database_per_tenant", tier: "high");
        Add("investment-bank", "Investment Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "treasury", "settlement", "custody" }, topology: "database_per_tenant");
        Add("digital-bank", "Digital Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "digital-banking", "payments", "beneficiary-management" },
            topology: "database_per_tenant", golden: true);
        Add("islamic-bank", "Islamic Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "digital-banking", "payments" }, topology: "database_per_tenant");
        Add("development-bank", "Development Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "treasury", "payments" }, topology: "database_per_tenant");
        Add("community-bank", "Community Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "digital-banking", "payments" });
        Add("cooperative-bank", "Cooperative Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "digital-banking", "payments" });
        Add("microfinance-bank", "Microfinance Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "digital-banking", "payments", "beneficiary-management" });
        Add("correspondent-bank", "Correspondent Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "swift-messaging", "iso20022", "reconciliation", "settlement" }, topology: "database_per_tenant");
        Add("sponsor-bank", "Sponsor Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "payments", "settlement" }, topology: "database_per_tenant");
        Add("custodian-bank", "Custodian Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "custody", "reconciliation" }, topology: "database_per_tenant");
        Add("merchant-bank", "Merchant Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "payments", "treasury" }, topology: "database_per_tenant");
        Add("treasury-bank", "Treasury Bank", "banking", "entity_type", "industry-banking",
            new[] { "BANK" }, new[] { "treasury", "settlement", "ledger-management" }, topology: "database_per_tenant");

        // Financial services
        Add("psp", "Payment Service Provider", "financial_services", "entity_type", "industry-financial-services", new[] { "ENTITY", "TENANT" }, new[] { "payments", "beneficiary-management" });
        Add("fintech", "FinTech", "financial_services", "entity_type", "industry-financial-services", new[] { "ENTITY", "TENANT" }, new[] { "payments" });
        Add("remittance", "Remittance Provider", "financial_services", "entity_type", "industry-financial-services", new[] { "ENTITY" }, new[] { "payments", "beneficiary-management", "sanctions" });
        Add("fx-provider", "FX Provider", "financial_services", "entity_type", "industry-financial-services", new[] { "ENTITY" }, new[] { "payments", "treasury" });
        Add("exchange", "Exchange", "financial_services", "entity_type", "industry-financial-services", new[] { "ENTITY" }, new[] { "settlement", "digital-assets" });
        Add("broker", "Broker", "financial_services", "entity_type", "industry-financial-services", new[] { "ENTITY" }, new[] { "treasury", "settlement" });
        Add("dealer", "Dealer", "financial_services", "entity_type", "industry-financial-services", new[] { "ENTITY" }, new[] { "treasury" });
        Add("asset-manager", "Asset Manager", "financial_services", "entity_type", "industry-financial-services", new[] { "ENTITY" }, new[] { "treasury", "custody" });
        Add("fund-manager", "Fund Manager", "financial_services", "entity_type", "industry-financial-services", new[] { "ENTITY" }, new[] { "treasury", "custody" });
        Add("private-equity", "Private Equity", "financial_services", "entity_type", "industry-financial-services", new[] { "ENTITY" }, new[] { "treasury" });
        Add("venture-capital", "Venture Capital", "financial_services", "entity_type", "industry-financial-services", new[] { "ENTITY" }, new[] { "treasury" });
        Add("insurance", "Insurance", "financial_services", "entity_type", "industry-financial-services", new[] { "ENTITY" }, new[] { "treasury", "beneficiary-management" });
        Add("pension-fund", "Pension Fund", "financial_services", "entity_type", "industry-financial-services", new[] { "ENTITY" }, new[] { "treasury", "custody" });
        Add("family-office", "Family Office", "financial_services", "entity_type", "industry-financial-services", new[] { "ENTITY" }, new[] { "treasury", "custody" });
        Add("trust-company", "Trust Company", "financial_services", "entity_type", "industry-financial-services", new[] { "ENTITY" }, new[] { "custody" });

        // KoreNation
        Add("korenation-entity", "KoreNation Entity", "korenation", "entity_type", "industry-sovereign", new[] { "KORENATION_ENTITY", "ENTITY" }, Array.Empty<string>(), golden: true);
        Add("kore-collective-entity", "Kore Collective Entity", "korenation", "entity_type", "industry-sovereign", new[] { "KORENATION_ENTITY" }, Array.Empty<string>());
        Add("kore-operations-entity", "Kore Operations Entity", "korenation", "entity_type", "industry-sovereign", new[] { "KORENATION_ENTITY" }, Array.Empty<string>());
        Add("foundation", "Foundation", "korenation", "entity_type", "industry-sovereign", new[] { "ENTITY" }, Array.Empty<string>());
        Add("sovereign-dao-cooperative", "Sovereign DAO Cooperative", "korenation", "entity_type", "industry-sovereign", new[] { "ENTITY" }, new[] { "digital-assets" });
        Add("treasury-entity", "Treasury Entity", "korenation", "entity_type", "industry-sovereign", new[] { "ENTITY" }, new[] { "treasury" });
        Add("spv", "Special Purpose Vehicle", "korenation", "entity_type", "industry-enterprise", new[] { "ENTITY" }, Array.Empty<string>());
        Add("project-company", "Project Company", "korenation", "entity_type", "industry-enterprise", new[] { "ENTITY" }, Array.Empty<string>());
        Add("holding-company", "Holding Company", "korenation", "entity_type", "industry-enterprise", new[] { "ENTITY" }, new[] { "treasury" });
        Add("operating-company", "Operating Company", "korenation", "entity_type", "industry-enterprise", new[] { "ENTITY" }, new[] { "vendor-management" });
        Add("humanitarian-entity", "Humanitarian Entity", "korenation", "entity_type", "industry-sovereign", new[] { "ENTITY" }, Array.Empty<string>());
        Add("development-entity", "Development Entity", "korenation", "entity_type", "industry-sovereign", new[] { "ENTITY" }, Array.Empty<string>());
        Add("academy", "Academy", "korenation", "entity_type", "industry-enterprise", new[] { "ENTITY" }, new[] { "kore-academy" });

        // Enterprise
        Add("enterprise", "Enterprise", "enterprise", "entity_type", "industry-enterprise", new[] { "TENANT" }, Array.Empty<string>(), golden: true);
        Add("sme", "SME", "enterprise", "entity_type", "industry-enterprise", new[] { "TENANT" }, Array.Empty<string>());
        Add("vendor", "Vendor", "enterprise", "entity_type", "industry-enterprise", new[] { "VENDOR" }, new[] { "kyv" }, golden: true);
        Add("technology-vendor", "Technology Vendor", "enterprise", "entity_type", "industry-enterprise", new[] { "VENDOR" }, new[] { "kyv" });
        Add("banking-technology-vendor", "Banking Technology Vendor", "enterprise", "entity_type", "industry-enterprise", new[] { "VENDOR" }, new[] { "kyv" }, tier: "high");
        Add("infrastructure-vendor", "Infrastructure Vendor", "enterprise", "entity_type", "industry-enterprise", new[] { "VENDOR" }, new[] { "kyv" }, tier: "high");
        Add("strategic-partner", "Strategic Partner", "enterprise", "entity_type", "industry-enterprise", new[] { "VENDOR", "ENTITY" }, new[] { "kyv" });
        Add("supplier", "Supplier", "enterprise", "entity_type", "industry-enterprise", new[] { "VENDOR" }, new[] { "kyv" });
        Add("contractor", "Contractor", "enterprise", "entity_type", "industry-enterprise", new[] { "VENDOR", "USER" }, new[] { "kyv" });
        Add("professional-services", "Professional Services", "enterprise", "entity_type", "industry-enterprise", new[] { "VENDOR" }, new[] { "kyv" });

        // Individual flows — user + beneficiary run through the same engine with a light chain.
        Add("individual", "Individual / User", "individual", "entity_type", "global-base",
            new[] { "USER", "BENEFICIARY" }, new[] { "kyc" },
            approvals: new[] { "operations", "final" });

        return t;
    }

    // ---------- JURISDICTION PACKS (§32) ----------
    public static IEnumerable<JurisdictionPackEntity> Jurisdictions()
    {
        JurisdictionPackEntity Pack(string key, string name, object residency, object retention, string[] docs)
            => new()
            {
                JurisdictionKey = key, Name = name,
                DataResidencyJson = J(residency), RetentionJson = J(retention),
                KycJson = J(new { tiers = new[] { "standard", "enhanced" }, idTypes = new[] { "national_id", "passport" } }),
                KybJson = J(new { required = true, uboThreshold = 0.25 }),
                AmlJson = J(new { screening = "required", pep = "required" }),
                PrivacyJson = J(new { framework = "regional", consentRequired = true }),
                SanctionsJson = J(new { lists = new[] { "UN", "OFAC", "EU", "local" } }),
                IdentifiersJson = J(new { corporate = "registration_number", bank = "BIC" }),
                ReportingJson = J(new { regulator = "national" }),
                DocumentRequirementsJson = J(docs)
            };

        yield return Pack("ZA", "South Africa",
            new { residency = "za-north", sovereign = true }, new { years = 7 },
            new[] { "ck-registration", "tax-pin", "proof-of-address", "ubo-declaration" });
        yield return Pack("GB", "United Kingdom",
            new { residency = "uk-south", sovereign = true }, new { years = 7 },
            new[] { "companies-house", "utr", "proof-of-address", "ubo-declaration" });
        yield return Pack("KE", "Kenya",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "brs-registration", "kra-pin", "proof-of-address" });
        yield return Pack("NG", "Nigeria",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "cac-registration", "tin", "proof-of-address" });
        yield return Pack("AE", "United Arab Emirates",
            new { residency = "uae-north", sovereign = true }, new { years = 10 },
            new[] { "trade-licence", "establishment-card", "ubo-declaration" });
        yield return Pack("EU", "European Union",
            new { residency = "eu", gdpr = true }, new { years = 10 },
            new[] { "lei", "vat", "ubo-declaration", "gdpr-dpa" });

        // Extended corridor coverage — African corridors, GCC, EU members,
        // Americas, APAC. Sovereign jurisdictions pin residency; others fall
        // back to the regional data plane.
        yield return Pack("GH", "Ghana",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "rgd-registration", "tin", "proof-of-address" });
        yield return Pack("TZ", "Tanzania",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "brela-registration", "tin", "proof-of-address" });
        yield return Pack("UG", "Uganda",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "ursb-registration", "tin", "proof-of-address" });
        yield return Pack("RW", "Rwanda",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "rdb-registration", "tin", "proof-of-address" });
        yield return Pack("BW", "Botswana",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "cipa-registration", "tin", "proof-of-address" });
        yield return Pack("NA", "Namibia",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "bipa-registration", "tin", "proof-of-address" });
        yield return Pack("ZM", "Zambia",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "pacra-registration", "tpin", "proof-of-address" });
        yield return Pack("ZW", "Zimbabwe",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "companies-registry", "tin", "proof-of-address" });
        yield return Pack("MZ", "Mozambique",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "commercial-registry", "nuit", "proof-of-address" });
        yield return Pack("EG", "Egypt",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "gafi-registration", "tax-card", "proof-of-address" });
        yield return Pack("MA", "Morocco",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "ompic-registration", "if-number", "proof-of-address" });
        yield return Pack("CI", "Côte d'Ivoire",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "rccm", "ncc", "proof-of-address" });
        yield return Pack("SN", "Senegal",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "rccm", "ninea", "proof-of-address" });
        yield return Pack("ET", "Ethiopia",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "trade-licence", "tin", "proof-of-address" });
        yield return Pack("MU", "Mauritius",
            new { residency = "africa", sovereign = true }, new { years = 7 },
            new[] { "brn", "tan", "ubo-declaration" });
        yield return Pack("SA", "Saudi Arabia",
            new { residency = "gcc", sovereign = true }, new { years = 10 },
            new[] { "commercial-registration", "vat", "zakat-cert" });
        yield return Pack("QA", "Qatar",
            new { residency = "gcc", sovereign = true }, new { years = 10 },
            new[] { "commercial-registration", "establishment-card" });
        yield return Pack("BH", "Bahrain",
            new { residency = "gcc", sovereign = true }, new { years = 10 },
            new[] { "commercial-registration", "cpr" });
        yield return Pack("DE", "Germany",
            new { residency = "eu", gdpr = true }, new { years = 10 },
            new[] { "handelsregister", "steuernummer", "ubo-declaration", "gdpr-dpa" });
        yield return Pack("FR", "France",
            new { residency = "eu", gdpr = true }, new { years = 10 },
            new[] { "siren", "siret", "ubo-declaration", "gdpr-dpa" });
        yield return Pack("NL", "Netherlands",
            new { residency = "eu", gdpr = true }, new { years = 10 },
            new[] { "kvk", "btw", "ubo-declaration", "gdpr-dpa" });
        yield return Pack("CH", "Switzerland",
            new { residency = "switzerland", sovereign = true }, new { years = 10 },
            new[] { "uid", "vat", "ubo-declaration" });
        yield return Pack("US", "United States",
            new { residency = "us", sovereign = true }, new { years = 7 },
            new[] { "ein", "state-incorporation", "w9", "finCEN-boi" });
        yield return Pack("CA", "Canada",
            new { residency = "canada", sovereign = true }, new { years = 7 },
            new[] { "bn", "neqc-or-articles", "ubo-declaration" });
        yield return Pack("BR", "Brazil",
            new { residency = "brazil", sovereign = true }, new { years = 7 },
            new[] { "cnpj", "state-registration", "ubo-declaration" });
        yield return Pack("MX", "Mexico",
            new { residency = "mexico", sovereign = true }, new { years = 7 },
            new[] { "rfc", "acta-constitutiva", "proof-of-address" });
        yield return Pack("SG", "Singapore",
            new { residency = "apac", sovereign = true }, new { years = 7 },
            new[] { "uen", "acra-profile", "ubo-declaration" });
        yield return Pack("HK", "Hong Kong",
            new { residency = "apac", sovereign = true }, new { years = 7 },
            new[] { "cr-number", "brn", "ubo-declaration" });
        yield return Pack("IN", "India",
            new { residency = "apac", sovereign = true }, new { years = 8 },
            new[] { "cin", "gstin", "pan", "ubo-declaration" });
        yield return Pack("JP", "Japan",
            new { residency = "apac", sovereign = true }, new { years = 7 },
            new[] { "corporate-number", "houjin-bangou" });
        yield return Pack("AU", "Australia",
            new { residency = "apac", sovereign = true }, new { years = 7 },
            new[] { "abn", "acn", "ubo-declaration" });

        yield return Pack("GLOBAL", "Global / Unspecified",
            new { residency = "any", sovereign = false }, new { years = 7 },
            new[] { "registration", "proof-of-address" });
    }

    // ---------- POLICY PACK (§31) ----------
    public static IEnumerable<PolicyEntity> Policies()
    {
        PolicyEntity Pol(string key, string name, string phase, object rule, string decision, string reason, string severity = "high")
            => new()
            {
                PolicyKey = key, Name = name, Phase = phase,
                RuleJson = J(new { all = rule }), Decision = decision,
                Reason = reason, Severity = severity
            };

        yield return Pol("sovereign-dedicated-mssql", "Sovereign workloads require dedicated MSSQL", "dsm",
            new object[]
            {
                new { path = "kind", op = "in", value = new[] { "COUNTRY", "KINGDOM", "REGULATOR" } },
                new { path = "databases.topology", op = "neq", value = "dedicated" }
            }, "REQUIRE_REMEDIATION",
            "Sovereign workload must run on dedicated MSSQL isolation (§4).");

        yield return Pol("central-bank-dedicated-mssql", "Central banks require dedicated MSSQL", "dsm",
            new object[]
            {
                new { path = "subtype", op = "in", value = new[] { "central-bank", "reserve-bank", "monetary-authority" } },
                new { path = "databases.topology", op = "neq", value = "dedicated" }
            }, "REQUIRE_REMEDIATION",
            "Central-bank workloads must run on dedicated MSSQL isolation (§4, §31).");

        yield return Pol("production-bank-dual-approval", "Production banks require dual approval", "plan",
            new object[]
            {
                new { path = "kind", op = "eq", value = "BANK" }
            }, "REQUIRE_APPROVAL",
            "Bank production provisioning requires the full approval chain (§33).");

        yield return Pol("payments-require-audit", "Payments capability requires audit fabric", "dsm",
            new object[]
            {
                new { path = "capabilities", op = "contains", value = "payments" }
            }, "REQUIRE_APPROVAL",
            "Payments workloads require audit coverage verified at DSM approval (§31).");

        yield return Pol("privileged-user-mfa", "Privileged users require MFA", "template",
            new object[]
            {
                new { path = "kind", op = "eq", value = "USER" },
                new { path = "riskTier", op = "in", value = new[] { "HIGH", "CRITICAL" } }
            }, "REQUIRE_APPROVAL",
            "Privileged user onboarding requires MFA + PAM attestation before activation.");

        yield return Pol("production-change-approved-dsm", "Production changes require an approved DSM", "change",
            new object[]
            {
                new { path = "environment", op = "eq", value = "production" }
            }, "REQUIRE_APPROVAL",
            "No ad hoc production mutation — DSM vNext + approval is mandatory (§40).");
    }
}
