using System.Text.Json.Serialization;

namespace KoreNetMobileApp.Models;

/// <summary>
/// Canonical payment lifecycle for KoreNet Mobile. One status vocabulary across
/// payments, transfers and settlement — replacing ad-hoc strings like
/// "Pending"/"Approved". Each status carries where its evidence comes from so
/// the UI can never collapse e.g. "KoreNet ledger posted" into "bank credited".
///
/// State changes only ever arrive from authoritative backend events — never
/// from timers, retries or client inference.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum PaymentLifecycleStatus
{
    Unknown = 0,
    Draft,
    AwaitingApproval,
    Approved,
    Queued,
    Reserved,
    Debited,
    Dispatched,
    Acknowledged,
    InProcessing,
    /// <summary>Credited per KoreNet internal evidence only — NOT bank-confirmed.</summary>
    CreditedInternalEvidence,
    /// <summary>Credited per authenticated external bank evidence.</summary>
    CreditedBankConfirmed,
    SettlementPending,
    Settled,
    Reconciled,
    Final,
    Rejected,
    Returned,
    Reversed,
    Failed,
    Cancelled,
    Exception
}

public sealed record PaymentStatusDescriptor(
    PaymentLifecycleStatus Status,
    string DisplayName,
    string Definition,
    bool IsTerminal,
    bool IsSuccess,
    bool IsExternallyVerified);

public static class PaymentStatusCatalog
{
    private static readonly IReadOnlyDictionary<PaymentLifecycleStatus, PaymentStatusDescriptor> Descriptors =
        new Dictionary<PaymentLifecycleStatus, PaymentStatusDescriptor>
        {
            [PaymentLifecycleStatus.Unknown] = new(PaymentLifecycleStatus.Unknown, "Unknown",
                "Status could not be retrieved from an authoritative source.", false, false, false),
            [PaymentLifecycleStatus.Draft] = new(PaymentLifecycleStatus.Draft, "Draft",
                "Instruction created locally, not yet submitted.", false, false, false),
            [PaymentLifecycleStatus.AwaitingApproval] = new(PaymentLifecycleStatus.AwaitingApproval, "Awaiting approval",
                "Submitted and pending required approvals.", false, false, false),
            [PaymentLifecycleStatus.Approved] = new(PaymentLifecycleStatus.Approved, "Approved",
                "All required approvals recorded. Not yet dispatched.", false, false, false),
            [PaymentLifecycleStatus.Queued] = new(PaymentLifecycleStatus.Queued, "Queued",
                "Accepted for processing by the payment orchestrator.", false, false, false),
            [PaymentLifecycleStatus.Reserved] = new(PaymentLifecycleStatus.Reserved, "Funds reserved",
                "Source ledger has reserved funds; no debit posted yet.", false, false, false),
            [PaymentLifecycleStatus.Debited] = new(PaymentLifecycleStatus.Debited, "Debited",
                "Source ledger debit posted (KoreNet ledger, not bank confirmation).", false, false, false),
            [PaymentLifecycleStatus.Dispatched] = new(PaymentLifecycleStatus.Dispatched, "Dispatched",
                "Instruction dispatched to the payment rail / bank interface.", false, false, false),
            [PaymentLifecycleStatus.Acknowledged] = new(PaymentLifecycleStatus.Acknowledged, "Acknowledged",
                "Receiving system acknowledged the instruction (e.g. pacs.002 received).", false, false, true),
            [PaymentLifecycleStatus.InProcessing] = new(PaymentLifecycleStatus.InProcessing, "In processing",
                "Actively being processed by bank or rail.", false, false, true),
            [PaymentLifecycleStatus.CreditedInternalEvidence] = new(PaymentLifecycleStatus.CreditedInternalEvidence, "Credited — internal evidence",
                "Credit recorded in KoreNet records only. NOT confirmed by the receiving institution.", false, false, false),
            [PaymentLifecycleStatus.CreditedBankConfirmed] = new(PaymentLifecycleStatus.CreditedBankConfirmed, "Credited — bank confirmed",
                "Beneficiary credit confirmed by the receiving institution.", false, true, true),
            [PaymentLifecycleStatus.SettlementPending] = new(PaymentLifecycleStatus.SettlementPending, "Settlement pending",
                "Obligation recorded; interbank/settlement leg not complete.", false, false, false),
            [PaymentLifecycleStatus.Settled] = new(PaymentLifecycleStatus.Settled, "Settled",
                "Settlement completed per settlement-engine evidence.", false, true, true),
            [PaymentLifecycleStatus.Reconciled] = new(PaymentLifecycleStatus.Reconciled, "Reconciled",
                "Ledger, statement and settlement records matched.", false, true, true),
            [PaymentLifecycleStatus.Final] = new(PaymentLifecycleStatus.Final, "Final",
                "Irreversible finality reached and reconciled.", true, true, true),
            [PaymentLifecycleStatus.Rejected] = new(PaymentLifecycleStatus.Rejected, "Rejected",
                "Rejected by an approval step or receiving system.", true, false, false),
            [PaymentLifecycleStatus.Returned] = new(PaymentLifecycleStatus.Returned, "Returned",
                "Returned by the receiving institution after acceptance.", true, false, true),
            [PaymentLifecycleStatus.Reversed] = new(PaymentLifecycleStatus.Reversed, "Reversed",
                "A previously posted movement was reversed.", true, false, false),
            [PaymentLifecycleStatus.Failed] = new(PaymentLifecycleStatus.Failed, "Failed",
                "Processing failed; no value moved or full reversal recorded.", true, false, false),
            [PaymentLifecycleStatus.Cancelled] = new(PaymentLifecycleStatus.Cancelled, "Cancelled",
                "Cancelled by the originator before dispatch.", true, false, false),
            [PaymentLifecycleStatus.Exception] = new(PaymentLifecycleStatus.Exception, "Exception",
                "Conflicting or missing evidence across sources. Under investigation.", false, false, false),
        };

