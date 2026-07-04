using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Common.Fabric.RetroOps.Idempotency;
using Common.Fabric.Security;
using KoreNet.Approvals.Application.Services;
using KoreNet.Common.Eventing;
using Microsoft.Extensions.Options;

namespace KoreNet.Approvals.Host.Services;

/// <summary>
/// Background consumer that drains the <c>korenet-approvals</c> Service Bus topic
/// (<c>approval-service</c> subscription) and dispatches each message to
/// <see cref="IApprovalsService"/>.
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
    private readonly ILogger<ServiceBusApprovalConsumer> _logger;

    private ServiceBusClient? _client;
    private ServiceBusProcessor? _processor;

    public ServiceBusApprovalConsumer(
        IOptions<ApprovalsConsumerOptions> options,
        IServiceScopeFactory scopeFactory,
        ILogger<ServiceBusApprovalConsumer> logger)
    {
        _options = options.Value;
        _scopeFactory = scopeFactory;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (string.IsNullOrWhiteSpace(_options.ConnectionString))
        {
            _logger.LogWarning(
                "ApprovalsConsumer dormant: no Service Bus connection string configured (topic={Topic}, subscription={Subscription}).",
                _options.TopicName, _options.SubscriptionName);
            return;
        }

        try
        {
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
            // A background worker must never take down the host (which also serves the API).
            // Log, route the error, and go dormant.
            _logger.LogCritical(ex,
                "ApprovalsConsumer failed to start; going dormant. Host stays up. Topic={Topic}, subscription={Subscription}.",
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
        var message = args.Message;
        var correlationId = message.CorrelationId is { Length: > 0 }
            ? message.CorrelationId
            : message.MessageId;

        EventEnvelope? envelope;
        try
        {
            envelope = JsonSerializer.Deserialize<EventEnvelope>(message.Body.ToString(), JsonOptions);
        }
        catch (JsonException ex)
        {
            await DeadLetterAsync(args, "malformed-envelope", ex, correlationId);
            return;
        }

        if (envelope is null || string.IsNullOrWhiteSpace(envelope.Type))
        {
            await DeadLetterAsync(args, "missing-type", null, correlationId);
            return;
        }

        var type = envelope.Type.Trim();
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

            var handled = await ApprovalMessageDispatcher.DispatchAsync(type, envelope, approvals, correlationId, args.CancellationToken);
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

    private Task OnProcessorErrorAsync(ProcessErrorEventArgs args)
    {
        _logger.LogError(args.Exception,
            "ApprovalsConsumer processor error: source={ErrorSource}, entity={EntityPath}.",
            args.ErrorSource, args.EntityPath);
        return Task.CompletedTask;
    }

    private async Task PublishErrorAsync(
        string errorCode, string message, string correlationId, ErrorSeverity severity, CancellationToken ct)
    {
        try
        {
            using var scope = _scopeFactory.CreateScope();
            var publisher = scope.ServiceProvider.GetService<IEventPublisher>();
            if (publisher is null)
            {
                return; // eventing not wired; structured log above is the record of record
            }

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
            // Error-publishing failure must not crash the consumer loop.
            _logger.LogError(ex, "Failed to publish approval consumer error event. CorrelationId={CorrelationId}", correlationId);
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
    /// Returns true when this message has already been fully processed. Uses the optional
    /// <see cref="IIdempotencyStore"/>; when it is not registered, dedupe is disabled and this
    /// returns false. Store failures fail OPEN (proceed) so a store outage cannot silently drop
    /// approvals — the structured log is the record of record.
    /// </summary>
    private async Task<bool> AlreadyProcessedAsync(IServiceProvider sp, string idempotencyKey, string correlationId, CancellationToken ct)
    {
        var store = sp.GetService<IIdempotencyStore>();
        if (store is null)
        {
            return false;
        }

        try
        {
            return await store.IsCompleteAsync(idempotencyKey, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Idempotency check failed (failing open, will process). Key={IdempotencyKey}, CorrelationId={CorrelationId}",
                idempotencyKey, correlationId);
            return false;
        }
    }

    /// <summary>
    /// Records that this message has been fully processed so a redelivery is skipped.
    /// No-op when the optional <see cref="IIdempotencyStore"/> is not registered.
    /// </summary>
    private async Task MarkProcessedAsync(IServiceProvider sp, string idempotencyKey, string correlationId, CancellationToken ct)
    {
        var store = sp.GetService<IIdempotencyStore>();
        if (store is null)
        {
            return;
        }

        try
        {
            await store.MarkCompleteAsync(idempotencyKey, correlationId, DateTime.UtcNow, correlationId, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Idempotency mark-complete failed. Key={IdempotencyKey}, CorrelationId={CorrelationId}",
                idempotencyKey, correlationId);
        }
    }

    public override async Task StopAsync(CancellationToken cancellationToken)
    {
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
