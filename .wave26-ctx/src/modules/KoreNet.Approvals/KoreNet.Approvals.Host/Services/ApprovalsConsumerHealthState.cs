using Microsoft.Extensions.Diagnostics.HealthChecks;

namespace KoreNet.Approvals.Host.Services;

public sealed class ApprovalsConsumerHealthState
{
    private readonly object _sync = new();
    private string _status = "not-configured";
    private string? _detail;

    public void MarkStarting() => Set("starting", null);

    public void MarkReady() => Set("ready", null);

    public void MarkFailed(string detail) => Set("failed", detail);

    public void MarkStopped() => Set("stopped", null);

    public HealthCheckResult Check()
    {
        lock (_sync)
        {
            return _status == "ready"
                ? HealthCheckResult.Healthy("The korenet-graph-events consumer is processing.")
                : HealthCheckResult.Unhealthy(
                    $"The korenet-graph-events consumer is {_status}.",
                    data: _detail is null
                        ? null
                        : new Dictionary<string, object> { ["detail"] = _detail });
        }
    }

    private void Set(string status, string? detail)
    {
        lock (_sync)
        {
            _status = status;
            _detail = detail;
        }
    }
}

public sealed class ApprovalsConsumerHealthCheck : IHealthCheck
{
    private readonly ApprovalsConsumerHealthState _state;

    public ApprovalsConsumerHealthCheck(ApprovalsConsumerHealthState state)
    {
        _state = state;
    }

    public Task<HealthCheckResult> CheckHealthAsync(
        HealthCheckContext context,
        CancellationToken cancellationToken = default) => Task.FromResult(_state.Check());
}