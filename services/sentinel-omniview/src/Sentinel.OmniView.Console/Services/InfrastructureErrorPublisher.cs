using System.Text.Json;
using Azure.Messaging.ServiceBus;

namespace Sentinel.OmniView.Console.Services;

/// <summary>Routes console infrastructure failures to Service Bus (korenet-infrastructure-errors).</summary>
public interface IInfrastructureErrorPublisher
{
    Task PublishAsync(InfrastructureError error, CancellationToken ct = default);
}

public sealed record InfrastructureError(
    string Code,
    string Message,
    string Severity,
    string CorrelationId,
    IReadOnlyDictionary<string, string> Context);

public sealed class ServiceBusInfrastructureErrorPublisher : IInfrastructureErrorPublisher, IAsyncDisposable
{
    public const string Topic = "korenet-infrastructure-errors";
    public const string Source = "Sentinel.OmniView.Console";

    private readonly ILogger<ServiceBusInfrastructureErrorPublisher> _logger;
    private readonly ServiceBusClient? _client;
    private readonly ServiceBusSender? _sender;

    public ServiceBusInfrastructureErrorPublisher(ILogger<ServiceBusInfrastructureErrorPublisher> logger, IConfiguration configuration)
    {
        _logger = logger;
        var connectionString = ResolveConnectionString(configuration);
        if (string.IsNullOrWhiteSpace(connectionString))
        {
            _logger.LogError(
                "Infrastructure error routing to {Topic} is not configured: set ServiceBus:ConnectionString, ConnectionStrings:ServiceBus or SERVICEBUS_CONNECTION_STRING.",
                Topic);
            return;
        }
        _client = new ServiceBusClient(connectionString);
        _sender = _client.CreateSender(Topic);
    }

    /// <summary>
    /// Resolves the Service Bus connection string from the console's own keys and the
    /// names the umbrella Helm chart injects from korenet-secrets.
    /// </summary>
    public static string? ResolveConnectionString(IConfiguration configuration) => new[]
    {
        configuration["ServiceBus:ConnectionString"],
        Environment.GetEnvironmentVariable("KORENET_SERVICEBUS_CONNECTION"),
        configuration.GetConnectionString("ServiceBus"),
        configuration["AzureServiceBus:ConnectionString"],
        Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING"),
    }.FirstOrDefault(v => !string.IsNullOrWhiteSpace(v));

    public static string Serialize(InfrastructureError error, DateTimeOffset timestamp) => JsonSerializer.Serialize(new
    {
        correlationId = error.CorrelationId,
        severity = error.Severity,
        topic = Topic,
        source = Source,
        timestamp = timestamp.ToString("O"),
        error = new { code = error.Code, message = error.Message, category = "infrastructure" },
        context = error.Context,
    });

    public async Task PublishAsync(InfrastructureError error, CancellationToken ct = default)
    {
        if (_sender is null)
        {
            _logger.LogError(
                "Infrastructure error {Code} (correlationId {CorrelationId}) not routed to {Topic}: Service Bus is not configured.",
                error.Code, error.CorrelationId, Topic);
            return;
        }
        try
        {
            var message = new ServiceBusMessage(Serialize(error, DateTimeOffset.UtcNow))
            {
                ContentType = "application/json",
                Subject = error.Code,
                CorrelationId = error.CorrelationId,
            };
            message.ApplicationProperties["severity"] = error.Severity;
            message.ApplicationProperties["source"] = Source;
            await _sender.SendMessageAsync(message, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Failed to publish infrastructure error {Code} (correlationId {CorrelationId}) to {Topic}.",
                error.Code, error.CorrelationId, Topic);
        }
    }

    public async ValueTask DisposeAsync()
    {
        if (_sender is not null)
        {
            await _sender.DisposeAsync();
        }
        if (_client is not null)
        {
            await _client.DisposeAsync();
        }
    }
}
