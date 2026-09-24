using System.Text;
using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace MSTeamsNotification.Module.Services;

/// <summary>Classification of a conversational-model failure, used to pick the EventBus topic and severity.</summary>
public enum ModelFailureCategory
{
    /// <summary>Endpoint/key not configured — deployment/config defect.</summary>
    NotConfigured,
    /// <summary>401/403 — bad or revoked key, disabled subscription.</summary>
    Auth,
    /// <summary>408/429/5xx or network/timeout — retryable upstream condition.</summary>
    Transient,
    /// <summary>4xx that is not auth (e.g. unsupported parameter, bad deployment name).</summary>
    Request,
    /// <summary>2xx but no usable content returned.</summary>
    EmptyContent
}

/// <summary>A single conversational-model failure with enough detail to route and triage it.</summary>
public sealed record ModelFailure(
    ModelFailureCategory Category,
    string Model,
    string Detail,
    int? StatusCode = null);

/// <summary>
/// Publishes conversational-model failures to the KoreNet EventBus so no model outage is silent
/// (doctrine: every caught error is logged AND published to its mapped Service Bus topic).
/// </summary>
public interface IConversationalModelErrorPublisher
{
    Task PublishModelFailureAsync(
        string personaName,
        ModelFailure failure,
        string correlationId,
        string causationId,
        bool fallbackSucceeded,
        CancellationToken cancellationToken = default);
}

/// <summary>
/// Service Bus-backed implementation. Constructed through <see cref="ServiceBusClientFactory"/>
/// (Workload Identity first, connection-string fallback). Fail-open by design: publishing is
/// best-effort and never breaks the user-facing chat turn — a publish failure is logged, not thrown.
///
/// Config (never inline — Key Vault / k8s secret injected):
///   Fleet:ServiceBusNamespaceFqdn / SERVICE_BUS_NAMESPACE_FQDN   preferred (Workload Identity)
///   Fleet:ServiceBusConnectionString / ServiceBus:ConnectionString  fallback
///   Conversational:ErrorBusEnabled    set false to disable publication (default true)
/// </summary>
public sealed class ServiceBusConversationalModelErrorPublisher : IConversationalModelErrorPublisher, IAsyncDisposable
{
    // Doctrine topic map: auth/credential failures are vault errors, everything else is infrastructure.
    private const string InfrastructureTopic = "korenet-infrastructure-errors";
    private const string VaultTopic = "korenet-vault-errors";

    private readonly ILogger<ServiceBusConversationalModelErrorPublisher> _logger;
    private readonly IConfiguration _configuration;
    private readonly SemaphoreSlim _initLock = new(1, 1);

    private ServiceBusClient? _client;
    private readonly Dictionary<string, ServiceBusSender> _senders = new(StringComparer.OrdinalIgnoreCase);
    private bool _initialised;
    private bool _disabled;

    private static readonly JsonSerializerOptions JsonOpts = new() { WriteIndented = false };

    public ServiceBusConversationalModelErrorPublisher(
        ILogger<ServiceBusConversationalModelErrorPublisher> logger,
        IConfiguration configuration)
    {
        _logger = logger;
        _configuration = configuration;
    }

    public async Task PublishModelFailureAsync(
        string personaName,
        ModelFailure failure,
        string correlationId,
        string causationId,
        bool fallbackSucceeded,
        CancellationToken cancellationToken = default)
    {
        var topic = failure.Category == ModelFailureCategory.Auth ? VaultTopic : InfrastructureTopic;
        var severity = ResolveSeverity(failure.Category, fallbackSucceeded);

        var envelope = new
        {
            correlationId,
            causationId,
            severity,
            topic,
            source = "msteams-notification.conversational-ai",
            component = "PrimaryOpusWithGptFallbackConversationalService",
            timestamp = DateTimeOffset.UtcNow.ToString("O"),
            eventType = fallbackSucceeded ? "model.primary.failed.fallback.served" : "model.all.failed",
            error = new
            {
                code = ResolveErrorCode(failure.Category),
                category = failure.Category.ToString(),
                message = failure.Detail,
                model = failure.Model,
                statusCode = failure.StatusCode
            },
            context = new { persona = personaName, fallbackSucceeded }
        };

        // Always log — the log line is the guaranteed record even if the bus is unreachable.
        _logger.LogError(
            "[{Persona}] model failure {Category} on {Model} (status {Status}) | fallbackSucceeded={Fallback} | correlationId={CorrelationId} | topic={Topic} severity={Severity}: {Detail}",
            personaName, failure.Category, failure.Model, failure.StatusCode, fallbackSucceeded,
            correlationId, topic, severity, failure.Detail);

        try
        {
            var sender = await GetSenderAsync(topic, cancellationToken);
            if (sender is null) return;

            var message = new ServiceBusMessage(BinaryData.FromString(JsonSerializer.Serialize(envelope, JsonOpts)))
            {
                ContentType = "application/json",
                Subject = envelope.eventType,
                CorrelationId = correlationId
            };
            message.ApplicationProperties["severity"] = severity;
            message.ApplicationProperties["source"] = "msteams-notification";
            message.ApplicationProperties["persona"] = personaName;

            await sender.SendMessageAsync(message, cancellationToken);
        }
        catch (Exception ex) when (!cancellationToken.IsCancellationRequested)
        {
            // Fail-open: a bus outage must never break the chat turn or mask the original model error.
            _logger.LogWarning(ex,
                "Failed to publish model-failure event to {Topic} (correlationId={CorrelationId}); log record retained",
                topic, correlationId);
        }
    }

