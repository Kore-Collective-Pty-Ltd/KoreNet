using System.Text.Json;
using Azure.Messaging.ServiceBus;
using KoreNet.Governance.Contracts;
using Microsoft.Extensions.Logging;

namespace KoreNet.OmegaEngine.Services;

/// <summary>
/// ISystemIntervention implementation backed by Azure Service Bus.
/// Emits intervention commands to appropriate topics for operator/Sentinel consumption.
/// </summary>
public sealed class AzureServiceBusSystemIntervention : ISystemIntervention, IAsyncDisposable
{
    private readonly ServiceBusClient _client;
    private readonly ServiceBusSender _interventionSender;
    private readonly ServiceBusSender _sentinelSender;
    private readonly ILogger<AzureServiceBusSystemIntervention> _logger;

    public AzureServiceBusSystemIntervention(
        ServiceBusClient client,
        ILogger<AzureServiceBusSystemIntervention> logger)
    {
        _client = client ?? throw new ArgumentNullException(nameof(client));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _interventionSender = _client.CreateSender("governance-interventions");
        _sentinelSender = _client.CreateSender("sentinel-escalations");
    }

    public async Task SuspendTransactionPipelineAsync(string reason, string correlationId, CancellationToken cancellationToken = default)
    {
        _logger.LogCritical("INTERVENTION: Suspending transaction pipeline — Reason: {Reason} — CorrelationId: {CorrelationId}", reason, correlationId);

        var message = CreateMessage("SuspendTransactionPipeline", new
        {
            Action = "SuspendTransactionPipeline",
            Reason = reason,
            CorrelationId = correlationId,
            Timestamp = DateTimeOffset.UtcNow
        }, correlationId);

        await _interventionSender.SendMessageAsync(message, cancellationToken);
    }

    public async Task FreezeVaultAsync(string vaultId, string reason, string correlationId, CancellationToken cancellationToken = default)
    {
        _logger.LogCritical("INTERVENTION: Freezing vault {VaultId} — Reason: {Reason} — CorrelationId: {CorrelationId}", vaultId, reason, correlationId);

        var message = CreateMessage("FreezeVault", new
        {
            Action = "FreezeVault",
            VaultId = vaultId,
            Reason = reason,
            CorrelationId = correlationId,
            Timestamp = DateTimeOffset.UtcNow
        }, correlationId);

        await _interventionSender.SendMessageAsync(message, cancellationToken);
    }

    public async Task PauseCorridorAsync(string corridorCode, string reason, string correlationId, CancellationToken cancellationToken = default)
    {
        _logger.LogCritical("INTERVENTION: Pausing corridor {CorridorCode} — Reason: {Reason} — CorrelationId: {CorrelationId}", corridorCode, reason, correlationId);

        var message = CreateMessage("PauseCorridor", new
        {
            Action = "PauseCorridor",
            CorridorCode = corridorCode,
            Reason = reason,
            CorrelationId = correlationId,
            Timestamp = DateTimeOffset.UtcNow
        }, correlationId);

        await _interventionSender.SendMessageAsync(message, cancellationToken);
    }

    public async Task TriggerEmergencyLiquidityAsync(string reason, string correlationId, CancellationToken cancellationToken = default)
    {
        _logger.LogCritical("INTERVENTION: Triggering emergency liquidity — Reason: {Reason} — CorrelationId: {CorrelationId}", reason, correlationId);

        var message = CreateMessage("TriggerEmergencyLiquidity", new
        {
            Action = "TriggerEmergencyLiquidity",
            Reason = reason,
            CorrelationId = correlationId,
            Timestamp = DateTimeOffset.UtcNow
        }, correlationId);

        await _interventionSender.SendMessageAsync(message, cancellationToken);
    }

    public async Task EscalateToSentinelAsync(string reason, string correlationId, CancellationToken cancellationToken = default)
    {
        _logger.LogCritical("SENTINEL ESCALATION: {Reason} — CorrelationId: {CorrelationId}", reason, correlationId);

        var message = CreateMessage("EscalateToSentinel", new
        {
            Action = "EscalateToSentinel",
            Reason = reason,
            CorrelationId = correlationId,
            Timestamp = DateTimeOffset.UtcNow,
            Priority = "Critical",
            RequiresAcknowledgement = true
        }, correlationId);

        message.ApplicationProperties["Priority"] = "Critical";
        message.ApplicationProperties["RequiresAck"] = true;

        await _sentinelSender.SendMessageAsync(message, cancellationToken);
    }

    private static ServiceBusMessage CreateMessage(string action, object payload, string correlationId)
    {
        var json = JsonSerializer.Serialize(payload, new JsonSerializerOptions { WriteIndented = false });
        var message = new ServiceBusMessage(json)
        {
            Subject = action,
            CorrelationId = correlationId,
            ContentType = "application/json",
            MessageId = Guid.NewGuid().ToString("N")
        };
        message.ApplicationProperties["Action"] = action;
        message.ApplicationProperties["Source"] = "KoreNet.OmegaEngine";
        return message;
    }

    public async ValueTask DisposeAsync()
    {
        await _interventionSender.DisposeAsync();
        await _sentinelSender.DisposeAsync();
    }
}
