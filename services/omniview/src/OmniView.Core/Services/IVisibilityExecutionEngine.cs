using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// Engine that executes visibility repair actions via configured connectors.
/// </summary>
public interface IVisibilityExecutionEngine
{
    /// <summary>
    /// Executes repair actions for all current visibility gaps.
    /// </summary>
    Task<ExecutionSummary> ExecuteAllAsync(CancellationToken ct = default);

    /// <summary>
    /// Executes repair actions for specific visibility records by ID.
    /// </summary>
    Task<ExecutionSummary> ExecuteByIdsAsync(IEnumerable<Guid> recordIds, CancellationToken ct = default);

    /// <summary>
    /// Executes repair action for a single visibility record.
    /// </summary>
    Task<RecordExecutionResult> ExecuteSingleAsync(VisibilityRecord record, CancellationToken ct = default);
}
