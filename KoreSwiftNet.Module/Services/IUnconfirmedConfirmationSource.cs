using Microsoft.Extensions.Logging;

namespace KoreSwiftNet.Module.Services;

/// <summary>
/// A payment whose settlement confirmation / ACK is still outstanding. Supplied to
/// the confirmation-escalation worker by an <see cref="IUnconfirmedConfirmationSource"/>.
/// </summary>
public sealed class UnconfirmedPayment
{
    public string Uetr { get; init; } = string.Empty;
    public string SenderBic { get; init; } = string.Empty;
    public string ReceiverBic { get; init; } = string.Empty;

    /// <summary>When the payment was created / last observed unconfirmed (UTC). Drives SLA age.</summary>
    public DateTime CreatedAtUtc { get; init; }

    /// <summary>
    /// The payment's existing LICK signature, if known. Required for the status-request
    /// to pass the fail-closed LICK gate; when absent the gateway returns REJECTED
    /// (still a valid, audited outcome — no money moves either way).
    /// </summary>
    public string? LickSignature { get; init; }
}

/// <summary>
/// Source of payments awaiting settlement confirmation / ACK. This is the seam to the
/// (currently fragmented, canonical-store-pending) settlement datastore. It is a READ
/// contract only — implementations must never move money or fabricate settlement rows.
/// </summary>
public interface IUnconfirmedConfirmationSource
{
    Task<IReadOnlyList<UnconfirmedPayment>> GetUnconfirmedAsync(int max, CancellationToken ct);
}

/// <summary>
/// Safe default source used until a real, canonical-store-backed provider is wired.
/// Returns nothing and fabricates no settlement data — the escalation worker stays idle.
/// </summary>
public sealed class NullUnconfirmedConfirmationSource : IUnconfirmedConfirmationSource
{
    private readonly ILogger<NullUnconfirmedConfirmationSource> _logger;

    public NullUnconfirmedConfirmationSource(ILogger<NullUnconfirmedConfirmationSource> logger)
    {
        _logger = logger;
    }

    public Task<IReadOnlyList<UnconfirmedPayment>> GetUnconfirmedAsync(int max, CancellationToken ct)
    {
        _logger.LogDebug(
            "No unconfirmed-payment source wired (NullUnconfirmedConfirmationSource) — escalation idle. source=koreswiftnet");
        return Task.FromResult<IReadOnlyList<UnconfirmedPayment>>(Array.Empty<UnconfirmedPayment>());
    }
}
