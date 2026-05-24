using System.Text;
using System.Text.Json;
using Azure.Identity;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Audit;
using KoreOps.PNR.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Services;

/// <summary>
/// Slice E: PNR preflight gate on the bus.
///
/// Subscribes to <c>korenet-payment-errors</c> and <c>korenet-settlement-errors</c>
/// in peek-lock mode. Every inbound message is:
///   1. Classified via <see cref="PnrErrorClassifier"/>.
///   2. LICK-signed and republished as a <c>pnr.policy.violation</c> event so
///      downstream PNR consumers see a single canonical violation stream.
///   3. Recorded into a sliding-window CRITICAL counter. When the window
///      threshold is exceeded and <c>AutoArmKillSwitchOnFlood</c> is set,
///      the kill-switch is auto-armed with a non-empty reason.
///
/// All consumed messages are completed even when downstream republish fails:
/// abandoning would cause redelivery and the violation publisher already has
/// its own audit trail. Failures inside the handler are surfaced through the
/// audit trail and log, never silently dropped.
/// </summary>
public sealed class PnrErrorBusConsumerService : BackgroundService
{
    private readonly IServiceProvider _serviceProvider;
    private readonly PnrErrorBusConsumerOptions _options;
    private readonly ILogger<PnrErrorBusConsumerService> _logger;

    private readonly object _criticalLock = new();
    private readonly LinkedList<DateTime> _recentCriticalUtc = new();

    private ServiceBusClient? _client;
    private readonly List<ServiceBusProcessor> _processors = new();

    public PnrErrorBusConsumerService(
        IServiceProvider serviceProvider,
        PnrErrorBusConsumerOptions options,
        ILogger<PnrErrorBusConsumerService> logger)
    {
        _serviceProvider = serviceProvider;
        _options = options;
        _logger = logger;
    }

    /// <summary>
    /// Resolves <see cref="IAuditTrail"/> from a fresh scope and writes a single
    /// entry.  <c>IAuditTrail</c> is registered as scoped in
    /// <c>Common.Fabric/DependencyInjection.cs</c>, so this BackgroundService
    /// (a singleton) must never hold a captured reference.
    /// </summary>
    private async Task LogAuditAsync(string eventType, object payload)
    {
        try
        {
            using var scope = _serviceProvider.CreateScope();
            var auditTrail = scope.ServiceProvider.GetRequiredService<IAuditTrail>();
            await auditTrail.LogAsync(eventType, payload);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex,
                "PnrErrorBusConsumerService: audit-trail write failed for {EventType}", eventType);
        }
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (!_options.Enabled)
        {
            _logger.LogInformation(
                "PnrErrorBusConsumerService disabled (PnrControlPlane:ErrorConsumer:Enabled=false)");
            return;
        }

        try
        {
            _client = BuildClient();
        }
        catch (Exception ex)
        {
            // Fail-closed visibility: do not crash the host (other PNR services
            // must keep serving the HTTP gate), but make sure the operator
            // sees that the consumer never came up.
            _logger.LogError(ex,
                "PnrErrorBusConsumerService could not initialize ServiceBusClient — consumer is OFFLINE");
            await LogAuditAsync("PnrErrorBusConsumerOffline", new
            {
                reason = ex.Message,
                _options.PaymentErrorsTopic,
                _options.SettlementErrorsTopic,
            });
            return;
        }

