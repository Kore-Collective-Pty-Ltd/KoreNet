using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using JPMPrimevalSource.Module.Models;
using Common.Fabric.Audit;
using Common.Fabric.Services;

namespace JPMPrimevalSource.Module.Services
{
    public interface IOmniViewPrimevalService
    {
        Task<OmniViewPrimevalReport> GetPrimevalReportAsync(string flowInstanceId, CancellationToken ct = default);
        Task<OmniViewPrimevalReport> GetLickAuthenticatedReportAsync(string flowInstanceId, string lickSignature, CancellationToken ct = default);
        Task<Dictionary<string, object>> GetPrimevalDashboardAsync(CancellationToken ct = default);
        Task<List<PrimevalKRPTEvent>> GetRecentEventsAsync(int count, CancellationToken ct = default);
        Task<bool> BroadcastPrimevalVisibilityAsync(string flowInstanceId, CancellationToken ct = default);
    }

    public class OmniViewPrimevalService : IOmniViewPrimevalService
    {
        private readonly ILogger<OmniViewPrimevalService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IPrimevalFlowEngine _flowEngine;
        private readonly IPrimevalFieldEngine _fieldEngine;
        private readonly IContinuityHarmonic _continuityHarmonic;
        private readonly IUniversalLickService _lickService;
        private readonly IOmniviewVisibilityService _omniviewService;

        private readonly List<PrimevalKRPTEvent> _recentEvents = new();
        private readonly object _eventsLock = new();

        public OmniViewPrimevalService(
            ILogger<OmniViewPrimevalService> logger,
            IAuditTrail auditTrail,
            IPrimevalFlowEngine flowEngine,
            IPrimevalFieldEngine fieldEngine,
            IContinuityHarmonic continuityHarmonic,
            IUniversalLickService lickService,
            IOmniviewVisibilityService omniviewService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _flowEngine = flowEngine;
            _fieldEngine = fieldEngine;
            _continuityHarmonic = continuityHarmonic;
            _lickService = lickService;
            _omniviewService = omniviewService;
        }

        public async Task<OmniViewPrimevalReport> GetPrimevalReportAsync(
            string flowInstanceId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating OmniView Primeval report for flow {FlowInstanceId}", flowInstanceId);

            var report = new OmniViewPrimevalReport
            {
                ReportId = Guid.Empty.ToString("N").ToUpper(),
                Mode = "PRIMEVAL",
                GeneratedAt = DateTime.UtcNow,
                LickAuthenticated = false
            };

            try
            {
                report.ActiveFlow = await _flowEngine.GetFlowInstanceAsync(flowInstanceId, ct);
            }
            catch
            {
                report.ActiveFlow = null;
            }

            report.FieldStates = await _fieldEngine.GetActiveFieldsAsync(ct);
            report.ActiveHarmonics = await _continuityHarmonic.GetActiveHarmonicsAsync(ct);

            report.StepStatusCounts = new Dictionary<string, int>
            {
                ["PENDING"] = report.ActiveFlow?.StepInstances.Count(s => s.Status == "PENDING") ?? 0,
                ["IN_PROGRESS"] = report.ActiveFlow?.StepInstances.Count(s => s.Status == "IN_PROGRESS") ?? 0,
                ["SUCCEEDED"] = report.ActiveFlow?.StepInstances.Count(s => s.Status == "SUCCEEDED") ?? 0,
                ["FAILED"] = report.ActiveFlow?.StepInstances.Count(s => s.Status == "FAILED") ?? 0
            };

            lock (_eventsLock)
            {
                report.RecentEvents = _recentEvents.TakeLast(10).ToList();
            }

            await _auditTrail.LogAsync("OmniViewPrimevalReportGenerated", new
            {
                report.ReportId,
                flowInstanceId,
                fieldCount = report.FieldStates.Count,
                harmonicCount = report.ActiveHarmonics.Count,
                timestamp = DateTime.UtcNow
            });

            return report;
        }

        public async Task<OmniViewPrimevalReport> GetLickAuthenticatedReportAsync(
            string flowInstanceId,
            string lickSignature,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating LICK-authenticated OmniView Primeval report for flow {FlowInstanceId}",
                flowInstanceId);

