using System;
using System.Text.Json;
using System.Threading.Tasks;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Logging;
using Sentinel.ForceClear.Domain.Models;
using System.Security.Cryptography;

namespace Sentinel.ForceClear.Infrastructure.ServiceBus;

/// <summary>
/// Service Bus publisher interface
/// </summary>
public interface IServiceBusPublisher
{
    Task PublishDecisionAsync(Decision decision);
    Task PublishClearanceCommandAsync(ClearanceCommand command);
    Task PublishEvidenceEventAsync(EvidenceRecord evidence);
    Task PublishFundEventAsync(FundEvent fundEvent);
    Task PublishLedgerSignalAsync(LedgerSignal signal);
}

/// <summary>
/// Azure Service Bus publisher implementation
/// </summary>
public class AzureServiceBusPublisher : IServiceBusPublisher, IAsyncDisposable
{
    private readonly ServiceBusClient _client;
    private readonly ILogger<AzureServiceBusPublisher> _logger;
    
    // Topic names as specified in requirements
    private const string FundEventsTopic = "bank.funds.events";
    private const string LedgerSignalsTopic = "bank.ledger.signals";
    private const string DecisionsTopic = "sentinel.decisions";
    private const string ClearanceCommandsTopic = "sentinel.clearance.commands";
    private const string EvidenceEventsTopic = "sentinel.evidence.events";

    private readonly ServiceBusSender _fundEventsSender;
    private readonly ServiceBusSender _ledgerSignalsSender;
    private readonly ServiceBusSender _decisionsSender;
    private readonly ServiceBusSender _clearanceCommandsSender;
    private readonly ServiceBusSender _evidenceEventsSender;

    public AzureServiceBusPublisher(string connectionString, ILogger<AzureServiceBusPublisher> logger)
    {
        _client = new ServiceBusClient(connectionString);
        _logger = logger;

        _fundEventsSender = _client.CreateSender(FundEventsTopic);
        _ledgerSignalsSender = _client.CreateSender(LedgerSignalsTopic);
        _decisionsSender = _client.CreateSender(DecisionsTopic);
        _clearanceCommandsSender = _client.CreateSender(ClearanceCommandsTopic);
        _evidenceEventsSender = _client.CreateSender(EvidenceEventsTopic);
    }

    /// <summary>
    /// Publish a decision to the sentinel.decisions topic
    /// </summary>
    public async Task PublishDecisionAsync(Decision decision)
    {
        _logger.LogInformation("Publishing decision {DecisionId} to {Topic}", decision.Id, DecisionsTopic);

        var message = CreateMessage(decision, new
        {
            bankName = decision.BankName,
            accountType = decision.AccountType.ToString(),
            signalType = "DECISION",
            outcome = decision.Outcome.ToString(),
            amount = decision.Amount,
            koreId = decision.KoreId,
            uetr = decision.Uetr,
            trn = decision.Trn
        });

        await _decisionsSender.SendMessageAsync(message);
        _logger.LogDebug("Decision {DecisionId} published successfully", decision.Id);
    }

    /// <summary>
    /// Publish a clearance command to the sentinel.clearance.commands topic
    /// </summary>
    public async Task PublishClearanceCommandAsync(ClearanceCommand command)
    {
        _logger.LogInformation("Publishing clearance command {CommandId} to {Topic}", command.CommandId, ClearanceCommandsTopic);

        var message = CreateMessage(command, new
        {
            bankName = command.BankName,
            accountNumber = command.AccountNumber,
            signalType = "CLEARANCE_COMMAND",
            decisionId = command.DecisionId
        });

        // Add subscription filter properties for bank-specific routing
        message.ApplicationProperties["bankName"] = command.BankName;

        await _clearanceCommandsSender.SendMessageAsync(message);
        _logger.LogDebug("Clearance command {CommandId} published successfully", command.CommandId);
    }

