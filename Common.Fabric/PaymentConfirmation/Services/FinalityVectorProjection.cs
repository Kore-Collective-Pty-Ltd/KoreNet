using Common.Fabric.Finality;
using Common.Fabric.PaymentConfirmation.Models;

namespace Common.Fabric.PaymentConfirmation.Services;

/// <summary>
/// Projects a <see cref="PaymentConfirmationRecord"/> onto the consumer-facing
/// <see cref="PaymentFinalityVector"/> contract (<c>payment-finality-vector.v1</c>)
/// that KoreOracle and ULL read via <see cref="IPaymentFinalityVectorClient"/>.
///
/// Dimension status derives strictly from the recorded evidence chain — never
/// from internal flags. A dimension is VERIFIED only when the state machine
/// reached the state that dimension requires, on evidence of the class that
/// state demands; DISPUTED when the payment went terminal; otherwise
/// PENDING_EVIDENCE. <c>evidenceAuthenticity</c> downgrades to
/// INSUFFICIENT_EVIDENCE whenever any recorded observation was internal or
/// self-reported — recording that weaker evidence arrived is honest;
/// upgrading it is not. <c>complianceAuthorization</c> has no evidence class
/// in this model, so it stays PENDING_EVIDENCE with an outstanding condition
/// until a compliance evidence type exists; consumers therefore never see
/// <c>final</c> compliance they should not act on.
/// </summary>
public static class FinalityVectorProjection
{
    private const string Verified = "VERIFIED";
    private const string Pending = "PENDING_EVIDENCE";
    private const string Disputed = "DISPUTED";
    private const string Insufficient = "INSUFFICIENT_EVIDENCE";

    /// <summary>All ten canonical dimension names, in contract order.</summary>
    public static readonly string[] DimensionNames =
    {
        "instructionValidity", "instructionAcceptance", "bankProcessing", "interbankSettlement",
        "beneficiaryCredit", "ledgerReconciliation", "liquidityAvailability", "evidenceAuthenticity",
        "complianceAuthorization", "finalityAssessment",
    };

    /// <summary>Build the vector for a confirmation record (or a missing record).</summary>
    public static PaymentFinalityVector Project(PaymentConfirmationRecord? record, DateTimeOffset evaluatedAtUtc)
    {
        var paymentId = record?.Reference.Uetr
            ?? record?.Reference.EndToEndId
            ?? record?.Reference.TransactionRef
            ?? "unknown";

        var state = record?.CurrentState ?? FinalityState.PendingEvidence;
        var terminal = record?.Terminal == PaymentTerminalOutcome.RejectedOrReturned;
        var advancements = record?.Advancements ?? (IReadOnlyList<FinalityAdvancement>)[];

        var recorded = record?.Recorded ?? (IReadOnlyList<RecordedEvidenceRef>)[];

        var dimensions = new Dictionary<string, FinalityDimension>(StringComparer.Ordinal);
        foreach (var name in DimensionNames)
        {
            dimensions[name] = BuildDimension(name, state, terminal, advancements, recorded);
        }

        // Contract vocabulary (payment-finality-vector.v1, pcf/convergence.py):
        // convergence uses NOT_CONVERGED/PARTIALLY_CONVERGED/CONVERGENCE_PENDING/
        // CONVERGENCE_EXCEPTION/DELIVERY_FINAL; finality FINAL requires every
        // dimension verified — compliance evidence included — so `final` is
        // never asserted prematurely.
        var allVerified = dimensions.Values.All(d => d.Status == Verified);
        var finalityState =
            terminal ? "REFUTED"
            : state == FinalityState.BeneficiaryAvailabilityVerified && allVerified ? "FINAL"
            : "NOT_FINAL";

        var convergenceState =
            terminal ? "CONVERGENCE_EXCEPTION"
            : record is null ? "NOT_CONVERGED"
            : state == FinalityState.PendingEvidence ? "CONVERGENCE_PENDING"
            : state == FinalityState.BeneficiaryAvailabilityVerified ? "DELIVERY_FINAL"
            : "PARTIALLY_CONVERGED";

        var escalations = new List<string>();
        if (terminal) escalations.Add("payment rejected or returned — settlement authority review required");
        if (dimensions["complianceAuthorization"].Status != Verified)
            escalations.Add("compliance authorization evidence outstanding");
        if (dimensions["evidenceAuthenticity"].Status == Insufficient)
            escalations.Add("internal or self-reported evidence recorded — external evidence required");

        return new PaymentFinalityVector(
            PaymentFinalityPolicy.SchemaVersion,
            $"fv-{paymentId}",
            paymentId,
            record?.Reference.Uetr,
            convergenceState,
            finalityState,
            finalityState == "FINAL",
            dimensions,
            escalations);
    }

