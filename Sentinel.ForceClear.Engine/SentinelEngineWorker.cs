using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Sentinel.ForceClear.Application.Services;
using Sentinel.ForceClear.Domain.Models;
using Sentinel.ForceClear.Domain.Rules;
using Sentinel.ForceClear.Infrastructure.ServiceBus;

namespace Sentinel.ForceClear.Engine;

/// <summary>
/// Sentinel Engine Worker - subscribes to Service Bus topics and processes events
/// </summary>
public class SentinelEngineWorker : BackgroundService
{
    private readonly ILogger<SentinelEngineWorker> _logger;
    private readonly ILoggerFactory _loggerFactory;
    private readonly IConfiguration _configuration;
    private readonly ISentinelForceClearService _sentinelService;
    private readonly IServiceBusPublisher _serviceBusPublisher;
    private readonly TuningPackLoader _tuningPackLoader;
    private AzureServiceBusSubscriber? _subscriber;

    public SentinelEngineWorker(
        ILogger<SentinelEngineWorker> logger,
        ILoggerFactory loggerFactory,
        IConfiguration configuration,
        ISentinelForceClearService sentinelService,
        IServiceBusPublisher serviceBusPublisher,
        TuningPackLoader tuningPackLoader)
    {
        _logger = logger;
        _loggerFactory = loggerFactory;
        _configuration = configuration;
        _sentinelService = sentinelService;
        _serviceBusPublisher = serviceBusPublisher;
        _tuningPackLoader = tuningPackLoader;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Sentinel Engine Worker starting");

        var serviceBusConnectionString = _configuration["ServiceBus:ConnectionString"];

        if (string.IsNullOrEmpty(serviceBusConnectionString))
        {
            _logger.LogWarning("Service Bus connection string not configured. Running in standalone mode.");
            await RunStandaloneModeAsync(stoppingToken);
            return;
        }

        try
        {
            _subscriber = new AzureServiceBusSubscriber(
                serviceBusConnectionString,
                _loggerFactory.CreateLogger<AzureServiceBusSubscriber>(),
                ProcessFundEventAsync,
                ProcessLedgerSignalAsync);

            await _subscriber.StartAsync(stoppingToken);

            _logger.LogInformation("Sentinel Engine Worker started - listening for events");

            // Keep running until cancellation
            await Task.Delay(Timeout.Infinite, stoppingToken);
        }
        catch (OperationCanceledException)
        {
            _logger.LogInformation("Sentinel Engine Worker stopping");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Sentinel Engine Worker error");
            throw;
        }
        finally
        {
            if (_subscriber != null)
            {
                await _subscriber.StopAsync(stoppingToken);
                await _subscriber.DisposeAsync();
            }
        }
    }

    /// <summary>
    /// Process incoming fund event
    /// </summary>
    private async Task ProcessFundEventAsync(FundEvent fundEvent)
    {
        _logger.LogInformation("Processing fund event {EventId} for bank {BankName}", fundEvent.EventId, fundEvent.BankName);

        try
        {
            // Check for idempotency - skip if already processed
            var existingDecisions = await GetExistingDecisionsAsync(fundEvent.EventId);
            if (existingDecisions.Any())
            {
                _logger.LogInformation("Fund event {EventId} already processed, skipping", fundEvent.EventId);
                return;
            }

            // Evaluate the fund event
            var result = await _sentinelService.EvaluateAsync(fundEvent);

            if (!result.Success)
            {
                _logger.LogError("Failed to evaluate fund event {EventId}: {Error}", fundEvent.EventId, result.ErrorMessage);
                return;
            }

            _logger.LogInformation("Fund event {EventId} evaluated: Classification={Classification}, Outcome={Outcome}, TriggeredRules={RuleCount}",
                fundEvent.EventId, result.Classification, result.Outcome, result.TriggeredRules.Count);

            // If rules were triggered and auto-clear is enabled, dispatch clearance
            var tuningPack = _tuningPackLoader.GetPack(fundEvent.BankName);
            if (result.TriggeredRules.Count > 0 && tuningPack.AutoClearEnabled)
            {
                _logger.LogInformation("Auto-clear enabled for bank {BankName}, dispatching clearance", fundEvent.BankName);

                // Note: In production, this would require LICK signature and user approval
                // For auto-clear, we would need pre-authorized credentials
                var clearanceResult = await _sentinelService.DispatchClearanceAsync(
                    result.DecisionId,
                    fundEvent.BankName,
                    fundEvent.AccountNumber,
                    result.RequiredActions,
                    "AUTO_CLEAR_LICK_SIGNATURE", // Would be real LICK signature in production
                    "AUTO_CLEAR_APPROVAL");

                _logger.LogInformation("Auto-clear result for {DecisionId}: Outcome={Outcome}", result.DecisionId, clearanceResult.Outcome);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing fund event {EventId}", fundEvent.EventId);
        }
    }

    /// <summary>
    /// Process incoming ledger signal
    /// </summary>
    private async Task ProcessLedgerSignalAsync(LedgerSignal signal)
    {
        _logger.LogInformation("Processing ledger signal {SignalId} for bank {BankName}", signal.SignalId, signal.BankName);

        try
        {
            // Convert ledger signal to fund event for evaluation
            var fundEvent = new FundEvent
            {
                EventId = signal.SignalId,
                BankName = signal.BankName,
                AccountNumber = signal.AccountNumber,
                KoreId = signal.KoreId,
                Uetr = signal.Uetr,
                Trn = signal.Trn,
                Amount = signal.Amount,
                Currency = signal.Currency,
                SignalType = signal.SignalType,
                Metadata = signal.Metadata,
                CorrelationId = signal.CorrelationId,
                Timestamp = signal.Timestamp
            };

            // Set flags based on signal type
            switch (signal.SignalType.ToUpperInvariant())
            {
                case "INTERNAL_RECOGNITION":
                    fundEvent.InternalLedgerRecognition = true;
                    fundEvent.InternalRecognitionTime = signal.Timestamp;
                    break;
                case "POSTING":
                    fundEvent.Posted = true;
                    fundEvent.PostingTime = signal.Timestamp;
                    break;
                case "VISIBILITY":
                    fundEvent.CustomerVisible = true;
                    break;
                case "RESTRICTION":
                    fundEvent.RestrictionFlag = true;
                    fundEvent.RestrictionReason = signal.Metadata.GetValueOrDefault("reason")?.ToString() ?? "Unknown";
                    break;
                case "COMPLIANCE_HOLD":
                    fundEvent.Status = "COMPLIANCE_HOLD";
                    break;
            }

            await ProcessFundEventAsync(fundEvent);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing ledger signal {SignalId}", signal.SignalId);
        }
    }

    /// <summary>
    /// Check for existing decisions (idempotency)
    /// </summary>
    private async Task<IEnumerable<Decision>> GetExistingDecisionsAsync(string eventId)
    {
        // This would query the decision repository
        // For now, return empty to allow processing
        return Enumerable.Empty<Decision>(); // Production: empty enumerable return
    }

    /// <summary>
    /// Run in standalone mode without Service Bus
    /// </summary>
    private async Task RunStandaloneModeAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Running in standalone mode - no Service Bus connection");

        while (!stoppingToken.IsCancellationRequested)
        {
            // In standalone mode, just keep the worker alive
            // Events would be processed via direct API calls
            await Task.Delay(TimeSpan.FromMinutes(1), stoppingToken);
        }
    }
}
