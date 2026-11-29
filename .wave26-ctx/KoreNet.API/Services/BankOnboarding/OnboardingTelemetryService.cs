using System;
using System.Collections.Concurrent;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.BankOnboarding
{
    public interface IOnboardingTelemetryService
    {
        void RecordSubmission(string applicationId, string country, string result);
        void RecordValidationResult(string applicationId, string result, decimal riskScore);
        void RecordInvalidPayload(string reason, string ipAddress);
        void RecordFraudIndicator(string applicationId, string indicatorType, string details);
        void RecordUpload(string applicationId, string documentType, long fileSize);
        Task<OnboardingMetrics> GetMetricsAsync();
    }

    public class OnboardingMetrics
    {
        public long TotalSubmissions { get; set; }
        public long SubmissionsLastHour { get; set; }
        public long SubmissionsLastDay { get; set; }
        public long InvalidPayloads { get; set; }
        public long FraudIndicators { get; set; }
        public long PassedValidation { get; set; }
        public long ManualReview { get; set; }
        public long Rejected { get; set; }
        public long DocumentUploads { get; set; }
        public decimal AverageRiskScore { get; set; }
    }

    public class OnboardingTelemetryService : IOnboardingTelemetryService
    {
        private readonly ILogger<OnboardingTelemetryService> _logger;
        private long _totalSubmissions;
        private long _invalidPayloads;
        private long _fraudIndicators;
        private long _passedValidation;
        private long _manualReview;
        private long _rejected;
        private long _documentUploads;
        private decimal _riskScoreSum;
        private long _riskScoreCount;
        private readonly ConcurrentQueue<DateTimeOffset> _recentSubmissions = new();
        private readonly IDistributedCache _cache;
        private readonly object _riskLock = new();

        private static readonly DistributedCacheEntryOptions IpWindowTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(60) };
        private static string IpKey(string ip) => $"bankonboard:ip:{ip}";

        private const int AnomalyThresholdPerMinute = 50;
        private const int SuspiciousIpThreshold = 10;

        public OnboardingTelemetryService(ILogger<OnboardingTelemetryService> logger, IDistributedCache cache)
        {
            _logger = logger;
            _cache = cache;
        }

        public void RecordSubmission(string applicationId, string country, string result)
        {
            Interlocked.Increment(ref _totalSubmissions);
            _recentSubmissions.Enqueue(DateTimeOffset.UtcNow);

            PruneOldSubmissions();
            CheckAnomalies();

            _logger.LogInformation(
                "OnboardingMetric: submission recorded app={ApplicationId} country={Country} result={Result} total={Total}",
                applicationId, country, result, _totalSubmissions);
        }

        public void RecordValidationResult(string applicationId, string result, decimal riskScore)
        {
            switch (result)
            {
                case "pass":
                    Interlocked.Increment(ref _passedValidation);
                    break;
                case "manual_review":
                    Interlocked.Increment(ref _manualReview);
                    break;
                case "reject":
                    Interlocked.Increment(ref _rejected);
                    break;
            }

            lock (_riskLock)
            {
                _riskScoreSum += riskScore;
                _riskScoreCount++;
            }

            if (riskScore >= 70)
            {
                _logger.LogWarning(
                    "OnboardingAlert: HIGH_RISK application={ApplicationId} riskScore={RiskScore} result={Result}",
                    applicationId, riskScore, result);
            }
        }

        public void RecordInvalidPayload(string reason, string ipAddress)
        {
            Interlocked.Increment(ref _invalidPayloads);

            // Fire-and-forget IP counter in distributed cache
            _ = Task.Run(async () =>
            {
                try
                {
                    var raw = await _cache.GetStringAsync(IpKey(ipAddress));
                    var count = raw != null ? int.Parse(raw) + 1 : 1;
                    await _cache.SetStringAsync(IpKey(ipAddress), count.ToString(), IpWindowTtl);
                    if (count >= SuspiciousIpThreshold)
                    {
                        _logger.LogWarning(
                            "OnboardingAlert: SUSPICIOUS_IP ip={IpAddress} invalidCount={Count} reason={Reason}",
                            ipAddress, count, reason);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to update IP counter for {IpAddress}", ipAddress);
                }
            });

            _logger.LogInformation(
                "OnboardingMetric: invalid_payload reason={Reason} ip={IpAddress}",
                reason, ipAddress);
        }

        public void RecordFraudIndicator(string applicationId, string indicatorType, string details)
        {
            Interlocked.Increment(ref _fraudIndicators);

            _logger.LogWarning(
                "OnboardingAlert: FRAUD_INDICATOR app={ApplicationId} type={IndicatorType} details={Details}",
                applicationId, indicatorType, details);
        }

        public void RecordUpload(string applicationId, string documentType, long fileSize)
        {
            Interlocked.Increment(ref _documentUploads);

            _logger.LogInformation(
                "OnboardingMetric: document_upload app={ApplicationId} type={DocumentType} size={FileSize}",
                applicationId, documentType, fileSize);
        }

        public Task<OnboardingMetrics> GetMetricsAsync()
        {
            PruneOldSubmissions();

            var now = DateTimeOffset.UtcNow;
            long lastHour = 0;
            long lastDay = 0;

            foreach (var ts in _recentSubmissions)
            {
                var age = now - ts;
                if (age.TotalHours <= 1) lastHour++;
                if (age.TotalHours <= 24) lastDay++;
            }

            decimal avgRisk;
            lock (_riskLock)
            {
                avgRisk = _riskScoreCount > 0 ? _riskScoreSum / _riskScoreCount : 0;
            }

            return Task.FromResult(new OnboardingMetrics
            {
                TotalSubmissions = Interlocked.Read(ref _totalSubmissions),
                SubmissionsLastHour = lastHour,
                SubmissionsLastDay = lastDay,
                InvalidPayloads = Interlocked.Read(ref _invalidPayloads),
                FraudIndicators = Interlocked.Read(ref _fraudIndicators),
                PassedValidation = Interlocked.Read(ref _passedValidation),
                ManualReview = Interlocked.Read(ref _manualReview),
                Rejected = Interlocked.Read(ref _rejected),
                DocumentUploads = Interlocked.Read(ref _documentUploads),
                AverageRiskScore = avgRisk
            });
        }

        private void PruneOldSubmissions()
        {
            var cutoff = DateTimeOffset.UtcNow.AddHours(-25);
            while (_recentSubmissions.TryPeek(out var oldest) && oldest < cutoff)
            {
                _recentSubmissions.TryDequeue(out _);
            }
        }

        private void CheckAnomalies()
        {
            var now = DateTimeOffset.UtcNow;
            var oneMinuteAgo = now.AddMinutes(-1);
            int recentCount = 0;

            foreach (var ts in _recentSubmissions)
            {
                if (ts >= oneMinuteAgo) recentCount++;
            }

            if (recentCount >= AnomalyThresholdPerMinute)
            {
                _logger.LogWarning(
                    "OnboardingAlert: ANOMALY_DETECTED submissionsPerMinute={Count} threshold={Threshold}",
                    recentCount, AnomalyThresholdPerMinute);
            }
        }
    }
}
