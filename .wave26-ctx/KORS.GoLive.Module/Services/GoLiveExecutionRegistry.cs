using KORS.GoLive.Module.Models;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Tracks the active (or most recent) detached go-live pipeline run.
/// The pipeline outlives any single HTTP request: a caller disconnect must
/// never cancel a sovereign execution, so the run token is owned here rather
/// than bound to HttpContext.RequestAborted. One active run at a time.
/// </summary>
public interface IGoLiveExecutionRegistry
{
    bool TryStart(out GoLiveRunState run, out CancellationToken runToken);
    GoLiveRunState? Get(string? runId);
    void MarkSucceeded(string runId, GoLiveReport report, string markdown);
    void MarkFailed(string runId, string error);
}

public sealed class GoLiveRunState
{
    public required string RunId { get; init; }
    public required string Status { get; set; }
    public required DateTime StartedUtc { get; init; }
    public DateTime? CompletedUtc { get; set; }
    public string? Error { get; set; }
    public GoLiveReport? Report { get; set; }
    public string? Markdown { get; set; }
}

public sealed class GoLiveExecutionRegistry : IGoLiveExecutionRegistry
{
    private readonly object _gate = new();
    private GoLiveRunState? _current;
    private CancellationTokenSource? _currentCts;

    public bool TryStart(out GoLiveRunState run, out CancellationToken runToken)
    {
        lock (_gate)
        {
            if (_current is { Status: "RUNNING" })
            {
                run = _current;
                runToken = default;
                return false;
            }

            _currentCts?.Dispose();
            _currentCts = new CancellationTokenSource();
            _current = new GoLiveRunState
            {
                RunId = $"GO-LIVE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..40],
                Status = "RUNNING",
                StartedUtc = DateTime.UtcNow,
            };
            run = _current;
            runToken = _currentCts.Token;
            return true;
        }
    }

    public GoLiveRunState? Get(string? runId)
    {
        lock (_gate)
        {
            if (_current is null)
                return null;
            if (runId is not null && _current.RunId != runId)
                return null;
            return _current;
        }
    }

    public void MarkSucceeded(string runId, GoLiveReport report, string markdown)
    {
        lock (_gate)
        {
            if (_current?.RunId != runId)
                return;
            _current.Status = "SUCCEEDED";
            _current.CompletedUtc = DateTime.UtcNow;
            _current.Report = report;
            _current.Markdown = markdown;
        }
    }

    public void MarkFailed(string runId, string error)
    {
        lock (_gate)
        {
            if (_current?.RunId != runId)
                return;
            _current.Status = "HALTED";
            _current.CompletedUtc = DateTime.UtcNow;
            _current.Error = error;
        }
    }
}
