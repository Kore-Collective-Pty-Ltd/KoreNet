namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Academy Curriculum Engine (§50) — pure, deterministic mapping from
/// Role + Capability + Module to ordered Kore Academy course keys.
/// No I/O, no state; the same inputs always produce the same curriculum.
/// </summary>
public class AcademyCurriculumEngine
{
    /// <summary>Course catalogue metadata — seeded into registry.training_courses.</summary>
    public record CourseDefinition(string CourseKey, string Title, string Domain, string Level, int DurationMinutes);

    /// <summary>Role → curriculum. Unknown roles fall back to "default".</summary>
    public static readonly IReadOnlyDictionary<string, string[]> RoleCurriculum =
        new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase)
        {
            ["bank_admin"] = new[]
            {
                "koreid-fundamentals", "security-baseline", "banking-operations",
                "iso20022", "operations-runbooks"
            },
            ["treasury_officer"] = new[]
            {
                "treasury-ops", "settlement-flows", "reconciliation"
            },
            ["compliance_officer"] = new[]
            {
                "aml-foundations", "kyb-practice", "sanctions-screening"
            },
            ["admin"] = new[]
            {
                "security-baseline", "platform-operations"
            },
            ["default"] = new[]
            {
                "koreid-fundamentals"
            }
        };

    /// <summary>Capability → extra courses layered onto the role curriculum.</summary>
    public static readonly IReadOnlyDictionary<string, string[]> CapabilityExtras =
        new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase)
        {
            ["payments"] = new[] { "iso20022" },
            ["settlement"] = new[] { "settlement-flows" },
            ["aml"] = new[] { "aml-foundations" },
            ["treasury"] = new[] { "treasury-ops" },
            ["kyc"] = new[] { "kyb-practice" }
        };

    /// <summary>Module → extra courses (module dimension of §50 assignment).</summary>
    public static readonly IReadOnlyDictionary<string, string[]> ModuleExtras =
        new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase)
        {
            ["iso20022-engine"] = new[] { "iso20022" },
            ["payments-module"] = new[] { "iso20022" },
            ["settlement-module"] = new[] { "settlement-flows" },
            ["treasury-module"] = new[] { "treasury-ops" },
            ["reconciliation-engine"] = new[] { "reconciliation" },
            ["aml-engine"] = new[] { "aml-foundations" },
            ["kyc-engine"] = new[] { "kyb-practice" },
            ["sanctions-screening"] = new[] { "sanctions-screening" },
            ["digital-banking-module"] = new[] { "banking-operations" }
        };

    /// <summary>Full course catalogue used by SeedCatalogAsync.</summary>
    public static readonly IReadOnlyList<CourseDefinition> Catalog = new List<CourseDefinition>
    {
        new("koreid-fundamentals", "KoreID Fundamentals", "core", "foundation", 45),
        new("security-baseline", "Security Baseline", "security", "foundation", 60),
        new("platform-operations", "Platform Operations", "operations", "foundation", 60),
        new("banking-operations", "Banking Operations", "banking", "intermediate", 90),
        new("operations-runbooks", "Operations Runbooks", "operations", "intermediate", 60),
        new("iso20022", "ISO 20022 Messaging", "payments", "intermediate", 75),
        new("treasury-ops", "Treasury Operations", "finance", "intermediate", 75),
        new("settlement-flows", "Settlement Flows", "finance", "intermediate", 90),
        new("reconciliation", "Reconciliation Practice", "finance", "intermediate", 60),
        new("aml-foundations", "AML Foundations", "compliance", "foundation", 60),
        new("kyb-practice", "KYB Practice", "compliance", "intermediate", 60),
        new("sanctions-screening", "Sanctions Screening", "compliance", "intermediate", 45)
    };

    /// <summary>
    /// Resolve the ordered, distinct course list for a trainee:
    /// role curriculum first, then capability extras, then module extras.
    /// Unknown/empty roles fall back to the "default" curriculum.
    /// </summary>
    public List<string> ResolveCourses(
        string? role,
        IEnumerable<string>? capabilityKeys = null,
        IEnumerable<string>? moduleKeys = null)
    {
        var ordered = new List<string>();
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        void Add(string course)
        {
            if (seen.Add(course)) ordered.Add(course);
        }

        var key = NormalizeRole(role);
        foreach (var course in RoleCurriculum[key]) Add(course);

        foreach (var cap in capabilityKeys ?? Enumerable.Empty<string>())
            if (CapabilityExtras.TryGetValue(cap.Trim(), out var extras))
                foreach (var course in extras) Add(course);

        foreach (var mod in moduleKeys ?? Enumerable.Empty<string>())
            if (ModuleExtras.TryGetValue(mod.Trim(), out var extras))
                foreach (var course in extras) Add(course);

        return ordered;
    }

    /// <summary>Normalise a role claim to a curriculum key (bank_admin | treasury_officer | …).</summary>
    public static string NormalizeRole(string? role)
    {
        var key = (role ?? string.Empty).Trim().ToLowerInvariant()
            .Replace(' ', '_').Replace('-', '_');
        return key switch
        {
            "bankadmin" or "bank_administrator" or "banking_admin" => "bank_admin",
            "treasury" or "treasury_admin" or "treasuryofficer" => "treasury_officer",
            "compliance" or "complianceadmin" or "compliance_officer" => "compliance_officer",
            "administrator" or "tenant_admin" or "superadmin" => "admin",
            _ => RoleCurriculum.ContainsKey(key) ? key : "default"
        };
    }
}
