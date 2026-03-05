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
        var result = await _gateService.ExecuteGateChecksAsync(cancellationToken);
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

    public Task StopAsync(CancellationToken cancellationToken) => Task.CompletedTask;
}
