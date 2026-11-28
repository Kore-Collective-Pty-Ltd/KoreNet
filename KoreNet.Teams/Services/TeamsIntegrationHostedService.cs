using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Azure.Messaging.ServiceBus;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using System.Text.Json;
using System.Security.Cryptography;

namespace KoreNet.Teams.Services;

/// <summary>
/// Hosted service that subscribes to Azure Service Bus and processes KoreNet events
/// for Teams integration. Creates/updates Teams cases based on incoming events.
/// </summary>
public sealed class TeamsIntegrationHostedService : BackgroundService
{
    private readonly TeamsOptions _options;
    private readonly ILogger<TeamsIntegrationHostedService> _logger;
    private readonly IServiceProvider _serviceProvider;
    private readonly TeamsEventAuditThrottler _eventAuditThrottler;
    private ServiceBusClient? _serviceBusClient;
    private ServiceBusProcessor? _eventProcessor;
    private ServiceBusProcessor? _caseProcessor;
    private ServiceBusSender? _errorSender;
    private ServiceBusSender? _agentCommandSender;

    public TeamsIntegrationHostedService(
        IOptions<TeamsOptions> options,
        ILogger<TeamsIntegrationHostedService> logger,
        IServiceProvider serviceProvider)
    {
        _options = options.Value;
        _logger = logger;
        _serviceProvider = serviceProvider;
        _eventAuditThrottler = new TeamsEventAuditThrottler(_options.EventThrottling);
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("TeamsIntegrationHostedService starting...");

        // Log configuration diagnostics for troubleshooting
        _logger.LogInformation(
            "Teams config: Enabled={Enabled}, ServiceBus.EventsTopic={EventsTopic}, ServiceBus.Subscription={Subscription}, ServiceBus.CaseUpdatesQueue={CaseUpdatesQueue}, ServiceBus.ConnectionString={HasConnectionString}",
            _options.Enabled,
            _options.ServiceBus.EventsTopic,
            _options.ServiceBus.Subscription,
            _options.ServiceBus.CaseUpdatesQueue,
            !string.IsNullOrEmpty(_options.ServiceBus.ConnectionString) ? "configured" : "MISSING");

        if (!_options.Enabled)
        {
            _logger.LogWarning("Teams integration is disabled via configuration (Teams:Enabled=false). Event processing will not start.");
            return;
        }

        if (string.IsNullOrEmpty(_options.ServiceBus.ConnectionString))
        {
            _logger.LogError(
                "TEAMS INTEGRATION DOWN: Service Bus connection string not configured at Teams:ServiceBus:ConnectionString. " +
                "Verify the 'servicebus-connection' secret exists in Key Vault or that the Teams__ServiceBus__ConnectionString env var is set. " +
                "Event processing is disabled.");
            return;
        }

        if (!ServiceBusConnectionStringLooksValid(_options.ServiceBus.ConnectionString))
        {
            _logger.LogWarning("Service Bus connection string appears invalid/placeholder. Teams integration event processing disabled.");
            return;
        }

        try
        {
            await InitializeServiceBusAsync(stoppingToken);
            await StartProcessorsAsync(stoppingToken);

            _logger.LogInformation("TeamsIntegrationHostedService started successfully");

            // Keep running until cancellation
            await Task.Delay(Timeout.Infinite, stoppingToken);
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
        {
            _logger.LogInformation("TeamsIntegrationHostedService stopping due to cancellation");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "TeamsIntegrationHostedService encountered an error");
            throw;
        }
    }

