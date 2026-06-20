using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// Interface for publishing RepairBot-specific KRPT triggers.
/// </summary>
public interface IRepairBotKrptPublisher
{
    /// <summary>
    /// Publishes a KRPT trigger for a RepairBot batch.
    /// </summary>
    Task PublishRepairBotBatchAsync(RepairBotBatch batch, CancellationToken ct = default);
}
