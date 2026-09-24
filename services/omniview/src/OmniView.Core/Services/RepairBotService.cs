using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// In-memory implementation of the RepairBot service.
/// Manages repair batches and jobs with approval workflow.
/// </summary>
public sealed class RepairBotService : IRepairBotService
{
    private readonly IVisibilityRepairEngine _repairEngine;
    private readonly List<RepairBotBatch> _batches = new();
    private readonly List<RepairJob> _jobs = new();
    private readonly object _lock = new();

    public RepairBotService(IVisibilityRepairEngine repairEngine)
    {
        _repairEngine = repairEngine;
    }

    public Task<RepairBotBatch?> GetLatestBatchAsync(CancellationToken ct = default)
    {
        lock (_lock)
        {
            var latest = _batches
                .OrderByDescending(b => b.CreatedAtUtc)
                .FirstOrDefault();
            return Task.FromResult(latest); // Production: sync result wrapped
        }
    }

    public Task<IReadOnlyList<RepairJob>> GetJobsAsync(CancellationToken ct = default)
    {
        lock (_lock)
        {
            return Task.FromResult((IReadOnlyList<RepairJob>)_jobs
                .OrderByDescending(j => j.CreatedAtUtc)
                .ToList()
                .AsReadOnly());
        }
    }

    public Task<RepairJob?> GetJobAsync(Guid jobId, CancellationToken ct = default)
    {
        lock (_lock)
        {
            var job = _jobs.FirstOrDefault(j => j.Id == jobId);
            return Task.FromResult(job); // Production: sync result wrapped
        }
    }

    public Task<RepairJob?> ApproveJobAsync(Guid jobId, string approvedBy, CancellationToken ct = default)
    {
        lock (_lock)
        {
            var job = _jobs.FirstOrDefault(j => j.Id == jobId);
            if (job is null)
                return Task.FromResult<RepairJob?>(null);

            if (job.Status != RepairJobStatus.Pending)
                return Task.FromResult<RepairJob?>(job);

            job.Status = RepairJobStatus.Approved;
            job.ApprovedBy = approvedBy;
            job.ApprovedAtUtc = DateTime.UtcNow;

            return Task.FromResult<RepairJob?>(job);
        }
    }

    public async Task<RepairBotBatch> CreateBatchAsync(CancellationToken ct = default)
    {
        var actions = await _repairEngine.BuildRepairPlanAsync(ct);

        var batch = new RepairBotBatch
        {
            CreatedAtUtc = DateTime.UtcNow,
            Actions = actions.ToList(),
            SeveritySummary = new SeveritySummary
            {
                Critical = actions.Count(a => a.Severity == "critical"),
                Warn = actions.Count(a => a.Severity == "warn"),
                Info = actions.Count(a => a.Severity == "info")
            },
            Counts = new RepairBotCounts
            {
                TotalActions = actions.Count,
                UniqueRecords = actions.Select(a => a.VisibilityRecordId).Distinct().Count(),
                ReconcileActions = actions.Count(a => a.ActionType == "Reconcile"),
                AnchorActions = actions.Count(a => a.ActionType == "AnchorToKoreChain")
            }
        };

        lock (_lock)
        {
            _batches.Add(batch);
        }

        return batch;
    }

    public Task<RepairJob> CreateJobFromBatchAsync(RepairBotBatch batch, CancellationToken ct = default)
    {
        var job = new RepairJob
        {
            CreatedAtUtc = DateTime.UtcNow,
            Status = RepairJobStatus.Pending,
            RepairActionIds = batch.Actions.Select(a => a.Id).ToList(),
            BatchId = batch.Id
        };

        lock (_lock)
        {
            _jobs.Add(job);
        }

        return Task.FromResult(job); // Production: sync result wrapped
    }
}