    private async Task InitializeServiceBusAsync(CancellationToken cancellationToken)
    {
        _logger.LogInformation("Initializing Service Bus connection...");

        var clientOptions = new ServiceBusClientOptions
        {
            TransportType = ServiceBusTransportType.AmqpTcp,
            RetryOptions = new ServiceBusRetryOptions
            {
                Mode = ServiceBusRetryMode.Exponential,
                MaxRetries = 5,
                Delay = TimeSpan.FromSeconds(1),
                MaxDelay = TimeSpan.FromSeconds(30)
            }
        };

        _serviceBusClient = new ServiceBusClient(_options.ServiceBus.ConnectionString, clientOptions);

        // Outbound senders: error telemetry and agent-fleet return path
        _errorSender = _serviceBusClient.CreateSender("korenet-infrastructure-errors");
        _agentCommandSender = _serviceBusClient.CreateSender("agent-fleet-events");

        // Initialize event processor
        var eventProcessorOptions = new ServiceBusProcessorOptions
        {
            MaxConcurrentCalls = _options.ServiceBus.MaxConcurrentCalls,
            AutoCompleteMessages = false,
            PrefetchCount = _options.ServiceBus.PrefetchCount,
            ReceiveMode = ServiceBusReceiveMode.PeekLock
        };

        _eventProcessor = _serviceBusClient.CreateProcessor(
            _options.ServiceBus.EventsTopicName,
            _options.ServiceBus.TeamsSubscriptionName,
            eventProcessorOptions);

        _eventProcessor.ProcessMessageAsync += ProcessEventMessageAsync;
        _eventProcessor.ProcessErrorAsync += ProcessErrorAsync;

        // Initialize case processor
        var caseProcessorOptions = new ServiceBusProcessorOptions
        {
            MaxConcurrentCalls = _options.ServiceBus.MaxConcurrentCalls,
            AutoCompleteMessages = false,
            PrefetchCount = _options.ServiceBus.PrefetchCount,
            ReceiveMode = ServiceBusReceiveMode.PeekLock
        };

        _caseProcessor = _serviceBusClient.CreateProcessor(
            _options.ServiceBus.CasesQueueName,
            caseProcessorOptions);

        _caseProcessor.ProcessMessageAsync += ProcessCaseMessageAsync;
        _caseProcessor.ProcessErrorAsync += ProcessErrorAsync;

        _logger.LogInformation("Service Bus connection initialized");
    }

    private static bool ServiceBusConnectionStringLooksValid(string value)
    {
        var trimmed = value.Trim();
        if (trimmed.StartsWith("${", StringComparison.Ordinal) ||
            trimmed.StartsWith("#{", StringComparison.Ordinal))
        {
            return false;
        }

        return trimmed.Contains("Endpoint=", StringComparison.OrdinalIgnoreCase) &&
               (trimmed.Contains("SharedAccessKey=", StringComparison.OrdinalIgnoreCase) ||
                trimmed.Contains("SharedAccessSignature=", StringComparison.OrdinalIgnoreCase));
    }

    private async Task StartProcessorsAsync(CancellationToken cancellationToken)
    {
        _logger.LogInformation("Starting Service Bus processors...");

        if (_eventProcessor != null)
        {
            await _eventProcessor.StartProcessingAsync(cancellationToken);
            _logger.LogInformation("Event processor started for topic {Topic}, subscription {Subscription}",
                _options.ServiceBus.EventsTopicName, _options.ServiceBus.TeamsSubscriptionName);
        }

        if (_caseProcessor != null)
        {
            await _caseProcessor.StartProcessingAsync(cancellationToken);
            _logger.LogInformation("Case processor started for queue {Queue}",
                _options.ServiceBus.CasesQueueName);
        }
    }

