using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using KoreOps.PNR.Module.Models;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Services;

/// <summary>
/// ExecutionAgent — the first consumer of <c>pnr.approval.approved</c>.
///
/// Flow per inbound message (fail-closed at every step):
///   1. Decrypt + deserialize via <see cref="IMessageBus.SubscribeAsync{T}"/>
///      (PNR events are encrypted on the signal bus; a raw processor would only
///      see ciphertext).
///   2. Ignore anything whose <c>EventType</c> is not
///      <see cref="PnrTopicRegistry.ApprovalApproved"/> (a hub queue may carry
///      other PNR events).
///   3. <b>Kill-switch gate</b>: if <see cref="IPnrGoLiveStateStore.IsKillSwitchArmed"/>
///      is set, publish a <c>pnr.kill.armed</c> alert and abandon the message so
///      it is redelivered once the kill-switch is cleared. Execution NEVER runs
///      while the kill-switch is armed.
///   4. Delegate to the canonical, gated
///      <see cref="IPnrEmergencyPayrollOrchestrator.ExecutePaymentsAsync"/>. That
///      method re-checks the kill-switch, dual approval and the MT199
///      acknowledgement gate and is the ONLY thing that moves money. It already
///      publishes <c>pnr.executed</c>, so this agent does not.
///   5. Route genuine execution failures to <c>korenet-payment-errors</c>
///      (plaintext, per doctrine) and, on success, optionally post a Teams alert.
///
/// This BackgroundService is a singleton; every scoped dependency (orchestrator,
/// go-live state store, event publisher, audit trail) is resolved from a fresh
/// scope per message to avoid a captive-dependency bug.
/// </summary>
public sealed class PnrExecutionAgentConsumerService : BackgroundService
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
    };

    private readonly IServiceProvider _serviceProvider;
    private readonly PnrExecutionAgentConsumerOptions _options;
    private readonly ILogger<PnrExecutionAgentConsumerService> _logger;

    private IServiceScope? _subscriptionScope;
    private ServiceBusClient? _sinkClient;
    private ServiceBusSender? _errorSender;
    private ServiceBusSender? _teamsSender;

    public PnrExecutionAgentConsumerService(
        IServiceProvider serviceProvider,
        PnrExecutionAgentConsumerOptions options,
        ILogger<PnrExecutionAgentConsumerService> logger)
    {
        _serviceProvider = serviceProvider;
        _options = options;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (!_options.Enabled)
        {
            _logger.LogInformation(
                "PnrExecutionAgentConsumerService disabled (PnrControlPlane:ExecutionAgent:Enabled=false)");
            return;
        }

        // Build the plaintext error/teams sink client up-front. A sink outage must
        // not stop the agent from consuming; error routing degrades to a logged
        // warning but execution decisions still flow.
        BuildSinkClient();

        // IMessageBus is registered scoped; the subscription processor it creates
        // must outlive a single request, so we hold ONE scope for the service
        // lifetime and dispose it in StopAsync.
        try
        {
            _subscriptionScope = _serviceProvider.CreateScope();
            var messageBus = _subscriptionScope.ServiceProvider.GetRequiredService<IMessageBus>();
            await messageBus.SubscribeAsync<PnrExecutionApprovalEnvelope>(
                _options.ApprovalTopic, OnApprovalAsync);

            _logger.LogInformation(
                "PnrExecutionAgentConsumerService subscribed to {Topic}", _options.ApprovalTopic);
        }
        catch (Exception ex)
        {
            // Fail-closed visibility: do not crash the host (the HTTP execution
            // path must keep serving), but make the offline state loud.
            _logger.LogError(ex,
                "PnrExecutionAgentConsumerService could not subscribe to {Topic} — agent is OFFLINE",
                _options.ApprovalTopic);
            await LogAuditAsync("PnrExecutionAgentOffline", new
            {
                topic = _options.ApprovalTopic,
                reason = ex.Message,
            });
            return;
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

    private async Task OnApprovalAsync(PnrExecutionApprovalEnvelope envelope)
    {
        // A hub queue may carry other PNR event types; ignore anything that is not
        // an approval-approved event. Returning normally completes the message.
        if (!string.IsNullOrWhiteSpace(envelope.EventType) &&
            !string.Equals(envelope.EventType, PnrTopicRegistry.ApprovalApproved, StringComparison.Ordinal))
        {
            return;
        }

        var ticketId = envelope.Payload?.TicketId;
        var correlationId = envelope.CorrelationId != Guid.Empty
            ? envelope.CorrelationId.ToString()
            : Guid.NewGuid().ToString();

        if (string.IsNullOrWhiteSpace(ticketId))
        {
            _logger.LogWarning(
                "PnrExecutionAgentConsumerService: approval event without ticketId, correlationId={CorrelationId}",
                correlationId);
            await LogAuditAsync("PnrExecutionAgentMissingTicket", new { correlationId });
            return; // nothing to act on; complete to avoid a poison loop
        }

        using var scope = _serviceProvider.CreateScope();
        var goLive = scope.ServiceProvider.GetRequiredService<IPnrGoLiveStateStore>();

        // 3. Kill-switch gate — fail-closed. Never execute while armed.
        if (goLive.IsKillSwitchArmed)
        {
            await PublishKillArmedAsync(scope.ServiceProvider, ticketId, correlationId);
            _logger.LogWarning(
                "PnrExecutionAgentConsumerService: kill-switch ARMED — halting execution for ticket {TicketId}",
                ticketId);
            // Abandon (via throw) so the approval is redelivered once the
            // kill-switch is cleared, rather than silently dropped.
            throw new InvalidOperationException(
                $"Execution halted: global kill-switch armed (ticket {ticketId})");
        }

        var orchestrator = scope.ServiceProvider.GetRequiredService<IPnrEmergencyPayrollOrchestrator>();

        EmergencyPayrollOperationResult result;
        try
        {
            // 4. Canonical, gated execution. This re-validates the kill-switch,
            // dual approval and the MT199 acknowledgement gate and is the only
            // path that moves money. It publishes pnr.executed on success.
            result = await orchestrator.ExecutePaymentsAsync(ticketId, CancellationToken.None);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "PnrExecutionAgentConsumerService: execution threw for ticket {TicketId}", ticketId);
            await RoutePaymentErrorAsync(
                "EXECUTION_EXCEPTION", ex.Message, correlationId, ticketId);
            // Transient — abandon (via throw) so the broker redelivers; the
            // subscription dead-letters on max-delivery-count.
            throw;
        }

        if (result is null || (!result.Success && result.Error is not null &&
                               result.Error.Contains("not found", StringComparison.OrdinalIgnoreCase)))
        {
            _logger.LogWarning(
                "PnrExecutionAgentConsumerService: no release for ticket {TicketId}", ticketId);
            await LogAuditAsync("PnrExecutionAgentTicketNotFound", new { ticketId, correlationId });
            return; // nothing to retry
        }

        if (result.Success)
        {
            _logger.LogInformation(
                "PnrExecutionAgentConsumerService: executed ticket {TicketId}, phase={Phase}",
                ticketId, result.Phase);
            await LogAuditAsync("PnrExecutionAgentExecuted", new
            {
                ticketId,
                correlationId,
                phase = result.Phase.ToString(),
            });
            await PostTeamsSuccessAsync(ticketId, correlationId);
            return;
        }

        if (result.Halted)
        {
            // A gate (e.g. MT199 acknowledgement not yet received) blocked
            // execution. This is a normal deferral, NOT a payment error. Drop the
            // trigger; the HTTP /execute path drives execution once the gate is
            // satisfied.
            _logger.LogInformation(
                "PnrExecutionAgentConsumerService: execution deferred for ticket {TicketId} — {Reason}",
                ticketId, result.Error);
            await LogAuditAsync("PnrExecutionAgentDeferred", new
            {
                ticketId,
                correlationId,
                reason = result.Error,
                phase = result.Phase.ToString(),
            });
            return;
        }

        // Non-halt, non-success: a genuine execution failure (e.g. rail rejection).
        _logger.LogError(
            "PnrExecutionAgentConsumerService: execution FAILED for ticket {TicketId} — {Reason}",
            ticketId, result.Error);
        await RoutePaymentErrorAsync(
            "EXECUTION_FAILED", result.Error ?? "unknown execution failure", correlationId, ticketId);
    }

    private async Task PublishKillArmedAsync(
        IServiceProvider scopedProvider, string ticketId, string correlationId)
    {
        try
        {
            var publisher = scopedProvider.GetRequiredService<IPnrEventBusPublisher>();
            var tenantId = scopedProvider
                .GetService<Microsoft.Extensions.Configuration.IConfiguration>()?["PnrControlPlane:TenantId"]
                ?? "korenet-production";

            var parsedCorrelation = Guid.TryParse(correlationId, out var g) ? g : Guid.NewGuid();
            await publisher.PublishAsync(new PnrEventEnvelope
            {
                EventType = PnrTopicRegistry.KillArmed,
                CorrelationId = parsedCorrelation,
                CausationId = Guid.NewGuid(),
                TenantId = tenantId,
                Payload = new
                {
                    source = "PnrExecutionAgentConsumerService",
                    reason = "Execution attempt halted — global kill-switch armed",
                    ticketId,
                },
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "PnrExecutionAgentConsumerService: failed to publish pnr.kill.armed for ticket {TicketId}",
                ticketId);
        }
    }

    /// <summary>
    /// Route a payment error to <c>korenet-payment-errors</c> as PLAINTEXT JSON,
    /// matching the doctrine error envelope and the format produced by
    /// <c>ServiceBusEventPublisher</c> (the control-plane error topics are not
    /// encrypted, unlike the IMessageBus signal bus).
    /// </summary>
    private async Task RoutePaymentErrorAsync(
        string code, string message, string correlationId, string ticketId)
    {
        if (_errorSender is null)
        {
            _logger.LogWarning(
                "PnrExecutionAgentConsumerService: error sink offline; dropping error {Code} for ticket {TicketId}",
                code, ticketId);
            return;
        }

        var envelope = new
        {
            correlationId,
            severity = "HIGH",
            topic = _options.PaymentErrorsTopic,
            source = "pnr-execution-agent",
            timestamp = DateTime.UtcNow.ToString("O"),
            error = new { code, message, category = "payment" },
            context = new { ticketId },
        };

        try
        {
            var body = JsonSerializer.Serialize(envelope, JsonOptions);
            var sbMessage = new ServiceBusMessage(Encoding.UTF8.GetBytes(body))
            {
                Subject = _options.PaymentErrorsTopic,
                ContentType = "application/json",
                MessageId = $"ID-{Guid.NewGuid():N}",
                CorrelationId = correlationId,
            };
            EventEnvelopeStamping.Apply(sbMessage, envelope, "service:koreops-pnr-module"); // PUB-05
            await _errorSender.SendMessageAsync(sbMessage);
            await LogAuditAsync("PnrExecutionAgentErrorRouted", new
            {
                code, correlationId, ticketId, topic = _options.PaymentErrorsTopic,
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "PnrExecutionAgentConsumerService: failed to route error {Code} to {Topic}",
                code, _options.PaymentErrorsTopic);
        }
    }

    private async Task PostTeamsSuccessAsync(string ticketId, string correlationId)
    {
        if (!_options.PostTeamsOnSuccess || _teamsSender is null)
        {
            return;
        }

        var card = new
        {
            title = "\u2705 Payment Executed",
            text = $"CorrelationId: {correlationId}\nTicket: {ticketId}\nStatus: SUCCESS",
            correlationId,
            severity = "INFO",
            source = "pnr-execution-agent",
            timestamp = DateTime.UtcNow.ToString("O"),
        };

        try
        {
            var body = JsonSerializer.Serialize(card, JsonOptions);
            var sbMessage = new ServiceBusMessage(Encoding.UTF8.GetBytes(body))
            {
                Subject = _options.TeamsEventsTopic,
                ContentType = "application/json",
                MessageId = $"ID-{Guid.NewGuid():N}",
                CorrelationId = correlationId,
            };
            EventEnvelopeStamping.Apply(sbMessage, card, "service:koreops-pnr-module"); // PUB-05
            await _teamsSender.SendMessageAsync(sbMessage);
        }
        catch (Exception ex)
        {
            // Teams is a notification side-channel; a failure must never affect
            // the execution outcome.
            _logger.LogWarning(ex,
                "PnrExecutionAgentConsumerService: failed to post Teams success for ticket {TicketId}",
                ticketId);
        }
    }

    private void BuildSinkClient()
    {
        try
        {
            _sinkClient = ServiceBusClientFactory.CreateFromExplicit(
                _options.ServiceBusNamespaceFqdn,
                _options.ServiceBusConnectionString,
                _logger,
                clientLabel: "pnr-execution-agent-sink");

            if (_sinkClient is null)
            {
                _logger.LogWarning(
                    "PnrExecutionAgentConsumerService: no Service Bus FQDN/connection string for error+teams sink; " +
                    "error routing and Teams alerts are DISABLED (execution decisions still flow)");
                return;
            }

            _errorSender = _sinkClient.CreateSender(_options.PaymentErrorsTopic);
            if (_options.PostTeamsOnSuccess)
            {
                _teamsSender = _sinkClient.CreateSender(_options.TeamsEventsTopic);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "PnrExecutionAgentConsumerService: failed to build error+teams sink client — routing disabled");
        }
    }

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
                "PnrExecutionAgentConsumerService: audit-trail write failed for {EventType}", eventType);
        }
    }

    public override async Task StopAsync(CancellationToken cancellationToken)
    {
        try
        {
            if (_errorSender is not null) await _errorSender.DisposeAsync();
            if (_teamsSender is not null) await _teamsSender.DisposeAsync();
            if (_sinkClient is not null) await _sinkClient.DisposeAsync();
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "PnrExecutionAgentConsumerService: error disposing sink client");
        }

        _subscriptionScope?.Dispose();
        _subscriptionScope = null;

        await base.StopAsync(cancellationToken);
    }
}

/// <summary>
/// Decrypted wire shape of a <c>pnr.approval.approved</c> message as produced by
/// <c>PnrEventBusPublisher</c>. Only the fields the agent needs are modelled;
/// extra fields (LickSignature, Timestamp, CausationId, …) are ignored.
/// </summary>
public sealed class PnrExecutionApprovalEnvelope
{
    public string? EventType { get; init; }
    public Guid CorrelationId { get; init; }
    public PnrExecutionApprovalPayload? Payload { get; init; }
}

public sealed class PnrExecutionApprovalPayload
{
    public string? TicketId { get; init; }
    public string? BatchName { get; init; }
}
