using System.Diagnostics;
using System.Diagnostics.Metrics;
using Microsoft.Extensions.Logging;

namespace RailSync.Module.Observability
{
    /// <summary>
    /// Rail Sync Metrics - Observability and metrics for the rail-sync system.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    public interface IRailSyncMetrics
    {
        // Ingestion metrics
        void RecordEventIngested(string source, string eventType);
        void RecordIngestionLag(string source, TimeSpan lag);
        void RecordDuplicateDetected(string source, string eventType);

        // Matching metrics
        void RecordMatchAttempt(string matchStrength, bool success);
        void RecordMatchConfidence(string matchStrength, decimal confidence);
        void RecordManualMatchOverride(string source);
        void RecordFalsePositiveMatch();

        // Reconciliation metrics
        void RecordReconciliationRun(string checkType, bool success, TimeSpan duration);
        void RecordUnmatchedArtifact(string source);

        // Break metrics
        void RecordBreakCreated(string breakType, string severity);
        void RecordBreakResolved(string breakType, string resolutionType, TimeSpan timeToResolve);
        void RecordSlaBreached(string breakType, string severity);
        void RecordBreakEscalated(string fromQueue, string toQueue);

        // State machine metrics
        void RecordStateTransition(string fromState, string toState);

        // Get current metrics snapshot
        MetricsSnapshot GetSnapshot();
    }

    /// <summary>Snapshot of current metrics</summary>
    public class MetricsSnapshot
    {
        public DateTime Timestamp { get; set; }

        // Ingestion
        public Dictionary<string, long> EventsIngestedBySource { get; set; } = new();
        public Dictionary<string, double> IngestionLagBySource { get; set; } = new();
        public long TotalDuplicatesDetected { get; set; }
        public double DedupeRate { get; set; }

        // Matching
        public Dictionary<string, long> MatchAttemptsByStrength { get; set; } = new();
        public Dictionary<string, double> MatchSuccessRateByStrength { get; set; } = new();
        public long ManualMatchOverrides { get; set; }
        public double FalsePositiveRate { get; set; }

        // Reconciliation
        public long UnmatchedArtifactsCount { get; set; }
        public Dictionary<string, double> ReconcileTimeByCheckType { get; set; } = new();

        // Breaks
        public Dictionary<string, long> BreakCountsByType { get; set; } = new();
        public Dictionary<string, long> BreakCountsBySeverity { get; set; } = new();
        public Dictionary<string, long> BreakCountsByAgeBucket { get; set; } = new();
        public long SlaBreachedCount { get; set; }

        // State machine
        public Dictionary<string, long> StateTransitionCounts { get; set; } = new();
    }

    /// <summary>Implementation of IRailSyncMetrics using System.Diagnostics.Metrics</summary>
    public class RailSyncMetrics : IRailSyncMetrics
    {
        private readonly Meter _meter;
        private readonly ILogger<RailSyncMetrics> _logger;

        // Counters
        private readonly Counter<long> _eventsIngested;
        private readonly Counter<long> _duplicatesDetected;
        private readonly Counter<long> _matchAttempts;
        private readonly Counter<long> _matchSuccesses;
        private readonly Counter<long> _manualMatchOverrides;
        private readonly Counter<long> _falsePositives;
        private readonly Counter<long> _breaksCreated;
        private readonly Counter<long> _breaksResolved;
        private readonly Counter<long> _slaBreaches;
        private readonly Counter<long> _escalations;
        private readonly Counter<long> _stateTransitions;
        private readonly Counter<long> _unmatchedArtifacts;

        // Histograms
        private readonly Histogram<double> _ingestionLag;
        private readonly Histogram<double> _matchConfidence;
        private readonly Histogram<double> _reconcileTime;
        private readonly Histogram<double> _breakResolutionTime;

        // In-memory tracking for snapshot
        private readonly Dictionary<string, long> _eventsIngestedBySource = new();
        private readonly Dictionary<string, double> _ingestionLagBySource = new();
        private readonly Dictionary<string, long> _matchAttemptsByStrength = new();
        private readonly Dictionary<string, long> _matchSuccessesByStrength = new();
        private readonly Dictionary<string, long> _breakCountsByType = new();
        private readonly Dictionary<string, long> _breakCountsBySeverity = new();
        private readonly Dictionary<string, long> _stateTransitionCounts = new();
        private readonly Dictionary<string, double> _reconcileTimeByCheckType = new();
        private long _totalEventsIngested;
        private long _totalDuplicates;
        private long _totalManualOverrides;
        private long _totalFalsePositives;
        private long _totalMatchAttempts;
        private long _totalSlaBreaches;
        private long _totalUnmatchedArtifacts;
        private readonly object _lock = new();