    private static string ResolveSeverity(ModelFailureCategory category, bool fallbackSucceeded)
    {
        if (!fallbackSucceeded) return "CRITICAL";           // no model answered the user
        return category switch
        {
            ModelFailureCategory.Auth => "HIGH",              // credential/subscription problem
            ModelFailureCategory.NotConfigured => "HIGH",     // deployment defect
            ModelFailureCategory.Request => "HIGH",           // wrong model/param — won't self-heal
            _ => "MEDIUM"                                     // transient/empty, fallback covered it
        };
    }

    private static string ResolveErrorCode(ModelFailureCategory category) => category switch
    {
        ModelFailureCategory.NotConfigured => "MODEL_NOT_CONFIGURED",
        ModelFailureCategory.Auth => "MODEL_AUTH_FAILED",
        ModelFailureCategory.Transient => "MODEL_TRANSIENT_FAILURE",
        ModelFailureCategory.Request => "MODEL_REQUEST_REJECTED",
        ModelFailureCategory.EmptyContent => "MODEL_EMPTY_RESPONSE",
        _ => "MODEL_FAILURE"
    };

    private async ValueTask<ServiceBusSender?> GetSenderAsync(string topic, CancellationToken ct)
    {
        if (_disabled) return null;
        if (_initialised && _senders.TryGetValue(topic, out var existing)) return existing;

        await _initLock.WaitAsync(ct);
        try
        {
            if (_disabled) return null;
            if (_senders.TryGetValue(topic, out var cached)) return cached;

            if (!_initialised)
            {
                _initialised = true;

                if (!_configuration.GetValue("Conversational:ErrorBusEnabled", true))
                {
                    _logger.LogInformation("Conversational model-error bus publication disabled via Conversational:ErrorBusEnabled=false");
                    _disabled = true;
                    return null;
                }

                var fqdn = _configuration["Fleet:ServiceBusNamespaceFqdn"]
                    ?? Environment.GetEnvironmentVariable("SERVICE_BUS_NAMESPACE_FQDN")
                    ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_FQDN");

                var conn = _configuration["Fleet:ServiceBusConnectionString"]
                    ?? _configuration["ServiceBus:ConnectionString"]
                    ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("AZURE_SERVICE_BUS_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");

                _client = ServiceBusClientFactory.CreateFromExplicit(
                    fqdn,
                    conn,
                    _logger,
                    clientLabel: "conversational-model-error-publisher");

                if (_client is null)
                {
                    _logger.LogWarning(
                        "Conversational model-error publisher: bus client could not be constructed; " +
                        "model failures will be logged only");
                    _disabled = true;
                    return null;
                }
            }

            if (_client is null) return null;

            var sender = _client.CreateSender(topic);
            _senders[topic] = sender;
            return sender;
        }
        catch (Exception ex) when (!ct.IsCancellationRequested)
        {
            _logger.LogWarning(ex, "Could not create Service Bus sender for {Topic}; model failures will be logged only", topic);
            _disabled = true;
            return null;
        }
        finally
        {
            _initLock.Release();
        }
    }

    public async ValueTask DisposeAsync()
    {
        foreach (var sender in _senders.Values)
        {
            try { await sender.DisposeAsync(); } catch { /* disposal is best-effort */ }
        }
        _senders.Clear();

        if (_client is not null)
        {
            try { await _client.DisposeAsync(); } catch { /* disposal is best-effort */ }
        }

        _initLock.Dispose();
    }
}
