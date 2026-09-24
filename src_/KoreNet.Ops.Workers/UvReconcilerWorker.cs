namespace KoreNet.Ops.Workers;

using System.Text.Json;
using System.Text.Json.Serialization;
using Azure.Messaging.ServiceBus;
using KoreNet.Ops.Domain.Configuration;
using KoreNet.Ops.Domain.Enums;
using KoreNet.Ops.Domain.Interfaces;
using KoreNet.Ops.Domain.Models;
using Microsoft.ApplicationInsights;
using Microsoft.ApplicationInsights.DataContracts;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

public sealed class UvReconcilerWorker : BackgroundService
{
    private readonly ServiceBusClient _serviceBusClient;
    private readonly IKoreOrchestratorClient _orchestratorClient;
    private readonly IPostingEvidenceEvaluator _evidenceEvaluator;
    private readonly OrchestratorOptions _orchestratorOptions;
    private readonly TelemetryClient _telemetryClient;
    private readonly ILogger<UvReconcilerWorker> _logger;

    private const string QueueName = "korenet-uv-reconciliation";
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        Converters = { new JsonStringEnumConverter() }
    };

    public UvReconcilerWorker(
        ServiceBusClient serviceBusClient,
        IKoreOrchestratorClient orchestratorClient,
        IPostingEvidenceEvaluator evidenceEvaluator,
        IOptions<OrchestratorOptions> orchestratorOptions,
        TelemetryClient telemetryClient,
        ILogger<UvReconcilerWorker> logger)
    {
        _serviceBusClient = serviceBusClient;
        _orchestratorClient = orchestratorClient;
        _evidenceEvaluator = evidenceEvaluator;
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
            using var operation = _telemetryClient.StartOperation<RequestTelemetry>("ReconcileUvState");

            try
            {
                var body = args.Message.Body.ToString();
                var reconcileMsg = JsonSerializer.Deserialize<UvReconcileMessage>(body, JsonOptions);

                if (reconcileMsg is null)
                {
                    await args.DeadLetterMessageAsync(args.Message, "DeserializationFailed", cancellationToken: args.CancellationToken);
                    return;
                }

                _logger.LogInformation("Reconciling UV state for {KoreId}, target={TargetState}",
                    reconcileMsg.KoreId, reconcileMsg.TargetState);

                var record = new UvVisibilityRecord
                {
                    KoreId = reconcileMsg.KoreId,
                    TransactionId = reconcileMsg.TransactionId
                };

                var evidence = new PostingEvidence
                {
                    TransactionId = reconcileMsg.TransactionId,
                    KoreId = reconcileMsg.KoreId,
                    CorrelationId = reconcileMsg.CorrelationId,
                    Timestamp = DateTimeOffset.UtcNow,
                    Items = reconcileMsg.EvidenceItems.Select(e => new EvidenceItem
                    {
                        Name = e.Name,
                        Category = e.Category,
                        IsPresent = e.IsPresent,
                        IsValid = e.IsValid,
                        IsExpired = e.IsExpired,
                        ReasonArtifact = e.ReasonArtifact,
                        Hash = e.Hash,
                        CollectedAt = e.CollectedAt
                    }).ToList()
                };

                var evaluated = _evidenceEvaluator.Evaluate(evidence);

                if (reconcileMsg.TargetState == UvVisibilityState.EXCEPTION)
                {
                    record.ForceException("Reconciliation target: EXCEPTION");
                    _logger.LogInformation("UV forced EXCEPTION for {KoreId}", reconcileMsg.KoreId);
                }
                else if (reconcileMsg.TargetState == UvVisibilityState.NOT_VISIBLE)
                {
                    _logger.LogInformation("UV target NOT_VISIBLE for {KoreId}: no transitions needed", reconcileMsg.KoreId);
                }
                else
                {
                    var stateChain = GetStateChain(reconcileMsg.TargetState);
                    foreach (var targetState in stateChain)
                    {
                        record.TransitionTo(targetState, evaluated);
                        _logger.LogInformation("UV transition {KoreId}: → {State}", reconcileMsg.KoreId, targetState);
                    }
                }

                _telemetryClient.TrackEvent("UvReconciled", new Dictionary<string, string>
                {
                    ["KoreId"] = reconcileMsg.KoreId,
                    ["FinalState"] = record.CurrentState.ToString(),
                    ["Transitions"] = record.TransitionHistory.Count.ToString()
                });

                if (_orchestratorOptions.Enabled)
                {
                    await _orchestratorClient.ReportStateAsync(
                        reconcileMsg.WorkflowId, "UV_RECONCILED",
                        $"{reconcileMsg.KoreId}:{record.CurrentState}", args.CancellationToken);
                }

                await args.CompleteMessageAsync(args.Message, args.CancellationToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error reconciling UV state");
                operation.Telemetry.Success = false;
                throw;
            }
        };

        processor.ProcessErrorAsync += args =>
        {
            _logger.LogError(args.Exception, "UV reconciler processor error: {Source}", args.ErrorSource);
            return Task.CompletedTask;
        };

        await processor.StartProcessingAsync(stoppingToken);

        try
        {
            await Task.Delay(Timeout.Infinite, stoppingToken);
        }
        catch (OperationCanceledException)
        {
            _logger.LogInformation("UvReconcilerWorker shutting down");
        }

        await processor.StopProcessingAsync();
        await processor.DisposeAsync();
    }

    private static List<UvVisibilityState> GetStateChain(UvVisibilityState target)
    {
        var chain = new List<UvVisibilityState>();
        var allStates = new[]
        {
            UvVisibilityState.VISIBLE,
            UvVisibilityState.DEPENDABLE,
            UvVisibilityState.AVAILABLE,
            UvVisibilityState.SPENDABLE
        };

        foreach (var state in allStates)
        {
            chain.Add(state);
            if (state == target) break;
        }

        return chain;
    }
}

public sealed class UvReconcileMessage
{
    public required string KoreId { get; init; }
    public required string TransactionId { get; init; }
    public required string CorrelationId { get; init; }
    public required string WorkflowId { get; init; }
    public required UvVisibilityState TargetState { get; init; }
    public required List<EvidenceItemDto> EvidenceItems { get; init; }
}
