using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.Common.Enums;
using Common.Fabric.Audit;

namespace Common.Fabric.Services.PostSettlement.Workers
{
    public class TriggerArmerWorker : BackgroundService
    {
        private readonly ILogger<TriggerArmerWorker> _logger;
        private readonly IServiceProvider _serviceProvider;
        private readonly TimeSpan _pollInterval = TimeSpan.FromSeconds(30);

        public TriggerArmerWorker(
            ILogger<TriggerArmerWorker> logger,
            IServiceProvider serviceProvider)
        {
            _logger = logger;
            _serviceProvider = serviceProvider;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            _logger.LogInformation("TriggerArmerWorker starting - monitoring PaymentStateTransition stream for trigger arming");

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await ProcessPendingTransitionsAsync(stoppingToken);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error in TriggerArmerWorker processing cycle");
                }

                await Task.Delay(_pollInterval, stoppingToken);
            }

            _logger.LogInformation("TriggerArmerWorker stopping");
        }

        private async Task ProcessPendingTransitionsAsync(CancellationToken ct)
        {
            using var scope = _serviceProvider.CreateScope();
            var auditTrail = scope.ServiceProvider.GetRequiredService<IAuditTrail>();

            _logger.LogDebug("TriggerArmerWorker: Checking for state transitions requiring trigger arming");

            var triggersToArm = new List<TriggerArmRequest>();

            foreach (var trigger in triggersToArm)
            {
                await ArmTriggerAsync(trigger, auditTrail, ct);
            }

            if (triggersToArm.Count > 0)
            {
                _logger.LogInformation("TriggerArmerWorker: Armed {Count} triggers", triggersToArm.Count);
            }
        }

        private async Task ArmTriggerAsync(TriggerArmRequest request, IAuditTrail auditTrail, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation(
                    "Arming trigger {TriggerType} for payment {PaymentId}",
                    request.TriggerType, request.PaymentId);

                var slaDeadline = CalculateSlaDeadline(request.TriggerType, request.Rail);

                await auditTrail.LogAsync("SentinelTriggerArmed", new
                {
                    request.PaymentId,
                    request.KoreId,
                    request.TriggerType,
                    request.TransitionId,
                    request.NewState,
                    SlaDeadline = slaDeadline,
                    ArmedAt = DateTime.UtcNow,
                    Severity = GetTriggerSeverity(request.TriggerType)
                });

                _logger.LogInformation(
                    "Trigger {TriggerType} armed for payment {PaymentId}, SLA deadline: {SlaDeadline}",
                    request.TriggerType, request.PaymentId, slaDeadline);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to arm trigger {TriggerType} for payment {PaymentId}",
                    request.TriggerType, request.PaymentId);
            }
        }

        private DateTime CalculateSlaDeadline(SentinelTriggerType triggerType, PaymentRail rail)
        {
            var now = DateTime.UtcNow;

            return triggerType switch
            {
                SentinelTriggerType.POST_CREDIT_VISIBILITY_MONITOR => GetEndOfDay(now),
                SentinelTriggerType.NO_ACK_SLA => rail switch
                {
                    PaymentRail.FEDWIRE => now.AddHours(2),
                    PaymentRail.SWIFT => now.AddHours(4),
                    PaymentRail.ISO20022 => now.AddHours(4),
                    PaymentRail.INTERNAL => now.AddMinutes(30),
                    _ => now.AddHours(4)
                },
                SentinelTriggerType.REJECTED_RERUN_ALLOWED => now.AddHours(24),
                SentinelTriggerType.MT950_MONITOR => GetEndOfDay(now),
                SentinelTriggerType.CAMT_MONITOR => GetEndOfDay(now),
                _ => now.AddHours(4)
            };
        }

        private DateTime GetEndOfDay(DateTime date)
        {
            return date.Date.AddDays(1).AddSeconds(-1);
        }

        private SeverityLevel GetTriggerSeverity(SentinelTriggerType triggerType)
        {
            return triggerType switch
            {
                SentinelTriggerType.POST_CREDIT_VISIBILITY_MONITOR => SeverityLevel.HIGH,
                SentinelTriggerType.NO_ACK_SLA => SeverityLevel.CRITICAL,
                SentinelTriggerType.REJECTED_RERUN_ALLOWED => SeverityLevel.MEDIUM,
                SentinelTriggerType.MT950_MONITOR => SeverityLevel.LOW,
                SentinelTriggerType.CAMT_MONITOR => SeverityLevel.LOW,
                _ => SeverityLevel.MEDIUM
            };
        }
    }

    public class TriggerArmRequest
    {
        public Guid PaymentId { get; set; }
        public Guid KoreId { get; set; }
        public Guid TransitionId { get; set; }
        public PaymentState NewState { get; set; }
        public SentinelTriggerType TriggerType { get; set; }
        public PaymentRail Rail { get; set; }
    }
}
