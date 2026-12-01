namespace KoreNet.Qgm.Domain;

/// <summary>
/// Spec §6 — a single step in a record's transformation history.
/// Append-only: entries are never removed or rewritten.
/// </summary>
public sealed record GenesisTransformation
{
    public required string TransformedBy { get; init; }
    public required string Policy { get; init; }
    public required DateTimeOffset At { get; init; }
    public required string ResultingHash { get; init; }
    public string? Description { get; init; }
}

/// <summary>
/// Spec §6 — the provenance record for a significant piece of data. Answers where a
/// record originated, who created it, when, under which authority and mandate, in
/// which system, what transformations it underwent, and what its original and
/// current hashes are. Genesis history is append-only.
/// </summary>
public sealed record GenesisRecord
{
    public required string GenesisId { get; init; }
    public required string KoreId { get; init; }
    public required string SourceAuthority { get; init; }
    public required string SourceInstitution { get; init; }
    public required string SourceSystem { get; init; }
    public required DateTimeOffset CreatedAt { get; init; }
    public required string CreatedBy { get; init; }
    public required string OriginalHash { get; init; }
    public required string CurrentHash { get; init; }
    public IReadOnlyList<GenesisTransformation> TransformationChain { get; init; } =
        Array.Empty<GenesisTransformation>();
    public string? TrustAnchorId { get; init; }
    public string? MandateId { get; init; }
    public string? Jurisdiction { get; init; }
    public string? Classification { get; init; }
    public string? RetentionPolicy { get; init; }
    public IReadOnlyList<string> EvidenceReferences { get; init; } = Array.Empty<string>();
}
