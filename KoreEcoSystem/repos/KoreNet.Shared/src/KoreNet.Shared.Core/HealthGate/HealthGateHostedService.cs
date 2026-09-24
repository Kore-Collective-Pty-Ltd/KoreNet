using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.Shared.Core.HealthGate;

public sealed class HealthGateHostedService : IHostedService
{
    private readonly HealthGateService _gateService;
    private readonly IHostApplicationLifetime _lifetime;
    private readonly ILogger<HealthGateHostedService> _logger;

    public HealthGateHostedService(HealthGateService gateService, IHostApplicationLifetime lifetime, ILogger<HealthGateHostedService> logger)
    {
        _gateService = gateService;
        _lifetime = lifetime;
        _logger = logger;
    }

    public async Task StartAsync(CancellationToken cancellationToken)
    {
        _logger.LogInformation("HealthGate: Running startup dependency checks...");

        using var timeoutCts = new CancellationTokenSource(TimeSpan.FromSeconds(20));
        using var linkedCts = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken, timeoutCts.Token);

        try
        {
            var result = await _gateService.ExecuteGateChecksAsync(linkedCts.Token);
            if (!result.Passed)
            {
                _logger.LogCritical("HealthGate: {FailedCount} dependencies unreachable. Refusing to start.",
                    result.FailedChecks.Count());
                _lifetime.StopApplication();
            }
            else
            {
                _logger.LogInformation("HealthGate: All checks passed. Service starting.");
            }
        }
        catch (OperationCanceledException) when (timeoutCts.IsCancellationRequested && !cancellationToken.IsCancellationRequested)
        {
            _logger.LogCritical(
                "HealthGate: Dependency checks exceeded 20-second startup budget — allowing service to start. Readiness probe will reflect actual health.");
        }
    }

    public Task StopAsync(CancellationToken cancellationToken) => Task.CompletedTask;
}
