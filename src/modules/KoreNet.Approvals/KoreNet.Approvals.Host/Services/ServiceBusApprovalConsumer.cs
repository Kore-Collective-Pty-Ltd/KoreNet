using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Common.Fabric.RetroOps.Idempotency;
using Common.Fabric.Security;
using KoreNet.Approvals.Application.Services;
using KoreNet.Common.Eventing;
using Microsoft.Extensions.Options;

namespace KoreNet.Approvals.Host.Services;

/// <summary>
/// Background consumer that drains the canonical <c>korenet-graph-events</c> Service Bus
/// topic and maps eligible Graph notifications into approval requests.
///
/// Peek-lock discipline: every message is explicitly completed, abandoned (transient
/// failure → redelivery) or dead-lettered (poison / business-rule violation). Errors are
/// never swallowed — they are logged with correlationId and routed to the infrastructure
/// error topic when an <see cref="IEventPublisher"/> is available.
/// </summary>
public sealed class ServiceBusApprovalConsumer : BackgroundService
{
    private const string Component = "approvals-sb-consumer";
    private const string LickSignatureHeader = "X-Kore-LICK-Signature";
    private const string LickTimestampHeader = "X-Kore-LICK-Timestamp";

    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web)
    {
        PropertyNameCaseInsensitive = true
    };

    private readonly ApprovalsConsumerOptions _options;
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly GraphApprovalMapper _graphMapper;
    private readonly ApprovalsConsumerHealthState _healthState;
    private readonly ILogger<ServiceBusApprovalConsumer> _logger;

    private ServiceBusClient? _client;
    private ServiceBusProcessor? _processor;

    public ServiceBusApprovalConsumer(
        IOptions<ApprovalsConsumerOptions> options,
        IServiceScopeFactory scopeFactory,
        GraphApprovalMapper graphMapper,
        ApprovalsConsumerHealthState healthState,
        ILogger<ServiceBusApprovalConsumer> logger)
    {
        _options = options.Value;
        _scopeFactory = scopeFactory;
        _graphMapper = graphMapper;
        _healthState = healthState;
        _logger = logger;
    }

    /// <summary>
    /// Returns true for transient Service Bus processor faults that the client continues
    /// to retry. These point-in-time receive failures must not permanently latch consumer
    /// readiness when no messages arrive to prove recovery.
    /// </summary>
    public static bool IsTransientProcessorError(Exception exception) =>
        exception is TimeoutException
        || exception is ServiceBusException { IsTransient: true };

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (string.IsNullOrWhiteSpace(_options.ConnectionString))
        {
            _healthState.MarkFailed("Service Bus connection string is not configured.");
            _logger.LogError(
                "ApprovalsConsumer unavailable: no Service Bus connection string configured (topic={Topic}, subscription={Subscription}).",
                _options.TopicName, _options.SubscriptionName);
            return;
        }

        _healthState.MarkStarting();
        try
        {
            using (var scope = _scopeFactory.CreateScope())
            {
                ApprovalsConsumerDependencies.Validate(scope.ServiceProvider);
            }

            _client = new ServiceBusClient(_options.ConnectionString);
            _processor = _client.CreateProcessor(_options.TopicName, _options.SubscriptionName, new ServiceBusProcessorOptions
            {
                AutoCompleteMessages = false,
                MaxConcurrentCalls = Math.Max(1, _options.MaxConcurrentCalls),
                PrefetchCount = Math.Max(0, _options.PrefetchCount),
                ReceiveMode = ServiceBusReceiveMode.PeekLock
            });

            _processor.ProcessMessageAsync += OnMessageAsync;
            _processor.ProcessErrorAsync += OnProcessorErrorAsync;

            await _processor.StartProcessingAsync(stoppingToken);
            _healthState.MarkReady();
            _logger.LogInformation(
                "ApprovalsConsumer started: topic={Topic}, subscription={Subscription}, maxConcurrent={MaxConcurrent}.",
                _options.TopicName, _options.SubscriptionName, _options.MaxConcurrentCalls);

            await Task.Delay(Timeout.Infinite, stoppingToken);
        }
        catch (OperationCanceledException)
        {
            // graceful shutdown
        }
        catch (Exception ex)
        {
            _healthState.MarkFailed(ex.GetType().Name);
            _logger.LogCritical(ex,
                "ApprovalsConsumer failed to start. Readiness is failing. Topic={Topic}, subscription={Subscription}.",
                _options.TopicName, _options.SubscriptionName);
            await PublishErrorAsync(
                ErrorCodes.UnhandledException,
                $"ApprovalsConsumer startup failed: {ex.Message}",
                "approvals-consumer-startup",
                ErrorSeverity.Critical,
                CancellationToken.None);
        }
    }

    private async Task OnMessageAsync(ProcessMessageEventArgs args)
    {
        _healthState.MarkReady();
        var message = args.Message;
        var correlationId = message.CorrelationId is { Length: > 0 }
            ? message.CorrelationId
            : message.MessageId;

        EventEnvelope? envelope = null;
        GraphBusEnvelope? graphEnvelope = null;
        var rawBody = message.Body.ToString();
        try
        {
            using var document = JsonDocument.Parse(rawBody);
            var root = document.RootElement;
            var isGraphEnvelope = root.TryGetProperty("topic", out var topic)
                && topic.ValueKind == JsonValueKind.String
                && string.Equals(topic.GetString(), "korenet-graph-events", StringComparison.Ordinal);

            if (isGraphEnvelope)
            {
                graphEnvelope = JsonSerializer.Deserialize<GraphBusEnvelope>(rawBody, JsonOptions);
            }
            else
            {
                envelope = JsonSerializer.Deserialize<EventEnvelope>(rawBody, JsonOptions);
            }
        }
        catch (JsonException ex)
        {
            await DeadLetterAsync(args, "malformed-envelope", ex, correlationId);
            return;
        }

        if (graphEnvelope is null && (envelope is null || string.IsNullOrWhiteSpace(envelope.Type)))
        {
            await DeadLetterAsync(args, "missing-type", null, correlationId);
            return;
        }

        var type = graphEnvelope is null ? envelope!.Type.Trim() : $"graph.{graphEnvelope.ChangeType}";
        using var logScope = _logger.BeginScope(new Dictionary<string, object>
        {
            ["correlationId"] = correlationId,
            ["messageId"] = message.MessageId,
            ["eventType"] = type
        });

        try
        {
            using var scope = _scopeFactory.CreateScope();

            // (1) LICK inbound-signature verification (AGENTS.md: LICK signature verified on
            //     inbound). A present-but-invalid signature is ALWAYS rejected; missing/absent
            //     signatures are rejected only when RequireLickSignature is enabled.
            if (VerifyLickSignature(scope.ServiceProvider, message, correlationId) == LickCheck.Invalid)
            {
                await DeadLetterAsync(args, "lick-verification-failed", null, correlationId);
                return;
            }

            // (2) Idempotency — Service Bus is at-least-once; never process the same approval
            //     twice. Dedupe on the stable broker MessageId.
            var idempotencyKey = $"approvals:{message.MessageId}";
            if (await AlreadyProcessedAsync(scope.ServiceProvider, idempotencyKey, correlationId, args.CancellationToken))
            {
                _logger.LogInformation(
                    "Approval message already processed (idempotent skip): type={EventType}, key={IdempotencyKey}.",
                    type, idempotencyKey);
                await args.CompleteMessageAsync(message, args.CancellationToken);
                return;
            }

            var approvals = scope.ServiceProvider.GetRequiredService<IApprovalsService>();

            bool handled;
            if (graphEnvelope is not null)
            {
                var notification = graphEnvelope.ToNotification(rawBody);
                var request = _graphMapper.Map(notification);
                if (request is null)
                {
                    await MarkProcessedAsync(scope.ServiceProvider, idempotencyKey, correlationId, args.CancellationToken);
                    await args.CompleteMessageAsync(message, args.CancellationToken);
                    _logger.LogInformation("Graph notification intentionally filtered: type={EventType}.", type);
                    return;
                }

                await approvals.RequestApprovalAsync(
                    request.TenantId,
                    request.SubjectType,
                    request.SubjectId,
                    request.PolicyKey,
                    request.RequestedBy,
                    request.RequestPayloadJson,
                    correlationId,
                    request.ExpiresAt,
                    ApprovalMessageDispatcher.ConsumerActor,
                    args.CancellationToken);
                handled = true;
            }
            else
            {
                handled = await ApprovalMessageDispatcher.DispatchAsync(
                    type, envelope!, approvals, correlationId, args.CancellationToken);
            }

            if (!handled)
            {
                await DeadLetterAsync(args, "unknown-type", null, correlationId);
                return;
            }

            await MarkProcessedAsync(scope.ServiceProvider, idempotencyKey, correlationId, args.CancellationToken);
            await args.CompleteMessageAsync(message, args.CancellationToken);
            _logger.LogInformation("Approval message processed: type={EventType}.", type);
        }
        catch (Exception ex) when (ApprovalMessageDispatcher.IsPermanent(ex))
        {
            await DeadLetterAsync(args, "business-rule-violation", ex, correlationId);
        }
        catch (Exception ex)
        {
            // Transient — abandon for redelivery. Broker auto-DLQs after max delivery count.
            _logger.LogError(ex,
                "Transient failure processing approval message type={EventType}; abandoning for retry. CorrelationId={CorrelationId}",
                type, correlationId);
            await PublishErrorAsync(ErrorCodes.UnhandledException, ex.Message, correlationId, ErrorSeverity.Error, args.CancellationToken);
            await args.AbandonMessageAsync(message, cancellationToken: args.CancellationToken);
        }
    }

    private async Task DeadLetterAsync(ProcessMessageEventArgs args, string reason, Exception? ex, string correlationId)
    {
        _logger.LogError(ex,
            "Dead-lettering approval message: reason={Reason}, messageId={MessageId}, correlationId={CorrelationId}",
            reason, args.Message.MessageId, correlationId);

        await PublishErrorAsync(
            ErrorCodes.UnhandledException,
            $"Dead-lettered approval message ({reason}): {ex?.Message ?? "n/a"}",
            correlationId,
            ErrorSeverity.Error,
            args.CancellationToken);

        await args.DeadLetterMessageAsync(
            args.Message,
            deadLetterReason: reason,
            deadLetterErrorDescription: ex?.Message,
            cancellationToken: args.CancellationToken);
    }

    private async Task OnProcessorErrorAsync(ProcessErrorEventArgs args)
    {
        var isTransient = IsTransientProcessorError(args.Exception);
        if (!isTransient)
        {
            // Non-transient failures (for example authorization or entity configuration)
            // recur indefinitely; keep those visible through readiness.
            _healthState.MarkFailed(args.Exception.GetType().Name);
        }

        if (isTransient)
        {
            // ServiceBusProcessor continues its receive/retry loop after transient faults.
            // A point-in-time network or service blip therefore must not become a permanent
            // readiness failure merely because the subscription has no messages to process.
            _logger.LogWarning(args.Exception,
                "Transient ApprovalsConsumer processor error; processor retry loop remains active. source={ErrorSource}, entity={EntityPath}.",
                args.ErrorSource, args.EntityPath);
        }
        else
        {
            _logger.LogError(args.Exception,
                "ApprovalsConsumer processor error: source={ErrorSource}, entity={EntityPath}.",
                args.ErrorSource, args.EntityPath);
        }

        await PublishErrorAsync(
            ErrorCodes.UnhandledException,
            args.Exception.Message,
            $"processor-{Guid.NewGuid():N}",
            isTransient ? ErrorSeverity.Warning : ErrorSeverity.Error,
            CancellationToken.None);
    }

    private async Task PublishErrorAsync(
        string errorCode, string message, string correlationId, ErrorSeverity severity, CancellationToken ct)
    {
        try
        {
            using var scope = _scopeFactory.CreateScope();
            var publisher = scope.ServiceProvider.GetRequiredService<IEventPublisher>();

            var error = new ErrorEvent
            {
                ErrorCode = errorCode,
                Message = message,
                Component = Component,
                Severity = severity,
                CorrelationId = correlationId
            };
            await publisher.PublishErrorAsync(error, ServiceBusTopics.InfrastructureErrors, ct);
        }
        catch (Exception ex)
        {
            _healthState.MarkFailed($"error-publisher:{ex.GetType().Name}");
            _logger.LogCritical(ex,
                "Failed to publish required approval consumer error event. CorrelationId={CorrelationId}",
                correlationId);
        }
    }

    private enum LickCheck { Verified, Missing, Invalid }

    /// <summary>
    /// Verifies the inbound LICK HMAC signature carried on the Service Bus message headers
    /// (<c>X-Kore-LICK-Signature</c> / <c>X-Kore-LICK-Timestamp</c>) against the message body.
    /// Returns <see cref="LickCheck.Verified"/> on a good signature, <see cref="LickCheck.Invalid"/>
    /// when a signature is present but does not verify (or is mandated by
    /// <see cref="ApprovalsConsumerOptions.RequireLickSignature"/> but absent), and
    /// <see cref="LickCheck.Missing"/> when no signature is present and enforcement is not
    /// required. When no <see cref="ILickSigner"/> is registered the check is Missing unless
    /// enforcement is required (then Invalid — fail closed).
    /// </summary>
    private LickCheck VerifyLickSignature(IServiceProvider sp, ServiceBusReceivedMessage message, string correlationId)
    {
        var signer = sp.GetService<ILickSigner>();

        var hasSig = message.ApplicationProperties.TryGetValue(LickSignatureHeader, out var sigObj)
                     && sigObj is string sigStr && !string.IsNullOrWhiteSpace(sigStr);
        var hasTs = message.ApplicationProperties.TryGetValue(LickTimestampHeader, out var tsObj)
                    && tsObj is not null && long.TryParse(tsObj.ToString(), out _);

        if (signer is null)
        {
            if (_options.RequireLickSignature)
            {
                _logger.LogError(
                    "LICK enforcement required but no ILickSigner is registered; rejecting message. CorrelationId={CorrelationId}",
                    correlationId);
                return LickCheck.Invalid;
            }
            return LickCheck.Missing;
        }

        if (!hasSig || !hasTs)
        {
            if (_options.RequireLickSignature)
            {
                _logger.LogError(
                    "LICK signature/timestamp headers missing; rejecting message. CorrelationId={CorrelationId}",
                    correlationId);
                return LickCheck.Invalid;
            }
            return LickCheck.Missing;
        }

        var ts = long.Parse(tsObj!.ToString()!);
        var verified = signer.Verify(message.Body.ToString(), ts, (string)sigObj!);
        if (!verified)
        {
            _logger.LogError(
                "LICK signature verification FAILED for approval message. CorrelationId={CorrelationId}",
                correlationId);
            return LickCheck.Invalid;
        }

        return LickCheck.Verified;
    }

    /// <summary>
    /// Returns true when this message has already been fully processed. Missing stores and
    /// store failures throw so the message is abandoned for retry rather than processed.
    /// </summary>
    private async Task<bool> AlreadyProcessedAsync(IServiceProvider sp, string idempotencyKey, string correlationId, CancellationToken ct)
    {
        try
        {
            return await ApprovalsConsumerDependencies.IsCompleteAsync(sp, idempotencyKey, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Idempotency check failed; approval processing is blocked. Key={IdempotencyKey}, CorrelationId={CorrelationId}",
                idempotencyKey, correlationId);
            throw;
        }
    }

    /// <summary>
    /// Records that this message has been fully processed so a redelivery is skipped.
    /// </summary>
    private async Task MarkProcessedAsync(IServiceProvider sp, string idempotencyKey, string correlationId, CancellationToken ct)
    {
        var store = sp.GetRequiredService<IIdempotencyStore>();

        try
        {
            await store.MarkCompleteAsync(idempotencyKey, correlationId, DateTime.UtcNow, correlationId, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Idempotency mark-complete failed. Key={IdempotencyKey}, CorrelationId={CorrelationId}",
                idempotencyKey, correlationId);
            throw;
        }
    }

    public override async Task StopAsync(CancellationToken cancellationToken)
    {
        _healthState.MarkStopped();
        if (_processor is not null)
        {
            await _processor.StopProcessingAsync(cancellationToken);
            await _processor.DisposeAsync();
        }
        if (_client is not null)
        {
            await _client.DisposeAsync();
        }
        await base.StopAsync(cancellationToken);
    }
}
