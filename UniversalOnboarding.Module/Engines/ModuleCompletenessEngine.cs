using System.Text.Json;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Module completeness evaluation (§13) — pure, deterministic, no I/O.
/// Measures a <see cref="ModuleCatalogEntity"/> against the §13 registry spec:
/// every required metadata field must be populated before the module may serve
/// production resolutions. Gaps feed <c>missing_fields_json</c> on enrichment
/// queue items; the score feeds dashboards and the scan audit.
/// </summary>
public static class ModuleCompletenessEngine
{
    /// <summary>§13 required-field keys, in stable report order.</summary>
    public static readonly string[] RequiredFields =
    {
        "description", "owner", "version", "mssqlRequirements", "dependencies",
        "apis", "roles", "jurisdiction", "entityTypes", "securityLevel",
        "complianceRequirements", "training", "productionStatus"
    };

    /// <summary>Field keys that are empty, undeclared or malformed on the entity.</summary>
    public static List<string> MissingFields(ModuleCatalogEntity module)
    {
        var missing = new List<string>();

        if (string.IsNullOrWhiteSpace(module.Description)) missing.Add("description");
        if (string.IsNullOrWhiteSpace(module.Owner)) missing.Add("owner");
        if (string.IsNullOrWhiteSpace(module.Version)) missing.Add("version");

        // requires_mssql is the declaration; when set, infrastructure_json must
        // enumerate the actual MSSQL requirements (edition, sizing, topology).
        if (module.RequiresMssql && !IsNonEmptyJsonArray(module.InfrastructureJson))
            missing.Add("mssqlRequirements");

        // Dependencies may legitimately be empty, but they must be DECLARED —
        // a missing or malformed JSON array means the field was never filled in.
        if (!IsJsonArray(module.DependenciesJson)) missing.Add("dependencies");

        if (!IsNonEmptyJsonArray(module.ApisJson)) missing.Add("apis");
        if (!IsNonEmptyJsonArray(module.RolesJson)) missing.Add("roles");
        if (!IsNonEmptyJsonArray(module.JurisdictionsJson)) missing.Add("jurisdiction");
        if (!IsNonEmptyJsonArray(module.EntityKindsJson)) missing.Add("entityTypes");

        if (string.IsNullOrWhiteSpace(module.SecurityLevel)) missing.Add("securityLevel");

        if (!IsNonEmptyJsonArray(module.ComplianceJson)) missing.Add("complianceRequirements");
        if (!IsNonEmptyJsonArray(module.TrainingJson)) missing.Add("training");

        // 'enrichment_queue' is the absence of a production declaration — the
        // module has not been cleared for production resolutions.
        if (string.IsNullOrWhiteSpace(module.ProductionStatus)
            || module.ProductionStatus == "enrichment_queue")
            missing.Add("productionStatus");

        return missing;
    }

    /// <summary>0–100 completeness score: share of §13 required fields populated.</summary>
    public static int CompletenessScore(ModuleCatalogEntity module)
        => (int)Math.Round(
            100.0 * (RequiredFields.Length - MissingFields(module).Count) / RequiredFields.Length);

    /// <summary>True only when every §13 required field is populated.</summary>
    public static bool IsComplete(ModuleCatalogEntity module)
        => MissingFields(module).Count == 0;

    /// <summary>JSON parses successfully and the root is an array (empty counts as declared).</summary>
    private static bool IsJsonArray(string? json)
    {
        if (string.IsNullOrWhiteSpace(json)) return false;
        try
        {
            using var doc = JsonDocument.Parse(json);
            return doc.RootElement.ValueKind == JsonValueKind.Array;
        }
        catch (JsonException) { return false; }
    }

    /// <summary>JSON parses to an array with at least one element.</summary>
    private static bool IsNonEmptyJsonArray(string? json)
    {
        if (string.IsNullOrWhiteSpace(json)) return false;
        try
        {
            using var doc = JsonDocument.Parse(json);
            return doc.RootElement.ValueKind == JsonValueKind.Array
                && doc.RootElement.GetArrayLength() > 0;
        }
        catch (JsonException) { return false; }
    }
}
