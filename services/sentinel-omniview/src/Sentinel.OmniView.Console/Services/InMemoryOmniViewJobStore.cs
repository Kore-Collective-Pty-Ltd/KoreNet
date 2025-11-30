using System.Collections.Concurrent;
using Sentinel.OmniView.Console.Models;

namespace Sentinel.OmniView.Console.Services;

public sealed class InMemoryOmniViewJobStore : IOmniViewJobStore
{
    private readonly ConcurrentDictionary<string, OmniViewJob> _jobs = new();

    public Task<OmniViewJob> CreateJobAsync(
        OmniViewTriggerRequest request,
        string? triggeredBy,
        string? triggeredByRole,
        CancellationToken ct = default)
    {
        var job = new OmniViewJob
        {
            JobRunId = Guid.NewGuid().ToString("N").ToUpper(),
            KrptId = $"KRPT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}",
            Mode = request.Mode,
            Status = OmniViewJobStatus.Pending,
            CreatedAt = DateTime.UtcNow,
            TriggeredBy = triggeredBy,
            TriggeredByRole = triggeredByRole,
            Parameters = new OmniViewJobParameters
            {
                DateFrom = request.DateFrom ?? DateTime.UtcNow.AddDays(-1),
                DateTo = request.DateTo ?? DateTime.UtcNow,
                AccountFilter = request.AccountFilter ?? new List<string>(),
                DryRun = request.DryRun,
                EnforceVisibility = request.EnforceVisibility,
                Profile = request.Profile,
                LickLevel = request.LickLevel,
                AnchorToBlockchain = request.AnchorToBlockchain,
                BroadcastToUll = request.BroadcastToUll,
                GenerateReports = request.GenerateReports,
                ReportFormats = request.ReportFormats ?? new List<string> { "PDF", "JSON" }
            }
        };

        _jobs[job.JobRunId] = job;
        return Task.FromResult(job);
    }

    public Task<OmniViewJob?> GetJobAsync(string jobRunId, CancellationToken ct = default)
    {
        _jobs.TryGetValue(jobRunId, out var job);
        return Task.FromResult(job);
    }

    public Task<IReadOnlyList<OmniViewJob>> GetJobsAsync(
        int take = 100,
        OmniViewJobStatus? status = null,
        CancellationToken ct = default)
    {
        var query = _jobs.Values.AsEnumerable();

        if (status.HasValue)
        {
            query = query.Where(j => j.Status == status.Value);
        }

        var jobs = query
            .OrderByDescending(j => j.CreatedAt)
            .Take(take)
            .ToList();

        return Task.FromResult<IReadOnlyList<OmniViewJob>>(jobs);
    }

    public Task<OmniViewJob> UpdateJobStatusAsync(
        string jobRunId,
        OmniViewJobStatus status,
        OmniViewJobSummary? summary = null,
        string? errorMessage = null,
        CancellationToken ct = default)
    {
        if (!_jobs.TryGetValue(jobRunId, out var job))
        {
            throw new KeyNotFoundException($"Job {jobRunId} not found");
        }

        job.Status = status;

        if (status == OmniViewJobStatus.Running && !job.StartedAt.HasValue)
        {
            job.StartedAt = DateTime.UtcNow;
        }

        if (status == OmniViewJobStatus.Completed || status == OmniViewJobStatus.Failed || status == OmniViewJobStatus.Cancelled)
        {
            job.CompletedAt = DateTime.UtcNow;
        }

        if (summary != null)
        {
            job.Summary = summary;
        }

        if (!string.IsNullOrEmpty(errorMessage))
        {
            job.ErrorMessage = errorMessage;
        }

        return Task.FromResult(job);
    }

    public Task<int> GetJobCountAsync(OmniViewJobStatus? status = null, CancellationToken ct = default)
    {
        var count = status.HasValue
            ? _jobs.Values.Count(j => j.Status == status.Value)
            : _jobs.Count;

        return Task.FromResult(count);
    }
}
