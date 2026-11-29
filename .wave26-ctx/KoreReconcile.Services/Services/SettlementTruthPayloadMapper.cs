using KoreReconcile.Core.Models;

namespace KoreReconcile.Services;

/// <summary>
/// W7 mapper: projects the canonical payment-truth report
/// (<see cref="PaymentTruthReporting.TruthReport"/>) onto the plain-DTO
/// <see cref="SettlementTruthSection"/> embedded in escalation instruction
/// payloads. KoreReconcile.Core cannot reference Common.Fabric, so the truth
/// block travels as plain fields inside the payload JSON.
/// </summary>
public static class SettlementTruthPayloadMapper
{
    /// <summary>Map a truth report to the payload-embedded truth section.</summary>
    public static SettlementTruthSection ToSection(PaymentTruthReporting.TruthReport report)
    {
        ArgumentNullException.ThrowIfNull(report);
        return new SettlementTruthSection
        {
            CanonicalEvidenceClass = report.CanonicalEvidenceClass,
            RecordedEvidenceClasses = report.RecordedClasses.ToList(),
            TransportAckVerified = report.TransportAcknowledged,
            RailSettlementVerified = report.RailSettled,
            DestinationPostingVerified = report.DestinationPosted,
            BeneficiaryCreditVerified = report.BeneficiaryCredited,
            EndToEndVerified = report.EndToEndComplete,
            PartialOutcome = report.PartialOutcome,
            SettlementTruthStoreAvailable = report.StoreAvailable,
            SettlementTruthNote = PaymentTruthReporting.TruthNote(report)
        };
    }
}
