namespace KoreNet.Shared.Core.Abstractions;

public interface ISchemaValidator
{
    Task<SchemaValidationResult> ValidateAsync(string schemaType, string payload, CancellationToken cancellationToken = default);
}

public sealed record SchemaValidationResult
{
    public required bool IsValid { get; init; }
    public IReadOnlyList<string> Errors { get; init; } = Array.Empty<string>();
    public required string SchemaType { get; init; }
    public required string SchemaVersion { get; init; }
}
