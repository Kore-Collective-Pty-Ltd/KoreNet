using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Services;

/// <summary>
/// Observes PNR_GO_LIVE_ARMED env at startup but does NOT arm from config alone.
/// GO-LIVE requires sovereign ceremony via POST /api/v1/pnr/go-live/arm.
/// </summary>
public sealed class PnrGoLiveBootstrapHostedService : IHostedService
{
    private readonly IPnrGoLiveStateStore _state;
    private readonly IConfiguration _configuration;
    private readonly ILogger<PnrGoLiveBootstrapHostedService> _logger;

    public PnrGoLiveBootstrapHostedService(
        IPnrGoLiveStateStore state,
        IConfiguration configuration,
        ILogger<PnrGoLiveBootstrapHostedService> logger)
    {
        _state = state;
        _configuration = configuration;
        _logger = logger;
    }

    public Task StartAsync(CancellationToken cancellationToken)
    {
        var envArmed = string.Equals(
            Environment.GetEnvironmentVariable("PNR_GO_LIVE_ARMED"),
            "true",
            StringComparison.OrdinalIgnoreCase);
        var configArmed = _configuration.GetValue("PnrControlPlane:GoLiveArmed", false);

        if ((envArmed || configArmed) && !_state.IsGoLiveArmed)
        {
            _logger.LogWarning(
                "PNR_GO_LIVE_ARMED is set in environment/config but runtime is NOT armed. " +
                "Execute sovereign arming: POST /api/v1/pnr/go-live/arm or .\\Scripts\\arm-pnr-go-live.ps1");
        }

        return Task.CompletedTask;
    }

    public Task StopAsync(CancellationToken cancellationToken) => Task.CompletedTask;
}
