using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using PaymentFinality.Module.Entities;
using PaymentFinality.Module.Models;

namespace PaymentFinality.Module.Services
{
    /// <summary>
    /// Settlement Sentinel Service Implementation.
    /// 
    /// Continuously monitors:
    /// - MT202 / CHIPS / Fedwire reports
    /// - Nostro balances
    /// - External settlement confirmations
    /// 
    /// If settlement not confirmed within SLA:
    /// - Auto-escalate
    /// - Block downstream assumptions
    /// - Generate ops incident
    /// </summary>
    public class SettlementSentinelService : ISettlementSentinelService
    {
        private readonly PaymentFinalityDbContext _dbContext;
        private readonly IPaymentFinalityService _paymentFinalityService;
        private readonly ILogger<SettlementSentinelService> _logger;

        public SettlementSentinelService(
            PaymentFinalityDbContext dbContext,
            IPaymentFinalityService paymentFinalityService,
            ILogger<SettlementSentinelService> logger)
        {
            _dbContext = dbContext;
            _paymentFinalityService = paymentFinalityService;
            _logger = logger;
        }

        public async Task<SentinelMonitorResult> MonitorSettlementAsync(string koreId, CancellationToken cancellationToken = default)
        {
            var payment = await _dbContext.PaymentFinalities
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken);

            if (payment == null)
            {
                return new SentinelMonitorResult
                {
                    Success = false,
                    KoreId = koreId,
                    SentinelType = SentinelTypes.SETTLEMENT
                };
            }

            var now = DateTime.UtcNow;
            var result = new SentinelMonitorResult
            {
                Success = true,
                KoreId = koreId,
                SentinelType = SentinelTypes.SETTLEMENT,
                ConfirmationReceived = payment.InterbankSettled
            };

            // Check if settlement is confirmed
            if (payment.InterbankSettled)
            {
                _logger.LogDebug("Settlement confirmed for {KoreId}", koreId);
                return result;
            }

            // Check SLA breach
            if (payment.InterbankSlaDeadline.HasValue && now > payment.InterbankSlaDeadline.Value)
            {
                result.SlaBreached = true;
                _logger.LogWarning("Settlement SLA breached for {KoreId}. Deadline was {Deadline}", 
                    koreId, payment.InterbankSlaDeadline);

                // Auto-escalate
                var alert = await EscalateSettlementBreachAsync(koreId, cancellationToken);
                result.AlertId = alert.Id;
            }

            // Schedule next check
            result.NextCheckAt = now.AddMinutes(5);

            return result;
        }

        public async Task<SettlementCheckResult> CheckSettlementStatusAsync(string koreId, CancellationToken cancellationToken = default)
        {
            var payment = await _dbContext.PaymentFinalities
                .AsNoTracking()
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken);

            if (payment == null)
            {
                throw new KeyNotFoundException($"Payment {koreId} not found");
            }

            var now = DateTime.UtcNow;
            var timeToSla = payment.InterbankSlaDeadline.HasValue 
                ? payment.InterbankSlaDeadline.Value - now 
                : (TimeSpan?)null;

