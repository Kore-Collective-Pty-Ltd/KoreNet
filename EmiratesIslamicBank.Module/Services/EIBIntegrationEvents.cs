using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Messaging;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace EmiratesIslamicBank.Module.Services;

public interface IEIBIntegrationEvents
{
    bool IsConfigured { get; }
    Task RejectAsync(string code, string category);
}

public sealed class EIBEventDeliveryException : InvalidOperationException
{
    public EIBEventDeliveryException() : base("EIB error-event delivery is unconfirmed") { }
}

public sealed class EIBIntegrationEvents : IEIBIntegrationEvents, IAsyncDisposable
{
    private readonly ServiceBusClient? _client;
    private readonly ILogger<EIBIntegrationEvents> _logger;
    private readonly IHttpContextAccessor _context;

    public bool IsConfigured => _client is not null;

    public EIBIntegrationEvents(IConfiguration configuration,
        ILogger<EIBIntegrationEvents> logger, IHttpContextAccessor context,
        ServiceBusClient? client = null)
    {
        _logger = logger;
        _context = context;
        _client = client ?? ServiceBusClientFactory.Create(configuration, logger,
            new ServiceBusClientFactoryOptions
            {
                ConfigurationSection = "MessageBus",
                ClientLabel = "emirates-islamic-bank-errors"
            });
    }

    public async Task RejectAsync(string code, string category)
    {
        var headers = _context.HttpContext?.Request.Headers;
        var correlationId = Guid.TryParse(headers?["X-Correlation-ID"].ToString(), out var supplied)
            ? supplied.ToString() : Guid.NewGuid().ToString();
        var topic = category == "vault" ? "korenet-vault-errors"
            : category == "compliance" ? "korenet-compliance-errors"
            : "korenet-infrastructure-errors";
        var payload = new
        {
            correlationId,
            causationId = correlationId,
            timestampUtc = DateTimeOffset.UtcNow,
            severity = "HIGH",
            source = "EmiratesIslamicBank.Module",
            eventType = "eib.webhook.rejected",
            error = new { code, category, message = "Webhook rejected; request details redacted" }
        };
        var json = JsonSerializer.Serialize(payload);
        _logger.LogError("{EibErrorEvent}", json);
        try
        {
            if (_client is null) throw new EIBEventDeliveryException();
            await using var sender = _client.CreateSender(topic);
            var message = new ServiceBusMessage(json)
            {
                CorrelationId = correlationId,
                Subject = payload.eventType,
                ContentType = "application/json"
            };
            EventEnvelopeStamping.Apply(message, payload, "service:emirates-islamic-bank-module"); // PUB-05
            await sender.SendMessageAsync(message);
        }
        catch (Exception)
        {
            _logger.LogError("{EibDeliveryError}", JsonSerializer.Serialize(new
            {
                correlationId,
                causationId = correlationId,
                timestampUtc = DateTimeOffset.UtcNow,
                source = "EmiratesIslamicBank.Module",
                severity = "HIGH",
                eventType = "eib.error.delivery_unconfirmed",
                code
            }));
            throw new EIBEventDeliveryException();
        }
    }

    public async ValueTask DisposeAsync()
    {
        if (_client is not null) await _client.DisposeAsync();
    }
}
