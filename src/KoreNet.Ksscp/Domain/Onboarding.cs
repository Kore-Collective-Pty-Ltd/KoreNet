namespace KoreNet.Ksscp.Domain;

/// <summary>Spec §32 — everything a bank node bootstrap requires before activation.</summary>
public sealed record BankOnboardingRequest
{
    public required string InstitutionId { get; init; }
    public required string Jurisdiction { get; init; }
    public required string TenantId { get; init; }
    /// <summary>AP / member number issued to the institution.</summary>
    public required string ApNumber { get; init; }
    public required string CertificateThumbprint { get; init; }
    /// <summary>The mandate under which the bank delegates node operations.</summary>
    public required string MandateId { get; init; }
    /// <summary>Explicit bank consent reference (signed consent artifact id).</summary>
    public required string BankConsentReference { get; init; }
    /// <summary>Desired capabilities — granted only as delegated.</summary>
    public IReadOnlySet<string> RequestedCapabilities { get; init; } = new HashSet<string>();
    /// <summary>Edge node this bank node pairs with.</summary>
    public required string EdgeNodeId { get; init; }
    public string? TargetCountryId { get; init; }
}

/// <summary>Result of one bootstrap/whitelist pipeline stage.</summary>
public sealed record PipelineStageResult
{
    public required string Stage { get; init; }
    public required bool Passed { get; init; }
    public string? Detail { get; init; }
}

/// <summary>Spec §31/§32 — the outcome of whitelist automation or bank bootstrap.</summary>
public sealed record OnboardingResult
{
    public required bool Activated { get; init; }
    public required IReadOnlyList<PipelineStageResult> Stages { get; init; }
    public string? NodeId { get; init; }
    public string? PairingId { get; init; }
    /// <summary>The stage at which the pipeline failed closed, if any.</summary>
    public string? FailedAtStage { get; init; }
}
