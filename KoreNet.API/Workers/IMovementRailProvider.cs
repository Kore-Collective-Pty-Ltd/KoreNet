using Fabric.Data.Data.Models;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Workers;

/// <summary>
/// Result returned by a payment rail provider after a dispatch attempt.
/// </summary>
public sealed class RailDispatchResult
{
    public bool Success { get; init; }

    public bool OutcomeUnknown { get; init; }

    public bool SafeToRetry { get; init; }

    public bool RequiresApproval { get; init; }

    public string? ApprovalReference { get; init; }

    /// <summary>RFC4122 UETR assigned by the network, or pre-allocated by the worker on success.</summary>
    public string? Uetr { get; init; }

    /// <summary>
    /// Provider-specific payment / transaction ID (e.g. WellsFargo PaymentId, PayShap TxnId).
    /// Stored in TreasuryTransfer.ProviderReference for status lookups by the reconciliation worker.
    /// </summary>
    public string? ProviderRef { get; init; }

    /// <summary>Short name of the settlement rail (e.g. "SWIFT", "ACH", "RTP", "WISE").</summary>
    public string Rail { get; init; } = "UNKNOWN";

    /// <summary>Short name of the provider (e.g. "WellsFargo", "PayShap", "Wise").</summary>
    public string Provider { get; init; } = "UNKNOWN";

    /// <summary>Error message on failure.</summary>
    public string? Error { get; init; }
}

/// <summary>
/// Abstraction for a payment rail used by the Movement Orchestrator.
/// Implement this interface to add a new payment rail (e.g. SEPA, PASA, Crypto).
/// </summary>
public interface IMovementRailProvider
{
    /// <summary>Unique key for this provider (e.g. "WELLSFARGO", "PAYSHAP", "WISE").</summary>
    string ProviderKey { get; }

    /// <summary>
    /// Returns true if this provider should handle the given transfer.
    /// Workers iterate registered providers in registration order; the first match wins.
    /// </summary>
    bool CanHandle(TreasuryTransfer transfer);

    /// <summary>Dispatch the transfer to the payment network and return the result.</summary>
    Task<RailDispatchResult> DispatchAsync(
        TreasuryTransfer transfer,
        TreasuryRecipient recipient,
        CancellationToken ct);
}
