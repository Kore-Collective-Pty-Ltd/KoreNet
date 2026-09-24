using System.Text.Json.Serialization;

namespace KoreNet.Common.Eventing;

/// <summary>
/// Canonical envelope wrapping every domain event published to Azure Service Bus.
/// </summary>
public sealed record EventEnvelope
{
    public Guid Id { get; init; } = Guid.NewGuid();
    public required string Type { get; init; }
    public DateTimeOffset Ts { get; init; } = DateTimeOffset.UtcNow;
    public string? CorrelationId { get; init; }
    public string? CausationId { get; init; }
    public string? TenantId { get; init; }
    public int SchemaVersion { get; init; } = 1;

    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public object? Payload { get; init; }

    public static EventEnvelope Create<T>(
        string type,
        T payload,
        string? correlationId = null,
        string? causationId = null,
        string? tenantId = null) =>
        new()
        {
            Type = type,
            Payload = payload,
            CorrelationId = correlationId,
            CausationId = causationId,
            TenantId = tenantId
        };
}
