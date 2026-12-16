using Microsoft.Extensions.Logging;
using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>
/// Automatic reconciliation: matches paymentId, correlationId, beneficiary,
/// approved destination, amount, currency, external provider reference, and
/// the KoreLedger entry. Requires ZERO unexplained variance before FINAL.
/// </summary>
public sealed class ReconciliationEngine
{
    private readonly IKoreLedgerWriter _ledger;
    private readonly USettleFinalityController _usettle;
    private readonly ILogger<ReconciliationEngine> _logger;

    public ReconciliationEngine(
        IKoreLedgerWriter ledger,
        USettleFinalityController usettle,
        ILogger<ReconciliationEngine> logger)
    {
        _ledger = ledger;
        _usettle = usettle;
        _logger = logger;
    }

    public async Task<ReconciliationOutcome> ReconcileAsync(CanonicalTransfer t, CancellationToken ct)
    {
        var outcome = new ReconciliationOutcome { PaymentId = t.PaymentId, CorrelationId = t.CorrelationId };

        var evt = _usettle.GetEvent(t.PaymentId);
        var ledger = await _ledger.GetByPaymentIdAsync(t.PaymentId, ct);

        outcome.PaymentIdMatch = evt is not null && evt.PaymentId == t.PaymentId;
        outcome.CorrelationMatch = evt is not null && evt.CorrelationId == t.CorrelationId;
        outcome.BeneficiaryMatch = evt is not null && evt.BeneficiaryId == t.Beneficiary.BeneficiaryId;
        outcome.DestinationMatch = evt is not null && evt.DestinationAddress == t.Destination.Address;
        outcome.AmountMatch = evt is not null && ledger is not null && evt.Amount == t.Amount && ledger.Amount == t.Amount;
        outcome.CurrencyMatch = evt is not null && evt.Currency == t.Currency;
        outcome.ExternalReferenceMatch =
            evt is not null && t.ExternalReference is not null &&
            evt.ExternalReference == t.ExternalReference;
        outcome.KoreLedgerMatch = ledger is not null;

        // Residual variance: what the settlement record says moved vs instructed.
        outcome.UnexplainedVariance = evt is null || ledger is null
            ? t.Amount
            : Math.Abs(t.Amount - evt.Amount) + Math.Abs(t.Amount - ledger.Amount);

        if (!outcome.PaymentIdMatch) outcome.Mismatches.Add("paymentId");
        if (!outcome.CorrelationMatch) outcome.Mismatches.Add("correlationId");
        if (!outcome.BeneficiaryMatch) outcome.Mismatches.Add("beneficiary");
        if (!outcome.DestinationMatch) outcome.Mismatches.Add("destination");
        if (!outcome.AmountMatch) outcome.Mismatches.Add("amount");
        if (!outcome.CurrencyMatch) outcome.Mismatches.Add("currency");
        if (!outcome.ExternalReferenceMatch) outcome.Mismatches.Add("externalReference");
        if (!outcome.KoreLedgerMatch) outcome.Mismatches.Add("koreLedgerEntry");

        if (!outcome.Passed)
            _logger.LogWarning(
                "Reconciliation mismatch for {PaymentId} (corr {CorrelationId}): {Mismatches}, variance {Variance}",
                t.PaymentId, t.CorrelationId, string.Join(",", outcome.Mismatches), outcome.UnexplainedVariance);

        return outcome;
    }
}
