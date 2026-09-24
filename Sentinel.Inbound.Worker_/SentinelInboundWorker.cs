using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Sentinel.Inbound.Module.Models;
using Sentinel.Inbound.Module.Services;

namespace Sentinel.Inbound.Worker;

/// <summary>
/// Sentinel Inbound Worker Service.
/// Subscribes to Service Bus topics for inbound settlement signals.
/// Drives the state machine, emits transitions, generates evidence, and writes to SQL.
/// </summary>
public class SentinelInboundWorker : BackgroundService
{
    private readonly ILogger<SentinelInboundWorker> _logger;
    private readonly IServiceProvider _serviceProvider;
    private readonly IConfiguration _configuration;
    private ServiceBusClient? _serviceBusClient;
    private ServiceBusProcessor? _bankSignalsProcessor;
    private ServiceBusProcessor? _txnTraceProcessor;

    public SentinelInboundWorker(
        ILogger<SentinelInboundWorker> logger,
        IServiceProvider serviceProvider,
        IConfiguration configuration)
    {
        _logger = logger;
        _serviceProvider = serviceProvider;
        _configuration = configuration;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Sentinel Inbound Worker starting...");

        var connectionString = _configuration["ServiceBus:ConnectionString"]
            ?? _configuration.GetConnectionString("ServiceBus");

        if (string.IsNullOrEmpty(connectionString))
        {
            _logger.LogWarning("Service Bus connection string not configured. Worker will not process messages.");
            return;
        }

        try
        {
            _serviceBusClient = new ServiceBusClient(connectionString);

            _bankSignalsProcessor = _serviceBusClient.CreateProcessor(
                "bank.signals",
                "sentinel.worker",
                new ServiceBusProcessorOptions
                {
                    MaxConcurrentCalls = 10,
                    AutoCompleteMessages = false,
                    PrefetchCount = 20
                });

            _bankSignalsProcessor.ProcessMessageAsync += ProcessBankSignalAsync;
            _bankSignalsProcessor.ProcessErrorAsync += ProcessErrorAsync;

            _txnTraceProcessor = _serviceBusClient.CreateProcessor(
                "korenet.txn.trace",
                "sentinel.worker",
                new ServiceBusProcessorOptions
                {
                    MaxConcurrentCalls = 5,
                    AutoCompleteMessages = false,
                    PrefetchCount = 10
                });

            _txnTraceProcessor.ProcessMessageAsync += ProcessTxnTraceAsync;
            _txnTraceProcessor.ProcessErrorAsync += ProcessErrorAsync;

            await _bankSignalsProcessor.StartProcessingAsync(stoppingToken);
            await _txnTraceProcessor.StartProcessingAsync(stoppingToken);

            _logger.LogInformation("Sentinel Inbound Worker started. Listening for messages...");

            await Task.Delay(Timeout.Infinite, stoppingToken);
        }
        catch (OperationCanceledException)
        {
            _logger.LogInformation("Sentinel Inbound Worker stopping...");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in Sentinel Inbound Worker");
            throw;
        }
    }

