using Common.Fabric.Configuration;
using global::Common.Fabric.Services;

namespace KoreNet.API.Services
{
    public interface IAuthServiceHealthProbe
    {
        Task<AuthServiceHealthReport> ProbeAsync(
            string serviceName,
            Func<bool>? additionalChecks = null,
            CancellationToken ct = default);
    }

    public sealed class AuthServiceHealthReport
    {
        public required string Service { get; init; }
        public required string Status { get; init; }
        public required bool LickAvailable { get; init; }
        public required bool VisibilityAvailable { get; init; }
        public required bool TenantConfigured { get; init; }
        public string? LickError { get; init; }
        public string? VisibilityError { get; init; }
        public string? OverallHealth { get; init; }
        public int LickVariants { get; init; }
        public int VisibilityModes { get; init; }
        public DateTime Timestamp { get; init; }
    }

    public class AuthServiceHealthProbe : IAuthServiceHealthProbe
    {
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly IConfiguration _configuration;
        private readonly ILogger<AuthServiceHealthProbe> _logger;

        public AuthServiceHealthProbe(
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService,
            IConfiguration configuration,
            ILogger<AuthServiceHealthProbe> logger)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _configuration = configuration;
            _logger = logger;
        }

        public async Task<AuthServiceHealthReport> ProbeAsync(
            string serviceName,
            Func<bool>? additionalChecks = null,
            CancellationToken ct = default)
        {
            var lickAvailable = false;
            var visibilityAvailable = false;
            string? lickError = null;
            string? visibilityError = null;
            string? overallHealth = null;

            try
            {
                var probePayload = System.Text.Json.JsonSerializer.Serialize(new
                {
                    probe = "health",
                    service = serviceName,
                    timestamp = DateTime.UtcNow
                });
                var sig = await _lickService.GenerateLickSignatureAsync(
                    probePayload, $"{serviceName}-health-probe", ct);
                lickAvailable = !string.IsNullOrEmpty(sig.Signature);
            }
            catch (Exception ex)
            {
                lickError = ex.Message;
                _logger.LogWarning(ex, "LICK health probe failed for {Service}", serviceName);
            }

            try
            {
                var health = await _visibilityService.GetSystemHealthAsync(ct);
                visibilityAvailable = true;
                overallHealth = health.OverallHealth;
            }
            catch (Exception ex)
            {
                visibilityError = ex.Message;
                _logger.LogWarning(ex, "Visibility health probe failed for {Service}", serviceName);
            }

            var tenantConfigured = !string.IsNullOrEmpty(EntraSecretResolver.ResolveTenantId(_configuration));
            var extraOk = additionalChecks?.Invoke() ?? true;

            var status = lickAvailable && visibilityAvailable && extraOk
                ? "healthy"
                : lickAvailable || visibilityAvailable
                    ? "degraded"
                    : "unhealthy";

            return new AuthServiceHealthReport
            {
                Service = serviceName,
                Status = status,
                LickAvailable = lickAvailable,
                VisibilityAvailable = visibilityAvailable,
                TenantConfigured = tenantConfigured,
                LickError = lickError,
                VisibilityError = visibilityError,
                OverallHealth = overallHealth,
                LickVariants = UniversalLickService.SupportedVariants.Count,
                VisibilityModes = UniversalVisibilityService.SupportedModes.Count,
                Timestamp = DateTime.UtcNow
            };
        }
    }
}
