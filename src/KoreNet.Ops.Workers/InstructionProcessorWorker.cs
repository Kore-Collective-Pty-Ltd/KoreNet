namespace KoreNet.Ops.Workers;

using System.Text.Json;
using System.Text.Json.Serialization;
using Azure.Messaging.ServiceBus;
using KoreNet.Ops.Domain.Configuration;
using KoreNet.Ops.Domain.Enums;
using KoreNet.Ops.Domain.Interfaces;
using KoreNet.Ops.Domain.Models;
using KoreNet.Ops.Domain.Services;
using Microsoft.ApplicationInsights;
using Microsoft.ApplicationInsights.DataContracts;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

public sealed class InstructionProcessorWorker : BackgroundService
{
    private readonly ServiceBusClient _serviceBusClient;
    private readonly ConnectorGovernanceService _governanceService;
    private readonly IKoreOrchestratorClient _orchestratorClient;
    private readonly IPostingEvidenceEvaluator _evidenceEvaluator;
    private readonly OrchestratorOptions _orchestratorOptions;
    private readonly TelemetryClient _telemetryClient;
    private readonly ILogger<InstructionProcessorWorker> _logger;

    private const string QueueName = "korenet-instructions";
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        Converters = { new JsonStringEnumConverter() }
    };

    public InstructionProcessorWorker(
        ServiceBusClient serviceBusClient,
        ConnectorGovernanceService governanceService,
        IKoreOrchestratorClient orchestratorClient,
        IPostingEvidenceEvaluator evidenceEvaluator,
        IOptions<OrchestratorOptions> orchestratorOptions,
        TelemetryClient telemetryClient,
        ILogger<InstructionProcessorWorker> logger)
    {
        _serviceBusClient = serviceBusClient;
        _governanceService = governanceService;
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
            MaxConcurrentCalls = 5,
            PrefetchCount = 10
        });

        processor.ProcessMessageAsync += async args =>
        {
            using var operation = _telemetryClient.StartOperation<RequestTelemetry>("ProcessInstruction");

            try
            {
                var body = args.Message.Body.ToString();
                var instruction = JsonSerializer.Deserialize<InstructionMessage>(body, JsonOptions);

                if (instruction is null)
                {
                    _logger.LogError("Failed to deserialize instruction message");
                    await args.DeadLetterMessageAsync(args.Message, "DeserializationFailed", cancellationToken: args.CancellationToken);
                    return;
                }

                _logger.LogInformation("Processing instruction {InstructionId} for connector {ConnectorId}",
                    instruction.InstructionId, instruction.ConnectorId);

                if (_orchestratorOptions.Enabled)
                {
                    await _orchestratorClient.ReportStateAsync(
                        instruction.WorkflowId, "INSTRUCTION_PROCESSING", instruction.InstructionId, args.CancellationToken);
                }

                var evidence = new PostingEvidence
                {
                    TransactionId = instruction.TransactionId,
                    KoreId = instruction.KoreId,
                    CorrelationId = instruction.CorrelationId,
                    Timestamp = DateTimeOffset.UtcNow,
                    Items = instruction.EvidenceItems.Select(e => new EvidenceItem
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

                if (evaluated.Status == PostingStatus.FAILED)
                {
                    _logger.LogWarning("Instruction {InstructionId} evidence evaluation FAILED: {Reason}",
                        instruction.InstructionId, evaluated.Reason);

                    if (_orchestratorOptions.Enabled)
                    {
                        await _orchestratorClient.ReportStateAsync(
                            instruction.WorkflowId, "INSTRUCTION_FAILED", evaluated.Reason.ToString(), args.CancellationToken);
                    }

                    await args.DeadLetterMessageAsync(args.Message, evaluated.Reason.ToString(), cancellationToken: args.CancellationToken);
                    return;
                }

                _telemetryClient.TrackEvent("InstructionProcessed", new Dictionary<string, string>
                {
                    ["InstructionId"] = instruction.InstructionId,
                    ["ConnectorId"] = instruction.ConnectorId,
                    ["Status"] = evaluated.Status.ToString()
                });

                if (_orchestratorOptions.Enabled)
                {
                    await _orchestratorClient.ReportStateAsync(
                        instruction.WorkflowId, "INSTRUCTION_COMPLETED", instruction.InstructionId, args.CancellationToken);
                }

                await args.CompleteMessageAsync(args.Message, args.CancellationToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing instruction message");
                operation.Telemetry.Success = false;
                throw;
            }
        };

        processor.ProcessErrorAsync += args =>
        {
            _logger.LogError(args.Exception, "Service Bus processor error: {Source}", args.ErrorSource);
            return Task.CompletedTask;
        };

        await processor.StartProcessingAsync(stoppingToken);

        try
        {
            await Task.Delay(Timeout.Infinite, stoppingToken);
        }
        catch (OperationCanceledException)
        {
            _logger.LogInformation("InstructionProcessorWorker shutting down");
        }

        await processor.StopProcessingAsync();
        await processor.DisposeAsync();
    }
}

public sealed class InstructionMessage
{
    public required string InstructionId { get; init; }
    public required string ConnectorId { get; init; }
    public required string TransactionId { get; init; }
    public required string KoreId { get; init; }
    public required string CorrelationId { get; init; }
    public required string WorkflowId { get; init; }
    public required List<EvidenceItemDto> EvidenceItems { get; init; }
}

public sealed class EvidenceItemDto
{
    public required string Name { get; init; }
    public required string Category { get; init; }
    public bool IsPresent { get; init; }
    public bool IsValid { get; init; }
    public bool IsExpired { get; init; }
    public string? ReasonArtifact { get; init; }
    public string? Hash { get; init; }
    public DateTimeOffset? CollectedAt { get; init; }
}
