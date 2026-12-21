using System.Security.Cryptography;
using System.Text;

namespace Common.Fabric.Finality.NostroFfc;

/// <summary>
/// Ledger Finality Mesh route-rule evaluation for nostro/FFC payments
/// (docs/architecture/payment-finality-nostro-ffc.md). Pure: reports the highest
/// <em>proved</em> operator status, the explicit decision, missing evidence and
/// contradictions. Booking A never implies Booking B; Booking B never implies
/// availability; nothing is inferred.
/// </summary>
public static class LedgerFinalityRules
{
    public const string Decider = "ledger-finality-mesh/nostro-ffc";
    public const string NostroFundedFfcPendingLabel = "Nostro funded · FFC pending";

    public static string Label(OperatorFinalityStatus status) => status switch
    {
        OperatorFinalityStatus.Dispatched => "Dispatched",
        OperatorFinalityStatus.ReceivedByBank => "Received by bank",
        OperatorFinalityStatus.NostroFundedFfcPending => NostroFundedFfcPendingLabel,
        OperatorFinalityStatus.BeneficiaryPosted => "Beneficiary posted",
        OperatorFinalityStatus.FundsAvailable => "Funds available",
        OperatorFinalityStatus.PaymentFinalityVerified => "Payment finality verified",
        OperatorFinalityStatus.RejectedOrReturned => "Rejected / returned",
        _ => "No evidence",
    };

