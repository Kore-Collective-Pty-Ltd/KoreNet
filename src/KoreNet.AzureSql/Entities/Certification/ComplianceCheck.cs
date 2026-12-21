namespace KoreNet.AzureSql.Entities.Certification;

/// <summary>A compliance check and its outcome.</summary>
/// <remarks>
/// §18A.3 puts sanctions screening in-path and blocking. A check carrying an
/// unresolved blocking violation cannot be recorded as PASS — enforced by
/// constraint, so a screening result cannot be overridden by writing a different
/// status.
/// </remarks>
public sealed class ComplianceCheck
{
    public long CheckPk { get; set; }

    public string CheckReference { get; set; } = null!;
    public string Regulation { get; set; } = null!;
    public string EntityType { get; set; } = null!;
    public string EntityId { get; set; } = null!;

    /// <summary>PENDING, PASS, FAIL or ERROR. Never PASS while a blocking violation is open.</summary>
    public string Status { get; set; } = ComplianceStatus.Pending;

    /// <summary>Count of violations still open. Maintained by the caller, checked by constraint.</summary>
    public int BlockingViolationCount { get; set; }

    public decimal? Score { get; set; }
    public DateTimeOffset PerformedAt { get; set; }

    /// <summary>Who or what ran it. An automated screen is not a human review.</summary>
    public string PerformedBy { get; set; } = null!;

    public string CorrelationId { get; set; } = null!;

    /// <summary>The evidence artefact this result rests on, where one exists.</summary>
    public long? EvidenceArtefactPk { get; set; }

    public string? Detail { get; set; }

    public ICollection<ComplianceViolation> Violations { get; set; } = new List<ComplianceViolation>();
}

public sealed class ComplianceViolation
{
    public long ViolationPk { get; set; }
    public long CheckPk { get; set; }

    public string Regulation { get; set; } = null!;
    public string ViolationType { get; set; } = null!;
    public string Description { get; set; } = null!;

    /// <summary>BLOCKING, HIGH, MEDIUM or LOW.</summary>
    public string Severity { get; set; } = null!;

    public DateTimeOffset RaisedAt { get; set; }
    public DateTimeOffset? ResolvedAt { get; set; }
    public string? Resolution { get; set; }

    public ComplianceCheck Check { get; set; } = null!;
}

public static class ComplianceStatus
{
    public const string Pending = "PENDING";
    public const string Pass = "PASS";
    public const string Fail = "FAIL";
    public const string Error = "ERROR";

    public static readonly IReadOnlyList<string> All = [Pending, Pass, Fail, Error];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}

public static class ViolationSeverity
{
    public const string Blocking = "BLOCKING";
    public const string High = "HIGH";
    public const string Medium = "MEDIUM";
    public const string Low = "LOW";

    public static readonly IReadOnlyList<string> All = [Blocking, High, Medium, Low];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}
