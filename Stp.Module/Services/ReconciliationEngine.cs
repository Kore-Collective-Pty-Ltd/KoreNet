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

/// <summary>
/// Unknown-outcome resolver (handoff unknownOutcome). On timeout/unknown the
/// transfer enters RECONCILING and this sequence runs — never a blind resend:
/// QUERY_PROVIDER → QUERY_UETR → QUERY_TX_HASH → QUERY_NETWORK_OR_BANK_STATUS →
/// CHECK_USETTLE → CHECK_KORELEDGER → RECONCILE → RESOLVE_SETTLED_OR_FAILED.
/// </summary>
public sealed class UnknownOutcomeResolver
{
    private readonly USettleFinalityController _usettle;
    private readonly IKoreLedgerWriter _ledger;
    private readonly IReadOnlyList<IRouteAdapter> _adapters;
    private readonly ILogger<UnknownOutcomeResolver> _logger;

    public UnknownOutcomeResolver(
        USettleFinalityController usettle,
        IKoreLedgerWriter ledger,
        IEnumerable<IRouteAdapter> adapters,
        ILogger<UnknownOutcomeResolver> logger)
    {
        _usettle = usettle;
        _ledger = ledger;
        _adapters = adapters.ToList();
        _logger = logger;
    }

    /// <summary>
    /// Resolve the original economic transfer's true outcome. Returns
    /// "SETTLED", "FAILED" or null (still unknown — remain RECONCILING).
    /// Never resubmits; the original transfer is resolved before any retry.
    /// </summary>
    public async Task<string?> ResolveAsync(CanonicalTransfer t, CancellationToken ct)
    {
        // 1-4: query provider / UETR / tx-hash / network-or-bank status via adapter.
        var adapter = _adapters.FirstOrDefault(a =>
            string.Equals(a.Rail, t.SelectedRail, StringComparison.OrdinalIgnoreCase) &&
            string.Equals(a.Provider, t.SelectedProvider, StringComparison.OrdinalIgnoreCase))
            ?? _adapters.FirstOrDefault(a =>
                string.Equals(a.Rail, t.SelectedRail, StringComparison.OrdinalIgnoreCase));

        if (adapter is not null)
        {
            var queried = await adapter.QueryOutcomeAsync(t, ct);
            if (queried.Settled)
            {
                if (!string.IsNullOrWhiteSpace(queried.ExternalReference))
                    t.ExternalReference ??= queried.ExternalReference;
                _logger.LogInformation(
                    "RECONCILING {PaymentId}: provider query resolved SETTLED (ref {Ref})",
                    t.PaymentId, queried.ExternalReference);
                return "SETTLED";
            }
            if (queried.Failed)
            {
                _logger.LogInformation(
                    "RECONCILING {PaymentId}: provider query resolved FAILED: {Detail}",
                    t.PaymentId, queried.Detail);
                return "FAILED";
            }
        }

        // 5-6: check USETTLE + KoreLedger — the internal truth of what was posted.
        var evt = _usettle.GetEvent(t.PaymentId);
        var ledger = await _ledger.GetByPaymentIdAsync(t.PaymentId, ct);
        if (evt is not null && ledger is not null)
        {
            _logger.LogInformation(
                "RECONCILING {PaymentId}: USETTLE+KoreLedger evidence found; resolved SETTLED", t.PaymentId);
            return "SETTLED";
        }

        // 7-8: evidence inconclusive — the transfer REMAINS in RECONCILING and
        // resolution is re-attempted by the monitoring loop. An inconclusive
        // pass never resolves FAILED on absence-of-evidence alone, and never
        // resubmits: only an authenticated provider failure resolves FAILED.
        _logger.LogInformation(
            "RECONCILING {PaymentId}: evidence inconclusive; remaining in RECONCILING", t.PaymentId);
        return null;
    }
}
