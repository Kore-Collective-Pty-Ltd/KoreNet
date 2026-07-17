namespace KoreMessages.Core.Models;

public sealed record MessageEnvelope
{
    public required string EnvelopeId { get; init; }
    public required string MessageType { get; init; }
    public required string SchemaType { get; init; }
    public required string SchemaVersion { get; init; }
    public required string RawPayload { get; init; }
    public required string CanonicalPayload { get; init; }
    public required string CanonicalHash { get; init; }
    public string? LickSignature { get; init; }
    public string? LickKeyId { get; init; }
    public DateTimeOffset Timestamp { get; init; } = DateTimeOffset.UtcNow;
    public string? CorrelationId { get; init; }
    public string? CausationId { get; init; }
    public string Status { get; init; } = "Received";
    public IDictionary<string, string> Headers { get; init; } = new Dictionary<string, string>();
}

public sealed record IdempotencyRecord
{
    public required string IdempotencyKey { get; init; }
    public required string EnvelopeId { get; init; }
    public required DateTimeOffset ProcessedAt { get; init; }
    public required string Result { get; init; }
}