    private static FinalityDimension BuildDimension(
        string name, FinalityState state, bool terminal,
        IReadOnlyList<FinalityAdvancement> advancements, IReadOnlyList<RecordedEvidenceRef> recorded)
    {
        var requiredState = RequiredState(name);
        string status;
        var conditions = new List<string>();

        if (terminal && name is "interbankSettlement" or "beneficiaryCredit" or "finalityAssessment")
        {
            status = Disputed;
            conditions.Add("payment rejected or returned before this dimension could be satisfied");
        }
        else if (name == "evidenceAuthenticity")
        {
            status = AuthenticityStatus(advancements, recorded, conditions);
        }
        else if (name == "complianceAuthorization")
        {
            status = recorded.Any(r => r.EvidenceType == PaymentEvidenceType.ComplianceScreeningEvidence && r.External)
                ? Verified
                : Pending;
            if (status == Pending)
                conditions.Add("external compliance-screening evidence not yet observed");
        }
        else if (name == "ledgerReconciliation")
        {
            status = advancements.Any(a => a.EvidenceType is
                    PaymentEvidenceType.BankStatement or PaymentEvidenceType.Camt053)
                ? Verified
                : Pending;
            if (status == Pending) conditions.Add("bank ledger record (camt.053 / statement) not yet observed");
        }
        else
        {
            status = state.Ordinal() >= requiredState.Ordinal() ? Verified : Pending;
            if (status == Pending)
                conditions.Add($"requires {requiredState} evidence; payment is at {state}");
        }

        var relevant = name switch
        {
            "evidenceAuthenticity" => advancements.ToArray(),
            "ledgerReconciliation" => advancements.Where(a => a.EvidenceType is
                PaymentEvidenceType.BankStatement or PaymentEvidenceType.Camt053).ToArray(),
            "complianceAuthorization" => [],
            _ => advancements.Where(a => a.To >= requiredState && requiredState != FinalityState.PendingEvidence)
                .ToArray(),
        };
        var provenance = relevant.LastOrDefault()?.AssertingParty;

        return new FinalityDimension(
            status,
            relevant.Select(a => a.EvidenceRef).ToArray(),
            provenance,
            relevant.LastOrDefault()?.OccurredAtUtc.ToString("O"),
            status switch
            {
                Verified => "PASS",
                Disputed => "FAIL",
                _ => "INCONCLUSIVE",
            },
            provenance is null ? "NONE" : "BANK_ATTESTED",
            conditions);
    }

    /// <summary>The finality state whose evidence satisfies the dimension.</summary>
    private static FinalityState RequiredState(string name) => name switch
    {
        "instructionValidity" => FinalityState.NetworkConfirmed,
        "instructionAcceptance" => FinalityState.NetworkConfirmed,
        "bankProcessing" => FinalityState.BankAccepted,
        "interbankSettlement" => FinalityState.SettlementFinalityConfirmed,
        "beneficiaryCredit" => FinalityState.BankCreditConfirmed,
        "liquidityAvailability" => FinalityState.BeneficiaryAvailabilityVerified,
        "finalityAssessment" => FinalityState.BeneficiaryAvailabilityVerified,
        _ => FinalityState.PendingEvidence,
    };

    private static string AuthenticityStatus(
        IReadOnlyList<FinalityAdvancement> advancements, IReadOnlyList<RecordedEvidenceRef> recorded,
        List<string> conditions)
    {
        var internalCount = recorded.Count(r => !r.External);
        if (internalCount > 0)
        {
            conditions.Add($"{internalCount} internal/self-reported observation(s) recorded; " +
                "external evidence required");
            return Insufficient;
        }

        if (advancements.Count == 0)
        {
            conditions.Add("no external evidence recorded");
            return Pending;
        }

        return Verified;
    }
}
