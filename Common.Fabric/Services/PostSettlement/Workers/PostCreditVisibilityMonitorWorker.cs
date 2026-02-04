using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using KoreNet.Common.Enums;
using Common.Fabric.Audit;
using System.Security.Cryptography;

namespace Common.Fabric.Services.PostSettlement.Workers
{
    public class PostCreditVisibilityMonitorWorker : BackgroundService
    {
        private readonly ILogger<PostCreditVisibilityMonitorWorker> _logger;
        private readonly IServiceProvider _serviceProvider;
        private readonly IConfiguration _configuration;
        private readonly TimeSpan _pollInterval;
        private readonly TimeSpan _twoHourSla;
        private readonly TimeSpan _endOfDaySla;

        public PostCreditVisibilityMonitorWorker(
            ILogger<PostCreditVisibilityMonitorWorker> logger,
            IServiceProvider serviceProvider,
            IConfiguration configuration)
        {
            _logger = logger;
            _serviceProvider = serviceProvider;
            _configuration = configuration;

            _pollInterval = TimeSpan.FromMinutes(
                configuration.GetValue<int>("PostSettlement:VisibilityMonitor:PollIntervalMinutes", 5));
            _twoHourSla = TimeSpan.FromHours(
                configuration.GetValue<int>("PostSettlement:VisibilityMonitor:TwoHourSlaHours", 2));
            _endOfDaySla = TimeSpan.FromHours(
                configuration.GetValue<int>("PostSettlement:VisibilityMonitor:EndOfDaySlaHours", 24));
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            _logger.LogInformation(
                "PostCreditVisibilityMonitorWorker starting - monitoring armed POST_CREDIT_VISIBILITY_MONITOR triggers");

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await ProcessArmedTriggersAsync(stoppingToken);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error in PostCreditVisibilityMonitorWorker processing cycle");
                }

                await Task.Delay(_pollInterval, stoppingToken);
            }

