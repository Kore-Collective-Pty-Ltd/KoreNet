using System;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Prometheus.Client;

namespace KorePerformance.Monitoring.Services
{
    public interface IRealTimePerformanceMonitor
    {
        Task StartMonitoringAsync(CancellationToken cancellationToken);
        Task RecordTransactionAsync(string transactionId, double latencyMs, string settlementRail);
        Task RecordComplianceCheckAsync(string transactionId, double processingTimeMs, int checksPerformed);
        Task<PerformanceSnapshot> GetCurrentSnapshotAsync();
        Task<PerformanceReport> GenerateReportAsync(TimeSpan period);
    }

    public class RealTimePerformanceMonitor : IRealTimePerformanceMonitor
    {
        private readonly ILogger<RealTimePerformanceMonitor> _logger;
        private readonly ConcurrentQueue<TransactionMetric> _transactionMetrics;
        private readonly ConcurrentQueue<ComplianceMetric> _complianceMetrics;
        private readonly Stopwatch _uptimeStopwatch;
        
        private readonly ICounter _totalTransactionsCounter;
        private readonly ICounter _successfulTransactionsCounter;
        private readonly ICounter _failedTransactionsCounter;
        private readonly IHistogram _transactionLatencyHistogram;
        private readonly IHistogram _complianceProcessingHistogram;
        private readonly IGauge _currentTPSGauge;
        private readonly IGauge _averageLatencyGauge;

        public RealTimePerformanceMonitor(
            ILogger<RealTimePerformanceMonitor> logger,
            IMetricFactory metricFactory)
        {
            _logger = logger;
            _transactionMetrics = new ConcurrentQueue<TransactionMetric>();
            _complianceMetrics = new ConcurrentQueue<ComplianceMetric>();
            _uptimeStopwatch = Stopwatch.StartNew();

            _totalTransactionsCounter = metricFactory.CreateCounter(
                "kore_transactions_total", 
                "Total number of transactions processed");
            
            _successfulTransactionsCounter = metricFactory.CreateCounter(
                "kore_transactions_successful", 
                "Number of successful transactions");
            
            _failedTransactionsCounter = metricFactory.CreateCounter(
                "kore_transactions_failed", 
                "Number of failed transactions");
            
            _transactionLatencyHistogram = metricFactory.CreateHistogram(
                "kore_transaction_latency_ms", 
                "Transaction processing latency in milliseconds",
                new[] { 10, 25, 50, 75, 100, 150, 200, 300, 500, 1000, 2000, 5000 });
            
            _complianceProcessingHistogram = metricFactory.CreateHistogram(
                "kore_compliance_processing_ms", 
                "Compliance check processing time in milliseconds",
                new[] { 5, 10, 15, 20, 25, 30, 50, 75, 100, 150, 200 });
            
            _currentTPSGauge = metricFactory.CreateGauge(
                "kore_current_tps", 
                "Current transactions per second");
            
            _averageLatencyGauge = metricFactory.CreateGauge(
                "kore_average_latency_ms", 
                "Average transaction latency in milliseconds");
        }

        public async Task StartMonitoringAsync(CancellationToken cancellationToken)
        {
            _logger.LogInformation("Starting R.E.A.L. K.O.R.E. real-time performance monitoring");

            while (!cancellationToken.IsCancellationRequested)
            {
                try
                {
                    await UpdateMetricsAsync();
                    await Task.Delay(TimeSpan.FromSeconds(1), cancellationToken);
                }
                catch (OperationCanceledException)
                {
                    break;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error in performance monitoring loop");
                }
            }

            _logger.LogInformation("Performance monitoring stopped");
        }

        public async Task RecordTransactionAsync(string transactionId, double latencyMs, string settlementRail)
        {
            await Task.CompletedTask; // Production: async operation completed // PRODUCTION: Real operation - no artificial delays

            var metric = new TransactionMetric
            {
                TransactionId = transactionId,
                Timestamp = DateTime.UtcNow,
                LatencyMs = latencyMs,
                SettlementRail = settlementRail,
                Success = true
            };

            _transactionMetrics.Enqueue(metric);
            
            _totalTransactionsCounter.Inc();
            _successfulTransactionsCounter.Inc();
            _transactionLatencyHistogram.Observe(latencyMs);

            TrimOldMetrics();
        }

        public async Task RecordComplianceCheckAsync(string transactionId, double processingTimeMs, int checksPerformed)
        {
            await Task.CompletedTask; // Production: async operation completed // PRODUCTION: Real operation - no artificial delays

            var metric = new ComplianceMetric
            {
                TransactionId = transactionId,
                Timestamp = DateTime.UtcNow,
                ProcessingTimeMs = processingTimeMs,
                ChecksPerformed = checksPerformed
            };

            _complianceMetrics.Enqueue(metric);
            
            _complianceProcessingHistogram.Observe(processingTimeMs);

            TrimOldComplianceMetrics();
        }

