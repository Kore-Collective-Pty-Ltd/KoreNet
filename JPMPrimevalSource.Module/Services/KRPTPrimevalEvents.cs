using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using JPMPrimevalSource.Module.Models;
using Common.Fabric.Audit;

namespace JPMPrimevalSource.Module.Services
{
    public interface IKRPTPrimevalEvents
    {
        Task<PrimevalKRPTEvent> EmitEventAsync(string eventType, string flowInstanceId, int stepIndex, object payload, CancellationToken ct = default);
        Task<List<PrimevalKRPTEvent>> GetEventsForFlowAsync(string flowInstanceId, CancellationToken ct = default);
        Task<List<PrimevalKRPTEvent>> GetEventsByTypeAsync(string eventType, int limit, CancellationToken ct = default);
        Task<bool> ProcessEventAsync(string eventId, CancellationToken ct = default);
        Task<Dictionary<string, int>> GetEventStatisticsAsync(CancellationToken ct = default);
        Task SubscribeToEventsAsync(string subscriberId, Func<PrimevalKRPTEvent, Task> handler, CancellationToken ct = default);
    }

    public class KRPTPrimevalEvents : IKRPTPrimevalEvents
    {
        private readonly ILogger<KRPTPrimevalEvents> _logger;
        private readonly IAuditTrail _auditTrail;

        private readonly ConcurrentDictionary<string, PrimevalKRPTEvent> _events = new();
        private readonly ConcurrentDictionary<string, List<string>> _flowEvents = new();
        private readonly ConcurrentDictionary<string, Func<PrimevalKRPTEvent, Task>> _subscribers = new();

        private static readonly string[] EventTypes = new[]
        {
            "FLOW_INITIALIZED", "FLOW_STARTED", "FLOW_PAUSED", "FLOW_RESUMED", "FLOW_COMPLETED", "FLOW_FAILED",
            "PHASE_STARTED", "PHASE_COMPLETED",
            "STEP_STARTED", "STEP_COMPLETED", "STEP_FAILED", "STEP_SKIPPED",
            "FIELD_INITIALIZED", "FIELD_MEASURED", "FIELD_COLLAPSED", "FIELD_SYNCHRONIZED",
            "DISTINCTION_CREATED", "DISTINCTION_RENDERED",
            "IMPULSE_CREATED", "IMPULSE_PROPAGATED", "IMPULSE_DAMPENED",
            "HARMONIC_CREATED", "HARMONIC_SYNCHRONIZED", "HARMONIC_MODULATED",
            "LATTICE_NODE_CREATED", "LATTICE_CONNECTED", "LATTICE_PATH_FOUND",
            "VALUE_PRECURSOR_CREATED", "VALUE_PROJECTED", "VALUE_VALIDATED",
            "COMPLIANCE_CHECK_STARTED", "COMPLIANCE_CHECK_PASSED", "COMPLIANCE_CHECK_FAILED",
            "GOVERNANCE_REQUESTED", "GOVERNANCE_APPROVED", "GOVERNANCE_DENIED",
            "ESCROW_CREATED", "ESCROW_FUNDED", "ESCROW_RELEASED",
            "SETTLEMENT_INITIATED", "SETTLEMENT_EXECUTED", "SETTLEMENT_CONFIRMED",
            "LICK_AUTHENTICATED", "LICK_SIGNATURE_GENERATED", "LICK_MULTI_SIG_VALIDATED",
            "SENTINEL_NOTIFIED", "SENTINEL_APPROVED", "SENTINEL_EXECUTED",
            "VISIBILITY_BROADCAST", "AUDIT_LOGGED",
            "PRIMEVAL_VOLUME_GENERATED", "PRIMEVAL_BINDER_COMPLETED",
            "REGULATOR_PACK_GENERATED"
        };

