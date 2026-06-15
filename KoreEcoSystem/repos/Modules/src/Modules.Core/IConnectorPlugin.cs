namespace Modules.Core;

public interface IConnectorPlugin
{
    string ConnectorName { get; }
    string TransportType { get; }

    Task<ValidationResult> ValidateSchemaAsync(string payload, CancellationToken ct = default);
    Task<string> TransformToCanonicalAsync(string payload, CancellationToken ct = default);
    Task<string> TransformFromCanonicalAsync(string canonicalPayload, CancellationToken ct = default);
    Task<SignResult> SignOrVerifyWithLICKAsync(string canonicalPayload, string operation, CancellationToken ct = default);
    Task<DispatchResult> DispatchAsync(string payload, IDictionary<string, string> metadata, CancellationToken ct = default);
    Task<ReceiptResult> ConfirmReceiptAsync(string dispatchId, CancellationToken ct = default);
    Task EmitReconciliationEventAsync(string dispatchId, string status, CancellationToken ct = default);
    Task<HealthCheckResult> HealthCheckAsync(CancellationToken ct = default);
}

public sealed record ValidationResult(bool IsValid, IReadOnlyList<string> Errors);
public sealed record SignResult(string Signature, string KeyId, bool IsValid);
public sealed record DispatchResult(string DispatchId, bool Success, string? ErrorMessage);
public sealed record ReceiptResult(string DispatchId, string Status, DateTimeOffset? ConfirmedAt);
public sealed record HealthCheckResult(bool IsHealthy, string? ErrorMessage);