        public RailSyncMetrics(ILogger<RailSyncMetrics> logger)
        {
            _logger = logger;
            _meter = new Meter("RailSync.Module", "1.0.0");

            // Initialize counters
            _eventsIngested = _meter.CreateCounter<long>(
                "railsync.events.ingested",
                "events",
                "Number of events ingested");

            _duplicatesDetected = _meter.CreateCounter<long>(
                "railsync.events.duplicates",
                "events",
                "Number of duplicate events detected");

            _matchAttempts = _meter.CreateCounter<long>(
                "railsync.matching.attempts",
                "attempts",
                "Number of match attempts");

            _matchSuccesses = _meter.CreateCounter<long>(
                "railsync.matching.successes",
                "matches",
                "Number of successful matches");

            _manualMatchOverrides = _meter.CreateCounter<long>(
                "railsync.matching.manual_overrides",
                "overrides",
                "Number of manual match overrides");

            _falsePositives = _meter.CreateCounter<long>(
                "railsync.matching.false_positives",
                "matches",
                "Number of false positive matches");

            _breaksCreated = _meter.CreateCounter<long>(
                "railsync.breaks.created",
                "breaks",
                "Number of breaks created");

            _breaksResolved = _meter.CreateCounter<long>(
                "railsync.breaks.resolved",
                "breaks",
                "Number of breaks resolved");

            _slaBreaches = _meter.CreateCounter<long>(
                "railsync.breaks.sla_breaches",
                "breaches",
                "Number of SLA breaches");

            _escalations = _meter.CreateCounter<long>(
                "railsync.breaks.escalations",
                "escalations",
                "Number of break escalations");

            _stateTransitions = _meter.CreateCounter<long>(
                "railsync.state.transitions",
                "transitions",
                "Number of state transitions");

            _unmatchedArtifacts = _meter.CreateCounter<long>(
                "railsync.reconciliation.unmatched",
                "artifacts",
                "Number of unmatched artifacts");

            // Initialize histograms
            _ingestionLag = _meter.CreateHistogram<double>(
                "railsync.events.ingestion_lag",
                "ms",
                "Ingestion lag in milliseconds");

            _matchConfidence = _meter.CreateHistogram<double>(
                "railsync.matching.confidence",
                "score",
                "Match confidence scores");

            _reconcileTime = _meter.CreateHistogram<double>(
                "railsync.reconciliation.duration",
                "ms",
                "Reconciliation duration in milliseconds");

            _breakResolutionTime = _meter.CreateHistogram<double>(
                "railsync.breaks.resolution_time",
                "ms",
                "Break resolution time in milliseconds");
        }

        public void RecordEventIngested(string source, string eventType)
        {
            _eventsIngested.Add(1, new KeyValuePair<string, object?>("source", source),
                                   new KeyValuePair<string, object?>("event_type", eventType));

            lock (_lock)
            {
                _totalEventsIngested++;
                var key = source;
                _eventsIngestedBySource[key] = _eventsIngestedBySource.GetValueOrDefault(key, 0) + 1;
            }
        }

        public void RecordIngestionLag(string source, TimeSpan lag)
        {
            _ingestionLag.Record(lag.TotalMilliseconds, new KeyValuePair<string, object?>("source", source));

            lock (_lock)
            {
                _ingestionLagBySource[source] = lag.TotalMilliseconds;
            }
        }

        public void RecordDuplicateDetected(string source, string eventType)
        {
            _duplicatesDetected.Add(1, new KeyValuePair<string, object?>("source", source),
                                       new KeyValuePair<string, object?>("event_type", eventType));

            lock (_lock)
            {
                _totalDuplicates++;
            }
        }

        public void RecordMatchAttempt(string matchStrength, bool success)
        {
            _matchAttempts.Add(1, new KeyValuePair<string, object?>("match_strength", matchStrength),
                                  new KeyValuePair<string, object?>("success", success));

            if (success)
            {
                _matchSuccesses.Add(1, new KeyValuePair<string, object?>("match_strength", matchStrength));
            }

            lock (_lock)
            {
                _totalMatchAttempts++;
                _matchAttemptsByStrength[matchStrength] = _matchAttemptsByStrength.GetValueOrDefault(matchStrength, 0) + 1;
                if (success)
                {
                    _matchSuccessesByStrength[matchStrength] = _matchSuccessesByStrength.GetValueOrDefault(matchStrength, 0) + 1;
                }
            }
        }

        public void RecordMatchConfidence(string matchStrength, decimal confidence)
        {
            _matchConfidence.Record((double)confidence, new KeyValuePair<string, object?>("match_strength", matchStrength));
        }