    public static PaymentStatusDescriptor Describe(PaymentLifecycleStatus status) =>
        Descriptors.TryGetValue(status, out var d) ? d : Descriptors[PaymentLifecycleStatus.Unknown];

    /// <summary>
    /// Maps backend wire strings (legacy and canonical) onto the canonical enum.
    /// Unrecognised values map to Unknown rather than being trusted — a string
    /// the backend never sent must not become a fabricated status.
    /// </summary>
    public static PaymentLifecycleStatus FromWire(string? wire)
    {
        if (string.IsNullOrWhiteSpace(wire)) return PaymentLifecycleStatus.Unknown;

        return wire.Trim().ToLowerInvariant().Replace("-", "").Replace("_", "").Replace(" ", "") switch
        {
            "draft" => PaymentLifecycleStatus.Draft,
            "pending" or "awaitingapproval" or "approvalrequired" => PaymentLifecycleStatus.AwaitingApproval,
            "approved" => PaymentLifecycleStatus.Approved,
            "queued" or "accepted" => PaymentLifecycleStatus.Queued,
            "reserved" or "fundsreserved" => PaymentLifecycleStatus.Reserved,
            "debited" or "debitposted" => PaymentLifecycleStatus.Debited,
            "dispatched" or "sent" or "submitted" => PaymentLifecycleStatus.Dispatched,
            "acknowledged" or "ack" => PaymentLifecycleStatus.Acknowledged,
            "inprocessing" or "processing" => PaymentLifecycleStatus.InProcessing,
            "credited" or "creditedinternal" or "internalcredit" => PaymentLifecycleStatus.CreditedInternalEvidence,
            "creditedbank" or "bankconfirmed" or "beneficiarycredited" => PaymentLifecycleStatus.CreditedBankConfirmed,
            "settlementpending" or "pendingsettlement" => PaymentLifecycleStatus.SettlementPending,
            "settled" or "completed" => PaymentLifecycleStatus.Settled,
            "reconciled" or "matched" => PaymentLifecycleStatus.Reconciled,
            "final" or "finalised" or "finalized" => PaymentLifecycleStatus.Final,
            "rejected" or "declined" => PaymentLifecycleStatus.Rejected,
            "returned" => PaymentLifecycleStatus.Returned,
            "reversed" => PaymentLifecycleStatus.Reversed,
            "failed" or "error" => PaymentLifecycleStatus.Failed,
            "cancelled" or "canceled" => PaymentLifecycleStatus.Cancelled,
            "exception" or "reconciliationexception" or "break" => PaymentLifecycleStatus.Exception,
            _ => PaymentLifecycleStatus.Unknown
        };
    }
}

/// <summary>
/// A timestamped lifecycle transition with its evidence. The full history forms
/// the visual lifecycle in the transaction detail view.
/// </summary>
public sealed class StatusTransition
{
    [JsonPropertyName("status")]
    public string Status { get; set; } = string.Empty;

    [JsonPropertyName("occurredAt")]
    public DateTimeOffset OccurredAt { get; set; }

    /// <summary>e.g. "PAYMENT_ORCHESTRATOR", "BANK_API", "RECONCILIATION".</summary>
    [JsonPropertyName("responsibleSystem")]
    public string? ResponsibleSystem { get; set; }

    [JsonPropertyName("evidence")]
    public DataProvenance? Evidence { get; set; }

    [JsonIgnore]
    public PaymentLifecycleStatus CanonicalStatus => PaymentStatusCatalog.FromWire(Status);
}
