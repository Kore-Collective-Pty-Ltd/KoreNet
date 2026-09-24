using System.ComponentModel.DataAnnotations;

namespace SovereignGlobal.Module.Models;

/// <summary>UN Resolution registration — sovereign nation alignment with international law.</summary>
public sealed record UnResolution
{
    [Required] public string ResolutionId { get; init; } = string.Empty;
    [Required] public string ResolutionNumber { get; init; } = string.Empty;
    [Required] public string Title { get; init; } = string.Empty;
    [Required] public string Body { get; init; } = string.Empty; // UNGA, UNSC, UNHRC, ILO
    [Required] public string Subject { get; init; } = string.Empty;
    public IReadOnlyList<string> SupportingNations { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> AbstainedNations { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> OpposingNations { get; init; } = Array.Empty<string>();
    public string Status { get; init; } = "FILED"; // FILED, ADOPTED, REJECTED, VETOED
    public string KoreNetAlignment { get; init; } = "REVIEW_PENDING";
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset FiledAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? AdoptedAt { get; init; }
}

/// <summary>IMF debt record — sovereign debt profiling and restructuring tracking.</summary>
public sealed record ImfDebtRecord
{
    [Required] public string RecordId { get; init; } = string.Empty;
    [Required] public string MemberNationCode { get; init; } = string.Empty;
    [Required, Range(0, double.MaxValue)] public decimal OutstandingDebt { get; init; }
    [Required] public string Currency { get; init; } = string.Empty;
    public string DebtClassification { get; init; } = string.Empty; // SDRS, STANDBY, EFF, ECF
    public decimal? QuotaShare { get; init; }
    public string Status { get; init; } = "CURRENT"; // CURRENT, ARREARS, RESTRUCTURING
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset AsAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>BIS regulatory alignment — Basel III/IV, CPMI, IAIS compliance status.</summary>
public sealed record BisAlignment
{
    [Required] public string AlignmentId { get; init; } = string.Empty;
    [Required] public string NationCode { get; init; } = string.Empty;
    [Required] public string Framework { get; init; } = string.Empty; // BASEL_III, BASEL_IV, CPMI_PFMI, IAIS
    public decimal CapitalAdequacyRatio { get; init; }
    public decimal LiquidityCoverageRatio { get; init; }
    public decimal NetStableFundingRatio { get; init; }
    public string ComplianceStatus { get; init; } = "UNDER_REVIEW";
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset AssessedAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>Central bank interoperability request — real-time gross settlement (RTGS) linkage.</summary>
public sealed record CentralBankInteropRequest
{
    [Required] public string InteropId { get; init; } = string.Empty;
    [Required] public string OriginatingNationCode { get; init; } = string.Empty;
    [Required] public string DestinationNationCode { get; init; } = string.Empty;
    [Required] public string InteropType { get; init; } = string.Empty; // RTGS_LINK, FX_SWAP, NOSTRO_SYNC, LIQUIDITY_LINE
    [Required, Range(0.01, double.MaxValue)] public decimal Amount { get; init; }
    [Required] public string Currency { get; init; } = string.Empty;
    public string Status { get; init; } = "PENDING";
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset RequestedAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? SettledAt { get; init; }
}
