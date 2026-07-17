using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using RailSync.Module.Controls;
using RailSync.Module.Observability;

namespace RailSync.Module.Controllers
{
    /// <summary>
    /// Observability Controller - APIs for metrics, controls, and dashboards.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    [ApiController]
    [Route("api/rail-sync/observability")]
    public class ObservabilityController : ControllerBase
    {
        private readonly IRailSyncMetrics _metrics;
        private readonly IRailSyncControls _controls;
        private readonly ILogger<ObservabilityController> _logger;

        public ObservabilityController(
            IRailSyncMetrics metrics,
            IRailSyncControls controls,
            ILogger<ObservabilityController> logger)
        {
            _metrics = metrics;
            _controls = controls;
            _logger = logger;
        }

        /// <summary>
        /// GET /metrics
        /// Get current metrics snapshot.
        /// </summary>
        [HttpGet("metrics")]
        public ActionResult<MetricsSnapshot> GetMetrics()
        {
            var snapshot = _metrics.GetSnapshot();
            return Ok(snapshot);
        }

        /// <summary>
        /// GET /controls
        /// Get current controls snapshot.
        /// </summary>
        [HttpGet("controls")]
        public ActionResult<ControlsSnapshot> GetControls()
        {
            var snapshot = _controls.GetSnapshot();
            return Ok(snapshot);
        }

        /// <summary>
        /// PUT /controls
        /// Update controls.
        /// </summary>
        [HttpPut("controls")]
        public ActionResult<ControlsSnapshot> UpdateControls(
            [FromBody] ControlsUpdate update)
        {
            _controls.UpdateControls(update);

            _logger.LogInformation(
                "Controls updated by {UpdatedBy}",
                update.UpdatedBy ?? "unknown");

            var snapshot = _controls.GetSnapshot();
            return Ok(snapshot);
        }

        /// <summary>
        /// POST /controls/rail/{rail}/enable
        /// Enable a rail.
        /// </summary>
        [HttpPost("controls/rail/{rail}/enable")]
        public ActionResult EnableRail(string rail)
        {
            _controls.SetRailEnabled(rail, true);
            return Ok(new { rail, enabled = true });
        }

        /// <summary>
        /// POST /controls/rail/{rail}/disable
        /// Disable a rail (kill switch).
        /// </summary>
        [HttpPost("controls/rail/{rail}/disable")]
        public ActionResult DisableRail(string rail)
        {
            _controls.SetRailEnabled(rail, false);

            _logger.LogWarning("Rail {Rail} DISABLED via kill switch", rail);

            return Ok(new { rail, enabled = false, warning = "Kill switch activated" });
        }

        /// <summary>
        /// POST /controls/corridor/{corridor}/enable
        /// Enable a corridor.
        /// </summary>
        [HttpPost("controls/corridor/{corridor}/enable")]
        public ActionResult EnableCorridor(string corridor)
        {
            _controls.SetCorridorEnabled(corridor, true);
            return Ok(new { corridor, enabled = true });
        }

        /// <summary>
        /// POST /controls/corridor/{corridor}/disable
        /// Disable a corridor (kill switch).
        /// </summary>
        [HttpPost("controls/corridor/{corridor}/disable")]
        public ActionResult DisableCorridor(string corridor)
        {
            _controls.SetCorridorEnabled(corridor, false);

            _logger.LogWarning("Corridor {Corridor} DISABLED via kill switch", corridor);

            return Ok(new { corridor, enabled = false, warning = "Kill switch activated" });
        }

        /// <summary>
        /// POST /controls/auto-matching/threshold
        /// Set auto-matching confidence threshold.
        /// </summary>
        [HttpPost("controls/auto-matching/threshold")]
        public ActionResult SetAutoMatchThreshold(
            [FromBody] SetThresholdRequest request)
        {
            _controls.SetAutoMatchConfidenceThreshold(
                request.Rail ?? string.Empty,
                request.Corridor ?? string.Empty,
                request.Threshold);

            return Ok(new
            {
                rail = request.Rail,
                corridor = request.Corridor,
                threshold = request.Threshold
            });
        }

