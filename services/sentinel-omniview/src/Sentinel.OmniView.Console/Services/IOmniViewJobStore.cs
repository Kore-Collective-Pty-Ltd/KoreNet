using Sentinel.OmniView.Console.Models;

namespace Sentinel.OmniView.Console.Services;

public interface IOmniViewJobStore
{
    Task<OmniViewJob> CreateJobAsync(OmniViewTriggerRequest request, string? triggeredBy, string? triggeredByRole, CancellationToken ct = default);
    Task<OmniViewJob?> GetJobAsync(string jobRunId, CancellationToken ct = default);
    Task<IReadOnlyList<OmniViewJob>> GetJobsAsync(int take = 100, OmniViewJobStatus? status = null, CancellationToken ct = default);
    Task<OmniViewJob> UpdateJobStatusAsync(string jobRunId, OmniViewJobStatus status, OmniViewJobSummary? summary = null, string? errorMessage = null, CancellationToken ct = default);
    Task<int> GetJobCountAsync(OmniViewJobStatus? status = null, CancellationToken ct = default);
}
