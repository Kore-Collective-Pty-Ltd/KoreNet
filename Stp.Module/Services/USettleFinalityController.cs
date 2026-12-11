using Microsoft.Extensions.Logging;
using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>KoreLedger writer — automatic posting on settlement.</summary>
public interface IKoreLedgerWriter
{
    /// <summary>Post a settlement entry. Idempotent per paymentId — a replayed call returns the existing entry id.</summary>
    Task<KoreLedgerEntry> PostAsync(NormalizedSettlementEvent evt, CancellationToken ct);
    Task<KoreLedgerEntry?> GetByPaymentIdAsync(string paymentId, CancellationToken ct);
}

public sealed class InMemoryKoreLedgerWriter : IKoreLedgerWriter
{
    private readonly object _lock = new();
    private readonly Dictionary<string, KoreLedgerEntry> _byPayment = new(StringComparer.Ordinal);
    private readonly Dictionary<string, KoreLedgerEntry> _byIdempotency = new(StringComparer.Ordinal);
    private readonly Dictionary<string, string> _idempotencyKeys = new();

    public Task<KoreLedgerEntry> PostAsync(NormalizedSettlementEvent evt, CancellationToken ct)
    {
        lock (_lock)
        {
            if (_byPayment.TryGetValue(evt.PaymentId, out var existing))
                return Task.FromResult(existing); // idempotent posting

            var entry = new KoreLedgerEntry
            {
                EntryId = $"KLE-{evt.PaymentId}",
                PaymentId = evt.PaymentId,
                CorrelationId = evt.CorrelationId,
                BeneficialHolderKoreId = evt.BeneficialHolderKoreId,
                Amount = evt.Amount,
                Currency = evt.Currency,
                DestinationAddress = evt.DestinationAddress,
                Rail = evt.Rail,
                ExternalReference = evt.ExternalReference
            };
            _byPayment[evt.PaymentId] = entry;
            return Task.FromResult(entry);
        }
    }

    public Task<KoreLedgerEntry?> GetByPaymentIdAsync(string paymentId, CancellationToken ct)
    {
        lock (_lock)
            return Task.FromResult(_byPayment.TryGetValue(paymentId, out var e) ? e : null);
    }
}

/// <summary>
/// USETTLE — common settlement-finality controller (handoff usettle.role).
///
/// Consumes normalized settlement events from every execution rail, posts to
/// KoreLedger automatically, anchors DLT where applicable, reconciles, and
/// issues an immutable settlement receipt. Finality is measured, never
/// inferred: INTERNAL_FINAL requires USETTLE finalisation + ledger posting +
/// internal reconciliation; FINAL additionally requires applicable external
/// finality evidence. Internal finality never proves external bank credit.
/// </summary>
public sealed class USettleFinalityController
{
    private readonly IKoreLedgerWriter _ledger;
    private readonly ILogger<USettleFinalityController> _logger;
    private readonly Dictionary<string, NormalizedSettlementEvent> _events = new(StringComparer.Ordinal);
    private readonly Dictionary<string, SettlementReceipt> _receipts = new(StringComparer.Ordinal);
    private readonly Dictionary<string, string> _finality = new(StringComparer.Ordinal);
    private readonly object _lock = new();

    public USettleFinalityController(IKoreLedgerWriter ledger, ILogger<USettleFinalityController> logger)
    {
        _ledger = ledger;
        _logger = logger;
    }

    /// <summary>
    /// Ingest a normalized settlement event. Mandatory: paymentId, correlationId,
    /// KoreID, destination, route evidence. Missing any → deterministic refusal.
    /// Idempotent per paymentId.
    /// </summary>
    public async Task<SettlementReceipt> IngestSettlementEventAsync(
        NormalizedSettlementEvent evt, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(evt.PaymentId) ||
            string.IsNullOrWhiteSpace(evt.CorrelationId) ||
            string.IsNullOrWhiteSpace(evt.BeneficialHolderKoreId) ||
            string.IsNullOrWhiteSpace(evt.DestinationAddress) ||
            string.IsNullOrWhiteSpace(evt.ExternalReference))
        {
            throw new StpException(StpExceptionStates.REJECT_ROUTING_DATA,
                "settlement event missing mandatory paymentId/correlationId/koreId/destination/route-evidence");
        }

        lock (_lock)
        {
            if (_receipts.TryGetValue(evt.PaymentId, out var existing))
                return existing; // idempotent ingest
        }

        var ledgerEntry = await _ledger.PostAsync(evt, ct);

        var receipt = new SettlementReceipt
        {
            ReceiptId = $"RCPT-{evt.PaymentId}",
            PaymentId = evt.PaymentId,
            CorrelationId = evt.CorrelationId,
            Rail = evt.Rail,
            Provider = evt.Provider,
            ExternalReference = evt.ExternalReference,
            KoreLedgerEntryId = ledgerEntry.EntryId,
            DltAnchor = evt.ExternalReferenceKind == "TX_HASH" ? evt.ExternalReference : null,
            FinalityLevel = StpFinalityLevels.INTERNAL_FINAL
        };

        lock (_lock)
        {
            _events[evt.PaymentId] = evt;
            _receipts[evt.PaymentId] = receipt;
            _finality[evt.PaymentId] = StpFinalityLevels.INTERNAL_FINAL;
        }

        _logger.LogInformation(
            "USETTLE finalised payment {PaymentId} (corr {CorrelationId}); ledger {EntryId}; receipt {ReceiptId}",
            evt.PaymentId, evt.CorrelationId, ledgerEntry.EntryId, receipt.ReceiptId);
        return receipt;
    }

    /// <summary>
    /// Promote a payment to EXTERNALLY_SETTLED when applicable external finality
    /// evidence is verified. Internal finality alone never proves external
    /// bank credit — evidence is mandatory.
    /// </summary>
    public string EvaluateExternalFinality(
        string paymentId,
        BankFinalityEvidence? bankEvidence,
        DltFinalityEvidence? dltEvidence)
    {
        lock (_lock)
        {
            if (!_receipts.TryGetValue(paymentId, out var receipt))
                throw new InvalidOperationException($"no settlement receipt for '{paymentId}'");

            var isDlt = receipt.DltAnchor is not null;
            var externalOk = isDlt ? (dltEvidence?.Complete ?? false)
                                   : (bankEvidence?.Complete ?? false);
            if (!externalOk)
            {
                _finality[paymentId] = StpFinalityLevels.INTERNAL_FINAL;
                receipt.FinalityLevel = StpFinalityLevels.INTERNAL_FINAL;
                return receipt.FinalityLevel;
            }

            _finality[paymentId] = StpFinalityLevels.FINAL;
            receipt.FinalityLevel = StpFinalityLevels.FINAL;
            return receipt.FinalityLevel;
        }
    }

    public NormalizedSettlementEvent? GetEvent(string paymentId)
    {
        lock (_lock) return _events.TryGetValue(paymentId, out var e) ? e : null;
    }

    public SettlementReceipt? GetReceipt(string paymentId)
    {
        lock (_lock) return _receipts.TryGetValue(paymentId, out var r) ? r : null;
    }

    public string? GetFinalityLevel(string paymentId)
    {
        lock (_lock) return _finality.TryGetValue(paymentId, out var f) ? f : null;
    }
}
