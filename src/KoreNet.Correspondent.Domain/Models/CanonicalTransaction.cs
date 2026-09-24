namespace KoreNet.Correspondent.Domain.Models;

using KoreNet.Correspondent.Domain.Enums;

public sealed class CanonicalTransaction
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid MirrorStatementId { get; set; }
    public DateTimeOffset ValueDate { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public TransactionDirection Direction { get; set; }
    public string Reference { get; set; } = string.Empty;
    public string Narrative { get; set; } = string.Empty;
    public DateTimeOffset CreatedUtc { get; set; } = DateTimeOffset.UtcNow;
}