        public void RecordManualMatchOverride(string source)
        {
            _manualMatchOverrides.Add(1, new KeyValuePair<string, object?>("source", source));

            lock (_lock)
            {
                _totalManualOverrides++;
            }
        }

        public void RecordFalsePositiveMatch()
        {
            _falsePositives.Add(1);

            lock (_lock)
            {
                _totalFalsePositives++;
            }
        }

        public void RecordReconciliationRun(string checkType, bool success, TimeSpan duration)
        {
            _reconcileTime.Record(duration.TotalMilliseconds,
                new KeyValuePair<string, object?>("check_type", checkType),
                new KeyValuePair<string, object?>("success", success));

            lock (_lock)
            {
                _reconcileTimeByCheckType[checkType] = duration.TotalMilliseconds;
            }
        }

        public void RecordUnmatchedArtifact(string source)
        {
            _unmatchedArtifacts.Add(1, new KeyValuePair<string, object?>("source", source));

            lock (_lock)
            {
                _totalUnmatchedArtifacts++;
            }
        }

        public void RecordBreakCreated(string breakType, string severity)
        {
            _breaksCreated.Add(1, new KeyValuePair<string, object?>("break_type", breakType),
                                  new KeyValuePair<string, object?>("severity", severity));

            lock (_lock)
            {
                _breakCountsByType[breakType] = _breakCountsByType.GetValueOrDefault(breakType, 0) + 1;
                _breakCountsBySeverity[severity] = _breakCountsBySeverity.GetValueOrDefault(severity, 0) + 1;
            }
        }

        public void RecordBreakResolved(string breakType, string resolutionType, TimeSpan timeToResolve)
        {
            _breaksResolved.Add(1, new KeyValuePair<string, object?>("break_type", breakType),
                                   new KeyValuePair<string, object?>("resolution_type", resolutionType));

            _breakResolutionTime.Record(timeToResolve.TotalMilliseconds,
                new KeyValuePair<string, object?>("break_type", breakType));
        }

        public void RecordSlaBreached(string breakType, string severity)
        {
            _slaBreaches.Add(1, new KeyValuePair<string, object?>("break_type", breakType),
                                new KeyValuePair<string, object?>("severity", severity));

            lock (_lock)
            {
                _totalSlaBreaches++;
            }
        }

        public void RecordBreakEscalated(string fromQueue, string toQueue)
        {
            _escalations.Add(1, new KeyValuePair<string, object?>("from_queue", fromQueue),
                                new KeyValuePair<string, object?>("to_queue", toQueue));
        }

        public void RecordStateTransition(string fromState, string toState)
        {
            _stateTransitions.Add(1, new KeyValuePair<string, object?>("from_state", fromState),
                                     new KeyValuePair<string, object?>("to_state", toState));

            lock (_lock)
            {
                var key = $"{fromState}->{toState}";
                _stateTransitionCounts[key] = _stateTransitionCounts.GetValueOrDefault(key, 0) + 1;
            }
        }

        public MetricsSnapshot GetSnapshot()
        {
            lock (_lock)
            {
                var snapshot = new MetricsSnapshot
                {
                    Timestamp = DateTime.UtcNow,
                    EventsIngestedBySource = new Dictionary<string, long>(_eventsIngestedBySource),
                    IngestionLagBySource = new Dictionary<string, double>(_ingestionLagBySource),
                    TotalDuplicatesDetected = _totalDuplicates,
                    DedupeRate = _totalEventsIngested > 0
                        ? (double)_totalDuplicates / _totalEventsIngested
                        : 0,
                    MatchAttemptsByStrength = new Dictionary<string, long>(_matchAttemptsByStrength),
                    MatchSuccessRateByStrength = _matchAttemptsByStrength.ToDictionary(
                        kvp => kvp.Key,
                        kvp => kvp.Value > 0
                            ? (double)_matchSuccessesByStrength.GetValueOrDefault(kvp.Key, 0) / kvp.Value
                            : 0),
                    ManualMatchOverrides = _totalManualOverrides,
                    FalsePositiveRate = _totalMatchAttempts > 0
                        ? (double)_totalFalsePositives / _totalMatchAttempts
                        : 0,
                    UnmatchedArtifactsCount = _totalUnmatchedArtifacts,
                    ReconcileTimeByCheckType = new Dictionary<string, double>(_reconcileTimeByCheckType),
                    BreakCountsByType = new Dictionary<string, long>(_breakCountsByType),
                    BreakCountsBySeverity = new Dictionary<string, long>(_breakCountsBySeverity),
                    SlaBreachedCount = _totalSlaBreaches,
                    StateTransitionCounts = new Dictionary<string, long>(_stateTransitionCounts)
                };

                return snapshot;
            }
        }
    }
}
