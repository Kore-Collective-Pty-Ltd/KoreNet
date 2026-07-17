using GSSC.Module.Hubs;
using GSSC.Module.Services;
using Microsoft.AspNetCore.SignalR;

namespace GSSC.Module.Workers;

public sealed class StabilityLoopWorker : BackgroundService
{
    private readonly IServiceProvider _services;
    private readonly IHubContext<GSSCHub> _hub;
    private readonly ILogger<StabilityLoopWorker> _logger;
    private readonly TimeSpan _interval = TimeSpan.FromSeconds(60);

    public StabilityLoopWorker(IServiceProvider services, IHubContext<GSSCHub> hub, ILogger<StabilityLoopWorker> logger)
    {
        _services = services;
        _hub = hub;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("GSSC Stability Loop Worker starting");

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                using var scope = _services.CreateScope();
                var orchestrator = scope.ServiceProvider.GetRequiredService<IGSSCOrchestratorService>();
                var sri = scope.ServiceProvider.GetRequiredService<ISRIComputationService>();
                var mode = scope.ServiceProvider.GetRequiredService<IModeTransitionService>();

                await orchestrator.RunStabilityLoopAsync();

                var latestSRI = await sri.GetLatestSRIAsync();
                var currentMode = await mode.GetCurrentModeAsync();

                if (latestSRI is not null)
                {
                    await _hub.Clients.Group("sri-updates").SendAsync("SRIUpdate", latestSRI, stoppingToken);
                    await _hub.Clients.Group("all-updates").SendAsync("SRIUpdate", latestSRI, stoppingToken);
                }

                await _hub.Clients.Group("mode-changes").SendAsync("ModeUpdate", currentMode, stoppingToken);
                await _hub.Clients.Group("all-updates").SendAsync("ModeUpdate", currentMode, stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GSSC Stability loop iteration failed");
            }

            await Task.Delay(_interval, stoppingToken);
        }
    }
}
