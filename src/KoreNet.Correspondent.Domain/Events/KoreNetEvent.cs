namespace KoreNet.Correspondent.Domain.Events;

public sealed class KoreNetEvent
{
    public Guid EventId { get; set; } = Guid.NewGuid();
    public string EventType { get; set; } = string.Empty;
    public string Subject { get; set; } = string.Empty;
    public object? Payload { get; set; }
    public DateTimeOffset Timestamp { get; set; } = DateTimeOffset.UtcNow;
}
