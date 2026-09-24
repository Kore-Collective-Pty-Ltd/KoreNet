using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace RailSync.Module.Controls
{
    /// <summary>
    /// Rail Sync Controls - Feature flags and kill switches for the rail-sync system.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    public interface IRailSyncControls
    {
        // Auto-matching controls
        bool IsAutoMatchingEnabled(string rail, string corridor);
        decimal GetAutoMatchConfidenceThreshold(string rail, string corridor);
        void SetAutoMatchingEnabled(string rail, string corridor, bool enabled);
        void SetAutoMatchConfidenceThreshold(string rail, string corridor, decimal threshold);

        // Rail controls
        bool IsRailEnabled(string rail);
        void SetRailEnabled(string rail, bool enabled);

        // Corridor controls
        bool IsCorridorEnabled(string corridor);
        void SetCorridorEnabled(string corridor, bool enabled);

        // Reconciliation controls
        bool IsContinuousReconciliationEnabled();
        void SetContinuousReconciliationEnabled(bool enabled);
        TimeSpan GetReconciliationInterval();
        void SetReconciliationInterval(TimeSpan interval);

        // Break workflow controls
        bool IsAutoEscalationEnabled();
        void SetAutoEscalationEnabled(bool enabled);
        bool IsSlaEnforcementEnabled();
        void SetSlaEnforcementEnabled(bool enabled);

        // Replay/backfill controls
        bool IsReplayModeEnabled();
        void SetReplayModeEnabled(bool enabled);
        DateTime? GetReplayFromDate();
        void SetReplayFromDate(DateTime? fromDate);

        // Get all controls as snapshot
        ControlsSnapshot GetSnapshot();

        // Bulk update controls
        void UpdateControls(ControlsUpdate update);
    }

    /// <summary>Snapshot of all controls</summary>
    public class ControlsSnapshot
    {
        public DateTime Timestamp { get; set; }

        // Auto-matching
        public bool GlobalAutoMatchingEnabled { get; set; }
        public decimal GlobalAutoMatchConfidenceThreshold { get; set; }
        public Dictionary<string, bool> AutoMatchingByRail { get; set; } = new();
        public Dictionary<string, bool> AutoMatchingByCorridor { get; set; } = new();
        public Dictionary<string, decimal> ConfidenceThresholdByRail { get; set; } = new();
        public Dictionary<string, decimal> ConfidenceThresholdByCorridor { get; set; } = new();

        // Rails
        public Dictionary<string, bool> RailsEnabled { get; set; } = new();

        // Corridors
        public Dictionary<string, bool> CorridorsEnabled { get; set; } = new();

        // Reconciliation
        public bool ContinuousReconciliationEnabled { get; set; }
        public TimeSpan ReconciliationInterval { get; set; }

        // Break workflow
        public bool AutoEscalationEnabled { get; set; }
        public bool SlaEnforcementEnabled { get; set; }

        // Replay
        public bool ReplayModeEnabled { get; set; }
        public DateTime? ReplayFromDate { get; set; }
    }

    /// <summary>Bulk update request for controls</summary>
    public class ControlsUpdate
    {
        public bool? GlobalAutoMatchingEnabled { get; set; }
        public decimal? GlobalAutoMatchConfidenceThreshold { get; set; }
        public Dictionary<string, bool>? AutoMatchingByRail { get; set; }
        public Dictionary<string, bool>? AutoMatchingByCorridor { get; set; }
        public Dictionary<string, decimal>? ConfidenceThresholdByRail { get; set; }
        public Dictionary<string, decimal>? ConfidenceThresholdByCorridor { get; set; }
        public Dictionary<string, bool>? RailsEnabled { get; set; }
        public Dictionary<string, bool>? CorridorsEnabled { get; set; }
        public bool? ContinuousReconciliationEnabled { get; set; }
        public TimeSpan? ReconciliationInterval { get; set; }
        public bool? AutoEscalationEnabled { get; set; }
        public bool? SlaEnforcementEnabled { get; set; }
        public bool? ReplayModeEnabled { get; set; }
        public DateTime? ReplayFromDate { get; set; }
        public string? UpdatedBy { get; set; }
    }

    /// <summary>Implementation of IRailSyncControls</summary>
    public class RailSyncControls : IRailSyncControls
    {
        private readonly IControlsRepository _repository;
        private readonly ILogger<RailSyncControls> _logger;
        private readonly object _lock = new();

        // In-memory cache
        private bool _globalAutoMatchingEnabled = true;
        private decimal _globalAutoMatchConfidenceThreshold = 0.85m;
        private readonly Dictionary<string, bool> _autoMatchingByRail = new();
        private readonly Dictionary<string, bool> _autoMatchingByCorridor = new();
        private readonly Dictionary<string, decimal> _confidenceThresholdByRail = new();
        private readonly Dictionary<string, decimal> _confidenceThresholdByCorridor = new();
        private readonly Dictionary<string, bool> _railsEnabled = new();
        private readonly Dictionary<string, bool> _corridorsEnabled = new();
        private bool _continuousReconciliationEnabled = true;
        private TimeSpan _reconciliationInterval = TimeSpan.FromMinutes(5);
        private bool _autoEscalationEnabled = true;
        private bool _slaEnforcementEnabled = true;
        private bool _replayModeEnabled = false;
        private DateTime? _replayFromDate = null;

        // Default rails
        private static readonly string[] DefaultRails = { "SWIFT", "FEDWIRE", "CHIPS", "SEPA", "RTGS", "NOSTRO_STMT", "CORE_BANK", "GL", "SUB_LEDGER" };

        // Default corridors
        private static readonly string[] DefaultCorridors = { "USD->ZAR", "EUR->ZAR", "GBP->ZAR", "ZAR->USD", "ZAR->EUR", "USD->EUR", "EUR->USD" };

        public RailSyncControls(
            IControlsRepository repository,
            ILogger<RailSyncControls> logger)
        {
            _repository = repository;
            _logger = logger;

            // Initialize defaults
            foreach (var rail in DefaultRails)
            {
                _railsEnabled[rail] = true;
                _autoMatchingByRail[rail] = true;
                _confidenceThresholdByRail[rail] = 0.85m;
            }

            foreach (var corridor in DefaultCorridors)
            {
                _corridorsEnabled[corridor] = true;
                _autoMatchingByCorridor[corridor] = true;
                _confidenceThresholdByCorridor[corridor] = 0.85m;
            }

            // Load from repository
            LoadFromRepository();
        }

        private void LoadFromRepository()
        {
            try
            {
                var snapshot = _repository.LoadAsync().GetAwaiter().GetResult();
                if (snapshot != null)
                {
                    ApplySnapshot(snapshot);
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to load controls from repository, using defaults");
            }
        }

        private void ApplySnapshot(ControlsSnapshot snapshot)
        {
            lock (_lock)
            {
                _globalAutoMatchingEnabled = snapshot.GlobalAutoMatchingEnabled;
                _globalAutoMatchConfidenceThreshold = snapshot.GlobalAutoMatchConfidenceThreshold;

                foreach (var kvp in snapshot.AutoMatchingByRail)
                {
                    _autoMatchingByRail[kvp.Key] = kvp.Value;
                }

                foreach (var kvp in snapshot.AutoMatchingByCorridor)
                {
                    _autoMatchingByCorridor[kvp.Key] = kvp.Value;
                }

                foreach (var kvp in snapshot.ConfidenceThresholdByRail)
                {
                    _confidenceThresholdByRail[kvp.Key] = kvp.Value;
                }

                foreach (var kvp in snapshot.ConfidenceThresholdByCorridor)
                {
                    _confidenceThresholdByCorridor[kvp.Key] = kvp.Value;
                }

                foreach (var kvp in snapshot.RailsEnabled)
                {
                    _railsEnabled[kvp.Key] = kvp.Value;
                }

                foreach (var kvp in snapshot.CorridorsEnabled)
                {
                    _corridorsEnabled[kvp.Key] = kvp.Value;
                }

                _continuousReconciliationEnabled = snapshot.ContinuousReconciliationEnabled;
                _reconciliationInterval = snapshot.ReconciliationInterval;
                _autoEscalationEnabled = snapshot.AutoEscalationEnabled;
                _slaEnforcementEnabled = snapshot.SlaEnforcementEnabled;
                _replayModeEnabled = snapshot.ReplayModeEnabled;
                _replayFromDate = snapshot.ReplayFromDate;
            }
        }

        private async Task PersistAsync()
        {
            try
            {
                var snapshot = GetSnapshot();
                await _repository.SaveAsync(snapshot);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to persist controls");
            }
        }

        public bool IsAutoMatchingEnabled(string rail, string corridor)
        {
            lock (_lock)
            {
                if (!_globalAutoMatchingEnabled)
                {
                    return false;
                }

                if (_autoMatchingByRail.TryGetValue(rail, out var railEnabled) && !railEnabled)
                {
                    return false;
                }

                if (_autoMatchingByCorridor.TryGetValue(corridor, out var corridorEnabled) && !corridorEnabled)
                {
                    return false;
                }

                return true;
            }
        }

        public decimal GetAutoMatchConfidenceThreshold(string rail, string corridor)
        {
            lock (_lock)
            {
                // Check corridor-specific first
                if (_confidenceThresholdByCorridor.TryGetValue(corridor, out var corridorThreshold))
                {
                    return corridorThreshold;
                }

                // Check rail-specific
                if (_confidenceThresholdByRail.TryGetValue(rail, out var railThreshold))
                {
                    return railThreshold;
                }

                return _globalAutoMatchConfidenceThreshold;
            }
        }

        public void SetAutoMatchingEnabled(string rail, string corridor, bool enabled)
        {
            lock (_lock)
            {
                if (!string.IsNullOrEmpty(rail))
                {
                    _autoMatchingByRail[rail] = enabled;
                }

                if (!string.IsNullOrEmpty(corridor))
                {
                    _autoMatchingByCorridor[corridor] = enabled;
                }
            }

            _ = PersistAsync();

            _logger.LogInformation(
                "Auto-matching {Action} for rail={Rail}, corridor={Corridor}",
                enabled ? "enabled" : "disabled",
                rail,
                corridor);
        }

        public void SetAutoMatchConfidenceThreshold(string rail, string corridor, decimal threshold)
        {
            lock (_lock)
            {
                if (!string.IsNullOrEmpty(rail))
                {
                    _confidenceThresholdByRail[rail] = threshold;
                }

                if (!string.IsNullOrEmpty(corridor))
                {
                    _confidenceThresholdByCorridor[corridor] = threshold;
                }
            }

            _ = PersistAsync();

            _logger.LogInformation(
                "Auto-match confidence threshold set to {Threshold} for rail={Rail}, corridor={Corridor}",
                threshold,
                rail,
                corridor);
        }

        public bool IsRailEnabled(string rail)
        {
            lock (_lock)
            {
                return _railsEnabled.GetValueOrDefault(rail, true);
            }
        }

        public void SetRailEnabled(string rail, bool enabled)
        {
            lock (_lock)
            {
                _railsEnabled[rail] = enabled;
            }

            _ = PersistAsync();

            _logger.LogWarning(
                "Rail {Rail} {Action}",
                rail,
                enabled ? "enabled" : "DISABLED (kill switch)");
        }

        public bool IsCorridorEnabled(string corridor)
        {
            lock (_lock)
            {
                return _corridorsEnabled.GetValueOrDefault(corridor, true);
            }
        }

        public void SetCorridorEnabled(string corridor, bool enabled)
        {
            lock (_lock)
            {
                _corridorsEnabled[corridor] = enabled;
            }

            _ = PersistAsync();

            _logger.LogWarning(
                "Corridor {Corridor} {Action}",
                corridor,
                enabled ? "enabled" : "DISABLED (kill switch)");
        }

        public bool IsContinuousReconciliationEnabled()
        {
            lock (_lock)
            {
                return _continuousReconciliationEnabled;
            }
        }

        public void SetContinuousReconciliationEnabled(bool enabled)
        {
            lock (_lock)
            {
                _continuousReconciliationEnabled = enabled;
            }

            _ = PersistAsync();

            _logger.LogInformation(
                "Continuous reconciliation {Action}",
                enabled ? "enabled" : "disabled");
        }

        public TimeSpan GetReconciliationInterval()
        {
            lock (_lock)
            {
                return _reconciliationInterval;
            }
        }

        public void SetReconciliationInterval(TimeSpan interval)
        {
            lock (_lock)
            {
                _reconciliationInterval = interval;
            }

            _ = PersistAsync();

            _logger.LogInformation(
                "Reconciliation interval set to {Interval}",
                interval);
        }

        public bool IsAutoEscalationEnabled()
        {
            lock (_lock)
            {
                return _autoEscalationEnabled;
            }
        }

        public void SetAutoEscalationEnabled(bool enabled)
        {
            lock (_lock)
            {
                _autoEscalationEnabled = enabled;
            }

            _ = PersistAsync();

            _logger.LogInformation(
                "Auto-escalation {Action}",
                enabled ? "enabled" : "disabled");
        }

        public bool IsSlaEnforcementEnabled()
        {
            lock (_lock)
            {
                return _slaEnforcementEnabled;
            }
        }

        public void SetSlaEnforcementEnabled(bool enabled)
        {
            lock (_lock)
            {
                _slaEnforcementEnabled = enabled;
            }

            _ = PersistAsync();

            _logger.LogInformation(
                "SLA enforcement {Action}",
                enabled ? "enabled" : "disabled");
        }

        public bool IsReplayModeEnabled()
        {
            lock (_lock)
            {
                return _replayModeEnabled;
            }
        }

        public void SetReplayModeEnabled(bool enabled)
        {
            lock (_lock)
            {
                _replayModeEnabled = enabled;
            }

            _ = PersistAsync();

            _logger.LogWarning(
                "Replay mode {Action}",
                enabled ? "ENABLED" : "disabled");
        }

        public DateTime? GetReplayFromDate()
        {
            lock (_lock)
            {
                return _replayFromDate;
            }
        }

        public void SetReplayFromDate(DateTime? fromDate)
        {
            lock (_lock)
            {
                _replayFromDate = fromDate;
            }

            _ = PersistAsync();

            _logger.LogInformation(
                "Replay from date set to {FromDate}",
                fromDate?.ToString("u") ?? "null");
        }

        public ControlsSnapshot GetSnapshot()
        {
            lock (_lock)
            {
                return new ControlsSnapshot
                {
                    Timestamp = DateTime.UtcNow,
                    GlobalAutoMatchingEnabled = _globalAutoMatchingEnabled,
                    GlobalAutoMatchConfidenceThreshold = _globalAutoMatchConfidenceThreshold,
                    AutoMatchingByRail = new Dictionary<string, bool>(_autoMatchingByRail),
                    AutoMatchingByCorridor = new Dictionary<string, bool>(_autoMatchingByCorridor),
                    ConfidenceThresholdByRail = new Dictionary<string, decimal>(_confidenceThresholdByRail),
                    ConfidenceThresholdByCorridor = new Dictionary<string, decimal>(_confidenceThresholdByCorridor),
                    RailsEnabled = new Dictionary<string, bool>(_railsEnabled),
                    CorridorsEnabled = new Dictionary<string, bool>(_corridorsEnabled),
                    ContinuousReconciliationEnabled = _continuousReconciliationEnabled,
                    ReconciliationInterval = _reconciliationInterval,
                    AutoEscalationEnabled = _autoEscalationEnabled,
                    SlaEnforcementEnabled = _slaEnforcementEnabled,
                    ReplayModeEnabled = _replayModeEnabled,
                    ReplayFromDate = _replayFromDate
                };
            }
        }

        public void UpdateControls(ControlsUpdate update)
        {
            lock (_lock)
            {
                if (update.GlobalAutoMatchingEnabled.HasValue)
                {
                    _globalAutoMatchingEnabled = update.GlobalAutoMatchingEnabled.Value;
                }

                if (update.GlobalAutoMatchConfidenceThreshold.HasValue)
                {
                    _globalAutoMatchConfidenceThreshold = update.GlobalAutoMatchConfidenceThreshold.Value;
                }

                if (update.AutoMatchingByRail != null)
                {
                    foreach (var kvp in update.AutoMatchingByRail)
                    {
                        _autoMatchingByRail[kvp.Key] = kvp.Value;
                    }
                }

                if (update.AutoMatchingByCorridor != null)
                {
                    foreach (var kvp in update.AutoMatchingByCorridor)
                    {
                        _autoMatchingByCorridor[kvp.Key] = kvp.Value;
                    }
                }

                if (update.ConfidenceThresholdByRail != null)
                {
                    foreach (var kvp in update.ConfidenceThresholdByRail)
                    {
                        _confidenceThresholdByRail[kvp.Key] = kvp.Value;
                    }
                }

                if (update.ConfidenceThresholdByCorridor != null)
                {
                    foreach (var kvp in update.ConfidenceThresholdByCorridor)
                    {
                        _confidenceThresholdByCorridor[kvp.Key] = kvp.Value;
                    }
                }

                if (update.RailsEnabled != null)
                {
                    foreach (var kvp in update.RailsEnabled)
                    {
                        _railsEnabled[kvp.Key] = kvp.Value;
                    }
                }

                if (update.CorridorsEnabled != null)
                {
                    foreach (var kvp in update.CorridorsEnabled)
                    {
                        _corridorsEnabled[kvp.Key] = kvp.Value;
                    }
                }

                if (update.ContinuousReconciliationEnabled.HasValue)
                {
                    _continuousReconciliationEnabled = update.ContinuousReconciliationEnabled.Value;
                }

                if (update.ReconciliationInterval.HasValue)
                {
                    _reconciliationInterval = update.ReconciliationInterval.Value;
                }

                if (update.AutoEscalationEnabled.HasValue)
                {
                    _autoEscalationEnabled = update.AutoEscalationEnabled.Value;
                }

                if (update.SlaEnforcementEnabled.HasValue)
                {
                    _slaEnforcementEnabled = update.SlaEnforcementEnabled.Value;
                }

                if (update.ReplayModeEnabled.HasValue)
                {
                    _replayModeEnabled = update.ReplayModeEnabled.Value;
                }

                if (update.ReplayFromDate.HasValue)
                {
                    _replayFromDate = update.ReplayFromDate;
                }
            }

            _ = PersistAsync();

            _logger.LogInformation(
                "Controls bulk updated by {UpdatedBy}",
                update.UpdatedBy ?? "unknown");
        }
    }

    /// <summary>Repository interface for controls persistence</summary>
    public interface IControlsRepository
    {
        Task<ControlsSnapshot?> LoadAsync(CancellationToken cancellationToken = default);
        Task SaveAsync(ControlsSnapshot snapshot, CancellationToken cancellationToken = default);
    }
}