            _logger.LogInformation("PostCreditVisibilityMonitorWorker stopping");
        }

        private async Task ProcessArmedTriggersAsync(CancellationToken ct)
        {
            using var scope = _serviceProvider.CreateScope();
            var auditTrail = scope.ServiceProvider.GetRequiredService<IAuditTrail>();

            _logger.LogDebug("PostCreditVisibilityMonitorWorker: Checking armed visibility triggers");

            var armedTriggers = new List<VisibilityTriggerInfo>();

            foreach (var trigger in armedTriggers)
            {
                await ProcessTriggerAsync(trigger, auditTrail, ct);
            }

            if (armedTriggers.Count > 0)
            {
                _logger.LogInformation(
                    "PostCreditVisibilityMonitorWorker: Processed {Count} armed triggers",
                    armedTriggers.Count);
            }
        }

        private async Task ProcessTriggerAsync(VisibilityTriggerInfo trigger, IAuditTrail auditTrail, CancellationToken ct)
        {
            try
            {
                _logger.LogDebug(
                    "Processing visibility trigger {TriggerId} for payment {PaymentId}",
                    trigger.TriggerId, trigger.PaymentId);

                var visibilityStatus = await CheckVisibilityStatusAsync(trigger, ct);

                if (visibilityStatus.IsVisible && !visibilityStatus.HasHold)
                {
                    await ResolveTriggerAsync(trigger, visibilityStatus, auditTrail, ct);
                    return;
                }

                var now = DateTime.UtcNow;
                var timeSinceArmed = now - trigger.ArmedAt;

                if (timeSinceArmed > _twoHourSla && !trigger.TwoHourBreachNotified)
                {
                    await CreateEscalationAsync(trigger, EscalationLevel.BRANCH, "T+2h SLA breach", auditTrail, ct);
                    trigger.TwoHourBreachNotified = true;
                }

                if (now > trigger.SlaDeadline && !trigger.EndOfDayBreachNotified)
                {
                    await CreateEscalationAsync(trigger, EscalationLevel.REGIONAL_OPS, "T+EOD SLA breach", auditTrail, ct);
                    await FireTriggerAsync(trigger, "SLA_BREACH_EOD", auditTrail, ct);
                    trigger.EndOfDayBreachNotified = true;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "Failed to process visibility trigger {TriggerId} for payment {PaymentId}",
                    trigger.TriggerId, trigger.PaymentId);
            }
        }

        private Task<VisibilityCheckResult> CheckVisibilityStatusAsync(VisibilityTriggerInfo trigger, CancellationToken ct)
        {
            _logger.LogDebug("Checking visibility status for payment {PaymentId}", trigger.PaymentId);

            return Task.FromResult(new VisibilityCheckResult
            {
                PaymentId = trigger.PaymentId,
                IsVisible = false,
                HasHold = true,
                HoldCode = "PENDING_VERIFICATION",
                LastCheckedAt = DateTime.UtcNow
            }); // Production: sync result wrapped
        }

        private async Task ResolveTriggerAsync(
            VisibilityTriggerInfo trigger,
            VisibilityCheckResult visibilityStatus,
            IAuditTrail auditTrail,
            CancellationToken ct)
        {
            _logger.LogInformation(
                "Resolving visibility trigger {TriggerId} for payment {PaymentId} - visibility confirmed",
                trigger.TriggerId, trigger.PaymentId);

            await auditTrail.LogAsync("SentinelTriggerResolved", new
            {
                trigger.TriggerId,
                trigger.PaymentId,
                trigger.KoreId,
                TriggerType = SentinelTriggerType.POST_CREDIT_VISIBILITY_MONITOR,
                Resolution = "VISIBILITY_CONFIRMED",
                ResolvedAt = DateTime.UtcNow,
                VisibilityStatus = visibilityStatus
            });
        }

        private async Task FireTriggerAsync(
            VisibilityTriggerInfo trigger,
            string fireReason,
            IAuditTrail auditTrail,
            CancellationToken ct)
        {
            _logger.LogWarning(
                "Firing visibility trigger {TriggerId} for payment {PaymentId} - reason: {Reason}",
                trigger.TriggerId, trigger.PaymentId, fireReason);

            var krptEvent = new KrptEventPayload
            {
                EventId = new Guid(RandomNumberGenerator.GetBytes(16)),
                PaymentId = trigger.PaymentId,
                KoreId = trigger.KoreId,
                TriggerId = trigger.TriggerId,
                TriggerType = SentinelTriggerType.POST_CREDIT_VISIBILITY_MONITOR,
                FireReason = fireReason,
                FiredAt = DateTime.UtcNow,
                Severity = SeverityLevel.HIGH,
                CorrelationId = trigger.CorrelationId,
                EvidenceIds = trigger.EvidenceIds
            };

            await auditTrail.LogAsync("SentinelTriggerFired", krptEvent);
            await auditTrail.LogAsync("KRPTEventGenerated", krptEvent);

            _logger.LogInformation(
                "KRPT event {EventId} generated for trigger {TriggerId}",
                krptEvent.EventId, trigger.TriggerId);
        }

        private async Task CreateEscalationAsync(
            VisibilityTriggerInfo trigger,
            EscalationLevel level,
            string reason,
            IAuditTrail auditTrail,
            CancellationToken ct)
        {
            _logger.LogWarning(
                "Creating escalation for payment {PaymentId} at level {Level} - reason: {Reason}",
                trigger.PaymentId, level, reason);

            var escalation = new EscalationPayload
            {
                EscalationId = new Guid(RandomNumberGenerator.GetBytes(16)),
                PaymentId = trigger.PaymentId,
                KoreId = trigger.KoreId,
                TriggerId = trigger.TriggerId,
                Level = level,
                Reason = reason,
                CreatedAt = DateTime.UtcNow,
                Status = OpsEscalationStatus.OPEN,
                Channel = EscalationChannel.TICKET
            };

            await auditTrail.LogAsync("OpsEscalationCreated", escalation);

            _logger.LogInformation(
                "Escalation {EscalationId} created for payment {PaymentId} at level {Level}",
                escalation.EscalationId, trigger.PaymentId, level);
        }
    }

    public class VisibilityTriggerInfo
    {
        public Guid TriggerId { get; set; }
        public Guid PaymentId { get; set; }
        public Guid KoreId { get; set; }
        public DateTime ArmedAt { get; set; }
        public DateTime SlaDeadline { get; set; }
        public Guid CorrelationId { get; set; }
        public List<Guid> EvidenceIds { get; set; } = new();
        public bool TwoHourBreachNotified { get; set; }
        public bool EndOfDayBreachNotified { get; set; }
    }

    public class VisibilityCheckResult
    {
        public Guid PaymentId { get; set; }
        public bool IsVisible { get; set; }
        public bool HasHold { get; set; }
        public string? HoldCode { get; set; }
        public string? HoldReason { get; set; }
        public DateTime LastCheckedAt { get; set; }
    }

    public class KrptEventPayload
    {
        public Guid EventId { get; set; }
        public Guid PaymentId { get; set; }
        public Guid KoreId { get; set; }
        public Guid TriggerId { get; set; }
        public SentinelTriggerType TriggerType { get; set; }
        public string FireReason { get; set; } = string.Empty;
        public DateTime FiredAt { get; set; }
        public SeverityLevel Severity { get; set; }
        public Guid CorrelationId { get; set; }
        public List<Guid> EvidenceIds { get; set; } = new();
    }

    public class EscalationPayload
    {
        public Guid EscalationId { get; set; }
        public Guid PaymentId { get; set; }
        public Guid KoreId { get; set; }
        public Guid TriggerId { get; set; }
        public EscalationLevel Level { get; set; }
        public string Reason { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public OpsEscalationStatus Status { get; set; }
        public EscalationChannel Channel { get; set; }
    }
}
