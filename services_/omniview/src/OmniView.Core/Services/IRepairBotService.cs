using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// Interface for the RepairBot service that manages repair jobs and batches.
/// </summary>
public interface IRepairBotService
{
    /// <summary>
    /// Gets the latest repair plan snapshot.
    /// </summary>
    Task<RepairBotBatch?> GetLatestBatchAsync(CancellationToken ct = default);

    /// <summary>
    /// Gets all repair jobs.
    /// </summary>
    Task<IReadOnlyList<RepairJob>> GetJobsAsync(CancellationToken ct = default);

    /// <summary>
    /// Gets a specific repair job by ID.
    /// </summary>
    Task<RepairJob?> GetJobAsync(Guid jobId, CancellationToken ct = default);

    /// <summary>
    /// Approves a repair job for execution.
    /// </summary>
    Task<RepairJob?> ApproveJobAsync(Guid jobId, string approvedBy, CancellationToken ct = default);

    /// <summary>
    /// Creates a new batch from the current repair plan.
    /// </summary>
    Task<RepairBotBatch> CreateBatchAsync(CancellationToken ct = default);

    /// <summary>
    /// Creates a repair job from a batch.
    /// </summary>
    Task<RepairJob> CreateJobFromBatchAsync(RepairBotBatch batch, CancellationToken ct = default);
}
