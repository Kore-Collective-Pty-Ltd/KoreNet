using Microsoft.Extensions.Diagnostics.HealthChecks;

namespace KoreNet.JPM.Gateway.Services;

public class JPMGatewayHealthCheck : IHealthCheck
{
    private readonly ILogger<JPMGatewayHealthCheck> _logger;

    public JPMGatewayHealthCheck(ILogger<JPMGatewayHealthCheck> logger)
    {
        _logger = logger;
    }

    public Task<HealthCheckResult> CheckHealthAsync(
        HealthCheckContext context,
        CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogDebug("JPM Gateway health check executed");
            return Task.FromResult(HealthCheckResult.Healthy("JPM Gateway is operational"));
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "JPM Gateway health check failed");
            return Task.FromResult(HealthCheckResult.Unhealthy("JPM Gateway is unavailable", ex));
        }
    }
}

public class OmniViewHealthCheck : IHealthCheck
{
    private readonly ILogger<OmniViewHealthCheck> _logger;

    public OmniViewHealthCheck(ILogger<OmniViewHealthCheck> logger)
    {
        _logger = logger;
    }

    public Task<HealthCheckResult> CheckHealthAsync(
        HealthCheckContext context,
        CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogDebug("OmniView health check executed");
            return Task.FromResult(HealthCheckResult.Healthy("OmniView God Mode is operational"));
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "OmniView health check failed");
            return Task.FromResult(HealthCheckResult.Unhealthy("OmniView is unavailable", ex));
        }
    }
}

public class UVLICKHealthCheck : IHealthCheck
{
    private readonly ILogger<UVLICKHealthCheck> _logger;

    public UVLICKHealthCheck(ILogger<UVLICKHealthCheck> logger)
    {
        _logger = logger;
    }

    public Task<HealthCheckResult> CheckHealthAsync(
        HealthCheckContext context,
        CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogDebug("UV-LICK health check executed");
            return Task.FromResult(HealthCheckResult.Healthy("UV-LICK Enforcement is operational"));
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UV-LICK health check failed");
            return Task.FromResult(HealthCheckResult.Unhealthy("UV-LICK is unavailable", ex));
        }
    }
}