    private async Task ProcessEventMessageAsync(ProcessMessageEventArgs args)
    {
        var correlationId = Guid.TryParse(args.Message.CorrelationId, out var cid) ? cid : Guid.NewGuid();
        _logger.LogInformation("Processing event message {MessageId}, correlation {CorrelationId}",
            args.Message.MessageId, correlationId);

        try
        {
            var eventDto = JsonSerializer.Deserialize<KoreNetEventDto>(args.Message.Body.ToString());
            if (eventDto == null)
            {
                _logger.LogWarning("Failed to deserialize event message {MessageId}", args.Message.MessageId);
                await args.DeadLetterMessageAsync(args.Message, "DeserializationFailed", "Could not deserialize event DTO");
                return;
            }

            // Ensure correlation ID is set
            if (eventDto.CorrelationId == Guid.Empty)
            {
                eventDto.CorrelationId = correlationId;
            }

            // Process the event using scoped services
            using var scope = _serviceProvider.CreateScope();
            var caseService = scope.ServiceProvider.GetRequiredService<ICaseService>();
            var stateMachine = scope.ServiceProvider.GetRequiredService<ICaseStateMachine>();
            var auditWriter = scope.ServiceProvider.GetRequiredService<IAuditWriter>();

            // Find or create case
            var caseDto = await caseService.FindOrCreateCaseAsync(eventDto);

            // Compute next state based on event
            var transitionResult = stateMachine.ProcessEvent(caseDto, eventDto);
            if (transitionResult.TransitionOccurred)
            {
                await caseService.UpdateCaseStateAsync(
                    caseDto.Id,
                    transitionResult.NewState,
                    transitionResult.TransitionSummary ?? eventDto.HumanSummary,
                    transitionResult.NextAction ?? eventDto.NextAction);
            }

            var auditDecision = _eventAuditThrottler.Evaluate(eventDto.EventType, correlationId, caseDto.Id);
            if (auditDecision.ShouldWrite)
            {
                await auditWriter.WriteSystemActionAsync(
                    $"EVENT_PROCESSED_{eventDto.EventType}",
                    new
                    {
                        MessageId = args.Message.MessageId,
                        CaseId = caseDto.Id,
                        AuditThrottling = new
                        {
                            Applied = auditDecision.IsAutomatedEvent,
                            SuppressedSinceLastWrite = auditDecision.SuppressedSinceLastWrite,
                            WindowSeconds = auditDecision.WindowSeconds,
                            Scope = auditDecision.Scope,
                            Reason = auditDecision.Reason
                        }
                    },
                    correlationId,
                    true);
            }
            else
            {
                _logger.LogDebug(
                    "Audit notification for event message {MessageId}, type {EventType}, case {CaseId} coalesced ({Reason}); suppressed count for type is {SuppressedCount}",
                    args.Message.MessageId, eventDto.EventType, caseDto.Id, auditDecision.Reason, auditDecision.SuppressedSinceLastWrite);
            }

            await args.CompleteMessageAsync(args.Message);

            _logger.LogInformation("Event message {MessageId} processed successfully for case {CaseId}",
                args.Message.MessageId, caseDto.Id);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing event message {MessageId}", args.Message.MessageId);

            // Abandon for retry or dead-letter after max retries
            if (args.Message.DeliveryCount >= _options.ServiceBus.MaxDeliveryCount)
            {
                await args.DeadLetterMessageAsync(args.Message, "ProcessingFailed", ex.Message);
            }
            else
            {
                await args.AbandonMessageAsync(args.Message);
            }
        }
    }

