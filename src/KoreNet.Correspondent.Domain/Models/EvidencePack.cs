namespace KoreNet.Correspondent.Domain.Models;

public sealed class EvidencePack
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid RequestId { get; set; }
    public string GliId { get; set; } = string.Empty;
    public string FilePath { get; set; } = string.Empty;
    public int TransactionCount { get; set; }
    public int DeltaCount { get; set; }
    public int StatementCount { get; set; }
    public DateTimeOffset GeneratedUtc { get; set; } = DateTimeOffset.UtcNow;
}
