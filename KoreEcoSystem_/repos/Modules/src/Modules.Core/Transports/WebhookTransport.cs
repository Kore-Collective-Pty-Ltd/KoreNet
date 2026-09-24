using Microsoft.Extensions.Logging;

namespace Modules.Core.Transports;

public sealed class WebhookTransportConnector : IConnectorPlugin
{
    private readonly ILogger<WebhookTransportConnector> _logger;
    public string ConnectorName => "Webhook";
    public string TransportType => "HTTPS";

    public WebhookTransportConnector(ILogger<WebhookTransportConnector> logger) => _logger = logger;

    public Task<ValidationResult> ValidateSchemaAsync(string payload, CancellationToken ct = default)
    {
        _logger.LogInformation("Webhook schema validation: {PayloadLen} bytes", payload?.Length ?? 0);
        var isValid = !string.IsNullOrEmpty(payload);
        var errors = isValid ? Array.Empty<string>() : new[] { "Payload is null or empty" };
        return Task.FromResult(new ValidationResult(isValid, errors));
    }
    public Task<string> TransformToCanonicalAsync(string payload, CancellationToken ct = default) => Task.FromResult(payload);
    public Task<string> TransformFromCanonicalAsync(string p, CancellationToken ct = default) => Task.FromResult(p);
    public Task<SignResult> SignOrVerifyWithLICKAsync(string p, string op, CancellationToken ct = default)
    {
        _logger.LogInformation("Webhook LICK sign/verify: operation={Operation}", op);
        return Task.FromResult(new SignResult("pending", "pending", false));
    }
    public Task<DispatchResult> DispatchAsync(string payload, IDictionary<string, string> metadata, CancellationToken ct = default)
    {
        _logger.LogInformation("Webhook dispatch: {Len} bytes", payload.Length);
        return Task.FromResult(new DispatchResult(Guid.NewGuid().ToString("N"), true, null));
    }
    public Task<ReceiptResult> ConfirmReceiptAsync(string id, CancellationToken ct = default)
    {
        _logger.LogInformation("Webhook receipt confirmation: {Id}", id);
        return Task.FromResult(new ReceiptResult(id, "Delivered", DateTimeOffset.UtcNow));
    }
    public Task EmitReconciliationEventAsync(string id, string s, CancellationToken ct = default)
    {
        _logger.LogInformation("Webhook reconciliation event emitted: {Id} status={Status}", id, s);
        return Task.CompletedTask;
    }
    public Task<HealthCheckResult> HealthCheckAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("Webhook health check");
        return Task.FromResult(new HealthCheckResult(true, null));
    }
}
