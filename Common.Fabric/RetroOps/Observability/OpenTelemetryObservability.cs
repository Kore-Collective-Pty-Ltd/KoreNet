using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Diagnostics.Metrics;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.RetroOps.Observability
{
    public class OpenTelemetryObservability : IRetroOpsObservability
    {
        private readonly ILogger<OpenTelemetryObservability> _logger;
        private readonly ActivitySource _activitySource;
        private readonly Meter _meter;
        private readonly List<IAlertSink> _alertSinks;
        private readonly AlertConfig _alertConfig;
        
        private readonly ConcurrentDictionary<string, RunMetricsCollector> _runMetrics = new();
        
        private readonly Counter<long> _scannedCounter;
        private readonly Counter<long> _qualifiedCounter;
        private readonly Counter<long> _reconciledCounter;
        private readonly Counter<long> _skippedSettledCounter;
        private readonly Counter<long> _skippedAlreadyExecutedCounter;
        private readonly Counter<long> _exceptionCounter;
        private readonly Histogram<double> _latencyHistogram;
        private readonly Histogram<double> _connectorFailureRateHistogram;

        public OpenTelemetryObservability(
            ILogger<OpenTelemetryObservability> logger,
            IEnumerable<IAlertSink> alertSinks,
            AlertConfig? alertConfig = null)
        {
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
            _alertSinks = alertSinks?.ToList() ?? new List<IAlertSink>();
            _alertConfig = alertConfig ?? new AlertConfig();

            _activitySource = new ActivitySource("KoreNet.RetroOps", "77777.7.7");
            _meter = new Meter("KoreNet.RetroOps", "77777.7.7");

            _scannedCounter = _meter.CreateCounter<long>(
                "retro_ops_scanned_total",
                description: "Total number of transactions scanned");
            
            _qualifiedCounter = _meter.CreateCounter<long>(
                "retro_ops_qualified_total",
                description: "Total number of transactions qualified for processing");
            
            _reconciledCounter = _meter.CreateCounter<long>(
                "retro_ops_reconciled_total",
                description: "Total number of transactions reconciled");
            
            _skippedSettledCounter = _meter.CreateCounter<long>(
                "retro_ops_skipped_settled_total",
                description: "Total number of transactions skipped (already settled)");
            
            _skippedAlreadyExecutedCounter = _meter.CreateCounter<long>(
                "retro_ops_skipped_already_executed_total",
                description: "Total number of transactions skipped (already executed)");
            
            _exceptionCounter = _meter.CreateCounter<long>(
                "retro_ops_exceptions_total",
                description: "Total number of exceptions");
            
            _latencyHistogram = _meter.CreateHistogram<double>(
                "retro_ops_latency_ms",
                unit: "ms",
                description: "Latency per stage in milliseconds");
            
            _connectorFailureRateHistogram = _meter.CreateHistogram<double>(
                "retro_ops_connector_failure_rate",
                description: "Connector failure rate");
        }

        public IDisposable StartRunSpan(string runId, RetroOpsRunConfig config)
        {
            var activity = _activitySource.StartActivity("retro_ops_run", ActivityKind.Internal);
            if (activity != null)
            {
                activity.SetTag("run_id", runId);
                activity.SetTag("environment", config.Environment);
                activity.SetTag("operator_id", config.OperatorId);
                activity.SetTag("from_date", config.FromDate.ToString("O"));
                activity.SetTag("to_date", config.ToDate.ToString("O"));
                activity.SetTag("replay_override", config.ReplayOverride);
                activity.SetTag("two_person_enabled", config.TwoPersonEnabled);
            }

            _runMetrics[runId] = new RunMetricsCollector(runId);

            _logger.LogInformation(
                "Started retro-ops run span for {RunId} with trace_id={TraceId}",
                runId, activity?.TraceId.ToString() ?? "none");

            return new ActivityDisposer(activity, () =>
            {
                _logger.LogInformation(
                    "Completed retro-ops run span for {RunId}",
                    runId);
            });
        }

        public IDisposable StartTransactionSpan(string runId, string txId, RetroOpsStage stage)
        {
            var activity = _activitySource.StartActivity($"retro_ops_{stage.ToString().ToLowerInvariant()}", ActivityKind.Internal);
            if (activity != null)
            {
                activity.SetTag("run_id", runId);
                activity.SetTag("tx_id", txId);
                activity.SetTag("stage", stage.ToString());
            }

            var stopwatch = Stopwatch.StartNew();

            return new ActivityDisposer(activity, () =>
            {
                stopwatch.Stop();
                RecordLatency(stage.ToString(), stopwatch.ElapsedMilliseconds, new Dictionary<string, string>
                {
                    ["run_id"] = runId,
                    ["tx_id"] = txId
                });
            });
        }

        public void RecordMetric(string metricName, double value, Dictionary<string, string>? tags = null)
        {
            var tagList = tags != null
                ? new TagList(tags.Select(kvp => new KeyValuePair<string, object?>(kvp.Key, kvp.Value)).ToArray())
                : new TagList();

            _logger.LogDebug(
                "Recording metric {MetricName}={Value} with tags {Tags}",
                metricName, value, tags);
        }

        public void RecordCounter(string metricName, long increment = 1, Dictionary<string, string>? tags = null)
        {
            var tagList = tags != null
                ? new TagList(tags.Select(kvp => new KeyValuePair<string, object?>(kvp.Key, kvp.Value)).ToArray())
                : new TagList();

            var runId = tags?.GetValueOrDefault("run_id");
            if (!string.IsNullOrEmpty(runId) && _runMetrics.TryGetValue(runId, out var collector))
            {
                switch (metricName)
                {
                    case "scanned":
                        collector.IncrementScanned((int)increment);
                        _scannedCounter.Add(increment, tagList);
                        break;
                    case "qualified":
                        collector.IncrementQualified((int)increment);
                        _qualifiedCounter.Add(increment, tagList);
                        break;
                    case "reconciled":
                        collector.IncrementReconciled((int)increment);
                        _reconciledCounter.Add(increment, tagList);
                        break;
                    case "skipped_settled":
                        collector.IncrementSkippedSettled((int)increment);
                        _skippedSettledCounter.Add(increment, tagList);
                        break;
                    case "skipped_already_executed":
                        collector.IncrementSkippedAlreadyExecuted((int)increment);
                        _skippedAlreadyExecutedCounter.Add(increment, tagList);
                        break;
                    case "exception":
                        collector.IncrementException((int)increment);
                        _exceptionCounter.Add(increment, tagList);
                        break;
                }
            }
        }

        public void RecordLatency(string operationName, long latencyMs, Dictionary<string, string>? tags = null)
        {
            var tagList = tags != null
                ? new TagList(tags.Select(kvp => new KeyValuePair<string, object?>(kvp.Key, kvp.Value)).ToArray())
                : new TagList();
            tagList.Add("operation", operationName);

            _latencyHistogram.Record(latencyMs, tagList);

            var runId = tags?.GetValueOrDefault("run_id");
            if (!string.IsNullOrEmpty(runId) && _runMetrics.TryGetValue(runId, out var collector))
            {
                collector.RecordLatency(operationName, latencyMs);
            }
        }

        public async Task RaiseAlertAsync(AlertEvent alert, CancellationToken cancellationToken = default)
        {
            _logger.LogWarning(
                "Alert raised: [{Severity}] {Title} - {Message}",
                alert.Severity, alert.Title, alert.Message);

            Activity.Current?.AddEvent(new ActivityEvent("alert", tags: new ActivityTagsCollection
            {
                ["alert_id"] = alert.AlertId,
                ["severity"] = alert.Severity.ToString(),
                ["type"] = alert.AlertType,
                ["title"] = alert.Title
            }));

            foreach (var sink in _alertSinks)
            {
                try
                {
                    await sink.SendAlertAsync(alert, cancellationToken);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to send alert to sink {SinkType}", sink.SinkType);
                }
            }
        }

        public RetroOpsMetrics GetCurrentMetrics(string runId)
        {
            if (_runMetrics.TryGetValue(runId, out var collector))
            {
                return collector.ToMetrics();
            }

            return new RetroOpsMetrics { RunId = runId };
        }

        private class ActivityDisposer : IDisposable
        {
            private readonly Activity? _activity;
            private readonly Action? _onDispose;

            public ActivityDisposer(Activity? activity, Action? onDispose = null)
            {
                _activity = activity;
                _onDispose = onDispose;
            }

            public void Dispose()
            {
                _onDispose?.Invoke();
                _activity?.Dispose();
            }
        }

        private class RunMetricsCollector
        {
            private readonly string _runId;
            private int _scanned;
            private int _qualified;
            private int _reconciled;
            private int _skippedSettled;
            private int _skippedAlreadyExecuted;
            private int _exception;
            private readonly ConcurrentDictionary<string, LatencyStats> _latencyStats = new();

            public RunMetricsCollector(string runId)
            {
                _runId = runId;
            }

            public void IncrementScanned(int count = 1) => Interlocked.Add(ref _scanned, count);
            public void IncrementQualified(int count = 1) => Interlocked.Add(ref _qualified, count);
            public void IncrementReconciled(int count = 1) => Interlocked.Add(ref _reconciled, count);
            public void IncrementSkippedSettled(int count = 1) => Interlocked.Add(ref _skippedSettled, count);
            public void IncrementSkippedAlreadyExecuted(int count = 1) => Interlocked.Add(ref _skippedAlreadyExecuted, count);
            public void IncrementException(int count = 1) => Interlocked.Add(ref _exception, count);

            public void RecordLatency(string operation, long latencyMs)
            {
                var stats = _latencyStats.GetOrAdd(operation, _ => new LatencyStats());
                stats.Record(latencyMs);
            }

            public RetroOpsMetrics ToMetrics()
            {
                return new RetroOpsMetrics
                {
                    RunId = _runId,
                    ScannedCount = _scanned,
                    QualifiedCount = _qualified,
                    ReconciledCount = _reconciled,
                    SkippedSettledCount = _skippedSettled,
                    SkippedAlreadyExecutedCount = _skippedAlreadyExecuted,
                    ExceptionCount = _exception,
                    AvgLatencyMsPerStage = _latencyStats.ToDictionary(
                        kvp => kvp.Key,
                        kvp => kvp.Value.Average),
                    LastUpdated = DateTime.UtcNow
                };
            }
        }

        private class LatencyStats
        {
            private long _totalMs;
            private int _count;

            public void Record(long latencyMs)
            {
                Interlocked.Add(ref _totalMs, latencyMs);
                Interlocked.Increment(ref _count);
            }

            public double Average => _count == 0 ? 0 : (double)_totalMs / _count;
        }
    }
}