        foreach (var topic in new[] { _options.PaymentErrorsTopic, _options.SettlementErrorsTopic })
        {
            try
            {
                var processor = _client.CreateProcessor(topic, _options.SubscriptionName,
                    new ServiceBusProcessorOptions
                    {
                        AutoCompleteMessages = false,
                        MaxConcurrentCalls = 1,
                        PrefetchCount = 0,
                    });

                processor.ProcessMessageAsync += args => OnMessageAsync(topic, args);
                processor.ProcessErrorAsync += OnProcessorErrorAsync;

                await processor.StartProcessingAsync(stoppingToken);
                _processors.Add(processor);

                _logger.LogInformation(
                    "PnrErrorBusConsumerService subscribed to {Topic}/{Subscription}",
                    topic, _options.SubscriptionName);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "PnrErrorBusConsumerService failed to start processor for {Topic}/{Subscription}",
                    topic, _options.SubscriptionName);
                await LogAuditAsync("PnrErrorBusConsumerProcessorStartFailed", new
                {
                    topic,
                    _options.SubscriptionName,
                    reason = ex.Message,
                });
            }
        }

        try
        {
            await Task.Delay(Timeout.Infinite, stoppingToken);
        }
        catch (TaskCanceledException)
        {
            // expected on shutdown
        }
    }

    public override async Task StopAsync(CancellationToken cancellationToken)
    {
        foreach (var processor in _processors)
        {
            try
            {
                await processor.StopProcessingAsync(cancellationToken);
                await processor.DisposeAsync();
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "PnrErrorBusConsumerService: error stopping processor");
            }
        }
        _processors.Clear();

        if (_client is not null)
        {
            try
            {
                await _client.DisposeAsync();
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "PnrErrorBusConsumerService: error disposing ServiceBusClient");
            }
            _client = null;
        }

        await base.StopAsync(cancellationToken);
    }

    private async Task OnMessageAsync(string topic, ProcessMessageEventArgs args)
    {
        var body = args.Message.Body.ToString();
        var classification = PnrErrorClassifier.Classify(topic, body);

        // Record CRITICAL events for flood detection (sliding window).
        var floodTripped = false;
        if (classification.Severity == PnrErrorSeverity.Critical)
        {
            floodTripped = RecordCriticalAndCheckFlood(DateTime.UtcNow);
        }

        // Republish as a canonical pnr.policy.violation envelope. Resolve the
        // publisher / kill-switch / audit-trail through a scope because they
        // are registered as scoped (per-request) services and this hosted
        // service is a singleton — capturing them in the constructor would be
        // a captive-dependency bug.
        using var scope = _serviceProvider.CreateScope();
        var publisher = scope.ServiceProvider.GetRequiredService<IPnrEventBusPublisher>();
        var auditTrail = scope.ServiceProvider.GetRequiredService<IAuditTrail>();
        var tenantId = scope.ServiceProvider
            .GetRequiredService<IConfiguration>()["PnrControlPlane:TenantId"]
            ?? "korenet-production";

        var correlationId = TryParseGuid(classification.CorrelationId) ?? Guid.NewGuid();
        var envelope = new PnrEventEnvelope
        {
            EventType = PnrTopicRegistry.PolicyViolation,
            CorrelationId = correlationId,
            CausationId = Guid.NewGuid(),
            TenantId = tenantId,
            Payload = new
            {
                sourceTopic = classification.SourceTopic,
                source = classification.Source,
                evt = classification.Event,
                severity = classification.Severity.ToString().ToUpperInvariant(),
                reason = classification.Reason,
                parseSucceeded = classification.ParseSucceeded,
                floodTripped,
                rawCorrelationId = classification.CorrelationId,
            }
        };

        try
        {
            await publisher.PublishAsync(envelope, args.CancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "PnrErrorBusConsumerService: failed to republish pnr.policy.violation for {Topic}",
                topic);
            try
            {
                await auditTrail.LogAsync("PnrErrorBusConsumerRepublishFailed", new
                {
                    topic,
                    classification.Severity,
                    reason = ex.Message,
                });
            }
            catch (Exception auditEx)
            {
                _logger.LogWarning(auditEx,
                    "PnrErrorBusConsumerService: audit-trail write failed after republish failure on {Topic}",
                    topic);
            }
        }

        if (floodTripped && _options.AutoArmKillSwitchOnFlood)
        {
            await TryAutoArmKillSwitchAsync(scope.ServiceProvider, auditTrail, classification, args.CancellationToken);
        }

        try
        {
            await args.CompleteMessageAsync(args.Message, args.CancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex,
                "PnrErrorBusConsumerService: CompleteMessageAsync failed for {Topic}; message will be redelivered",
                topic);
        }
    }

    private async Task TryAutoArmKillSwitchAsync(
        IServiceProvider scopedProvider,
        IAuditTrail auditTrail,
        PnrErrorClassification classification,
        CancellationToken ct)
    {
        var killSwitch = scopedProvider.GetRequiredService<IPnrKillSwitchService>();
        var stateStore = scopedProvider.GetRequiredService<IPnrGoLiveStateStore>();

        if (stateStore.IsKillSwitchArmed)
        {
            _logger.LogInformation(
                "PnrErrorBusConsumerService: flood condition observed but kill-switch already armed");
            return;
        }

        var armedBy = string.IsNullOrWhiteSpace(_options.AutoArmActor)
            ? "PnrErrorBusConsumerService"
            : _options.AutoArmActor!;
        var reason =
            $"AUTO-ARM: CRITICAL flood on {classification.SourceTopic} " +
            $"(threshold={_options.CriticalFloodThreshold} in {_options.CriticalFloodWindowSeconds}s)";

        var request = new PnrKillSwitchArmRequest { ArmedBy = armedBy, Reason = reason };

        try
        {
            var result = await killSwitch.ArmAsync(request, ct);
            await auditTrail.LogAsync("PnrErrorBusConsumerAutoArm", new
            {
                request.ArmedBy,
                request.Reason,
                result.Success,
                result.Error,
                topic = classification.SourceTopic,
            });

            if (!result.Success)
            {
                _logger.LogError(
                    "PnrErrorBusConsumerService: auto-arm kill-switch FAILED — {Error}",
                    result.Error);
            }
            else
            {
                _logger.LogWarning(
                    "PnrErrorBusConsumerService: AUTO-ARMED kill-switch due to CRITICAL flood on {Topic}",
                    classification.SourceTopic);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "PnrErrorBusConsumerService: unhandled exception while auto-arming kill-switch");
            try
            {
                await auditTrail.LogAsync("PnrErrorBusConsumerAutoArmException", new
                {
                    reason = ex.Message,
                    topic = classification.SourceTopic,
                });
            }
            catch (Exception auditEx)
            {
                _logger.LogWarning(auditEx,
                    "PnrErrorBusConsumerService: audit-trail write failed inside auto-arm exception handler");
            }
        }
    }

    private Task OnProcessorErrorAsync(ProcessErrorEventArgs args)
    {
        _logger.LogError(args.Exception,
            "PnrErrorBusConsumerService: processor error on entity {Entity}, source {Source}",
            args.EntityPath, args.ErrorSource);
        return Task.CompletedTask;
    }

    private bool RecordCriticalAndCheckFlood(DateTime nowUtc)
    {
        lock (_criticalLock)
        {
            _recentCriticalUtc.AddLast(nowUtc);
            var window = TimeSpan.FromSeconds(Math.Max(1, _options.CriticalFloodWindowSeconds));
            var cutoff = nowUtc - window;

            while (_recentCriticalUtc.First is { } first && first.Value < cutoff)
            {
                _recentCriticalUtc.RemoveFirst();
            }

            return PnrErrorClassifier.IsFloodCondition(
                _recentCriticalUtc,
                nowUtc,
                window,
                _options.CriticalFloodThreshold);
        }
    }

    private ServiceBusClient BuildClient()
    {
        // Workload Identity / OIDC is the documented-preferred credential path
        // for PnrErrorBusConsumerOptions; the connection-string slot is a
        // fallback for environments where Workload Identity is not yet
        // available.  Check FQDN first so a co-configured connection string
        // (e.g. shared with MessageBus:ServiceBusConnectionString) does not
        // silently demote a Workload-Identity-enabled deployment.
        if (!string.IsNullOrWhiteSpace(_options.ServiceBusNamespaceFqdn))
        {
            return new ServiceBusClient(_options.ServiceBusNamespaceFqdn, new DefaultAzureCredential());
        }

        if (!string.IsNullOrWhiteSpace(_options.ServiceBusConnectionString))
        {
            return new ServiceBusClient(_options.ServiceBusConnectionString);
        }

        throw new InvalidOperationException(
            "PnrErrorBusConsumerService requires either a Service Bus namespace FQDN " +
            "(PnrControlPlane:ErrorConsumer:ServiceBusNamespaceFqdn — preferred, used with Workload Identity) " +
            "or a connection string (PnrControlPlane:ErrorConsumer:ServiceBusConnectionString — fallback).");
    }

    private static Guid? TryParseGuid(string? value)
    {
        if (string.IsNullOrWhiteSpace(value)) return null;
        return Guid.TryParse(value, out var g) ? g : null;
    }
}