            var validationResult = await _lickService.ValidateLickSignatureAsync(
                flowInstanceId, lickSignature, "primeval-omniview", ct);

            if (!validationResult.IsValid)
            {
                throw new UnauthorizedAccessException($"LICK authentication failed: {validationResult.ErrorMessage}");
            }

            var report = await GetPrimevalReportAsync(flowInstanceId, ct);
            report.LickAuthenticated = true;

            await _auditTrail.LogAsync("OmniViewPrimevalLickAuthenticated", new
            {
                report.ReportId,
                flowInstanceId,
                validationMethod = validationResult.ValidationMethod,
                timestamp = DateTime.UtcNow
            });

            return report;
        }

        public async Task<Dictionary<string, object>> GetPrimevalDashboardAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching Primeval dashboard data");

            var fieldStates = await _fieldEngine.GetActiveFieldsAsync(ct);
            var harmonics = await _continuityHarmonic.GetActiveHarmonicsAsync(ct);

            var dashboard = new Dictionary<string, object>
            {
                ["timestamp"] = DateTime.UtcNow,
                ["mode"] = "PRIMEVAL",
                ["version"] = "77777.7.7",
                ["totalPhases"] = _flowEngine.TotalPhases,
                ["totalSteps"] = _flowEngine.TotalSteps,
                ["activeFields"] = fieldStates.Count,
                ["activeHarmonics"] = harmonics.Count,
                ["fieldStates"] = fieldStates.Select(f => new
                {
                    f.FieldId,
                    f.QuantumState,
                    f.EnergyLevel,
                    f.CoherenceStatus
                }).ToList(),
                ["harmonicSummary"] = harmonics.Select(h => new
                {
                    h.HarmonicId,
                    h.Frequency,
                    h.Amplitude,
                    h.IsSynchronized
                }).ToList(),
                ["systemHealth"] = new
                {
                    status = "OPERATIONAL",
                    primevalEngines = 6,
                    regulatorPacks = 5,
                    integrationLayers = 4
                }
            };

            lock (_eventsLock)
            {
                dashboard["recentEventCount"] = _recentEvents.Count;
            }

            return dashboard;
        }

        public async Task<List<PrimevalKRPTEvent>> GetRecentEventsAsync(int count, CancellationToken ct = default)
        {
            lock (_eventsLock)
            {
                return _recentEvents.TakeLast(count).ToList();
            }
        }

        public async Task<bool> BroadcastPrimevalVisibilityAsync(
            string flowInstanceId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Broadcasting Primeval visibility for flow {FlowInstanceId}", flowInstanceId);

            var report = await GetPrimevalReportAsync(flowInstanceId, ct);

            var broadcastEvent = new PrimevalKRPTEvent
            {
                EventId = Guid.Empty.ToString("N").ToUpper(),
                EventType = "PRIMEVAL_VISIBILITY_BROADCAST",
                FlowInstanceId = flowInstanceId,
                StepIndex = report.ActiveFlow?.CurrentStep ?? 0,
                Payload = System.Text.Json.JsonSerializer.Serialize(new
                {
                    report.ReportId,
                    report.Mode,
                    fieldCount = report.FieldStates.Count,
                    harmonicCount = report.ActiveHarmonics.Count,
                    stepStatusCounts = report.StepStatusCounts
                }),
                EmittedAt = DateTime.UtcNow,
                Severity = "INFO",
                Metadata = new Dictionary<string, string>
                {
                    ["source"] = "OmniViewPrimevalService",
                    ["version"] = "77777.7.7"
                }
            };

            lock (_eventsLock)
            {
                _recentEvents.Add(broadcastEvent);
                if (_recentEvents.Count > 1000)
                {
                    _recentEvents.RemoveRange(0, _recentEvents.Count - 1000);
                }
            }

            await _auditTrail.LogAsync("PrimevalVisibilityBroadcast", new
            {
                flowInstanceId,
                broadcastEvent.EventId,
                timestamp = DateTime.UtcNow
            });

            return true;
        }
    }
}
