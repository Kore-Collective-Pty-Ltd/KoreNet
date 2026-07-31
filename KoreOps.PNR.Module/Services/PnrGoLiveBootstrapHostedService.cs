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
    private readonly IPnrCrmGoLiveAnchoringClient _crm;
    private readonly IConfiguration _configuration;
    private readonly ILogger<PnrGoLiveBootstrapHostedService> _logger;

    public PnrGoLiveBootstrapHostedService(
        IPnrGoLiveStateStore state,
        IPnrCrmGoLiveAnchoringClient crm,
        IConfiguration configuration,
        ILogger<PnrGoLiveBootstrapHostedService> logger)
    {
        _state = state;
        _crm = crm;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task StartAsync(CancellationToken cancellationToken)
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

        if (_crm.IsConfigured)
        {
            var status = _state.IsKillSwitchArmed
                ? "KILL_SWITCH_ARMED"
                : _state.IsGoLiveArmed ? "ARMED" : "NOT_ARMED";
            var correlationId = _state.LastCorrelationId == Guid.Empty
                ? Guid.NewGuid()
                : _state.LastCorrelationId;
            var anchored = await _crm.SetGoLiveStatusAsync(
                status,
                correlationId,
                new
                {
                    reconciliation = "startup",
                    _state.GoLiveArmedBy,
                    _state.GoLiveArmedAtUtc,
                    _state.KillSwitchArmedAtUtc
                },
                cancellationToken);
            if (!anchored)
            {
                _logger.LogWarning(
                    "Persisted PNR state {Status} could not be reconciled to CRM at startup; runtime remains fail-closed.",
                    status);
            }
        }
    }

    public Task StopAsync(CancellationToken cancellationToken) => Task.CompletedTask;
}
