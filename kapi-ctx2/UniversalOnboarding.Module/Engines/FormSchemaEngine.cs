using System.Text.Json.Nodes;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Configuration-as-Data form-schema engine (§54). ONE structured field model
/// per onboarding kind drives the portal renderer, backend payload validation
/// and the test-suite — a single source of truth with no parallel UI-only
/// models. Pure: no I/O, no DI, deterministic.
/// </summary>
public static class FormSchemaEngine
{
    public const string Version = "1";

    /// <summary>Field types understood by renderers and the validator.</summary>
    public static class FieldTypes
    {
        public const string String = "string";
        public const string Text = "text";
        public const string Number = "number";
        public const string Boolean = "boolean";
        public const string Select = "select";
        public const string Multiselect = "multiselect";
        public const string Date = "date";
        public const string Currency = "currency";
        public const string Identifier = "identifier";
    }

    /// <summary>Numeric/length bounds + regex pattern declared on a field.</summary>
    public sealed record FieldValidation(double? Min = null, double? Max = null, string? Pattern = null);

    /// <summary>Conditional visibility: field renders/is required only when payload[field] equals the given value.</summary>
    public sealed record VisibleWhen(string Field, JsonNode? EqualsValue);

    /// <summary>One form field: JSON-Schema fragment (type/enum/pattern/min-max) + UI hints in one record.</summary>
    public sealed record FormField(
        string Key, string Label, string Type, bool Required, string Help,
        IReadOnlyList<string>? Options, FieldValidation? Validation,
        VisibleWhen? VisibleWhen, bool Repeatable);

    /// <summary>A titled, ordered group of fields (a form step or card).</summary>
    public sealed record FormSection(string Key, string Title, int Order, IReadOnlyList<FormField> Fields);

    /// <summary>
    /// Full schema for one kind. RequiredGroups are "at least one of" field sets
    /// (e.g. BENEFICIARY requires iban|account AND bic|wallet).
    /// </summary>
    public sealed record FormSchema(
        OnboardingKind Kind,
        IReadOnlyList<FormSection> Sections,
        IReadOnlyList<IReadOnlyList<string>> RequiredGroups);

    // ---------- shared option sets / patterns ----------
    private static readonly string[] IsoCurrencies =
        { "USD", "EUR", "GBP", "ZAR", "KES", "NGN", "GHS", "AED", "CNY", "JPY", "CHF", "XOF", "XAF", "BTC", "ETH", "USDC" };
    private static readonly string[] Regions =
        { "eu-west", "eu-north", "uk-south", "west-europe", "south-africa-north", "east-us", "west-us", "uaenorth" };

    private const string IbanPattern = @"^[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}$";
    private const string BicPattern = @"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$";
    private const string LeiPattern = @"^[A-Z0-9]{20}$";
    private const string Iso2Pattern = @"^[A-Z]{2}$";
    private const string Iso3Pattern = @"^[A-Z]{3}$";
    private const string EmailPattern = @"^[^@\s]+@[^@\s]+\.[^@\s]+$";

    // ---------- builder helpers ----------
    private static FormField F(string key, string label, string type,
        bool required = false, string help = "", string[]? options = null,
        FieldValidation? v = null, VisibleWhen? when = null, bool repeatable = false)
        => new(key, label, type, required, help, options, v, when, repeatable);

    private static FieldValidation V(double? min = null, double? max = null, string? pattern = null)
        => new(min, max, pattern);

    private static VisibleWhen When(string field, object? equals)
        => new(field, equals is null ? null : JsonValue.Create(equals));

    private static FormSection S(string key, string title, int order, params FormField[] fields)
        => new(key, title, order, fields);

    // ---------- the catalogue (single source of truth) ----------
    public static readonly IReadOnlyDictionary<OnboardingKind, FormSchema> Schemas = Build();

    public static bool TryParseKind(string kind, out OnboardingKind parsed)
        => Enum.TryParse((kind ?? string.Empty).Trim(), ignoreCase: true, out parsed)
           && Schemas.ContainsKey(parsed);

    public static bool TryGet(string kind, out FormSchema schema)
    {
        if (TryParseKind(kind, out var k)) return Schemas.TryGetValue(k, out schema!);
        schema = null!;
        return false;
    }