    public static LedgerFinalityDecision Evaluate(
        NostroFfcEvidenceBundle bundle, FinalityRouteRules rules, DateTimeOffset nowUtc)
    {
        var missing = new List<string>();
        var conflicts = new List<string>();
        var refs = new List<string>();
        var trace = bundle.Trace;
        var ins = bundle.Instruction;
        var returns = bundle.Returns ?? Array.Empty<InstitutionalReturnEvidence>();

        if (!trace.IsValid)
            return Build(trace, OperatorFinalityStatus.NoEvidence, LedgerFinalityDecisionKind.UNKNOWN,
                refs, new[] { "immutable payment ID with correlation ID or UETR" }, conflicts, null, rules, nowUtc);

        var status = OperatorFinalityStatus.NoEvidence;

        // CoreLedger instruction + TRN dispatch.
        if (ins is null) missing.Add("CoreLedger instruction");
        else refs.Add($"coreledger:{ins.InstructionId}");
        if (bundle.Dispatch is null) missing.Add("TRN dispatch receipt");
        else if (!trace.Binds(bundle.Dispatch.CorrelationId))
            conflicts.Add("TRN dispatch correlation does not match the trace key");
        else refs.Add($"trn:{bundle.Dispatch.DispatchReference}");
        if (ins is not null && bundle.Dispatch is not null && trace.Binds(bundle.Dispatch.CorrelationId))
            status = OperatorFinalityStatus.Dispatched;

        // RTN — only authenticated, correlated returns count.
        var authenticReturns = returns.Where(r => r.Authenticated && trace.Binds(r.CorrelationId)).ToList();
        foreach (var r in authenticReturns) refs.Add($"rtn:{r.Issuer}:{r.BankReference}");
        if (returns.Any(r => !r.Authenticated || !trace.Binds(r.CorrelationId)))
            missing.Add("authentication/correlation for one or more RTN returns (ignored)");
        var rejected = authenticReturns.FirstOrDefault(r => r.Kind is InstitutionalReturnKind.Rejection or InstitutionalReturnKind.Return);
        if (status >= OperatorFinalityStatus.Dispatched
            && authenticReturns.Any(r => r.Kind == InstitutionalReturnKind.Acknowledgement))
            status = OperatorFinalityStatus.ReceivedByBank;

        // Booking A — correspondent/nostro credit.
        var a = bundle.BookingA;
        var aProved = false;
        if (a is null) missing.Add("Booking A (correspondent nostro/vostro credit)");
        else
        {
            var aConflicts = BookingConflicts("Booking A", a.Amount, a.Currency, a.FfcReference, ins);
            conflicts.AddRange(aConflicts);
            if (!a.Booked) missing.Add("Booking A booked status");
            if (!a.Authenticated) missing.Add("Booking A authenticated issuer");
            if (!a.ReconciledToNostroMirror) missing.Add("Booking A reconciliation to nostro mirror");
            aProved = status >= OperatorFinalityStatus.Dispatched && a.Booked && a.Authenticated
                      && a.ReconciledToNostroMirror && aConflicts.Count == 0;
            if (aProved)
            {
                refs.Add($"booking-a:{a.Issuer}:{a.BookingReference}");
                status = OperatorFinalityStatus.NostroFundedFfcPending;
            }
        }

        // Booking B — beneficiary credit, linked to FFC + Booking A.
        var b = bundle.BookingB;
        var bProved = false;
        string? sentinel = null;
        if (b is null) missing.Add("Booking B (beneficiary credit)");
        else
        {
            var bConflicts = BookingConflicts("Booking B", b.Amount, b.Currency, b.FfcReference, ins);
            if (ins is not null && !string.Equals(b.BeneficiaryAccount, ins.FfcBeneficiaryAccount, StringComparison.OrdinalIgnoreCase))
                bConflicts.Add("Booking B beneficiary account differs from the FFC beneficiary");
            if (a is not null && !string.Equals(b.LinkedBookingAReference, a.BookingReference, StringComparison.Ordinal))
                bConflicts.Add("Booking B is not linked to the Booking A reference");
            if (a is not null && b.ValueDate < a.ValueDate)
                bConflicts.Add("Booking B value date precedes Booking A");
            conflicts.AddRange(bConflicts);
            if (!b.Booked) missing.Add("Booking B booked status");
            if (!b.Authenticated) missing.Add("Booking B authenticated issuer");
            if (a is null || !aProved) sentinel = SentinelFinalityCaseReasons.BookingBUnlinked;
            bProved = aProved && b.Booked && b.Authenticated && bConflicts.Count == 0;
            if (bProved)
            {
                refs.Add($"booking-b:{b.Issuer}:{b.BookingReference}");
                status = OperatorFinalityStatus.BeneficiaryPosted;
            }
        }

        // Availability — distinct evidence class.
        var av = bundle.Availability;
        var avProved = false;
        if (av is null)
        {
            if (rules.RequiresAvailability) missing.Add("funds availability evidence");
        }
        else
        {
            if (!string.Equals(av.Currency, b?.Currency ?? ins?.Currency, StringComparison.OrdinalIgnoreCase))
                conflicts.Add("availability currency differs from the credited currency");
            if (!av.Authenticated) missing.Add("availability authenticated issuer");
            if (av.HoldOutstanding) missing.Add("hold disposition on credited funds");
            if (b is not null && av.AvailableAmount < b.Amount) missing.Add("availability of the full credited amount");
            avProved = bProved && av.Authenticated && !av.HoldOutstanding && b is not null
                       && av.AvailableAmount >= b.Amount
                       && string.Equals(av.Currency, b.Currency, StringComparison.OrdinalIgnoreCase);
            if (avProved)
            {
                refs.Add($"availability:{av.Issuer}:{av.Reference}");
                status = OperatorFinalityStatus.FundsAvailable;
            }
        }

        // DLT commit, only where the route requires one.
        var dltOk = !rules.RequiresDltCommit || IsCompleteProof(bundle.Dlt);
        if (bundle.Dlt is not null && IsCompleteProof(bundle.Dlt)) refs.Add($"dlt:{bundle.Dlt.NetworkId}:{bundle.Dlt.TxHash}");
        if (!dltOk) missing.Add("DLT commit proof (tx hash, network, finalized block)");

        // Ledger Truth reconciliation.
        var rec = bundle.Reconciliation;
        if (rec is null) missing.Add("Ledger Truth reconciliation record");
        else
        {
            refs.Add($"ledger-truth:{rec.ReconciliationId}");
            conflicts.AddRange(rec.UndispositionedContradictions ?? Array.Empty<string>());
            if (!rec.Reconciled) missing.Add("reconciled Ledger Truth outcome");
        }

        var settledEnough = rules.RequiresAvailability ? avProved : bProved;
        if (settledEnough && dltOk && rec is { Reconciled: true } && conflicts.Count == 0 && rejected is null)
            status = OperatorFinalityStatus.PaymentFinalityVerified;

        LedgerFinalityDecisionKind kind;
        if (rejected is not null)
        {
            refs.Add($"rtn-terminal:{rejected.BankReference}");
            if (aProved || bProved)
                conflicts.Add($"institution reported {rejected.Kind} after a booked credit");
            status = OperatorFinalityStatus.RejectedOrReturned;
            kind = LedgerFinalityDecisionKind.EXCEPTION;
            sentinel = conflicts.Count > 0 ? SentinelFinalityCaseReasons.LedgerTruthConflict : SentinelFinalityCaseReasons.RejectedOrReturned;
        }
        else if (conflicts.Count > 0)
        {
            kind = LedgerFinalityDecisionKind.EXCEPTION;
            sentinel = SentinelFinalityCaseReasons.LedgerTruthConflict;
        }
        else if (status == OperatorFinalityStatus.PaymentFinalityVerified)
        {
            kind = LedgerFinalityDecisionKind.FINAL;
            sentinel = null;
        }
        else
        {
            kind = status >= OperatorFinalityStatus.Dispatched ? LedgerFinalityDecisionKind.PARTIAL : LedgerFinalityDecisionKind.UNKNOWN;
            if (status == OperatorFinalityStatus.NostroFundedFfcPending && b is null)
                sentinel = SentinelFinalityCaseReasons.BookingBMissing;
            else if (sentinel is null && rules.RequiresDltCommit && !dltOk && settledEnough)
                sentinel = SentinelFinalityCaseReasons.DltCommitMissing;
        }

        return Build(trace, status, kind, refs, missing, conflicts, sentinel, rules, nowUtc);
    }

