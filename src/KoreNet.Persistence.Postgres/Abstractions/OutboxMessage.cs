namespace KoreNet.Persistence.Postgres.Abstractions;

public class OutboxMessage
{
    public Guid Id { get; set; } = Guid.CreateVersion7();
    public Guid TenantId { get; set; }
    public string EventType { get; set; } = string.Empty;
    public string Topic { get; set; } = string.Empty;
    public string Payload { get; set; } = string.Empty;
    public string? CorrelationId { get; set; }
    public string? KoreId { get; set; }
    public string? IdempotencyKey { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime? DispatchedAt { get; set; }
    public DateTime? FailedAt { get; set; }
    public string Status { get; set; } = OutboxStatus.Pending;
    public int RetryCount { get; set; }
    public string? ErrorMessage { get; set; }
}

public static class OutboxStatus
{
    public const string Pending = "pending";
    public const string Dispatched = "dispatched";
    public const string Failed = "failed";
}
