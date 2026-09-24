using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.RetroOps.Guards
{
    public class ReplayGuard : IReplayGuard
    {
        private readonly ILogger<ReplayGuard> _logger;
        private const string OpsControllerRole = "OpsController";

        public ReplayGuard(ILogger<ReplayGuard> logger)
        {
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
        }

        public Task<ReplayGuardResult> ValidateReplayRequestAsync(
            RetroOpsRunConfig config,
            CancellationToken cancellationToken = default)
        {
            var result = new ReplayGuardResult { Allowed = true };

            var isHistorical = IsHistoricalReplay(config.FromDate, config.ReplaySafeWindowDays);
            var isGenesisReplay = config.FromDate == DateTime.MinValue;

            _logger.LogInformation(
                "Validating replay request: FromDate={FromDate}, ToDate={ToDate}, IsHistorical={IsHistorical}, IsGenesis={IsGenesis}",
                config.FromDate, config.ToDate, isHistorical, isGenesisReplay);

            if (isHistorical || isGenesisReplay)
            {
                result.RequiresOverride = true;
                result.RequiredRole = OpsControllerRole;

                if (!config.ReplayOverride)
                {
                    result.Allowed = false;
                    result.DenialReason = isGenesisReplay
                        ? "GENESIS replay requires --replay-override true flag"
                        : $"Historical replay (older than {config.ReplaySafeWindowDays} days) requires --replay-override true flag";
                    
                    _logger.LogWarning(
                        "Replay request denied: {Reason}",
                        result.DenialReason);
                    
                    return Task.FromResult(result); // Production: sync result wrapped
                }

                if (!string.Equals(config.OperatorRole, OpsControllerRole, StringComparison.OrdinalIgnoreCase))
                {
                    result.Allowed = false;
                    result.DenialReason = $"Historical/GENESIS replay requires {OpsControllerRole} role. Current role: {config.OperatorRole}";
                    
                    _logger.LogWarning(
                        "Replay request denied due to insufficient role: {Reason}",
                        result.DenialReason);
                    
                    return Task.FromResult(result); // Production: sync result wrapped
                }

                if (isGenesisReplay && config.TwoPersonEnabled)
                {
                    result.RequiresTwoPersonRule = true;
                    
                    if (string.IsNullOrEmpty(config.ApproverId))
                    {
                        result.Allowed = false;
                        result.DenialReason = "GENESIS replay with two-person rule enabled requires an approver";
                        
                        _logger.LogWarning(
                            "Replay request denied: {Reason}",
                            result.DenialReason);
                        
                        return Task.FromResult(result); // Production: sync result wrapped
                    }

                    if (config.OperatorId == config.ApproverId)
                    {
                        result.Allowed = false;
                        result.DenialReason = "Two-person rule violation: operator and approver must be different";
                        
                        _logger.LogWarning(
                            "Replay request denied: {Reason}",
                            result.DenialReason);
                        
                        return Task.FromResult(result); // Production: sync result wrapped
                    }
                }
            }

            _logger.LogInformation(
                "Replay request validated successfully for run {RunId}",
                config.RunId);

            return Task.FromResult(result); // Production: sync result wrapped
        }

        public bool IsHistoricalReplay(DateTime fromDate, int safeWindowDays)
        {
            if (fromDate == DateTime.MinValue) return true;
            
            var safeWindowStart = DateTime.UtcNow.AddDays(-safeWindowDays);
            return fromDate < safeWindowStart;
        }

        public bool RequiresExplicitOverride(DateTime fromDate, int safeWindowDays)
        {
            return IsHistoricalReplay(fromDate, safeWindowDays);
        }
    }
}
