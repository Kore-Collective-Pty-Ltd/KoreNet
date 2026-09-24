namespace KoreNet.Persistence.Postgres.Abstractions;

public class IdempotencyRecord
{
    public Guid Id { get; set; } = Guid.CreateVersion7();
    public string MessageId { get; set; } = string.Empty;
    public string? BusinessKey { get; set; }
    public string ConsumerName { get; set; } = string.Empty;
    public DateTime ProcessedAt { get; set; } = DateTime.UtcNow;
    public DateTime ExpiresAt { get; set; } = DateTime.UtcNow.AddDays(30);
}
