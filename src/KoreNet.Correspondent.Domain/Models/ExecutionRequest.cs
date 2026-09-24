namespace KoreNet.Correspondent.Domain.Models;

public sealed class ExecutionRequest
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string ConnectorId { get; set; } = string.Empty;
    public Guid CorridorId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTimeOffset RequestedUtc { get; set; } = DateTimeOffset.UtcNow;
}
