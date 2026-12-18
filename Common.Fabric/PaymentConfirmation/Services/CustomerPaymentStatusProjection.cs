using Common.Fabric.PaymentConfirmation.Models;

namespace Common.Fabric.PaymentConfirmation.Services;

/// <summary>
/// OmegaFinal — the single customer-facing status projection shared by APIs,
/// portals and notifications. Status derives only from validated evidence:
/// authenticated, correlated to this transaction, bank-originated where the
/// meaning requires it, on the right account for the right amount, and of a
/// message type that carries that meaning under this bank's rail contract.
///
/// The projection is computed over the evidence set, not the arrival
/// sequence, so duplicates and out-of-order delivery cannot move status.
/// KoreNet-internal records (ULL anchors, oracle broadcasts, connector-ledger
/// entries, PCF events) keep their source reference but never upgrade the
/// bank status. Reversals and bank corrections are honoured; authenticated
/// evidence that contradicts itself puts the payment under review rather than
/// asserting either side. A legacy status string is shown as unverified only.
/// </summary>
public static class CustomerPaymentStatusProjection
{
    public static CustomerPaymentStatusView Project(
        PaymentStatusSubject subject,
        BankRailEvidenceContract contract,
        IEnumerable<StatusEvidence> evidence)
    {
        ArgumentNullException.ThrowIfNull(subject);
        ArgumentNullException.ThrowIfNull(contract);

        var dispositions = new List<EvidenceDisposition>();
        var internalRefs = new List<string>();
        var unique = new Dictionary<string, StatusEvidence>(StringComparer.Ordinal);
        foreach (var e in evidence.OrderBy(e => e.ObservedAtUtc).ThenBy(e => e.EvidenceId, StringComparer.Ordinal))
        {
            if (!unique.TryAdd(e.EvidenceId, e))
                dispositions.Add(new(e.EvidenceId, false, "duplicate evidence id; already considered"));
        }

        var valid = new List<StatusEvidence>();
        foreach (var e in unique.Values)
        {
            var rejection = Validate(e, subject, contract);
            if (rejection is null)
            {
                valid.Add(e);
                continue;
            }
            if (e.Origin == StatusEvidenceOrigin.KoreNetInternal)
                internalRefs.Add(e.SourceEvidenceRef);
            dispositions.Add(new(e.EvidenceId, false, rejection));
        }

        var superseded = valid.Where(e => e.SupersedesEvidenceId is not null)
            .ToDictionary(e => e.SupersedesEvidenceId!, e => e.EvidenceId, StringComparer.Ordinal);
        var effective = new List<StatusEvidence>();
        foreach (var e in valid)
        {
            if (superseded.TryGetValue(e.EvidenceId, out var by))
                dispositions.Add(new(e.EvidenceId, false, $"superseded by bank correction {by}"));
            else
                effective.Add(e);
        }

        bool Has(StatusEvidenceSemantic s) => effective.Any(e => e.Semantic == s);
        var reversed = Has(StatusEvidenceSemantic.Reversal);
        var rejected = Has(StatusEvidenceSemantic.Rejection);
        var positive = Has(StatusEvidenceSemantic.BankAcceptance) || Has(StatusEvidenceSemantic.AccountPosting)
                       || Has(StatusEvidenceSemantic.FundsAvailability);
        var contradictory = rejected && positive && !reversed;

        var outstanding = new List<string>();
        CustomerPaymentStatus status;
        if (contradictory)
        {
            status = CustomerPaymentStatus.UnderReview;
            outstanding.Add("authenticated rejection contradicts acceptance/posting evidence; operations review required");
        }
        else if (reversed) status = CustomerPaymentStatus.Returned;
        else if (rejected) status = CustomerPaymentStatus.Rejected;
        else if (Has(StatusEvidenceSemantic.FundsAvailability)) status = CustomerPaymentStatus.AvailableToSpend;
        else if (Has(StatusEvidenceSemantic.AccountPosting))
        {
            status = CustomerPaymentStatus.Posted;
            outstanding.Add(contract.AttestsAvailability
                ? "funds availability not yet verified by the bank"
                : $"{contract.BankId}/{contract.Rail} cannot attest funds availability; highest evidenced status retained");
        }
        else if (Has(StatusEvidenceSemantic.BankAcceptance)) status = CustomerPaymentStatus.AcceptedByBank;
        else if (Has(StatusEvidenceSemantic.TransportAcknowledgement)) status = CustomerPaymentStatus.Delivered;
        else status = CustomerPaymentStatus.AwaitingBankEvidence;

        if (status < CustomerPaymentStatus.Posted && status != CustomerPaymentStatus.AwaitingBankEvidence)
            outstanding.Add("posting to the beneficiary account not yet evidenced");
        if (status == CustomerPaymentStatus.AwaitingBankEvidence)
            outstanding.Add("no validated bank or network evidence yet");

        dispositions.AddRange(effective.Select(e => new EvidenceDisposition(e.EvidenceId, true, $"validated {e.Semantic}")));

        return new CustomerPaymentStatusView(
            subject.InstructionRef,
            status,
            Message(status, contract),
            PostingConfirmed: status is CustomerPaymentStatus.Posted or CustomerPaymentStatus.AvailableToSpend,
            AvailabilityConfirmed: status == CustomerPaymentStatus.AvailableToSpend,
            effective.Select(e => e.SourceEvidenceRef).ToList(),
            internalRefs,
            dispositions,
            outstanding,
            subject.LegacyStatus);
    }

