using System.Text.Json;
using Microsoft.Extensions.Logging;
using OmniView.Core.Models;
using OmniView.Core.Services;
using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// KRPT Publisher for RepairBot batches.
/// Publishes repair triggers with the krpt.visibility.repairbot.v1 name.
/// </summary>
public sealed class RepairBotKrptPublisher : IRepairBotKrptPublisher
{
    private const string TriggerName = "krpt.visibility.repairbot.v1";
    
    private readonly IKrptEventPublisher _eventPublisher;
    private readonly ILogger<RepairBotKrptPublisher>? _logger;

    public RepairBotKrptPublisher(
        IKrptEventPublisher eventPublisher,
        ILogger<RepairBotKrptPublisher>? logger = null)
    {
        _eventPublisher = eventPublisher;
        _logger = logger;
    }

    public async Task PublishRepairBotBatchAsync(RepairBotBatch batch, CancellationToken ct = default)
    {
        var payload = new
        {
            batchId = batch.Id,
            createdAtUtc = batch.CreatedAtUtc,
            actions = batch.Actions.Select(a => new
            {
                id = a.Id,
                visibilityRecordId = a.VisibilityRecordId,
                actionType = a.ActionType,
                description = a.Description,
                severity = a.Severity
            }),
            severitySummary = new
            {
                critical = batch.SeveritySummary.Critical,
                warn = batch.SeveritySummary.Warn,
                info = batch.SeveritySummary.Info,
                highestSeverity = batch.SeveritySummary.HighestSeverity
            },
            counts = new
            {
                totalActions = batch.Counts.TotalActions,
                uniqueRecords = batch.Counts.UniqueRecords,
                reconcileActions = batch.Counts.ReconcileActions,
                anchorActions = batch.Counts.AnchorActions
            }
        };

        var trigger = new KrptTrigger
        {
            Name = TriggerName,
            Severity = batch.SeveritySummary.HighestSeverity,
            RaisedAtUtc = DateTime.UtcNow,
            SourceSystem = "OmniView.RepairBot",
            PayloadJson = JsonSerializer.Serialize(payload)
        };

        _logger?.LogInformation(
            "Publishing RepairBot KRPT trigger for batch {BatchId} with severity {Severity}",
            batch.Id,
            trigger.Severity);

        await _eventPublisher.PublishAsync(trigger, ct);
    }
}