    private async Task ProcessBankSignalAsync(ProcessMessageEventArgs args)
    {
        var messageId = args.Message.MessageId;
        _logger.LogInformation("Processing bank signal message: {MessageId}", messageId);

        try
        {
            var body = args.Message.Body.ToString();
            var signal = JsonSerializer.Deserialize<InboundSignalEvent>(body, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            if (signal == null)
            {
                _logger.LogWarning("Failed to deserialize bank signal message: {MessageId}", messageId);
                await args.DeadLetterMessageAsync(args.Message, "DeserializationFailed", "Could not deserialize message body");
                return;
            }

            using var scope = _serviceProvider.CreateScope();
            var signalProcessor = scope.ServiceProvider.GetRequiredService<IInboundSignalProcessor>();
            var violationDetector = scope.ServiceProvider.GetRequiredService<IViolationDetector>();
            var escalationRouter = scope.ServiceProvider.GetRequiredService<IBankEscalationRouter>();

            var result = await signalProcessor.ProcessSignalAsync(signal);

            if (!result.Success)
            {
                _logger.LogWarning("Failed to process signal: {Error}", result.ErrorMessage);
                await args.DeadLetterMessageAsync(args.Message, "ProcessingFailed", result.ErrorMessage);
                return;
            }

            _logger.LogInformation(
                "Signal processed: IncidentId={IncidentId}, IsArmed={IsArmed}, Status={Status}",
                result.IncidentId, result.IsArmed, result.Status);

            if (result.IsArmed && result.Status == IncidentStatus.Armed)
            {
                var violationResult = await violationDetector.CheckViolationAsync(result.IncidentId!.Value);

                if (violationResult.IsViolation)
                {
                    _logger.LogWarning(
                        "VIOLATION DETECTED: IncidentId={IncidentId}, KoreId={KoreId}",
                        result.IncidentId, signal.KoreId);

                    await violationDetector.MarkViolationAsync(result.IncidentId!.Value);

                    await escalationRouter.EscalateAsync(
                        result.IncidentId!.Value,
                        1,
                        "SLA breach: Settlement confirmed but funds not posted nor rejected");
                }
            }

            await args.CompleteMessageAsync(args.Message);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing bank signal message: {MessageId}", messageId);
            await args.AbandonMessageAsync(args.Message);
        }
    }

    private async Task ProcessTxnTraceAsync(ProcessMessageEventArgs args)
    {
        var messageId = args.Message.MessageId;
        _logger.LogInformation("Processing transaction trace message: {MessageId}", messageId);

        try
        {
            var body = args.Message.Body.ToString();
            var traceData = JsonSerializer.Deserialize<JsonElement>(body);

            if (!traceData.TryGetProperty("koreId", out var koreIdElement))
            {
                _logger.LogWarning("Transaction trace missing koreId: {MessageId}", messageId);
                await args.DeadLetterMessageAsync(args.Message, "MissingKoreId", "Message does not contain koreId");
                return;
            }

            var koreId = koreIdElement.GetString();
            if (string.IsNullOrEmpty(koreId))
            {
                await args.DeadLetterMessageAsync(args.Message, "EmptyKoreId", "koreId is empty");
                return;
            }

            using var scope = _serviceProvider.CreateScope();
            var signalProcessor = scope.ServiceProvider.GetRequiredService<IInboundSignalProcessor>();
            var narrativeDetector = scope.ServiceProvider.GetRequiredService<INarrativeChangeDetector>();
            var escalationRouter = scope.ServiceProvider.GetRequiredService<IBankEscalationRouter>();

            var incident = await signalProcessor.GetIncidentByKoreIdAsync(koreId);
            if (incident == null)
            {
                _logger.LogDebug("No incident found for koreId: {KoreId}", koreId);
                await args.CompleteMessageAsync(args.Message);
                return;
            }

            if (traceData.TryGetProperty("narrative", out var narrativeElement))
            {
                var narrativeText = narrativeElement.GetString();
                if (!string.IsNullOrEmpty(narrativeText))
                {
                    var source = traceData.TryGetProperty("source", out var sourceElement)
                        ? sourceElement.GetString() ?? NarrativeSource.System
                        : NarrativeSource.System;

                    var analysisResult = await narrativeDetector.AnalyzeNarrativeAsync(
                        incident.Id, narrativeText, source);

                    if (analysisResult.TriggerEscalation)
                    {
                        _logger.LogWarning(
                            "NARRATIVE CONTRADICTION: IncidentId={IncidentId}, ChangeType={ChangeType}",
                            incident.Id, analysisResult.ChangeType);

                        await escalationRouter.EscalateForNarrativeContradictionAsync(
                            incident.Id, analysisResult);
                    }
                }
            }

            if (traceData.TryGetProperty("ledgerPosted", out var ledgerPostedElement) &&
                ledgerPostedElement.GetBoolean())
            {
                var violationDetector = scope.ServiceProvider.GetRequiredService<IViolationDetector>();
                await violationDetector.ResolveIncidentAsync(
                    incident.Id,
                    ResolutionType.FundsPostedToCustomerLedger,
                    "Ledger posting confirmed via transaction trace");
            }

            await args.CompleteMessageAsync(args.Message);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing transaction trace message: {MessageId}", messageId);
            await args.AbandonMessageAsync(args.Message);
        }
    }

    private Task ProcessErrorAsync(ProcessErrorEventArgs args)
    {
        _logger.LogError(
            args.Exception,
            "Service Bus error: Source={Source}, Namespace={Namespace}, EntityPath={EntityPath}",
            args.ErrorSource, args.FullyQualifiedNamespace, args.EntityPath);

        return Task.CompletedTask; // Production: sync completion
    }

    public override async Task StopAsync(CancellationToken cancellationToken)
    {
        _logger.LogInformation("Sentinel Inbound Worker stopping...");

        if (_bankSignalsProcessor != null)
        {
            await _bankSignalsProcessor.StopProcessingAsync(cancellationToken);
            await _bankSignalsProcessor.DisposeAsync();
        }

        if (_txnTraceProcessor != null)
        {
            await _txnTraceProcessor.StopProcessingAsync(cancellationToken);
            await _txnTraceProcessor.DisposeAsync();
        }

        if (_serviceBusClient != null)
        {
            await _serviceBusClient.DisposeAsync();
        }

        await base.StopAsync(cancellationToken);
    }
}