    private static string? Validate(StatusEvidence e, PaymentStatusSubject subject, BankRailEvidenceContract contract)
    {
        if (e.Origin == StatusEvidenceOrigin.KoreNetInternal)
            return "KoreNet-internal record retained with its source evidence; it cannot establish bank status";
        if (e.Semantic == StatusEvidenceSemantic.BalanceSnapshot)
            return "an undifferentiated balance does not establish posting or availability of this payment";
        if (!e.Authenticated)
            return "evidence not authenticated";

        if (e.InstructionRef is null && e.Uetr is null)
            return "evidence is not correlated to this transaction";
        if (e.InstructionRef is not null && !string.Equals(e.InstructionRef, subject.InstructionRef, StringComparison.Ordinal))
            return "evidence correlates to a different transaction";
        if (e.Uetr is not null && (subject.Uetr is null
                                   ? e.InstructionRef is null
                                   : !string.Equals(e.Uetr, subject.Uetr, StringComparison.OrdinalIgnoreCase)))
            return "evidence UETR does not match this transaction";

        if (!contract.TypesFor(e.Semantic).Contains(e.MessageType))
            return $"{e.MessageType} does not establish {e.Semantic} under the {contract.BankId}/{contract.Rail} contract";

        var bankOnly = e.Semantic is StatusEvidenceSemantic.BankAcceptance or StatusEvidenceSemantic.AccountPosting
            or StatusEvidenceSemantic.FundsAvailability or StatusEvidenceSemantic.Reversal;
        if (bankOnly && e.Origin != StatusEvidenceOrigin.Bank)
            return $"{e.Semantic} requires bank-originated evidence";

        if (e.Semantic is StatusEvidenceSemantic.AccountPosting or StatusEvidenceSemantic.FundsAvailability
            or StatusEvidenceSemantic.Reversal)
        {
            if (!string.Equals(e.AccountId, subject.BeneficiaryAccountId, StringComparison.Ordinal))
                return "evidence is for a different account";
            if (e.Amount != subject.Amount || !string.Equals(e.Currency, subject.Currency, StringComparison.Ordinal))
                return "evidence amount or currency does not match this payment";
        }

        if (e.Semantic == StatusEvidenceSemantic.FundsAvailability)
        {
            if (e.AvailableAmount is not { } available)
                return "availability evidence does not state the available amount";
            if (available < subject.Amount)
                return $"funds held: {available} of {subject.Amount} {subject.Currency} available"
                       + (e.HeldAmount is { } held ? $" ({held} held)" : string.Empty);
        }

        return null;
    }

    private static string Message(CustomerPaymentStatus status, BankRailEvidenceContract contract) => status switch
    {
        CustomerPaymentStatus.AwaitingBankEvidence => "Payment submitted. Awaiting confirmation from the bank.",
        CustomerPaymentStatus.Delivered => "Payment delivered to the bank. Not yet confirmed as accepted.",
        CustomerPaymentStatus.AcceptedByBank => "Accepted by the bank. Not yet posted to the beneficiary account.",
        CustomerPaymentStatus.Posted => contract.AttestsAvailability
            ? "Posted to the beneficiary account. The bank has not yet confirmed the funds are available to spend."
            : "Posted to the beneficiary account. This bank does not report when funds become available to spend.",
        CustomerPaymentStatus.AvailableToSpend => "Funds are available to spend in the beneficiary account.",
        CustomerPaymentStatus.Rejected => "The payment was rejected by the bank.",
        CustomerPaymentStatus.Returned => "The payment was returned by the bank.",
        CustomerPaymentStatus.UnderReview => "We have received conflicting information from the bank. This payment is under review.",
        _ => "Status unavailable.",
    };
}
