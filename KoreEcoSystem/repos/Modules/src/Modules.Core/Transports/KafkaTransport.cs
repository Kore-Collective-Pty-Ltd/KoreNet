using Microsoft.Extensions.Logging;

namespace Modules.Core.Transports;

public sealed class KafkaTransportConnector : IConnectorPlugin
{
    private readonly ILogger<KafkaTransportConnector> _logger;
    public string ConnectorName => "Kafka";
    public string TransportType => "Kafka";

    public KafkaTransportConnector(ILogger<KafkaTransportConnector> logger) => _logger = logger;

    public Task<ValidationResult> ValidateSchemaAsync(string payload, CancellationToken ct = default)
        => Task.FromResult(new ValidationResult(!string.IsNullOrEmpty(payload), Array.Empty<string>()));

    public Task<string> TransformToCanonicalAsync(string payload, CancellationToken ct = default)
        => Task.FromResult(payload);

    public Task<string> TransformFromCanonicalAsync(string canonicalPayload, CancellationToken ct = default)
        => Task.FromResult(canonicalPayload);

    public Task<SignResult> SignOrVerifyWithLICKAsync(string canonicalPayload, string operation, CancellationToken ct = default)
        => Task.FromResult(new SignResult("pending", "pending", false));

    public Task<DispatchResult> DispatchAsync(string payload, IDictionary<string, string> metadata, CancellationToken ct = default)
    {
        _logger.LogInformation("Kafka dispatch: {PayloadLen} bytes", payload.Length);
        return Task.FromResult(new DispatchResult(Guid.NewGuid().ToString("N"), true, null));
    }

    public Task<ReceiptResult> ConfirmReceiptAsync(string dispatchId, CancellationToken ct = default)
        => Task.FromResult(new ReceiptResult(dispatchId, "Produced", DateTimeOffset.UtcNow));

    public Task EmitReconciliationEventAsync(string dispatchId, string status, CancellationToken ct = default)
    {
        _logger.LogInformation("Kafka reconciliation: {DispatchId} = {Status}", dispatchId, status);
        return Task.CompletedTask;
    }

    public Task<HealthCheckResult> HealthCheckAsync(CancellationToken ct = default)
        => Task.FromResult(new HealthCheckResult(true, null));
}
