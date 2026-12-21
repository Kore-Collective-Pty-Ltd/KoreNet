namespace KoreNet.Shared.Core.Models;

public sealed record ReadinessIncident
{
    public required string IncidentId { get; init; }
    public required string ServiceName { get; init; }
    public required DateTimeOffset Timestamp { get; init; }
    public required IReadOnlyList<string> FailedDependencies { get; init; }
    public string? LickSignature { get; init; }
    public string? LickKeyId { get; init; }
    public required string MachineName { get; init; }
    public required string Severity { get; init; }
}
