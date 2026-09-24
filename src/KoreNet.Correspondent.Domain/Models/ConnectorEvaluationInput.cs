namespace KoreNet.Correspondent.Domain.Models;

public sealed class ConnectorEvaluationInput
{
    public string ConnectorId { get; set; } = string.Empty;
    public int EvidenceScore { get; set; }
    public int ReasonCodesScore { get; set; }
    public int ReversalScore { get; set; }
    public int IsoScore { get; set; }
    public int AuditExportScore { get; set; }
}
