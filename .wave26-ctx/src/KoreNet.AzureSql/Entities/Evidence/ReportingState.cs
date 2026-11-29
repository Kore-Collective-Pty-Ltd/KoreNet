namespace KoreNet.AzureSql.Entities.Evidence;

/// <summary>
/// The six reporting states (§20.1). Deliberately not collapsible.
/// </summary>
/// <remarks>
/// Collapsing these is the reporting failure that produced §0.12, where a
/// readiness layer reported 99.81% "Passed" from checks that could not fail.
/// <c>CODE_DEFINED</c> is not <c>RESOURCE_PROVISIONED</c>; <c>RESOURCE_HEALTHY</c>
/// is not <c>RESOURCE_CERTIFIED</c>.
/// </remarks>
public static class ReportingState
{
    /// <summary>Artifact exists in the repository. Never implies deployment.</summary>
    public const string CodeDefined = "CODE_DEFINED";

    /// <summary>Found in the estate; configuration not asserted.</summary>
    public const string ResourceDiscovered = "RESOURCE_DISCOVERED";

    /// <summary>Exists in Azure or AKS; health not asserted.</summary>
    public const string ResourceProvisioned = "RESOURCE_PROVISIONED";

    /// <summary>Provisioned and passing its own probes.</summary>
    public const string ResourceHealthy = "RESOURCE_HEALTHY";

    /// <summary>Healthy and certified from evidence (§17).</summary>
    public const string ResourceCertified = "RESOURCE_CERTIFIED";

    /// <summary>Cannot proceed; the dependency is named, with an owner.</summary>
    public const string BlockedByExternalDependency = "BLOCKED_BY_EXTERNAL_DEPENDENCY";

    public static readonly IReadOnlyList<string> All =
    [
        CodeDefined, ResourceDiscovered, ResourceProvisioned,
        ResourceHealthy, ResourceCertified, BlockedByExternalDependency,
    ];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}

/// <summary>Where an evidence artefact came from. Non-nullable by design (§16.1).</summary>
public static class EvidenceProvenance
{
    /// <summary>Originated at the bank — camt.053, camt.054, pacs.002, statement file.</summary>
    public const string ExternalBank = "EXTERNAL_BANK";

    /// <summary>Originated at a rail, scheme or PSP.</summary>
    public const string ExternalProvider = "EXTERNAL_PROVIDER";

    /// <summary>KoreNet produced it. Never proves external posting.</summary>
    public const string InternalGenerated = "INTERNAL_GENERATED";

    /// <summary>Computed from other records. Inherits the weakest input's standing.</summary>
    public const string Derived = "DERIVED";

    public static readonly IReadOnlyList<string> All =
        [ExternalBank, ExternalProvider, InternalGenerated, Derived];

    /// <summary>The only provenances that can corroborate an external bank posting.</summary>
    public static readonly IReadOnlyList<string> External = [ExternalBank, ExternalProvider];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));

    public static string SqlExternalList() => string.Join(",", External.Select(s => $"'{s}'"));
}
