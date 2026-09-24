namespace KoreNet.Correspondent.Domain.Models;

using KoreNet.Correspondent.Domain.Enums;

public sealed class MirrorStatement
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string GliId { get; set; } = string.Empty;
    public StatementFormat Format { get; set; }
    public string AccountIdentifier { get; set; } = string.Empty;
    public decimal OpeningBalance { get; set; }
    public decimal ClosingBalance { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string RawPayload { get; set; } = string.Empty;
    public DateTimeOffset StatementDate { get; set; }
    public DateTimeOffset IngestedUtc { get; set; } = DateTimeOffset.UtcNow;
    public List<CanonicalTransaction> Transactions { get; set; } = new();
}
