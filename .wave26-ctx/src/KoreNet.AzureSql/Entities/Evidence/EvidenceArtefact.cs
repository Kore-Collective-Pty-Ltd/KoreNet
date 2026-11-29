namespace KoreNet.AzureSql.Entities.Evidence;

/// <summary>
/// An artefact offered as evidence, carrying where it came from.
/// </summary>
/// <remarks>
/// §16.1(3): uncorroborated records retain their provenance and may not
/// contribute to a reported balance, regulatory total, settlement proof or
/// certification. <see cref="SupportsExternalAssertion"/> is constrained so it
/// can only be true for an externally originated artefact carrying a reference
/// the external party assigned — it cannot be set by assertion.
/// </remarks>
public sealed class EvidenceArtefact
{
    public long ArtefactPk { get; set; }

    /// <summary>camt.053, camt.054, pacs.002, MT940, statement, attestation…</summary>
    public string ArtefactType { get; set; } = null!;

    /// <summary>One of <see cref="EvidenceProvenance"/>. Never null.</summary>
    public string Provenance { get; set; } = null!;

    /// <summary>SHA-256 of the bytes this artefact was parsed from.</summary>
    public string SourceSha256 { get; set; } = null!;

    public string? SourceFileName { get; set; }
    public string SourceChannel { get; set; } = null!;

    /// <summary>Assigned by the bank. Null until the bank supplies it.</summary>
    public string? BankReference { get; set; }

    /// <summary>Assigned by a rail, scheme or PSP. Null until supplied.</summary>
    public string? ProviderReference { get; set; }

    /// <summary>
    /// Whether this artefact may corroborate an external bank posting. Enforced
    /// by constraint, not by the caller.
    /// </summary>
    public bool SupportsExternalAssertion { get; set; }

    public string? Uetr { get; set; }
    public string CorrelationId { get; set; } = null!;
    public string ReportingState { get; set; } = Evidence.ReportingState.ResourceDiscovered;

    public DateTimeOffset? OriginatedAt { get; set; }
    public DateTimeOffset ReceivedAt { get; set; }
    public string? Detail { get; set; }
}
