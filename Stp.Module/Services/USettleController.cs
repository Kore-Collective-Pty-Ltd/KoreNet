using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>KoreLedger — the internal books USETTLE posts to.</summary>
public interface IKoreLedger
{
    /// <summary>Idempotent posting keyed by paymentId+externalReference.</summary>
    Task<KoreLedgerEntry> PostAsync(NormalizedSettlementEvent evt, CancellationToken ct);
    Task<KoreLedgerEntry?> GetByPaymentIdAsync(string paymentId, CancellationToken ct);
}

/// <summary>DLT anchor writer — anchors settlement evidence on-chain where applicable.</summary>
public interface IDltAnchorService
{
    Task<string?> AnchorAsync(NormalizedSettlementEvent evt, KoreLedgerEntry entry, CancellationToken ct);
}

/// <summary>
/// USETTLE — common settlement-finality controller (handoff usettle).
/// Ingests normalized settlement events from every rail, posts KoreLedger
/// automatically, anchors DLT evidence where applicable, runs reconciliation,
/// and issues the immutable settlement receipt. Automatic processing only —
/// there is no manual release path.
/// </summary>
public sealed class USettleController
{
    private readonly IKoreLedger _ledger;
    private readonly IDltAnchorService? _anchor;
    private readonly List<NormalizedSettlementEvent> _events = new();
    private readonly List<SettlementReceipt> _receipts = new();
    private readonly object _lock = new();

    public USettleController(IKoreLedger ledger, IDltAnchorService? anchor = null)
    {
        _ledger = ledger;
        _anchor = anchor;
    }

    /// <summary>
    /// Ingest a normalized settlement event. Refuses (COMPLIANCE-level error)
    /// when mandatory fields are absent: paymentId, correlationId, KoreID,
    /// destination, route evidence.
    /// </summary>
    public async Task<SettlementReceipt> ProcessAsync(
        NormalizedSettlementEvent evt, ReconciliationOutcome recon, CancellationToken ct)
    {
        ValidateMandatory(evt);
        if (!recon.Passed)
            throw StpException.ReconciliationMismatch(
                $"reconciliation failed for payment '{evt.PaymentId}': {string.Join("; ", recon.Mismatches)}");

        var entry = await _ledger.PostAsync(evt, ct);
        var anchor = evt.Rail == StpRails.DLT && _anchor is not null
            ? await _anchor.AnchorAsync(evt, entry, ct)
            : null;

        var receipt = new SettlementReceipt
        {
            ReceiptId = $"USETTLE-{evt.PaymentId}-{entry.EntryId}",
            PaymentId = evt.PaymentId,
            CorrelationId = evt.CorrelationId,
            Rail = evt.Rail,
            Provider = evt.Provider,
            ExternalReference = evt.ExternalReference,
            KoreLedgerEntryId = entry.EntryId,
            DltAnchor = anchor,
            FinalityLevel = evt.ExternallySettledAtUtc.HasValue
                ? StpFinalityLevels.FINAL
                : StpFinalityLevels.INTERNAL_FINAL
        };

        lock (_lock)
        {
            _events.Add(evt);
            _receipts.Add(receipt);
        }
        return receipt;
    }

    private static void ValidateMandatory(NormalizedSettlementEvent evt)
    {
        var missing = new List<string>();
        if (string.IsNullOrWhiteSpace(evt.PaymentId)) missing.Add("paymentId");
        if (string.IsNullOrWhiteSpace(evt.CorrelationId)) missing.Add("correlationId");
        if (string.IsNullOrWhiteSpace(evt.BeneficialHolderKoreId)) missing.Add("koreId");
        if (string.IsNullOrWhiteSpace(evt.DestinationAddress)) missing.Add("destination");
        if (string.IsNullOrWhiteSpace(evt.ExternalReference)) missing.Add("routeEvidence");
        if (missing.Count > 0)
            throw new StpException(StpExceptionStates.REJECT_ROUTING_DATA,
                $"settlement event missing mandatory field(s): {string.Join(", ", missing)}");
    }

    public IReadOnlyList<SettlementReceipt> Receipts
    {
        get { lock (_lock) return _receipts.ToList(); }
    }

    public NormalizedSettlementEvent? GetEventFor(string paymentId)
    {
        lock (_lock) return _events.FirstOrDefault(e => e.PaymentId == paymentId);
    }
}

/// <summary>
/// Reconciler (handoff reconciliation): every match must pass and unexplained
/// variance must be exactly zero before FINAL.
/// </summary>
public sealed class StpReconciler
{
    public ReconciliationOutcome Reconcile(
        CanonicalTransfer transfer,
        NormalizedSettlementEvent evt,
        KoreLedgerEntry? ledgerEntry)
    {
        var o = new ReconciliationOutcome
        {
            PaymentId = transfer.PaymentId,
            CorrelationId = transfer.CorrelationId,
            PaymentIdMatch = evt.PaymentId == transfer.PaymentId,
            CorrelationMatch = evt.CorrelationId == transfer.CorrelationId,
            BeneficiaryMatch = evt.BeneficiaryId == transfer.Beneficiary.BeneficiaryId,
            DestinationMatch = evt.DestinationAddress == transfer.Destination.Address,
            AmountMatch = evt.Amount == transfer.Amount,
            CurrencyMatch = string.Equals(evt.Currency, transfer.Currency, StringComparison.OrdinalIgnoreCase),
            ExternalReferenceMatch = evt.ExternalReference == transfer.ExternalReference,
            KoreLedgerMatch = ledgerEntry is not null &&
                              ledgerEntry.PaymentId == transfer.PaymentId &&
                              ledgerEntry.Amount == transfer.Amount
        };

        void Flag(string name) => o.Mismatches.Add(name);
        if (!o.PaymentIdMatch) Flag("paymentId");
        if (!o.CorrelationMatch) Flag("correlationId");
        if (!o.BeneficiaryMatch) Flag("beneficiary");
        if (!o.DestinationMatch) Flag("destination");
        if (!o.AmountMatch) Flag("amount");
        if (!o.CurrencyMatch) Flag("currency");
        if (!o.ExternalReferenceMatch) Flag("externalReference");
        if (!o.KoreLedgerMatch) Flag("koreLedgerEntry");

        if (!o.AmountMatch && ledgerEntry is not null)
            o.UnexplainedVariance = Math.Abs(evt.Amount - transfer.Amount);
        else if (ledgerEntry is null)
            o.UnexplainedVariance = transfer.Amount;

        return o;
    }
}