        /// <summary>
        /// POST /controls/replay/enable
        /// Enable replay mode.
        /// </summary>
        [HttpPost("controls/replay/enable")]
        public ActionResult EnableReplayMode(
            [FromBody] EnableReplayRequest request)
        {
            _controls.SetReplayModeEnabled(true);
            _controls.SetReplayFromDate(request.FromDate);

            _logger.LogWarning(
                "Replay mode ENABLED from {FromDate}",
                request.FromDate?.ToString("u") ?? "beginning");

            return Ok(new
            {
                replay_mode = true,
                from_date = request.FromDate,
                warning = "Replay mode is active - events will be replayed"
            });
        }

        /// <summary>
        /// POST /controls/replay/disable
        /// Disable replay mode.
        /// </summary>
        [HttpPost("controls/replay/disable")]
        public ActionResult DisableReplayMode()
        {
            _controls.SetReplayModeEnabled(false);
            _controls.SetReplayFromDate(null);

            _logger.LogInformation("Replay mode disabled");

            return Ok(new { replay_mode = false });
        }

        /// <summary>
        /// GET /dashboard/rail-health
        /// Get rail health dashboard data.
        /// </summary>
        [HttpGet("dashboard/rail-health")]
        public ActionResult<RailHealthDashboard> GetRailHealthDashboard()
        {
            var metrics = _metrics.GetSnapshot();
            var controls = _controls.GetSnapshot();

            var dashboard = new RailHealthDashboard
            {
                Timestamp = DateTime.UtcNow,
                Rails = controls.RailsEnabled.Select(kvp => new RailHealth
                {
                    Rail = kvp.Key,
                    Enabled = kvp.Value,
                    EventsIngested = metrics.EventsIngestedBySource.GetValueOrDefault(kvp.Key, 0),
                    IngestionLagMs = metrics.IngestionLagBySource.GetValueOrDefault(kvp.Key, 0),
                    AutoMatchingEnabled = controls.AutoMatchingByRail.GetValueOrDefault(kvp.Key, true),
                    ConfidenceThreshold = controls.ConfidenceThresholdByRail.GetValueOrDefault(kvp.Key, 0.85m)
                }).ToList()
            };

            return Ok(dashboard);
        }

        /// <summary>
        /// GET /dashboard/breaks-aging
        /// Get breaks aging dashboard data.
        /// </summary>
        [HttpGet("dashboard/breaks-aging")]
        public ActionResult<BreaksAgingDashboard> GetBreaksAgingDashboard()
        {
            var metrics = _metrics.GetSnapshot();

            var dashboard = new BreaksAgingDashboard
            {
                Timestamp = DateTime.UtcNow,
                ByType = metrics.BreakCountsByType,
                BySeverity = metrics.BreakCountsBySeverity,
                ByAgeBucket = metrics.BreakCountsByAgeBucket,
                SlaBreachedCount = metrics.SlaBreachedCount,
                TotalOpen = metrics.BreakCountsBySeverity.Values.Sum()
            };

            return Ok(dashboard);
        }

        /// <summary>
        /// GET /dashboard/large-value-at-risk
        /// Get large value at risk dashboard data.
        /// </summary>
        [HttpGet("dashboard/large-value-at-risk")]
        public ActionResult<LargeValueAtRiskDashboard> GetLargeValueAtRiskDashboard()
        {
            var metrics = _metrics.GetSnapshot();

            var dashboard = new LargeValueAtRiskDashboard
            {
                Timestamp = DateTime.UtcNow,
                P0BreaksCount = metrics.BreakCountsBySeverity.GetValueOrDefault("P0", 0),
                P1BreaksCount = metrics.BreakCountsBySeverity.GetValueOrDefault("P1", 0),
                UnmatchedArtifactsCount = metrics.UnmatchedArtifactsCount,
                SlaBreachedCount = metrics.SlaBreachedCount,
                ManualOverridesCount = metrics.ManualMatchOverrides,
                FalsePositiveRate = metrics.FalsePositiveRate
            };

            return Ok(dashboard);
        }

