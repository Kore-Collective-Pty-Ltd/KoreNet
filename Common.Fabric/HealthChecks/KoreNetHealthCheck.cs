using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Logging;
using Common.Fabric.Configuration;

namespace Common.Fabric.HealthChecks
{
    public class KoreNetHealthCheck : IHealthCheck
    {
        private readonly IOptionsMonitor<BankingOptions> _bankingOptions;
        private readonly IOptionsMonitor<GovernanceOptions> _governanceOptions;
        private readonly ILogger<KoreNetHealthCheck> _logger;

        public KoreNetHealthCheck(
            IOptionsMonitor<BankingOptions> bankingOptions,
            IOptionsMonitor<GovernanceOptions> governanceOptions,
            ILogger<KoreNetHealthCheck> logger)
        {
            _bankingOptions = bankingOptions;
            _governanceOptions = governanceOptions;
            _logger = logger;
        }

        public async Task<HealthCheckResult> CheckHealthAsync(
            HealthCheckContext context,
            CancellationToken cancellationToken = default)
        {
            try
            {
                var banking = _bankingOptions.CurrentValue;
                var governance = _governanceOptions.CurrentValue;

                var data = new Dictionary<string, object>
                {
                    ["banking_features_enabled"] = banking.Features.EscrowEnabled && banking.Features.STPEnabled,
                    ["escrow_auto_release"] = banking.Escrow.AutoReleaseEnabled,
                    ["governance_emergency_controls"] = governance.Emergency.KillSwitchEnabled && governance.Emergency.QuarantineEnabled,
                    ["ai_risk_gates"] = governance.Risk.AIRiskGates,
                    ["production_mode"] = true,
                    ["timestamp"] = DateTime.UtcNow
                };

                return HealthCheckResult.Healthy("KoreNet services operational", data);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Health check failed");
                return HealthCheckResult.Unhealthy("KoreNet health check failed", ex);
            }
        }
    }
}
