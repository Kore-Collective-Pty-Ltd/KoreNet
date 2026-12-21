namespace KoreNet.OmegaEngine.Omega777;

/// <summary>Channel the outbound instruction was submitted through.</summary>
public enum ExecutionPath
{
    /// <summary>Interactive/API-submitted instruction.</summary>
    Api,

    /// <summary>Operator/runbook-submitted instruction (e.g. 4ONE7 dispatch).</summary>
    Operator,
}

/// <summary>Lifecycle state of an outbound instruction journal entry.</summary>
public enum InstructionState
{
    Received,
    Authorized,
    Dispatching,
    Transmitted,
    Reconciled,
    Failed,
    Unknown,
    PendingReconciliation,
}

/// <summary>Outcome of a single boundary dispatch attempt.</summary>
public enum DispatchOutcome
{
    /// <summary>The bank accepted the instruction for transmission.</summary>
    Transmitted,

    /// <summary>A prior attempt already reached the bank — not retransmitted.</summary>
    AlreadyHandled,

    /// <summary>The bank definitively refused the instruction before/at acceptance.</summary>
    Refused,

    /// <summary>A pre-flight control (release trust, route scope, mandate, assurance) blocked transmission.</summary>
    Blocked,

    /// <summary>The transmission outcome is unresolved — the bank may hold the instruction.</summary>
    Unknown,
}

/// <summary>Classification returned by the bank transport for one instruction.</summary>
public enum BankTransmissionKind
{
    Accepted,
    Rejected,
    Unknown,
}

/// <summary>An outbound payment instruction presented to the Omega777 boundary.</summary>
public sealed record OutboundInstruction(
    string InstructionId,
    string Route,
    string Uetr,
    string? CorrelationId,
    decimal? Amount,
    string? Currency,
    string? BeneficiaryAccount,
    ExecutionPath Path);

/// <summary>Journal entry for an outbound instruction (the OmegaEternal journal record).</summary>
public sealed class InstructionJournalEntry
{
    public required string InstructionId { get; init; }
    public required string Route { get; init; }
    public required string Uetr { get; init; }
    public string? CorrelationId { get; set; }
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }
    public string? BeneficiaryAccount { get; set; }
    public ExecutionPath Path { get; set; }
    public InstructionState State { get; set; } = InstructionState.Received;
    public string? BankReference { get; set; }
    public string? LastError { get; set; }
    public string? CallerId { get; set; }
    public int AttemptCount { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset UpdatedAt { get; set; } = DateTimeOffset.UtcNow;
}

/// <summary>Result of a boundary dispatch.</summary>
public sealed record DispatchResult(
    DispatchOutcome Outcome,
    InstructionJournalEntry Entry,
    string? Detail = null);

/// <summary>Transport-level classification of a bank submission.</summary>
public sealed class BankTransmissionResult
{
    private BankTransmissionResult(BankTransmissionKind kind, string? bankReference, string? reason)
    {
        Kind = kind;
        BankReference = bankReference;
        Reason = reason;
    }

    public BankTransmissionKind Kind { get; }
    public string? BankReference { get; }
    public string? Reason { get; }

    /// <summary>The bank accepted the instruction; <paramref name="bankReference"/> is its payment id.</summary>
    public static BankTransmissionResult Accept(string? bankReference = null) =>
        new(BankTransmissionKind.Accepted, bankReference, null);

    /// <summary>The bank provably refused the instruction — safe to release reservations.</summary>
    public static BankTransmissionResult Reject(string reason) =>
        new(BankTransmissionKind.Rejected, null, reason);

    /// <summary>The outcome is unresolved — the bank may hold the instruction.</summary>
    public static BankTransmissionResult Unknown(string reason) =>
        new(BankTransmissionKind.Unknown, null, reason);
}

/// <summary>Result of a bank-side status enquiry for an ambiguous instruction.</summary>
public sealed record BankStatusEnquiryResult(
    bool Found,
    InstructionState? State,
    string? BankReference,
    string? Detail = null)
{
    public static BankStatusEnquiryResult NotFound(string? detail = null) =>
        new(false, null, null, detail);
}

/// <summary>Per-rail recovery posture used by the Omega777 recovery worker.</summary>
public sealed record RailRecoveryProfile(
    string Rail,
    bool SafeReplay,
    bool SupportsStatusEnquiry);

/// <summary>Bank-side status enquiry for instructions whose transmission outcome is unresolved.</summary>
public interface IBankStatusEnquiry
{
    Task<BankStatusEnquiryResult> EnquireAsync(
        string route,
        string uetr,
        string? bankReference,
        CancellationToken ct = default);
}
