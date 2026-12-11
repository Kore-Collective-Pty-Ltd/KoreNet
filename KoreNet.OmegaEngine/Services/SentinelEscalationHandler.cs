using System.Diagnostics;
using Common.Fabric.Messaging;
using System.Text.Json;
using Azure.Messaging.ServiceBus;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.OmegaEngine.Services;

/// <summary>
/// Handles Sentinel escalation for Escalate or KillSwitch verdicts.
/// Emits real events/commands to Sentinel via Azure Service Bus.
/// Integrates with existing Sentinel/KRPT flow.
/// </summary>
public sealed class SentinelEscalationHandler
{
    private readonly ServiceBusClient _client;
    private readonly ILogger<SentinelEscalationHandler> _logger;
    private static readonly ActivitySource ActivitySource = new("KoreNet.Governance.Sentinel");

    public SentinelEscalationHandler(ServiceBusClient client, ILogger<SentinelEscalationHandler> logger)
    {
        _client = client ?? throw new ArgumentNullException(nameof(client));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    /// <summary>
    /// Escalates a governance verdict to Sentinel when decision is Escalate or KillSwitch.
    /// </summary>
    public async Task HandleEscalationAsync(GovernanceVerdict verdict, TransactionContext context, CancellationToken ct = default)
    {
        if (verdict.Decision is not (GovernanceDecision.Escalate or GovernanceDecision.KillSwitch))
            return;

        using var activity = ActivitySource.StartActivity("SentinelEscalation");
        activity?.SetTag("governance.decision", verdict.Decision.ToString());
        activity?.SetTag("transaction.id", verdict.TransactionId);

        var escalationPayload = new
        {
            Type = verdict.Decision == GovernanceDecision.KillSwitch ? "KillSwitch" : "Escalation",
            verdict.EvaluationId,
            verdict.TransactionId,
            verdict.CorrelationId,
            verdict.Decision,
            verdict.ReasonCode,
            verdict.ReasonDescription,
            verdict.Severity,
            context.OperationType,
            context.Currency,
            context.Amount,
            context.SourceVaultId,
            context.DestinationVaultId,
            context.CounterpartyId,
            context.CorridorCode,
            context.ActorUserId,
            context.ActorServiceId,
            BankingLayerFailures = verdict.BankingLayerResults
                .Where(r => r.IsBlocking)
                .Select(r => new { r.LayerName, r.ReasonCode, r.Severity })
                .ToArray(),
            OmegaLayerFailures = verdict.OmegaLayerResults
                .Where(r => r.IsBlocking)
                .Select(r => new { r.LayerName, r.ReasonCode, r.Severity })
                .ToArray(),
            verdict.PayloadHash,
            Timestamp = DateTimeOffset.UtcNow,
            RequiresHumanAcknowledgement = verdict.Decision == GovernanceDecision.KillSwitch ||
                                            verdict.Severity >= GovernanceSeverity.Sovereign
        };

        var json = JsonSerializer.Serialize(escalationPayload, new JsonSerializerOptions { WriteIndented = false });

        // Send to Sentinel escalation topic
        await using var sender = _client.CreateSender("sentinel-escalations");
        var message = new ServiceBusMessage(json)
        {
            Subject = verdict.Decision == GovernanceDecision.KillSwitch ? "KillSwitch" : "Escalation",
            CorrelationId = verdict.CorrelationId,
            ContentType = "application/json",
            MessageId = verdict.EvaluationId
        };

        message.ApplicationProperties["Decision"] = verdict.Decision.ToString();
        message.ApplicationProperties["Severity"] = verdict.Severity.ToString();
        message.ApplicationProperties["Source"] = "KoreNet.GovernanceEngine";
        message.ApplicationProperties["RequiresAck"] = escalationPayload.RequiresHumanAcknowledgement;

        if (verdict.Decision == GovernanceDecision.KillSwitch)
        {
            message.ApplicationProperties["Priority"] = "Critical";
            message.TimeToLive = TimeSpan.FromHours(24); // KillSwitch messages persist longer
        }

        EventEnvelopeStamping.Apply(message, escalationPayload, "service:korenet-omegaengine"); // PUB-05
        await sender.SendMessageAsync(message, ct);

        _logger.LogCritical(
            "Sentinel escalation sent: {Decision} for {TransactionId} — {ReasonCode} — RequiresAck: {RequiresAck}",
            verdict.Decision, verdict.TransactionId, verdict.ReasonCode,
            escalationPayload.RequiresHumanAcknowledgement);

        // If KillSwitch, also send KRPT trigger
        if (verdict.Decision == GovernanceDecision.KillSwitch)
        {
            await SendKrptTriggerAsync(verdict, ct);
        }
    }

    private async Task SendKrptTriggerAsync(GovernanceVerdict verdict, CancellationToken ct)
    {
        var krptPayload = new
        {
            Type = "KRPTTrigger",
            verdict.EvaluationId,
            verdict.TransactionId,
            verdict.CorrelationId,
            Trigger = "GovernanceKillSwitch",
            verdict.ReasonCode,
            verdict.ReasonDescription,
            Timestamp = DateTimeOffset.UtcNow
        };

        var json = JsonSerializer.Serialize(krptPayload, new JsonSerializerOptions { WriteIndented = false });

        await using var sender = _client.CreateSender("krpt-triggers");
        var message = new ServiceBusMessage(json)
        {
            Subject = "KRPTTrigger",
            CorrelationId = verdict.CorrelationId,
            ContentType = "application/json",
            MessageId = $"krpt-{verdict.EvaluationId}"
        };
        message.ApplicationProperties["Source"] = "KoreNet.GovernanceEngine";
        message.ApplicationProperties["Priority"] = "Critical";

        EventEnvelopeStamping.Apply(message, krptPayload, "service:korenet-omegaengine"); // PUB-05
        await sender.SendMessageAsync(message, ct);

        _logger.LogCritical("KRPT trigger sent for {TransactionId} — {ReasonCode}", verdict.TransactionId, verdict.ReasonCode);
    }
}