        /// <summary>
        /// GET /health
        /// Health check endpoint.
        /// </summary>
        [HttpGet("health")]
        public ActionResult<HealthCheckResult> HealthCheck()
        {
            var controls = _controls.GetSnapshot();
            var metrics = _metrics.GetSnapshot();

            var result = new HealthCheckResult
            {
                Status = "healthy",
                Timestamp = DateTime.UtcNow,
                Checks = new Dictionary<string, HealthCheckStatus>
                {
                    ["continuous_reconciliation"] = new HealthCheckStatus
                    {
                        Status = controls.ContinuousReconciliationEnabled ? "enabled" : "disabled",
                        Healthy = controls.ContinuousReconciliationEnabled
                    },
                    ["auto_escalation"] = new HealthCheckStatus
                    {
                        Status = controls.AutoEscalationEnabled ? "enabled" : "disabled",
                        Healthy = controls.AutoEscalationEnabled
                    },
                    ["sla_enforcement"] = new HealthCheckStatus
                    {
                        Status = controls.SlaEnforcementEnabled ? "enabled" : "disabled",
                        Healthy = controls.SlaEnforcementEnabled
                    },
                    ["replay_mode"] = new HealthCheckStatus
                    {
                        Status = controls.ReplayModeEnabled ? "ACTIVE" : "inactive",
                        Healthy = !controls.ReplayModeEnabled
                    },
                    ["sla_breaches"] = new HealthCheckStatus
                    {
                        Status = $"{metrics.SlaBreachedCount} breaches",
                        Healthy = metrics.SlaBreachedCount == 0
                    },
                    ["unmatched_artifacts"] = new HealthCheckStatus
                    {
                        Status = $"{metrics.UnmatchedArtifactsCount} unmatched",
                        Healthy = metrics.UnmatchedArtifactsCount < 100
                    }
                }
            };

            // Set overall status
            if (result.Checks.Values.Any(c => !c.Healthy))
            {
                result.Status = "degraded";
            }

            return Ok(result);
        }
    }

    #region Request/Response Models

    public class SetThresholdRequest
    {
        public string? Rail { get; set; }
        public string? Corridor { get; set; }
        public decimal Threshold { get; set; }
    }

    public class EnableReplayRequest
    {
        public DateTime? FromDate { get; set; }
    }

    public class RailHealthDashboard
    {
        public DateTime Timestamp { get; set; }
        public List<RailHealth> Rails { get; set; } = new();
    }

    public class RailHealth
    {
        public string Rail { get; set; } = string.Empty;
        public bool Enabled { get; set; }
        public long EventsIngested { get; set; }
        public double IngestionLagMs { get; set; }
        public bool AutoMatchingEnabled { get; set; }
        public decimal ConfidenceThreshold { get; set; }
    }

    public class BreaksAgingDashboard
    {
        public DateTime Timestamp { get; set; }
        public Dictionary<string, long> ByType { get; set; } = new();
        public Dictionary<string, long> BySeverity { get; set; } = new();
        public Dictionary<string, long> ByAgeBucket { get; set; } = new();
        public long SlaBreachedCount { get; set; }
        public long TotalOpen { get; set; }
    }

    public class LargeValueAtRiskDashboard
    {
        public DateTime Timestamp { get; set; }
        public long P0BreaksCount { get; set; }
        public long P1BreaksCount { get; set; }
        public long UnmatchedArtifactsCount { get; set; }
        public long SlaBreachedCount { get; set; }
        public long ManualOverridesCount { get; set; }
        public double FalsePositiveRate { get; set; }
    }

    public class HealthCheckResult
    {
        public string Status { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public Dictionary<string, HealthCheckStatus> Checks { get; set; } = new();
    }

    public class HealthCheckStatus
    {
        public string Status { get; set; } = string.Empty;
        public bool Healthy { get; set; }
    }

    #endregion
}
