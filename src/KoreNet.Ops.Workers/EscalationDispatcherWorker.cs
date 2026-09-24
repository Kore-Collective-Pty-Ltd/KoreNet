namespace KoreNet.Ops.Workers;

using System.Text.Json;
using System.Text.Json.Serialization;
using Azure.Messaging.ServiceBus;
using KoreNet.Ops.Domain.Configuration;
using KoreNet.Ops.Domain.Enums;
using KoreNet.Ops.Domain.Interfaces;
using Microsoft.ApplicationInsights;
using Microsoft.ApplicationInsights.DataContracts;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

public sealed class EscalationDispatcherWorker : BackgroundService
{
    private readonly ServiceBusClient _serviceBusClient;
    private readonly IKoreOrchestratorClient _orchestratorClient;
    private readonly OrchestratorOptions _orchestratorOptions;
    private readonly TelemetryClient _telemetryClient;
    private readonly ILogger<EscalationDispatcherWorker> _logger;

    private const string QueueName = "korenet-escalations";
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        Converters = { new JsonStringEnumConverter() }
    };

    public EscalationDispatcherWorker(
        ServiceBusClient serviceBusClient,
        IKoreOrchestratorClient orchestratorClient,
        IOptions<OrchestratorOptions> orchestratorOptions,
        TelemetryClient telemetryClient,
        ILogger<EscalationDispatcherWorker> logger)
    {
        _serviceBusClient = serviceBusClient;
        _orchestratorClient = orchestratorClient;
        _orchestratorOptions = orchestratorOptions.Value;
        _telemetryClient = telemetryClient;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var processor = _serviceBusClient.CreateProcessor(QueueName, new ServiceBusProcessorOptions
        {
            AutoCompleteMessages = false,
            MaxConcurrentCalls = 3,
            PrefetchCount = 5
        });

        processor.ProcessMessageAsync += async args =>
        {
            using var operation = _telemetryClient.StartOperation<RequestTelemetry>("DispatchEscalation");

            try
            {
                var body = args.Message.Body.ToString();
                var escalation = JsonSerializer.Deserialize<EscalationMessage>(body, JsonOptions);

                if (escalation is null)
                {
                    await args.DeadLetterMessageAsync(args.Message, "DeserializationFailed", cancellationToken: args.CancellationToken);
                    return;
                }

                _logger.LogInformation("Dispatching escalation {EscalationId} tier={Tier} for {KoreId}",
                    escalation.EscalationId, escalation.Tier, escalation.KoreId);

                var dispatched = await DispatchByTierAsync(escalation, args.CancellationToken);

                if (dispatched)
                {
                    _telemetryClient.TrackEvent("EscalationDispatched", new Dictionary<string, string>
                    {
                        ["EscalationId"] = escalation.EscalationId,
                        ["Tier"] = escalation.Tier.ToString(),
                        ["KoreId"] = escalation.KoreId,
                        ["ReasonCode"] = escalation.ReasonCode.ToString()
                    });

                    if (_orchestratorOptions.Enabled)
                    {
                        await _orchestratorClient.ReportStateAsync(
                            escalation.WorkflowId, $"ESCALATION_TIER_{escalation.Tier}",
                            escalation.EscalationId, args.CancellationToken);
                    }

                    await args.CompleteMessageAsync(args.Message, args.CancellationToken);
                }
                else if (escalation.Tier == 5 && !escalation.HumanGateApproved)
                {
                    _logger.LogWarning("Escalation {EscalationId} requires human gate approval — dead-lettering", escalation.EscalationId);
                    await args.DeadLetterMessageAsync(args.Message, "RequiresHumanGateApproval",
                        $"Tier 5 escalation for {escalation.KoreId} requires human gate approval before dispatch",
                        cancellationToken: args.CancellationToken);
                }
                else
                {
                    _logger.LogWarning("Escalation {EscalationId} dispatch failed (tier={Tier}) — dead-lettering", escalation.EscalationId, escalation.Tier);
                    await args.DeadLetterMessageAsync(args.Message, "DispatchFailed",
                        $"Escalation {escalation.EscalationId} for {escalation.KoreId} could not be dispatched (tier={escalation.Tier})",
                        cancellationToken: args.CancellationToken);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error dispatching escalation");
                operation.Telemetry.Success = false;
                throw;
            }
        };

        processor.ProcessErrorAsync += args =>
        {
            _logger.LogError(args.Exception, "Escalation dispatcher processor error: {Source}", args.ErrorSource);
            return Task.CompletedTask;
        };

        await processor.StartProcessingAsync(stoppingToken);

        try
        {
            await Task.Delay(Timeout.Infinite, stoppingToken);
        }
        catch (OperationCanceledException)
        {
            _logger.LogInformation("EscalationDispatcherWorker shutting down");
        }

        await processor.StopProcessingAsync();
        await processor.DisposeAsync();
    }

    private Task<bool> DispatchByTierAsync(EscalationMessage escalation, CancellationToken ct)
    {
        switch (escalation.Tier)
        {
            case 0:
                _logger.LogInformation("Tier 0 OBSERVATION: starting ACK timer for {KoreId}", escalation.KoreId);
                return Task.FromResult(true);

            case 1:
                _logger.LogInformation("Tier 1 TECHNICAL_NUDGE: generating inquiry pack for {KoreId}", escalation.KoreId);
                return Task.FromResult(true);

            case 2:
                _logger.LogInformation("Tier 2 OPERATIONS_ESCALATION: compiling evidence pack for {KoreId}", escalation.KoreId);
                return Task.FromResult(true);

            case 3:
                _logger.LogInformation("Tier 3 COMPLIANCE_NOTICE: generating compliance notice for {KoreId}", escalation.KoreId);
                return Task.FromResult(true);

            case 4:
                _logger.LogInformation("Tier 4 EXECUTIVE_NOTICE: generating executive brief for {KoreId}", escalation.KoreId);
                return Task.FromResult(true);

            case 5:
                _logger.LogWarning("Tier 5 REGULATORY_READINESS: requires human gate for {KoreId}", escalation.KoreId);
                return Task.FromResult(escalation.HumanGateApproved);

            default:
                _logger.LogError("Unknown escalation tier {Tier} for {KoreId}", escalation.Tier, escalation.KoreId);
                return Task.FromResult(false);
        }
    }
}

public sealed class EscalationMessage
{
    public required string EscalationId { get; init; }
    public required string KoreId { get; init; }
    public required string CorrelationId { get; init; }
    public required string WorkflowId { get; init; }
    public required int Tier { get; init; }
    public required ReasonCode ReasonCode { get; init; }
    public bool HumanGateApproved { get; init; }
    public string? EvidencePackUri { get; init; }
}
