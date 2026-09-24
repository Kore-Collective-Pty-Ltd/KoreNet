namespace KoreNet.Shared.Core.Models;

public sealed record CanonicalEnvelope
{
    public required string EnvelopeId { get; init; }
    public required string MessageType { get; init; }
    public required string SchemaVersion { get; init; }
    public required string Payload { get; init; }
    public required string CanonicalHash { get; init; }
    public required string LickSignature { get; init; }
    public required string LickKeyId { get; init; }
    public required string LickAlgorithm { get; init; }
    public DateTimeOffset Timestamp { get; init; } = DateTimeOffset.UtcNow;
    public string? CorrelationId { get; init; }
    public string? CausationId { get; init; }
    public IDictionary<string, string> Metadata { get; init; } = new Dictionary<string, string>();
}