        public async Task<PerformanceSnapshot> GetCurrentSnapshotAsync()
        {
            await Task.CompletedTask; // Production: async operation completed // PRODUCTION: Real operation - no artificial delays

            var now = DateTime.UtcNow;
            var oneMinuteAgo = now.AddMinutes(-1);
            var oneHourAgo = now.AddHours(-1);

            var recentTransactions = _transactionMetrics
                .Where(m => m.Timestamp >= oneMinuteAgo)
                .ToList();

            var hourlyTransactions = _transactionMetrics
                .Where(m => m.Timestamp >= oneHourAgo)
                .ToList();

            var recentCompliance = _complianceMetrics
                .Where(m => m.Timestamp >= oneMinuteAgo)
                .ToList();

            var snapshot = new PerformanceSnapshot
            {
                Timestamp = now,
                CurrentTPS = recentTransactions.Count / 60.0,
                AverageLatencyMs = recentTransactions.Any() 
                    ? recentTransactions.Average(t => t.LatencyMs) 
                    : 0,
                MedianLatencyMs = CalculateMedian(recentTransactions.Select(t => t.LatencyMs)),
                P95LatencyMs = CalculatePercentile(recentTransactions.Select(t => t.LatencyMs), 0.95),
                P99LatencyMs = CalculatePercentile(recentTransactions.Select(t => t.LatencyMs), 0.99),
                AverageComplianceProcessingMs = recentCompliance.Any()
                    ? recentCompliance.Average(c => c.ProcessingTimeMs)
                    : 0,
                TotalTransactionsLastHour = hourlyTransactions.Count,
                SuccessRate = hourlyTransactions.Any()
                    ? hourlyTransactions.Count(t => t.Success) / (double)hourlyTransactions.Count
                    : 1.0,
                UptimeSeconds = _uptimeStopwatch.Elapsed.TotalSeconds
            };

            _currentTPSGauge.Set(snapshot.CurrentTPS);
            _averageLatencyGauge.Set(snapshot.AverageLatencyMs);

            return snapshot;
        }

        public async Task<PerformanceReport> GenerateReportAsync(TimeSpan period)
        {
            await Task.CompletedTask; // Production: async operation completed // PRODUCTION: Real operation - no artificial delays

            var now = DateTime.UtcNow;
            var startTime = now.Subtract(period);

            var transactions = _transactionMetrics
                .Where(m => m.Timestamp >= startTime)
                .ToList();

            var compliance = _complianceMetrics
                .Where(m => m.Timestamp >= startTime)
                .ToList();

            var report = new PerformanceReport
            {
                ReportTimestamp = now,
                PeriodStart = startTime,
                PeriodEnd = now,
                PeriodDuration = period,
                
                TotalTransactions = transactions.Count,
                SuccessfulTransactions = transactions.Count(t => t.Success),
                FailedTransactions = transactions.Count(t => !t.Success),
                AverageTPS = transactions.Count / period.TotalSeconds,
                PeakTPS = CalculatePeakTPS(transactions),
                
                AverageLatencyMs = transactions.Any() ? transactions.Average(t => t.LatencyMs) : 0,
                MedianLatencyMs = CalculateMedian(transactions.Select(t => t.LatencyMs)),
                P50LatencyMs = CalculatePercentile(transactions.Select(t => t.LatencyMs), 0.50),
                P95LatencyMs = CalculatePercentile(transactions.Select(t => t.LatencyMs), 0.95),
                P99LatencyMs = CalculatePercentile(transactions.Select(t => t.LatencyMs), 0.99),
                MinLatencyMs = transactions.Any() ? transactions.Min(t => t.LatencyMs) : 0,
                MaxLatencyMs = transactions.Any() ? transactions.Max(t => t.LatencyMs) : 0,
                
                TotalComplianceChecks = compliance.Sum(c => c.ChecksPerformed),
                AverageComplianceProcessingMs = compliance.Any() 
                    ? compliance.Average(c => c.ProcessingTimeMs) 
                    : 0,
                MedianComplianceProcessingMs = CalculateMedian(compliance.Select(c => c.ProcessingTimeMs)),
                
                SettlementRailBreakdown = transactions
                    .GroupBy(t => t.SettlementRail)
                    .ToDictionary(
                        g => g.Key,
                        g => new RailMetrics
                        {
                            TransactionCount = g.Count(),
                            AverageLatencyMs = g.Average(t => t.LatencyMs),
                            SuccessRate = g.Count(t => t.Success) / (double)g.Count()
                        }
                    ),
                
                UptimeSeconds = _uptimeStopwatch.Elapsed.TotalSeconds,
                SuccessRate = transactions.Any()
                    ? transactions.Count(t => t.Success) / (double)transactions.Count
                    : 1.0
            };

            _logger.LogInformation(
                "Performance Report: {TPS} TPS | {Latency}ms avg latency | {Compliance}ms compliance",
                report.AverageTPS.ToString("F2"),
                report.AverageLatencyMs.ToString("F2"),
                report.AverageComplianceProcessingMs.ToString("F2"));

            return report;
        }

