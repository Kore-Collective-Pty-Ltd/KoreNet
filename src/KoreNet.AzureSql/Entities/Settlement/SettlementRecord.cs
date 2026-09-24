namespace KoreNet.AzureSql.Entities.Settlement;

/// <summary>Settlement lifecycle states. Finality is legally significant (§18A.2).</summary>
public static class SettlementState
{
    public const string Pending = "PENDING";
    public const string Submitted = "SUBMITTED";
    public const string Acknowledged = "ACKNOWLEDGED";

    /// <summary>Irrevocable. Reachable only with bank evidence.</summary>
    public const string Final = "FINAL";

    public const string Rejected = "REJECTED";
    public const string Returned = "RETURNED";

    public static readonly IReadOnlyList<string> All =
        [Pending, Submitted, Acknowledged, Final, Rejected, Returned];

    /// <summary>States asserting the money moved, which require external evidence.</summary>
    public static readonly IReadOnlyList<string> RequireBankEvidence = [Acknowledged, Final];

    public static string SqlInList() => string.Join(",", All.Select(v => $"'{v}'"));

    public static string SqlEvidenceRequiredList() =>
        string.Join(",", RequireBankEvidence.Select(v => $"'{v}'"));
}

/// <summary>
/// The settlement of a payment instruction.
/// </summary>
/// <remarks>
/// Cannot reach ACKNOWLEDGED or FINAL without a linked
/// <see cref="BankAcknowledgement"/>. That is a database constraint rather than
/// a service rule because the prohibition it enforces — never represent internal
/// settlement state as external bank posting without independent bank evidence —
/// is the one that matters most, and 975 of 1,084 existing settlements are
/// unreconciled.
/// </remarks>
public sealed class SettlementRecord
{
    public long SettlementPk { get; set; }
    public long InstructionPk { get; set; }

    public string SettlementReference { get; set; } = null!;
    public string State { get; set; } = SettlementState.Pending;

    public decimal Amount { get; set; }
    public string Currency { get; set; } = null!;

    /// <summary>
    /// The acknowledgement that permits ACKNOWLEDGED or FINAL. Null in every
    /// other state.
    /// </summary>
    public long? AcknowledgementPk { get; set; }

    public DateTimeOffset? SubmittedAt { get; set; }
    public DateTimeOffset? AcknowledgedAt { get; set; }

    /// <summary>When the payment became irrevocable on its rail.</summary>
    public DateTimeOffset? BecameFinalAt { get; set; }

    /// <summary>Whether the corresponding journal entry has been posted.</summary>
    public long? JournalEntryPk { get; set; }

    public string CorrelationId { get; set; } = null!;
    public DateTimeOffset CreatedAt { get; set; }
    public string? LastError { get; set; }

    public BankAcknowledgement? Acknowledgement { get; set; }
}