    /// <summary>
    /// Flattened field map for a kind — the SAME model the portal renders from
    /// is the map backend validation runs against.
    /// </summary>
    public static IReadOnlyDictionary<string, FormField> ValidationFromSchema(OnboardingKind kind)
        => Schemas.TryGetValue(kind, out var s)
            ? s.Sections.SelectMany(x => x.Fields)
                .ToDictionary(f => f.Key, f => f, StringComparer.OrdinalIgnoreCase)
            : new Dictionary<string, FormField>();

    private static Dictionary<OnboardingKind, FormSchema> Build() => new()
    {
        // ---------- USER (§21) ----------
        [OnboardingKind.USER] = new FormSchema(OnboardingKind.USER,
            new List<FormSection>
            {
                S("identity", "Identity", 1,
                    F("userType", "User type", FieldTypes.Select, required: true,
                        help: "Classification of the account being onboarded.",
                        options: new[] { "employee", "contractor", "service_account", "customer", "partner", "admin", "auditor" }),
                    F("displayName", "Display name", FieldTypes.String, required: true,
                        help: "Full name shown across KoreNet surfaces.", v: V(min: 2, max: 128)),
                    F("upn", "User principal name", FieldTypes.Identifier, required: true,
                        help: "user@domain identity used for KoreID issuance.", v: V(pattern: EmailPattern)),
                    F("employeeId", "Employee / HR identifier", FieldTypes.Identifier,
                        help: "HR-system or payroll identifier, when applicable.")),
                S("access", "Access", 2,
                    F("roles", "Roles", FieldTypes.Multiselect, required: true,
                        help: "RBAC roles granted at activation.",
                        options: new[] { "tenant_admin", "admin", "operator", "approver", "treasury_officer", "compliance_officer", "auditor", "viewer" }),
                    F("groups", "Groups", FieldTypes.String, repeatable: true,
                        help: "Directory/AD groups to join."),
                    F("mfa", "MFA method", FieldTypes.Select, required: true,
                        help: "Second-factor requirement for this identity.",
                        options: new[] { "totp", "passkey", "hardware_key", "fido2", "exempt" }),
                    F("privilegedAccess", "Privileged access", FieldTypes.Boolean, required: true,
                        help: "Marks the account for privileged-access workflow + dual approval.")),
                S("authority", "Authority", 3,
                    F("signingAuthority", "Signing authority", FieldTypes.Boolean,
                        help: "May sign payment/settlement instructions."),
                    F("approvalAuthority", "Approval authority", FieldTypes.Boolean,
                        help: "May approve onboarding, payment or change workflows."),
                    F("transactionLimit", "Transaction limit", FieldTypes.Currency,
                        help: "Maximum value the user may sign per transaction.",
                        v: V(min: 0), when: When("signingAuthority", true)))
            },
            Array.Empty<IReadOnlyList<string>>()),

        // ---------- TENANT (§15 — stages mapped to sections) ----------
        [OnboardingKind.TENANT] = new FormSchema(OnboardingKind.TENANT,
            new List<FormSection>
            {
                S("profile", "Stage 1 · Organisation profile", 1,
                    F("organisationType", "Organisation type", FieldTypes.Select, required: true,
                        options: new[] { "enterprise", "government", "startup", "nonprofit", "financial_institution", "sme" }),
                    F("industry", "Industry", FieldTypes.Select, required: true,
                        options: new[] { "banking", "retail", "manufacturing", "technology", "health", "education", "government", "energy", "other" }),
                    F("organisationSize", "Organisation size", FieldTypes.Select,
                        options: new[] { "1-10", "11-50", "51-200", "201-1000", "1001-5000", "5000+" }),
                    F("website", "Website", FieldTypes.String,
                        help: "Corporate site, used for domain verification.")),
                S("deployment", "Stage 2 · Deployment model", 2,
                    F("deploymentModel", "MSSQL topology", FieldTypes.Select, required: true,
                        help: "Database isolation target resolved into the DSM.",
                        options: new[] { "shared", "tenant_schema", "database_per_tenant", "dedicated" }),
                    F("regions", "Regions", FieldTypes.Multiselect, required: true,
                        help: "Azure regions the tenant may deploy to.", options: Regions),
                    F("dataResidency", "Data residency", FieldTypes.String, required: true,
                        help: "Residency commitment (e.g. ZA, EU, UK).", v: V(min: 2, max: 32))),
                S("contacts", "Stage 3 · Contacts", 3,
                    F("adminName", "Tenant admin name", FieldTypes.String, required: true),
                    F("adminEmail", "Tenant admin email", FieldTypes.Identifier, required: true,
                        v: V(pattern: EmailPattern)),
                    F("technicalContactEmail", "Technical contact", FieldTypes.Identifier,
                        v: V(pattern: EmailPattern)),
                    F("billingContactEmail", "Billing contact", FieldTypes.Identifier,
                        v: V(pattern: EmailPattern))),
                S("compliance", "Stage 4 · Compliance", 4,
                    F("complianceFrameworks", "Compliance frameworks", FieldTypes.Multiselect,
                        options: new[] { "iso27001", "soc2", "pci_dss", "gdpr", "popia", "hipaa" }),
                    F("riskTier", "Risk tier", FieldTypes.Select,
                        options: new[] { "LOW", "MEDIUM", "HIGH", "CRITICAL" }),
                    F("notes", "Notes", FieldTypes.Text,
                        help: "Free-form context for the onboarding team.", v: V(max: 4000)))
            },
            Array.Empty<IReadOnlyList<string>>()),

        // ---------- KINGDOM (§17) ----------
        [OnboardingKind.KINGDOM] = new FormSchema(OnboardingKind.KINGDOM,
            new List<FormSection>
            {
                S("identity", "Realm identity", 1,
                    F("monarchName", "Reigning monarch", FieldTypes.String, required: true,
                        help: "Name and regnal title.", v: V(min: 2, max: 256)),
                    F("royalHouse", "Royal house", FieldTypes.String, required: true),
                    F("successionType", "Succession model", FieldTypes.Select, required: true,
                        options: new[] { "hereditary", "elective", "absolute", "constitutional" }),
                    F("capitalCity", "Capital city", FieldTypes.String, required: true)),
                S("governance", "Governance", 2,
                    F("territories", "Territories", FieldTypes.String, repeatable: true,
                        help: "Provinces, protectorates or dominions of the realm."),
                    F("royalTreasuryOffice", "Royal treasury office", FieldTypes.String, required: true,
                        help: "Office administering the royal exchequer."),
                    F("nationalCurrency", "National currency", FieldTypes.Select, options: IsoCurrencies),
                    F("crownCorporations", "Crown corporations", FieldTypes.String, repeatable: true)),
                S("contact", "Contact", 3,
                    F("privyCouncilEmail", "Privy council contact", FieldTypes.Identifier,
                        help: "Official channel for sovereign correspondence.", v: V(pattern: EmailPattern)))
            },
            Array.Empty<IReadOnlyList<string>>()),

        // ---------- COUNTRY (§16) ----------
        [OnboardingKind.COUNTRY] = new FormSchema(OnboardingKind.COUNTRY,
            new List<FormSection>
            {
                S("identity", "State identity", 1,
                    F("iso2", "ISO 3166-1 alpha-2", FieldTypes.Identifier, required: true,
                        v: V(pattern: Iso2Pattern)),
                    F("iso3", "ISO 3166-1 alpha-3", FieldTypes.Identifier,
                        v: V(pattern: Iso3Pattern)),
                    F("officialName", "Official state name", FieldTypes.String, required: true,
                        v: V(min: 2, max: 256)),
                    F("governmentType", "Government type", FieldTypes.Select, required: true,
                        options: new[] { "republic", "constitutional_monarchy", "monarchy", "federation", "kingdom", "commonwealth", "other" }),
                    F("capital", "Capital city", FieldTypes.String, required: true)),
                S("finance", "Finance & administration", 2,
                    F("currency", "National currency", FieldTypes.Select, required: true, options: IsoCurrencies),
                    F("centralBank", "Central bank", FieldTypes.String, required: true),
                    F("financialRegulator", "Financial regulator", FieldTypes.String, required: true),
                    F("sovereignWealthFund", "Sovereign wealth fund", FieldTypes.Boolean,
                        help: "Whether a state investment fund must be onboarded alongside."),
                    F("population", "Population", FieldTypes.Number, v: V(min: 0)),
                    F("ministries", "Ministries", FieldTypes.String, repeatable: true,
                        help: "Ministries to onboard as entities."))
            },
            Array.Empty<IReadOnlyList<string>>()),

        // ---------- BANK (§18) ----------
        [OnboardingKind.BANK] = new FormSchema(OnboardingKind.BANK,
            new List<FormSection>
            {
                S("identity", "Institution identity", 1,
                    F("bankType", "Bank type", FieldTypes.Select, required: true,
                        options: new[] { "commercial_bank", "central_bank", "digital_bank", "investment_bank", "development_bank", "microfinance", "building_society" }),
                    F("licence", "Banking licence number", FieldTypes.Identifier, required: true,
                        help: "Licence issued by the primary regulator.", v: V(min: 3, max: 64)),
                    F("regulator", "Primary regulator", FieldTypes.String, required: true,
                        help: "Regulator name or registry key."),
                    F("incorporationJurisdiction", "Incorporation jurisdiction", FieldTypes.Identifier,
                        required: true, v: V(pattern: Iso2Pattern))),
                S("identifiers", "Market identifiers", 2,
                    F("bic", "BIC / SWIFT code", FieldTypes.Identifier, required: true,
                        v: V(pattern: BicPattern)),
                    F("lei", "Legal entity identifier", FieldTypes.Identifier,
                        v: V(pattern: LeiPattern)),
                    F("clearingIds", "Clearing identifiers", FieldTypes.Identifier, repeatable: true,
                        help: "Sort codes, CHIPS UID, national clearing IDs.")),
                S("market", "Market infrastructure", 3,
                    F("rtgsMemberships", "RTGS memberships", FieldTypes.Multiselect,
                        options: new[] { "target2", "fedwire", "chaps", "samos", "kepss", "papss", "lynx", "tips" }),
                    F("correspondents", "Correspondent banks", FieldTypes.Identifier, repeatable: true,
                        help: "BICs of correspondent relationships.", v: V(pattern: BicPattern)),
                    F("nostro", "Nostro accounts", FieldTypes.Identifier, repeatable: true,
                        help: "Nostro account references held abroad."),
                    F("vostro", "Vostro accounts", FieldTypes.Identifier, repeatable: true,
                        help: "Vostro accounts held for foreign banks.")),
                S("footprint", "Footprint", 4,
                    F("branches", "Branch codes", FieldTypes.String, repeatable: true),
                    F("currencies", "Operating currencies", FieldTypes.Multiselect, required: true,
                        options: IsoCurrencies),
                    F("products", "Product lines", FieldTypes.Multiselect,
                        options: new[] { "payments", "deposits", "lending", "trade_finance", "treasury", "custody", "digital_assets", "cards", "fx" })),
                S("contact", "Contacts", 5,
                    F("contacts", "Contact emails", FieldTypes.Identifier, repeatable: true,
                        v: V(pattern: EmailPattern)))
            },
            Array.Empty<IReadOnlyList<string>>()),

        // ---------- VENDOR (§19 — full KYV field list) ----------
        [OnboardingKind.VENDOR] = new FormSchema(OnboardingKind.VENDOR,
            new List<FormSection>
            {
                S("identity", "Vendor identity", 1,
                    F("legalName", "Legal name", FieldTypes.String, required: true, v: V(min: 2, max: 256)),
                    F("tradingName", "Trading name", FieldTypes.String, v: V(max: 256)),
                    F("registrationNumber", "Registration number", FieldTypes.Identifier, required: true,
                        v: V(min: 3, max: 64)),
                    F("taxId", "Tax identifier", FieldTypes.Identifier, v: V(max: 64)),
                    F("jurisdiction", "Incorporation jurisdiction", FieldTypes.Identifier, required: true,
                        v: V(pattern: Iso2Pattern)),
                    F("vendorType", "Vendor type", FieldTypes.Select, required: true,
                        options: new[] { "supplier", "contractor", "consultant", "technology", "logistics", "financial_services", "professional_services", "other" }),
                    F("website", "Website", FieldTypes.String, v: V(max: 256))),
                S("commercial", "Commercial terms", 2,
                    F("category", "Spend category", FieldTypes.Select,
                        options: new[] { "goods", "services", "technology", "facilities", "professional" }),
                    F("tier", "Vendor tier", FieldTypes.Select, required: true,
                        options: new[] { "critical", "strategic", "standard", "tactical" }),
                    F("contractValue", "Contract value", FieldTypes.Currency, v: V(min: 0)),
                    F("paymentTerms", "Payment terms", FieldTypes.Select,
                        options: new[] { "prepaid", "net15", "net30", "net45", "net60", "net90" }),
                    F("contractStart", "Contract start", FieldTypes.Date),
                    F("contractEnd", "Contract end", FieldTypes.Date),
                    F("insuranceExpiry", "Insurance expiry", FieldTypes.Date,
                        help: "Professional-indemnity / liability cover expiry.")),
                S("contacts", "Contacts & banking", 3,
                    F("contactName", "Primary contact", FieldTypes.String, required: true),
                    F("contactEmail", "Contact email", FieldTypes.Identifier, required: true,
                        v: V(pattern: EmailPattern)),
                    F("contactPhone", "Contact phone", FieldTypes.String, v: V(max: 32)),
                    F("address", "Registered address", FieldTypes.Text, v: V(max: 1024)),
                    F("bankAccountIban", "Settlement account IBAN", FieldTypes.Identifier,
                        v: V(pattern: IbanPattern))),
                S("risk", "Third-party risk", 4,
                    F("employeeCount", "Employee count", FieldTypes.Number, v: V(min: 0)),
                    F("scopeOfServices", "Scope of services", FieldTypes.Text, v: V(max: 4000)),
                    F("beneficialOwners", "Beneficial owners", FieldTypes.Identifier, repeatable: true,
                        help: "UBO names or registry identifiers for KYV."),
                    F("sanctionsConsent", "Sanctions-screening consent", FieldTypes.Boolean, required: true,
                        help: "Consent to sanctions/PEP screening of entity and owners."))
            },
            Array.Empty<IReadOnlyList<string>>()),

        // ---------- ENTITY (§20) ----------
        [OnboardingKind.ENTITY] = new FormSchema(OnboardingKind.ENTITY,
            new List<FormSection>
            {
                S("identity", "Entity identity", 1,
                    F("entityType", "Entity type", FieldTypes.Select, required: true,
                        options: new[] { "subsidiary", "spv", "foundation", "trust", "dao", "holding", "operating", "treasury", "project", "nonprofit", "development" }),
                    F("registrationNumber", "Registration number", FieldTypes.Identifier, required: true,
                        v: V(min: 3, max: 64)),
                    F("jurisdiction", "Incorporation jurisdiction", FieldTypes.Identifier, required: true,
                        v: V(pattern: Iso2Pattern)),
                    F("incorporationDate", "Incorporation date", FieldTypes.Date),
                    F("lei", "Legal entity identifier", FieldTypes.Identifier, v: V(pattern: LeiPattern))),
                S("ownership", "Ownership", 2,
                    F("parentEntity", "Parent entity", FieldTypes.Identifier,
                        help: "Onboarding ID or registry key of the parent."),
                    F("ownership", "Ownership entries", FieldTypes.String, repeatable: true,
                        help: "owner-name:percentage entries."),
                    F("ultimateBeneficialOwners", "Ultimate beneficial owners", FieldTypes.Identifier, repeatable: true),
                    F("regulatedActivity", "Regulated activity", FieldTypes.Boolean, required: true),
                    F("regulator", "Regulator", FieldTypes.String,
                        when: When("regulatedActivity", true),
                        help: "Regulator supervising the declared activity.")),
                S("relationships", "Relationships", 3,
                    F("relationships", "Entity relationships", FieldTypes.String, repeatable: true,
                        help: "entity-key:relation entries (e.g. guarantees, shared treasury)."))
            },
            Array.Empty<IReadOnlyList<string>>()),

        // ---------- BENEFICIARY (§22) ----------
        [OnboardingKind.BENEFICIARY] = new FormSchema(OnboardingKind.BENEFICIARY,
            new List<FormSection>
            {
                S("payee", "Payee", 1,
                    F("name", "Beneficiary name", FieldTypes.String, required: true, v: V(min: 2, max: 256)),
                    F("jurisdiction", "Jurisdiction", FieldTypes.Identifier, required: true,
                        v: V(pattern: Iso2Pattern)),
                    F("relationship", "Relationship", FieldTypes.Select,
                        options: new[] { "customer", "supplier", "partner", "subsidiary", "employee", "government", "other" }),
                    F("purpose", "Payment purpose", FieldTypes.Select, required: true,
                        options: new[] { "trade", "payroll", "treasury", "investment", "remittance", "settlement", "other" })),
                S("banking", "Banking details", 2,
                    F("bank", "Receiving bank", FieldTypes.String, required: true),
                    F("branch", "Branch", FieldTypes.String, v: V(max: 128)),
                    F("account", "Account number", FieldTypes.Identifier,
                        help: "Required when no IBAN is provided.", v: V(max: 64)),
                    F("iban", "IBAN", FieldTypes.Identifier,
                        help: "Required when no account number is provided.", v: V(pattern: IbanPattern)),
                    F("bic", "BIC / SWIFT code", FieldTypes.Identifier,
                        help: "Required when no wallet is provided.", v: V(pattern: BicPattern)),
                    F("routing", "Routing / sort code", FieldTypes.Identifier, v: V(max: 32))),
                S("digital", "Digital assets", 3,
                    F("wallet", "Wallet address", FieldTypes.Identifier,
                        help: "Required when no BIC is provided.", v: V(min: 26, max: 128))),
                S("limits", "Limits", 4,
                    F("currency", "Settlement currency", FieldTypes.Select, required: true, options: IsoCurrencies),
                    F("limits", "Per-transaction limit", FieldTypes.Currency, v: V(min: 0)))
            },
            new List<IReadOnlyList<string>>
            {
                new[] { "iban", "account" },   // at least one account identifier
                new[] { "bic", "wallet" }      // at least one reachability identifier
            }),

        // ---------- REGULATOR ----------
        [OnboardingKind.REGULATOR] = new FormSchema(OnboardingKind.REGULATOR,
            new List<FormSection>
            {
                S("identity", "Authority identity", 1,
                    F("regulatorType", "Regulator type", FieldTypes.Select, required: true,
                        options: new[] { "central_bank", "monetary_authority", "banking", "securities", "insurance", "payments", "financial_intelligence", "data_protection", "competition" }),
                    F("jurisdiction", "Jurisdiction", FieldTypes.Identifier, required: true,
                        v: V(pattern: Iso2Pattern)),
                    F("statutoryBasis", "Statutory basis", FieldTypes.String, required: true,
                        help: "Enabling legislation or charter.", v: V(min: 2, max: 256)),
                    F("mandate", "Mandate", FieldTypes.Text, v: V(max: 4000))),
                S("powers", "Supervisory powers", 2,
                    F("supervisoryPowers", "Supervisory powers", FieldTypes.Multiselect, required: true,
                        options: new[] { "licensing", "supervision", "enforcement", "rulemaking", "resolution", "sandbox" }),
                    F("reportingStandards", "Reporting standards", FieldTypes.Multiselect,
                        options: new[] { "basel_iii", "ifrs", "iso20022", "fatf", "iosco", "iais" })),
                S("contact", "Contact", 3,
                    F("officialGazette", "Official gazette", FieldTypes.String,
                        help: "Publication channel for rules and notices."),
                    F("contactEmail", "Official contact", FieldTypes.Identifier, required: true,
                        v: V(pattern: EmailPattern)),
                    F("secureSubmissionEndpoint", "Secure submission endpoint", FieldTypes.Identifier,
                        help: "Regulated-entity filing endpoint.", v: V(max: 512)))
            },
            Array.Empty<IReadOnlyList<string>>()),

        // ---------- KORENATION_ENTITY ----------
        [OnboardingKind.KORENATION_ENTITY] = new FormSchema(OnboardingKind.KORENATION_ENTITY,
            new List<FormSection>
            {
                S("identity", "KoreNation identity", 1,
                    F("entityClass", "Entity class", FieldTypes.Select, required: true,
                        options: new[] { "crown", "sovereign", "royal_house", "ministry", "agency", "province", "nation", "city", "enterprise", "foundation" }),
                    F("charterReference", "Charter reference", FieldTypes.Identifier, required: true,
                        help: "Charter, decree or instrument establishing the entity.", v: V(min: 3, max: 128)),
                    F("jurisdiction", "Jurisdiction", FieldTypes.Identifier, required: true,
                        v: V(pattern: Iso2Pattern))),
                S("authority", "Authority", 2,
                    F("sovereignAuthority", "Sovereign authority", FieldTypes.String, required: true,
                        help: "The authority under which the entity acts."),
                    F("koreNationRank", "KoreNation rank", FieldTypes.Select,
                        options: new[] { "crown", "national", "provincial", "municipal" }),
                    F("governanceModel", "Governance model", FieldTypes.Select,
                        options: new[] { "royal_decreed", "council", "board", "assembly" }),
                    F("parentNation", "Parent nation", FieldTypes.String, v: V(max: 128))),
                S("treasury", "Treasury", 3,
                    F("treasuryLinked", "Treasury-linked", FieldTypes.Boolean, required: true,
                        help: "Whether the entity draws on a KoreNation treasury account."),
                    F("treasuryEntity", "Treasury entity", FieldTypes.Identifier,
                        when: When("treasuryLinked", true),
                        help: "Onboarding ID / registry key of the treasury entity."),
                    F("mandates", "Mandates", FieldTypes.String, repeatable: true,
                        help: "Delegated mandates granted to this entity."))
            },
            Array.Empty<IReadOnlyList<string>>())
    };
}
