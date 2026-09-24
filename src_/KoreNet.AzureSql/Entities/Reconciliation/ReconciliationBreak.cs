namespace KoreNet.AzureSql.Entities.Reconciliation;

/// <summary>Break lifecycle (§18A.2). 975 unreconciled items currently have nowhere to go.</summary>
public static class BreakState
{
    public const string Open = "OPEN";
    public const string Investigating = "INVESTIGATING";
    public const string Resolved = "RESOLVED";
    public const string WrittenOff = "WRITTEN_OFF";

    public static readonly IReadOnlyList<string> All = [Open, Investigating, Resolved, WrittenOff];

    /// <summary>Terminal states, which require a stated reason.</summary>
    public static readonly IReadOnlyList<string> Terminal = [Resolved, WrittenOff];

    public static string SqlInList() => string.Join(",", All.Select(v => $"'{v}'"));

    public static string SqlTerminalList() => string.Join(",", Terminal.Select(v => $"'{v}'"));
}

/// <summary>A reconciliation difference, with somewhere to go and someone to answer for it.</summary>
public sealed class ReconciliationBreak
{
    public long BreakPk { get; set; }

    public string BreakReference { get; set; } = null!;
    public string BreakType { get; set; } = null!;
    public string State { get; set; } = BreakState.Open;
    public string Severity { get; set; } = null!;

    public long? InstructionPk { get; set; }
    public long? SettlementPk { get; set; }
    public long? StatementEntryPk { get; set; }

    /// <summary>What we say, what the bank says, and the difference between them.</summary>
    public decimal? InternalAmount { get; set; }

    public decimal? ExternalAmount { get; set; }
    public decimal? Variance { get; set; }
    public string? Currency { get; set; }

    public DateTimeOffset OpenedAt { get; set; }
    public DateTimeOffset? FirstEscalatedAt { get; set; }
    public DateTimeOffset? ClosedAt { get; set; }

    /// <summary>Required to close. A break cannot be dismissed silently.</summary>
    public string? Resolution { get; set; }

    public string? AssignedTo { get; set; }
    public string CorrelationId { get; set; } = null!;
    public string? Detail { get; set; }
}
