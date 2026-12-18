namespace KoreNet.Correspondent.Domain.Models;

using KoreNet.Correspondent.Domain.Enums;

public sealed class ConnectorCertification
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string ConnectorId { get; set; } = string.Empty;
    public int EvidenceScore { get; set; }
    public int ReasonCodesScore { get; set; }
    public int ReversalScore { get; set; }
    public int IsoScore { get; set; }
    public int AuditExportScore { get; set; }
    public int TotalScore { get; set; }
    public ConnectorCertificationStatus Status { get; set; }
    public DateTimeOffset EvaluatedUtc { get; set; } = DateTimeOffset.UtcNow;
}
