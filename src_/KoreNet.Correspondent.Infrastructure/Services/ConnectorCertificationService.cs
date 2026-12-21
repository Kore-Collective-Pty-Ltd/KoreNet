namespace KoreNet.Correspondent.Infrastructure.Services;

using KoreNet.Correspondent.Domain.Enums;
using KoreNet.Correspondent.Domain.Models;

public static class ConnectorCertificationService
{
    private const int MaxPerCategory = 20;
    private const int CertifiedThreshold = 80;

    public static ConnectorCertification Evaluate(ConnectorEvaluationInput input)
    {
        var evidence = Clamp(input.EvidenceScore, 0, MaxPerCategory);
        var reasonCodes = Clamp(input.ReasonCodesScore, 0, MaxPerCategory);
        var reversal = Clamp(input.ReversalScore, 0, MaxPerCategory);
        var iso = Clamp(input.IsoScore, 0, MaxPerCategory);
        var auditExport = Clamp(input.AuditExportScore, 0, MaxPerCategory);

        var total = evidence + reasonCodes + reversal + iso + auditExport;
        var status = total >= CertifiedThreshold
            ? ConnectorCertificationStatus.CERTIFIED
            : ConnectorCertificationStatus.PENDING;

        return new ConnectorCertification
        {
            ConnectorId = input.ConnectorId,
            EvidenceScore = evidence,
            ReasonCodesScore = reasonCodes,
            ReversalScore = reversal,
            IsoScore = iso,
            AuditExportScore = auditExport,
            TotalScore = total,
            Status = status
        };
    }

    private static int Clamp(int value, int min, int max)
    {
        if (value < min) return min;
        if (value > max) return max;
        return value;
    }
}
