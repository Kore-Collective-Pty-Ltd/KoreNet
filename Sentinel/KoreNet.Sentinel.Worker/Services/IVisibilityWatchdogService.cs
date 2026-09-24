using KoreNet.Sentinel.Worker.Models;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Interface for the Visibility Watchdog service.
/// Handles payment visibility state management and escalation logic.
/// </summary>
public interface IVisibilityWatchdogService
{
    /// <summary>
    /// Creates or updates a payment visibility state record.
    /// Idempotent - safe to call multiple times with the same event.
    /// </summary>
    Task<PaymentVisibilityState> UpsertVisibilityStateAsync(VisibilityEvent visibilityEvent);

    /// <summary>
    /// Gets payments that are due for escalation.
    /// </summary>
    Task<IReadOnlyList<PaymentVisibilityState>> GetPaymentsDueForEscalationAsync(int maxRecords = 100);

    /// <summary>
    /// Executes escalation for a payment.
    /// </summary>
    Task<EscalationResult> ExecuteEscalationAsync(PaymentVisibilityState payment);

    /// <summary>
    /// Confirms visibility for a payment, stopping further escalations.
    /// </summary>
    Task<VisibilityConfirmationResponse> ConfirmVisibilityAsync(VisibilityConfirmationRequest request);

    /// <summary>
    /// Gets the visibility state for a payment.
    /// </summary>
    Task<PaymentVisibilityState?> GetVisibilityStateAsync(Guid koreId);

    /// <summary>
    /// Checks if a payment can be replayed/resent.
    /// Returns false if CREDIT_CONFIRMED but visibility NOT_CONFIRMED (must use escalation workflow).
    /// </summary>
    Task<(bool CanReplay, string? Reason)> CanReplayPaymentAsync(Guid koreId);
}

/// <summary>
/// Visibility event from KoreNet internal events.
/// </summary>
public class VisibilityEvent
{
    public Guid KoreId { get; set; }
    public string EventType { get; set; } = string.Empty;
    public string? TransferId { get; set; }
    public string Rail { get; set; } = string.Empty;
    public string Bank { get; set; } = string.Empty;
    public string? BeneficiaryName { get; set; }
    public string? BeneficiaryAccount { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateOnly ValueDate { get; set; }
    public EvidenceRefs? EvidenceRefs { get; set; }
    public DateTime EventTimestamp { get; set; }
}

/// <summary>
/// Event types for visibility tracking.
/// </summary>
public static class VisibilityEventTypes
{
    public const string TRANSFER_COMPLETED = "TransferCompleted";
    public const string CREDIT_CONFIRMED = "CreditConfirmed";
    public const string BANK_ACK_SENDING = "BankAckReceived.Sending";
    public const string BANK_ACK_CLEARING = "BankAckReceived.Clearing";
    public const string BANK_ACK_RECEIVING = "BankAckReceived.Receiving";
    public const string PROOF_OF_PAYMENT_GENERATED = "ProofOfPaymentGenerated";
}

/// <summary>
/// Result of an escalation execution.
/// </summary>
public class EscalationResult
{
    public bool Success { get; set; }
    public Guid KoreId { get; set; }
    public int EscalationLevel { get; set; }
    public List<ChannelResult> ChannelResults { get; set; } = new();
    public DateTime? NextEscalationAt { get; set; }
    public string? Error { get; set; }
}

/// <summary>
/// Result of sending to a single escalation channel.
/// </summary>
public class ChannelResult
{
    public string Channel { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string? ReferenceId { get; set; }
    public string? Error { get; set; }
    public int DurationMs { get; set; }
}
