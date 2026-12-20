using System.Text;
using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;

namespace KoreTradeX.Module.Services;

public sealed record InfrastructureErrorEvent(
    string CorrelationId,
    string CausationId,
    string Severity,
    string Component,
    string ErrorCode,
    string Source,
    DateTimeOffset Timestamp,
    object Context);

public interface IInfrastructureErrorPublisher
{
    Task PublishAsync(InfrastructureErrorEvent errorEvent, CancellationToken cancellationToken = default);
}

public sealed class ServiceBusInfrastructureErrorPublisher : IInfrastructureErrorPublisher, IAsyncDisposable
{
    private const string Topic = "korenet-infrastructure-errors";
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);
    private readonly ServiceBusClient _client;
    private readonly ServiceBusSender _sender;

    public ServiceBusInfrastructureErrorPublisher(
        IConfiguration configuration,
        ILogger<ServiceBusInfrastructureErrorPublisher> logger)
    {
        _client = ServiceBusClientFactory.Create(configuration, logger, new ServiceBusClientFactoryOptions
        {
            ConfigurationSection = "MessageBus",
            ClientLabel = "koretradex-infrastructure-error-publisher",
            FqdnEnvVars = ["SERVICE_BUS_NAMESPACE_FQDN", "AZURE_SERVICEBUS_FQDN"],
            ConnectionStringEnvVars = [
                "AZURE_SERVICEBUS_CONNECTION_STRING",
                "AZURE_SERVICE_BUS_CONNECTION_STRING",
                "SERVICEBUS_CONNECTION_STRING",
                "SERVICE_BUS_CONNECTION_STRING"
            ]
        }) ?? throw new InvalidOperationException(
            "KoreTradeX infrastructure error routing requires Azure Service Bus configuration");
        _sender = _client.CreateSender(Topic);
    }

    public async Task PublishAsync(InfrastructureErrorEvent errorEvent, CancellationToken cancellationToken = default)
    {
        var json = JsonSerializer.Serialize(errorEvent, JsonOptions);
        var message = new ServiceBusMessage(Encoding.UTF8.GetBytes(json))
        {
            Subject = errorEvent.ErrorCode,
            ContentType = "application/json",
            CorrelationId = errorEvent.CorrelationId,
            MessageId = Guid.NewGuid().ToString()
        };
        message.ApplicationProperties["correlationId"] = errorEvent.CorrelationId;
        message.ApplicationProperties["causationId"] = errorEvent.CausationId;
        message.ApplicationProperties["severity"] = errorEvent.Severity;
        message.ApplicationProperties["component"] = errorEvent.Component;
        message.ApplicationProperties["errorCode"] = errorEvent.ErrorCode;
        message.ApplicationProperties["source"] = errorEvent.Source;
        message.ApplicationProperties["schemaVersion"] = "1.0";
        EventEnvelopeStamping.Apply(message, errorEvent, "service:koretradex-module"); // PUB-05
        await _sender.SendMessageAsync(message, cancellationToken);
    }

    public async ValueTask DisposeAsync()
    {
        await _sender.DisposeAsync();
        await _client.DisposeAsync();
    }
}

public sealed class KoreTradeXAuditTrail(
    ILogger<KoreTradeXAuditTrail> logger,
    IInfrastructureErrorPublisher errorPublisher,
    IHttpContextAccessor httpContextAccessor) : IAuditTrail
{
    public async Task LogAsync(string action, object data)
    {
        var timestamp = DateTimeOffset.UtcNow;
        var headers = httpContextAccessor.HttpContext?.Request.Headers;
        var correlationId = ValidUuid(headers?["X-Correlation-Id"].ToString()) ?? Guid.NewGuid().ToString();
        var causationId = ValidUuid(headers?["X-Causation-Id"].ToString()) ?? correlationId;
        logger.LogInformation(
            "KoreTradeX audit; action={Action}; correlationId={CorrelationId}; severity={Severity}; timestamp={Timestamp}; source={Source}; data={Data}",
            action, correlationId, action == "SimulationGuardViolation" ? "CRITICAL" : "LOW",
            timestamp, "koretradex", JsonSerializer.Serialize(data));
        if (action != "SimulationGuardViolation") return;

        var eventContext = BuildGuardContext(data);
        await errorPublisher.PublishAsync(new InfrastructureErrorEvent(
            correlationId,
            causationId,
            "CRITICAL",
            "KoreTradeX.Module",
            "SIMULATION_MODE_BLOCKED",
            "koretradex",
            timestamp,
            eventContext));
    }

    private static object BuildGuardContext(object data)
    {
        var source = JsonSerializer.SerializeToElement(data);
        return new
        {
            koreId = ReadString(source, "koreId"),
            rejectionType = ReadString(source, "rejectionType"),
            rejectionDetail = ReadString(source, "rejectionDetail"),
            path = ReadString(source, "path"),
            method = ReadString(source, "method")
        };
    }

    private static string? ReadString(JsonElement source, string propertyName) =>
        source.TryGetProperty(propertyName, out var value) && value.ValueKind == JsonValueKind.String
            ? value.GetString()
            : null;

    private static string? ValidUuid(string? value) => Guid.TryParse(value, out var parsed)
        ? parsed.ToString()
        : null;

    public Task LogAsync(AuditEntry entry) => LogAsync(entry.Action, new
    {
        entry.Entity,
        entry.EntityId,
        entry.Details,
        entry.Timestamp
    });

    public Task LogSecurityEventAsync(string eventType, string userId, object details) =>
        LogAsync("SECURITY_EVENT", new { eventType, userId, details });

    public Task LogVaultOperationAsync(string vaultId, string operation, object details) =>
        LogAsync("VAULT_OPERATION", new { vaultId, operation, details });

    public Task LogComplianceEventAsync(string complianceType, object data) =>
        LogAsync("COMPLIANCE", new { complianceType, data });
}