    /// <summary>
    /// Publish an evidence event to the sentinel.evidence.events topic
    /// </summary>
    public async Task PublishEvidenceEventAsync(EvidenceRecord evidence)
    {
        _logger.LogInformation("Publishing evidence event {EvidenceId} to {Topic}", evidence.Id, EvidenceEventsTopic);

        var message = CreateMessage(evidence, new
        {
            decisionId = evidence.DecisionId,
            evidenceType = evidence.EvidenceType,
            signalType = "EVIDENCE",
            sequenceNumber = evidence.SequenceNumber
        });

        await _evidenceEventsSender.SendMessageAsync(message);
        _logger.LogDebug("Evidence event {EvidenceId} published successfully", evidence.Id);
    }

    /// <summary>
    /// Publish a fund event to the bank.funds.events topic
    /// </summary>
    public async Task PublishFundEventAsync(FundEvent fundEvent)
    {
        _logger.LogInformation("Publishing fund event {EventId} to {Topic}", fundEvent.EventId, FundEventsTopic);

        var message = CreateMessage(fundEvent, new
        {
            bankName = fundEvent.BankName,
            accountType = fundEvent.AccountType.ToString(),
            signalType = fundEvent.SignalType,
            amount = fundEvent.Amount,
            koreId = fundEvent.KoreId,
            uetr = fundEvent.Uetr,
            trn = fundEvent.Trn
        });

        await _fundEventsSender.SendMessageAsync(message);
        _logger.LogDebug("Fund event {EventId} published successfully", fundEvent.EventId);
    }

    /// <summary>
    /// Publish a ledger signal to the bank.ledger.signals topic
    /// </summary>
    public async Task PublishLedgerSignalAsync(LedgerSignal signal)
    {
        _logger.LogInformation("Publishing ledger signal {SignalId} to {Topic}", signal.SignalId, LedgerSignalsTopic);

        var message = CreateMessage(signal, new
        {
            bankName = signal.BankName,
            signalType = signal.SignalType,
            amount = signal.Amount,
            koreId = signal.KoreId,
            uetr = signal.Uetr,
            trn = signal.Trn
        });

        await _ledgerSignalsSender.SendMessageAsync(message);
        _logger.LogDebug("Ledger signal {SignalId} published successfully", signal.SignalId);
    }

    private ServiceBusMessage CreateMessage<T>(T payload, object applicationProperties)
    {
        var json = JsonSerializer.Serialize(payload, new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase
        });

        var message = new ServiceBusMessage(json)
        {
            ContentType = "application/json",
            MessageId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString()
        };

        // Add application properties for filtering
        var props = JsonSerializer.Deserialize<Dictionary<string, object>>(
            JsonSerializer.Serialize(applicationProperties));

        if (props != null)
        {
            foreach (var prop in props)
            {
                message.ApplicationProperties[prop.Key] = prop.Value?.ToString();
            }
        }

        return message;
    }

    public async ValueTask DisposeAsync()
    {
        await _fundEventsSender.DisposeAsync();
        await _ledgerSignalsSender.DisposeAsync();
        await _decisionsSender.DisposeAsync();
        await _clearanceCommandsSender.DisposeAsync();
        await _evidenceEventsSender.DisposeAsync();
        await _client.DisposeAsync();
    }
}

/// <summary>
/// Service Bus subscriber for processing incoming events
/// </summary>
public interface IServiceBusSubscriber
{
    Task StartAsync(CancellationToken cancellationToken);
    Task StopAsync(CancellationToken cancellationToken);
}

/// <summary>
/// Azure Service Bus subscriber implementation
/// </summary>
public class AzureServiceBusSubscriber : IServiceBusSubscriber, IAsyncDisposable
{
    private readonly ServiceBusClient _client;
    private readonly ILogger<AzureServiceBusSubscriber> _logger;
    private readonly Func<FundEvent, Task> _fundEventHandler;
    private readonly Func<LedgerSignal, Task> _ledgerSignalHandler;

    private ServiceBusProcessor? _fundEventsProcessor;
    private ServiceBusProcessor? _ledgerSignalsProcessor;

