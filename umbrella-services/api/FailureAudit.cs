using System.Text.RegularExpressions;
using Azure.Identity;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace UmbrellaApi;

public interface IFailureAudit
{
    Task<string> RecordAsync(string correlationId, string errorType);
}

public sealed class FailureAudit : IFailureAudit, IAsyncDisposable
{
    public const string Topic = "korenet-infrastructure-errors";
    private readonly ServiceBusClient? client;
    private readonly ServiceBusSender? sender;
    private readonly ILogger<FailureAudit> logger;
    private readonly string? tenantId;

    public FailureAudit(IConfiguration configuration, ILogger<FailureAudit> logger)
    {
        this.logger = logger;
        var namespaceName = configuration["UMBRELLA_AUDIT_NAMESPACE"];
        var tenant = configuration["UMBRELLA_AUDIT_TENANT_ID"];
        if (namespaceName is null || !Regex.IsMatch(namespaceName, @"\A[a-zA-Z0-9][a-zA-Z0-9-]{4,48}[a-zA-Z0-9]\.servicebus\.windows\.net\z") ||
            !Guid.TryParse(tenant, out var parsedTenant) || parsedTenant == Guid.Empty)
            return;
        tenantId = parsedTenant.ToString();
        client = new ServiceBusClient(namespaceName, new DefaultAzureCredential(), new ServiceBusClientOptions
        {
            RetryOptions = new ServiceBusRetryOptions { MaxRetries = 0, TryTimeout = TimeSpan.FromSeconds(5) }
        });
        sender = client.CreateSender(Topic);
    }

    public FailureAudit(ServiceBusSender sender, string tenantId, ILogger<FailureAudit> logger)
    {
        this.sender = sender;
        this.tenantId = Guid.Parse(tenantId).ToString();
        this.logger = logger;
    }

    public async Task<string> RecordAsync(string correlationId, string errorType)
    {
        var eventId = Guid.NewGuid().ToString();
        if (sender is null)
        {
            LogUndelivered(correlationId, eventId, "NOT_CONFIGURED");
            return "NOT_CONFIGURED";
        }
        var message = new ServiceBusMessage(BinaryData.FromObjectAsJson(new
        {
            eventId, eventType = "umbrella.read.failed", source = "umbrella-api", severity = "HIGH",
            timestampUtc = DateTimeOffset.UtcNow, correlationId, causationId = correlationId,
            tenantId, error = new { code = "READ_BACKEND_FAILED", category = "infrastructure", type = errorType }
        })) { MessageId = eventId, CorrelationId = correlationId, Subject = "umbrella.read.failed", ContentType = "application/json" };
        try
        {
            using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            await sender.SendMessageAsync(message, deadline.Token);
            return "DELIVERED";
        }
        catch (Exception error) when (error is not OutOfMemoryException)
        {
            LogUndelivered(correlationId, eventId, error.GetType().Name);
            return "FAILED";
        }
    }

    private void LogUndelivered(string correlationId, string eventId, string reason) =>
        logger.LogError("eventType={EventType} source={Source} correlationId={CorrelationId} causationId={CausationId} eventId={EventId} severity={Severity} timestampUtc={TimestampUtc} delivery={Delivery} reason={Reason}",
            "umbrella.audit.undelivered", "umbrella-api", correlationId, correlationId, eventId, "HIGH", DateTimeOffset.UtcNow, "LOCAL_LOG_ONLY", reason);

    public async ValueTask DisposeAsync()
    {
        if (sender is not null) await sender.DisposeAsync();
        if (client is not null) await client.DisposeAsync();
    }
}