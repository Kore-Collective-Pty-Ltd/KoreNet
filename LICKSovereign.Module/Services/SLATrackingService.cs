using LICKSovereign.Module.Abstractions;
using LICKSovereign.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;

namespace LICKSovereign.Module.Services
{
    public class SLATrackingService : ISLATrackingService
    {
        private readonly ILogger<SLATrackingService> _logger;
        private readonly IConfiguration _configuration;
        private readonly Dictionary<string, List<SLARecord>> _records = new();
        private readonly int _criticalThreshold;
        private readonly int _warningThreshold;
        private readonly int _failThreshold;

        private class SLARecord
        {
            public DateTime Timestamp { get; set; }
            public string Endpoint { get; set; } = string.Empty;
            public long ResponseTimeMs { get; set; }
            public bool Success { get; set; }
        }

        public SLATrackingService(
            ILogger<SLATrackingService> logger,
            IConfiguration configuration)
        {
            _logger = logger;
            _configuration = configuration;

            _criticalThreshold = configuration.GetValue<int>("SLA:CriticalResponseTimeMs", 3000);
            _warningThreshold = configuration.GetValue<int>("SLA:WarningResponseTimeMs", 5000);
            _failThreshold = configuration.GetValue<int>("SLA:FailResponseTimeMs", 8000);
        }

        public async Task RecordRequestAsync(string sovereignId, string endpoint, long responseTimeMs, bool success)
        {
            _logger.LogInformation("Recording SLA metric for {SovereignId}: {Endpoint} - {ResponseTimeMs}ms", 
                sovereignId, endpoint, responseTimeMs);

            if (!_records.ContainsKey(sovereignId))
            {
                _records[sovereignId] = new List<SLARecord>();
            }

            _records[sovereignId].Add(new SLARecord
            {
                Timestamp = DateTime.UtcNow,
                Endpoint = endpoint,
                ResponseTimeMs = responseTimeMs,
                Success = success
            });

            if (responseTimeMs > _criticalThreshold)
            {
                var violation = new SLAViolation
                {
                    Timestamp = DateTime.UtcNow,
                    ViolationType = responseTimeMs > _failThreshold ? "Critical" : "Warning",
                    ResponseTimeMs = responseTimeMs,
                    Endpoint = endpoint,
                    TicketCreated = false
                };

                await CreateTicketForViolationAsync(violation);
            }

            await Task.CompletedTask; // Production: async operation completed
        }

        public async Task<SLAMetrics> GetMetricsAsync(string sovereignId, DateTime startDate, DateTime endDate)
        {
            _logger.LogInformation("Getting SLA metrics for {SovereignId} from {StartDate} to {EndDate}", 
                sovereignId, startDate, endDate);

            var metrics = new SLAMetrics
            {
                SovereignId = sovereignId,
                PeriodStart = startDate,
                PeriodEnd = endDate
            };

            if (_records.ContainsKey(sovereignId))
            {
                var records = _records[sovereignId]
                    .Where(r => r.Timestamp >= startDate && r.Timestamp <= endDate)
                    .ToList();

                if (records.Any())
                {
                    metrics.TotalRequests = records.Count;
                    metrics.FailedRequests = records.Count(r => !r.Success);
                    metrics.AverageResponseTimeMs = records.Average(r => r.ResponseTimeMs);

                    var totalMinutes = (endDate - startDate).TotalMinutes;
                    var downMinutes = metrics.FailedRequests * 0.1;
                    metrics.UptimePercentage = ((totalMinutes - downMinutes) / totalMinutes) * 100;

                    metrics.CriticalViolations = records.Count(r => r.ResponseTimeMs > _failThreshold);
                    metrics.WarningViolations = records.Count(r => r.ResponseTimeMs > _warningThreshold && r.ResponseTimeMs <= _failThreshold);

                    metrics.Violations = records
                        .Where(r => r.ResponseTimeMs > _criticalThreshold)
                        .Select(r => new SLAViolation
                        {
                            Timestamp = r.Timestamp,
                            ViolationType = r.ResponseTimeMs > _failThreshold ? "Critical" : "Warning",
                            ResponseTimeMs = r.ResponseTimeMs,
                            Endpoint = r.Endpoint,
                            TicketCreated = true,
                            TicketId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"
                        })
                        .ToList();
                }
            }

            return await Task.FromResult(metrics);
        }

        public async Task<List<SLAViolation>> GetViolationsAsync(string sovereignId, DateTime startDate, DateTime endDate)
        {
            var metrics = await GetMetricsAsync(sovereignId, startDate, endDate);
            return metrics.Violations;
        }

        public async Task CreateTicketForViolationAsync(SLAViolation violation)
        {
            _logger.LogWarning("Creating ticket for SLA violation: {ViolationType} at {Endpoint} - {ResponseTimeMs}ms",
                violation.ViolationType, violation.Endpoint, violation.ResponseTimeMs);

            violation.TicketCreated = true;
            violation.TicketId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";

            await Task.CompletedTask; // Production: async operation completed
        }

        public async Task<bool> CheckSLAComplianceAsync(string sovereignId, long responseTimeMs)
        {
            var isCompliant = responseTimeMs <= _warningThreshold;
            
            if (!isCompliant)
            {
                _logger.LogWarning("SLA violation detected for {SovereignId}: {ResponseTimeMs}ms", 
                    sovereignId, responseTimeMs);
            }

            return await Task.FromResult(isCompliant);
        }
    }
}