            return new SettlementCheckResult
            {
                Settled = payment.InterbankSettled,
                SettlementReference = payment.SettlementReference,
                SettlementSystem = payment.SettlementSystem,
                SettledAt = payment.InterbankSettledAt,
                WithinSla = !payment.SlaBreached && (timeToSla == null || timeToSla > TimeSpan.Zero),
                TimeToSla = timeToSla
            };
        }

        public async Task<IEnumerable<PaymentFinalityEntity>> GetAwaitingSettlementAsync(int limit = 100, CancellationToken cancellationToken = default)
        {
            return await _dbContext.PaymentFinalities
                .AsNoTracking()
                .Where(p => p.CurrentState == PaymentFinalityStates.INSTRUCTION_ACCEPTED && !p.InterbankSettled)
                .OrderBy(p => p.CreatedAt)
                .Take(limit)
                .ToListAsync(cancellationToken);
        }

        public async Task<PaymentFinalityResult> ProcessSettlementConfirmationAsync(SettlementConfirmationMessage message, CancellationToken cancellationToken = default)
        {
            _logger.LogInformation("Processing settlement confirmation for {KoreId} from {System}", 
                message.KoreId, message.SettlementSystem);

            var eventData = new InterbankSettlementEvent
            {
                SettlementReference = message.SettlementReference,
                SettlementSystem = message.SettlementSystem,
                ArtifactType = message.ArtifactType,
                SettledAt = message.SettledAt,
                SettlementAmount = message.Amount,
                SettlementCurrency = message.Currency,
                RawArtifactHash = message.RawPayloadHash,
                Evidence = new Dictionary<string, object>
                {
                    { "source", "SETTLEMENT_SENTINEL" },
                    { "artifact_type", message.ArtifactType },
                    { "settlement_system", message.SettlementSystem }
                }
            };

            return await _paymentFinalityService.RecordInterbankSettlementAsync(message.KoreId, eventData, cancellationToken);
        }

        public async Task<SentinelAlertEntity> EscalateSettlementBreachAsync(string koreId, CancellationToken cancellationToken = default)
        {
            var payment = await _dbContext.PaymentFinalities
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken)
                ?? throw new KeyNotFoundException($"Payment {koreId} not found");

            var now = DateTime.UtcNow;
            var slaBreachMinutes = payment.InterbankSlaDeadline.HasValue
                ? (int)(now - payment.InterbankSlaDeadline.Value).TotalMinutes
                : 0;

            // Determine escalation level based on breach duration
            var escalationLevel = DetermineEscalationLevel(slaBreachMinutes);
            var escalationTarget = EscalationTargets.GetTargetForLevel(escalationLevel);

            var alert = new SentinelAlertEntity
            {
                Id = Guid.NewGuid(),
                PaymentFinalityId = payment.Id,
                KoreId = koreId,
                CorrelationId = payment.CorrelationId,
                SentinelType = SentinelTypes.SETTLEMENT,
                AlertType = SentinelAlertTypes.SETTLEMENT_NOT_CONFIRMED,
                Severity = escalationLevel >= 3 ? AlertSeverity.CRITICAL : AlertSeverity.HIGH,
                Title = $"Settlement SLA Breach: {koreId}",
                Description = $"Interbank settlement not confirmed within SLA. Payment has been waiting for {slaBreachMinutes} minutes past deadline.",
                ExpectedState = PaymentFinalityStates.INTERBANK_SETTLED,
                ActualState = payment.CurrentState,
                SlaDeadline = payment.InterbankSlaDeadline,
                SlaBreachMinutes = slaBreachMinutes,
                Status = SentinelAlertStatus.OPEN,
                EscalationLevel = escalationLevel,
                EscalationTarget = escalationTarget,
                EscalatedAt = now,
                DownstreamBlocked = true,
                DownstreamBlockedAt = now,
                OpsIncidentGenerated = true,
                OpsIncidentId = $"INC-{koreId}-{now:yyyyMMddHHmmss}",
                MonitoredArtifact = payment.Rail,
                MonitoredArtifactType = GetExpectedArtifactType(payment.Rail),
                LastCheckedAt = now,
                CheckCount = 1,
                NextCheckAt = now.AddMinutes(5),
                CreatedAt = now,
                CreatedBy = "SETTLEMENT_SENTINEL"
            };

            _dbContext.SentinelAlerts.Add(alert);

            // Update payment with SLA breach info
            payment.SlaBreached = true;
            payment.SlaBreachType = "SETTLEMENT";
            payment.SlaBreachedAt = now;
            payment.EscalationLevel = escalationLevel;
            payment.UpdatedAt = now;

            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogWarning("Settlement SLA breach escalated for {KoreId}. Level: {Level}, Target: {Target}",
                koreId, escalationLevel, escalationTarget);

            return alert;
        }

        private static int DetermineEscalationLevel(int breachMinutes)
        {
            // Tier-based escalation per KoreNet Sentinel configuration
            return breachMinutes switch
            {
                < 60 => 0,      // Tier 0: OBSERVATION
                < 120 => 1,     // Tier 1: TECHNICAL_NUDGE
                < 180 => 2,     // Tier 2: OPERATIONS_ESCALATION
                < 300 => 3,     // Tier 3: COMPLIANCE_NOTICE
                < 420 => 4,     // Tier 4: EXECUTIVE_NOTICE
                _ => 5          // Tier 5: REGULATORY_READINESS (requires human gate)
            };
        }

        private static string GetExpectedArtifactType(string rail)
        {
            return rail switch
            {
                PaymentRails.SWIFT => MonitoredArtifactTypes.MT202,
                PaymentRails.FEDWIRE => MonitoredArtifactTypes.FEDWIRE_IMAD,
                PaymentRails.CHIPS => MonitoredArtifactTypes.CHIPS,
                PaymentRails.SEPA => MonitoredArtifactTypes.SEPA,
                PaymentRails.TARGET2 => MonitoredArtifactTypes.TARGET2,
                _ => MonitoredArtifactTypes.MT202
            };
        }
    }
}