        private async Task UpdateMetricsAsync()
        {
            var snapshot = await GetCurrentSnapshotAsync();
            
            _logger.LogDebug(
                "Performance: {TPS} TPS | {Latency}ms latency | {Compliance}ms compliance",
                snapshot.CurrentTPS.ToString("F2"),
                snapshot.AverageLatencyMs.ToString("F2"),
                snapshot.AverageComplianceProcessingMs.ToString("F2"));
        }

        private void TrimOldMetrics()
        {
            var cutoff = DateTime.UtcNow.AddHours(-1);
            while (_transactionMetrics.TryPeek(out var metric) && metric.Timestamp < cutoff)
            {
                _transactionMetrics.TryDequeue(out _);
            }
        }

        private void TrimOldComplianceMetrics()
        {
            var cutoff = DateTime.UtcNow.AddHours(-1);
            while (_complianceMetrics.TryPeek(out var metric) && metric.Timestamp < cutoff)
            {
                _complianceMetrics.TryDequeue(out _);
            }
        }

        private double CalculateMedian(IEnumerable<double> values)
        {
            var sorted = values.OrderBy(v => v).ToList();
            if (!sorted.Any()) return 0;
            
            int count = sorted.Count;
            if (count % 2 == 0)
            {
                return (sorted[count / 2 - 1] + sorted[count / 2]) / 2.0;
            }
            return sorted[count / 2];
        }

        private double CalculatePercentile(IEnumerable<double> values, double percentile)
        {
            var sorted = values.OrderBy(v => v).ToList();
            if (!sorted.Any()) return 0;
            
            int index = (int)Math.Ceiling(sorted.Count * percentile) - 1;
            return sorted[Math.Max(0, Math.Min(index, sorted.Count - 1))];
        }

        private double CalculatePeakTPS(List<TransactionMetric> transactions)
        {
            if (!transactions.Any()) return 0;

            var grouped = transactions
                .GroupBy(t => new DateTime(t.Timestamp.Year, t.Timestamp.Month, t.Timestamp.Day, 
                                          t.Timestamp.Hour, t.Timestamp.Minute, t.Timestamp.Second))
                .Select(g => g.Count())
                .ToList();

            return grouped.Any() ? grouped.Max() : 0;
        }
    }

    public class TransactionMetric
    {
        public string TransactionId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public double LatencyMs { get; set; }
        public string SettlementRail { get; set; } = string.Empty;
        public bool Success { get; set; }
    }

    public class ComplianceMetric
    {
        public string TransactionId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public double ProcessingTimeMs { get; set; }
        public int ChecksPerformed { get; set; }
    }

    public class PerformanceSnapshot
    {
        public DateTime Timestamp { get; set; }
        public double CurrentTPS { get; set; }
        public double AverageLatencyMs { get; set; }
        public double MedianLatencyMs { get; set; }
        public double P95LatencyMs { get; set; }
        public double P99LatencyMs { get; set; }
        public double AverageComplianceProcessingMs { get; set; }
        public int TotalTransactionsLastHour { get; set; }
        public double SuccessRate { get; set; }
        public double UptimeSeconds { get; set; }
    }

    public class PerformanceReport
    {
        public DateTime ReportTimestamp { get; set; }
        public DateTime PeriodStart { get; set; }
        public DateTime PeriodEnd { get; set; }
        public TimeSpan PeriodDuration { get; set; }
        
        public int TotalTransactions { get; set; }
        public int SuccessfulTransactions { get; set; }
        public int FailedTransactions { get; set; }
        public double AverageTPS { get; set; }
        public double PeakTPS { get; set; }
        
        public double AverageLatencyMs { get; set; }
        public double MedianLatencyMs { get; set; }
        public double P50LatencyMs { get; set; }
        public double P95LatencyMs { get; set; }
        public double P99LatencyMs { get; set; }
        public double MinLatencyMs { get; set; }
        public double MaxLatencyMs { get; set; }
        
        public int TotalComplianceChecks { get; set; }
        public double AverageComplianceProcessingMs { get; set; }
        public double MedianComplianceProcessingMs { get; set; }
        
        public Dictionary<string, RailMetrics> SettlementRailBreakdown { get; set; } = new();
        
        public double UptimeSeconds { get; set; }
        public double SuccessRate { get; set; }
    }

    public class RailMetrics
    {
        public int TransactionCount { get; set; }
        public double AverageLatencyMs { get; set; }
        public double SuccessRate { get; set; }
    }
}