    private const string FundEventsTopic = "bank.funds.events";
    private const string LedgerSignalsTopic = "bank.ledger.signals";
    private const string SubscriptionName = "sentinel-engine";

    public AzureServiceBusSubscriber(
        string connectionString,
        ILogger<AzureServiceBusSubscriber> logger,
        Func<FundEvent, Task> fundEventHandler,
        Func<LedgerSignal, Task> ledgerSignalHandler)
    {
        _client = new ServiceBusClient(connectionString);
        _logger = logger;
        _fundEventHandler = fundEventHandler;
        _ledgerSignalHandler = ledgerSignalHandler;
    }

    public async Task StartAsync(CancellationToken cancellationToken)
    {
        _logger.LogInformation("Starting Service Bus subscriber");

        // Create processors
        _fundEventsProcessor = _client.CreateProcessor(FundEventsTopic, SubscriptionName, new ServiceBusProcessorOptions
        {
            MaxConcurrentCalls = 10,
            AutoCompleteMessages = false
        });

        _ledgerSignalsProcessor = _client.CreateProcessor(LedgerSignalsTopic, SubscriptionName, new ServiceBusProcessorOptions
        {
            MaxConcurrentCalls = 10,
            AutoCompleteMessages = false
        });

        // Register handlers
        _fundEventsProcessor.ProcessMessageAsync += ProcessFundEventAsync;
        _fundEventsProcessor.ProcessErrorAsync += ProcessErrorAsync;

        _ledgerSignalsProcessor.ProcessMessageAsync += ProcessLedgerSignalAsync;
        _ledgerSignalsProcessor.ProcessErrorAsync += ProcessErrorAsync;

        // Start processing
        await _fundEventsProcessor.StartProcessingAsync(cancellationToken);
        await _ledgerSignalsProcessor.StartProcessingAsync(cancellationToken);

        _logger.LogInformation("Service Bus subscriber started");
    }

    public async Task StopAsync(CancellationToken cancellationToken)
    {
        _logger.LogInformation("Stopping Service Bus subscriber");

        if (_fundEventsProcessor != null)
        {
            await _fundEventsProcessor.StopProcessingAsync(cancellationToken);
        }

        if (_ledgerSignalsProcessor != null)
        {
            await _ledgerSignalsProcessor.StopProcessingAsync(cancellationToken);
        }

        _logger.LogInformation("Service Bus subscriber stopped");
    }

    private async Task ProcessFundEventAsync(ProcessMessageEventArgs args)
    {
        var body = args.Message.Body.ToString();
        _logger.LogDebug("Received fund event: {Body}", body);

        try
        {
            var fundEvent = JsonSerializer.Deserialize<FundEvent>(body, new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase
            });

            if (fundEvent != null)
            {
                await _fundEventHandler(fundEvent);
            }

            await args.CompleteMessageAsync(args.Message);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing fund event");
            await args.AbandonMessageAsync(args.Message);
        }
    }

    private async Task ProcessLedgerSignalAsync(ProcessMessageEventArgs args)
    {
        var body = args.Message.Body.ToString();
        _logger.LogDebug("Received ledger signal: {Body}", body);

        try
        {
            var signal = JsonSerializer.Deserialize<LedgerSignal>(body, new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase
            });

            if (signal != null)
            {
                await _ledgerSignalHandler(signal);
            }

            await args.CompleteMessageAsync(args.Message);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing ledger signal");
            await args.AbandonMessageAsync(args.Message);
        }
    }

    private Task ProcessErrorAsync(ProcessErrorEventArgs args)
    {
        _logger.LogError(args.Exception, "Service Bus error: {Source}", args.ErrorSource);
        return Task.CompletedTask;
    }

    public async ValueTask DisposeAsync()
    {
        if (_fundEventsProcessor != null)
        {
            await _fundEventsProcessor.DisposeAsync();
        }

        if (_ledgerSignalsProcessor != null)
        {
            await _ledgerSignalsProcessor.DisposeAsync();
        }

        await _client.DisposeAsync();
    }
}
