using Microsoft.Extensions.Logging;

namespace Modules.Core.Transports;

public sealed class WebhookTransportConnector : IConnectorPlugin
{
    private readonly ILogger<WebhookTransportConnector> _logger;
    public string ConnectorName => "Webhook";
    public string TransportType => "HTTPS";

    public WebhookTransportConnector(ILogger<WebhookTransportConnector> logger) => _logger = logger;

    public Task<ValidationResult> ValidateSchemaAsync(string payload, CancellationToken ct = default)
        => Task.FromResult(new ValidationResult(!string.IsNullOrEmpty(payload), Array.Empty<string>()));
    public Task<string> TransformToCanonicalAsync(string payload, CancellationToken ct = default) => Task.FromResult(payload);
    public Task<string> TransformFromCanonicalAsync(string p, CancellationToken ct = default) => Task.FromResult(p);
    public Task<SignResult> SignOrVerifyWithLICKAsync(string p, string op, CancellationToken ct = default)
        => Task.FromResult(new SignResult("pending", "pending", false));
    public Task<DispatchResult> DispatchAsync(string payload, IDictionary<string, string> metadata, CancellationToken ct = default)
    {
        _logger.LogInformation("Webhook dispatch: {Len} bytes", payload.Length);
        return Task.FromResult(new DispatchResult(Guid.NewGuid().ToString("N"), true, null));
    }
    public Task<ReceiptResult> ConfirmReceiptAsync(string id, CancellationToken ct = default)
        => Task.FromResult(new ReceiptResult(id, "Delivered", DateTimeOffset.UtcNow));
    public async Task EmitReconciliationEventAsync(string id, string s, CancellationToken ct = default)
    {
        _logger.LogInformation("Webhook reconciliation event emitted: {Id} status={Status}", id, s);
        await Task.CompletedTask;
    }
    public Task<HealthCheckResult> HealthCheckAsync(CancellationToken ct = default)
        => Task.FromResult(new HealthCheckResult(true, null));
}