    private static List<string> BookingConflicts(string leg, decimal amount, string currency, string? ffcRef, CoreLedgerInstruction? ins)
    {
        var list = new List<string>();
        if (ins is null) return list;
        if (amount != ins.Amount) list.Add($"{leg} amount {amount} differs from instruction {ins.Amount}");
        if (!string.Equals(currency, ins.Currency, StringComparison.OrdinalIgnoreCase))
            list.Add($"{leg} currency {currency} differs from instruction {ins.Currency}");
        if (!string.IsNullOrWhiteSpace(ins.FfcReference) && !string.Equals(ffcRef, ins.FfcReference, StringComparison.Ordinal))
            list.Add($"{leg} FFC reference does not match the instruction");
        return list;
    }

    private static bool IsCompleteProof(DltCommitProof? p) =>
        p is not null && !string.IsNullOrWhiteSpace(p.TxHash) && !string.IsNullOrWhiteSpace(p.NetworkId)
        && !string.IsNullOrWhiteSpace(p.FinalizedBlock) && !string.IsNullOrWhiteSpace(p.PayloadDigest);

    private static LedgerFinalityDecision Build(
        FinalityTraceKey trace, OperatorFinalityStatus status, LedgerFinalityDecisionKind kind,
        IReadOnlyList<string> refs, IReadOnlyList<string> missing, IReadOnlyList<string> conflicts,
        string? sentinel, FinalityRouteRules rules, DateTimeOffset nowUtc)
    {
        var canonical = string.Join("|", new[]
        {
            trace.PaymentId, trace.CorrelationId ?? "", trace.Uetr ?? "", status.ToString(), kind.ToString(),
            rules.RuleId, rules.RuleVersion, string.Join(",", refs), string.Join(",", conflicts),
        });
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
        return new LedgerFinalityDecision(
            trace, status, Label(status), kind, refs.Distinct().ToArray(), missing.Distinct().ToArray(),
            conflicts.Distinct().ToArray(), sentinel, rules.RuleId, rules.RuleVersion, Decider, nowUtc, hash);
    }
}