    private async Task ProcessCaseMessageAsync(ProcessMessageEventArgs args)
    {
        var correlationId = Guid.TryParse(args.Message.CorrelationId, out var cid) ? cid : Guid.NewGuid();
        _logger.LogInformation("Processing case message {MessageId}, correlation {CorrelationId}",
            args.Message.MessageId, correlationId);

        try
        {
            var caseAction = JsonSerializer.Deserialize<CaseActionMessage>(args.Message.Body.ToString());
            if (caseAction == null)
            {
                _logger.LogWarning("Failed to deserialize case message {MessageId}", args.Message.MessageId);
                await args.DeadLetterMessageAsync(args.Message, "DeserializationFailed", "Could not deserialize case action");
                return;
            }

            using var scope = _serviceProvider.CreateScope();
            var caseService = scope.ServiceProvider.GetRequiredService<ICaseService>();
            var auditWriter = scope.ServiceProvider.GetRequiredService<IAuditWriter>();

            switch (caseAction.Action.ToUpperInvariant())
            {
                case "UPDATE_STATE":
                    await caseService.UpdateCaseStateAsync(
                        caseAction.CaseId,
                        caseAction.NewState,
                        caseAction.Summary ?? "State updated",
                        caseAction.NextAction ?? "Review case");
                    break;

                case "RESOLVE":
                    await caseService.ResolveCaseAsync(
                        caseAction.CaseId,
                        caseAction.FinalMilestone ?? "SPENDABLE",
                        caseAction.ProofRef ?? "N/A",
                        caseAction.ResolvedBy ?? "system");
                    break;

                case "UPDATE_DETAILS":
                    await caseService.UpdateCaseDetailsAsync(
                        caseAction.CaseId,
                        caseAction.Summary,
                        caseAction.NextAction,
                        caseAction.CurrentMilestone);
                    break;

                default:
                    _logger.LogWarning("Unknown case action {Action} in message {MessageId}",
                        caseAction.Action, args.Message.MessageId);
                    break;
            }

            // Inbound Teams bot command → agent-fleet return path
            if (string.Equals(caseAction.Action, "AGENT_COMMAND", StringComparison.OrdinalIgnoreCase))
                await RouteToAgentFleetAsync(caseAction, correlationId);

            await auditWriter.WriteSystemActionAsync(
                $"CASE_ACTION_{caseAction.Action}",
                new { MessageId = args.Message.MessageId, CaseId = caseAction.CaseId },
                correlationId,
                true);

            await args.CompleteMessageAsync(args.Message);

            _logger.LogInformation("Case message {MessageId} processed successfully for case {CaseId}",
                args.Message.MessageId, caseAction.CaseId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing case message {MessageId}", args.Message.MessageId);

            if (args.Message.DeliveryCount >= _options.ServiceBus.MaxDeliveryCount)
            {
                await args.DeadLetterMessageAsync(args.Message, "ProcessingFailed", ex.Message);
            }
            else
            {
                await args.AbandonMessageAsync(args.Message);
            }
        }
    }

    private async Task RouteToAgentFleetAsync(CaseActionMessage command, Guid correlationId)
    {
        if (_agentCommandSender is null) return;
        try
        {
            var json = JsonSerializer.Serialize(new
            {
                event_type = "TEAMS_AGENT_COMMAND",
                severity = "INFO",
                command = command.Action,
                case_id = command.CaseId,
                summary = command.Summary,
                new_state = command.NewState,
                correlation_id = correlationId,
                source = "teams-bot",
                timestamp = DateTimeOffset.UtcNow.ToString("O"),
            });
            await _agentCommandSender.SendMessageAsync(new ServiceBusMessage(json)
            {
                CorrelationId = correlationId.ToString(),
                ApplicationProperties = { ["event_type"] = "TEAMS_AGENT_COMMAND" },
            });
            _logger.LogInformation(
                "RouteToAgentFleet: command '{Command}' published to agent-fleet-events (correlation {CorrelationId})",
                command.Action, correlationId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "RouteToAgentFleet: failed to route to agent-fleet-events (correlation {CorrelationId})", correlationId);
            if (_errorSender is not null)
                _ = _errorSender.SendMessageAsync(new ServiceBusMessage(JsonSerializer.Serialize(new
                {
                    event_type = "TEAMS_AGENT_ROUTE_FAILED",
                    severity = "ERROR",
                    error = ex.Message,
                    correlation_id = correlationId,
                    timestamp = DateTimeOffset.UtcNow.ToString("O"),
                })));
        }
    }

    private Task ProcessErrorAsync(ProcessErrorEventArgs args)
    {
        _logger.LogError(args.Exception,
            "Service Bus error in {Source}, entity {EntityPath}, namespace {Namespace}",
            args.ErrorSource, args.EntityPath, args.FullyQualifiedNamespace);

        if (_errorSender is not null)
        {
            var errPayload = JsonSerializer.Serialize(new
            {
                event_type = "TEAMS_SERVICEBUS_ERROR",
                severity = "ERROR",
                source = args.ErrorSource.ToString(),
                entity = args.EntityPath,
                ns = args.FullyQualifiedNamespace,
                error = args.Exception?.Message,
                timestamp = DateTimeOffset.UtcNow.ToString("O"),
            });
            _ = _errorSender.SendMessageAsync(new ServiceBusMessage(errPayload));
        }

        return Task.CompletedTask;
    }

    public override async Task StopAsync(CancellationToken cancellationToken)
    {
        _logger.LogInformation("TeamsIntegrationHostedService stopping...");

        if (_eventProcessor != null)
        {
            await _eventProcessor.StopProcessingAsync(cancellationToken);
            await _eventProcessor.DisposeAsync();
        }

        if (_caseProcessor != null)
        {
            await _caseProcessor.StopProcessingAsync(cancellationToken);
            await _caseProcessor.DisposeAsync();
        }

        if (_errorSender != null)
        {
            await _errorSender.DisposeAsync();
        }

        if (_agentCommandSender != null)
        {
            await _agentCommandSender.DisposeAsync();
        }

        if (_serviceBusClient != null)
        {
            await _serviceBusClient.DisposeAsync();
        }

        _logger.LogInformation("TeamsIntegrationHostedService stopped");

        await base.StopAsync(cancellationToken);
    }

    /// <summary>
    /// Internal message type for case actions from Service Bus.
    /// </summary>
    private sealed class CaseActionMessage
    {
        public Guid CaseId { get; set; }
        public string Action { get; set; } = string.Empty;
        public int NewState { get; set; }
        public string? Summary { get; set; }
        public string? NextAction { get; set; }
        public string? CurrentMilestone { get; set; }
        public string? FinalMilestone { get; set; }
        public string? ProofRef { get; set; }
        public string? ResolvedBy { get; set; }
    }
}