        public KRPTPrimevalEvents(
            ILogger<KRPTPrimevalEvents> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<PrimevalKRPTEvent> EmitEventAsync(
            string eventType,
            string flowInstanceId,
            int stepIndex,
            object payload,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Emitting KRPT event {EventType} for flow {FlowInstanceId} at step {StepIndex}",
                eventType, flowInstanceId, stepIndex);

            var krptEvent = new PrimevalKRPTEvent
            {
                EventId = Guid.Empty.ToString("N").ToUpper(),
                EventType = eventType,
                FlowInstanceId = flowInstanceId,
                StepIndex = stepIndex,
                Payload = JsonSerializer.Serialize(payload),
                EmittedAt = DateTime.UtcNow,
                Severity = DetermineSeverity(eventType),
                Metadata = new Dictionary<string, string>
                {
                    ["source"] = "KRPTPrimevalEvents",
                    ["version"] = "77777.7.7",
                    ["correlationId"] = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"
                }
            };

            _events[krptEvent.EventId] = krptEvent;

            _flowEvents.AddOrUpdate(
                flowInstanceId,
                new List<string> { krptEvent.EventId },
                (_, list) => { list.Add(krptEvent.EventId); return list; });

            await NotifySubscribersAsync(krptEvent, ct);

            await _auditTrail.LogAsync("KRPTPrimevalEventEmitted", new
            {
                krptEvent.EventId,
                krptEvent.EventType,
                krptEvent.FlowInstanceId,
                krptEvent.StepIndex,
                krptEvent.Severity,
                timestamp = DateTime.UtcNow
            });

            return krptEvent;
        }

        public async Task<List<PrimevalKRPTEvent>> GetEventsForFlowAsync(
            string flowInstanceId,
            CancellationToken ct = default)
        {
            if (!_flowEvents.TryGetValue(flowInstanceId, out var eventIds))
            {
                return new List<PrimevalKRPTEvent>(); // Production: empty list return
            }

            return eventIds
                .Select(id => _events.GetValueOrDefault(id))
                .Where(e => e != null)
                .Cast<PrimevalKRPTEvent>()
                .OrderBy(e => e.EmittedAt)
                .ToList();
        }

        public async Task<List<PrimevalKRPTEvent>> GetEventsByTypeAsync(
            string eventType,
            int limit,
            CancellationToken ct = default)
        {
            return _events.Values
                .Where(e => e.EventType == eventType)
                .OrderByDescending(e => e.EmittedAt)
                .Take(limit)
                .ToList();
        }

        public async Task<bool> ProcessEventAsync(
            string eventId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Processing KRPT event {EventId}", eventId);

            if (!_events.TryGetValue(eventId, out var krptEvent))
            {
                return false;
            }

            krptEvent.Metadata["processedAt"] = DateTime.UtcNow.ToString("O");
            krptEvent.Metadata["status"] = "PROCESSED";

            await _auditTrail.LogAsync("KRPTPrimevalEventProcessed", new
            {
                eventId,
                krptEvent.EventType,
                timestamp = DateTime.UtcNow
            });

            return true;
        }

        public async Task<Dictionary<string, int>> GetEventStatisticsAsync(CancellationToken ct = default)
        {
            var stats = new Dictionary<string, int>
            {
                ["totalEvents"] = _events.Count,
                ["totalFlows"] = _flowEvents.Count
            };

            foreach (var eventType in EventTypes)
            {
                stats[eventType] = _events.Values.Count(e => e.EventType == eventType);
            }

            var severityCounts = _events.Values
                .GroupBy(e => e.Severity)
                .ToDictionary(g => $"severity_{g.Key}", g => g.Count());

            foreach (var (key, value) in severityCounts)
            {
                stats[key] = value;
            }

            return stats;
        }

        public async Task SubscribeToEventsAsync(
            string subscriberId,
            Func<PrimevalKRPTEvent, Task> handler,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Subscriber {SubscriberId} registered for KRPT events", subscriberId);

            _subscribers[subscriberId] = handler;

            await _auditTrail.LogAsync("KRPTSubscriberRegistered", new
            {
                subscriberId,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task NotifySubscribersAsync(PrimevalKRPTEvent krptEvent, CancellationToken ct)
        {
            foreach (var (subscriberId, handler) in _subscribers)
            {
                try
                {
                    await handler(krptEvent);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to notify subscriber {SubscriberId} for event {EventId}",
                        subscriberId, krptEvent.EventId);
                }
            }
        }

        private string DetermineSeverity(string eventType)
        {
            if (eventType.Contains("FAILED") || eventType.Contains("DENIED"))
            {
                return "ERROR";
            }

            if (eventType.Contains("COMPLETED") || eventType.Contains("APPROVED") ||
                eventType.Contains("RELEASED") || eventType.Contains("CONFIRMED"))
            {
                return "SUCCESS";
            }

            if (eventType.Contains("STARTED") || eventType.Contains("INITIATED") ||
                eventType.Contains("CREATED"))
            {
                return "INFO";
            }

            if (eventType.Contains("PAUSED") || eventType.Contains("SKIPPED"))
            {
                return "WARNING";
            }

            return "INFO";
        }
    }
}
