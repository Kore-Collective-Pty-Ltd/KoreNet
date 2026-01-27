using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using PaymentFinality.Module.Entities;
using PaymentFinality.Module.Models;

namespace PaymentFinality.Module.Services
{
    /// <summary>
    /// Posting Sentinel Service Implementation.
    /// 
    /// Continuously monitors:
    /// - MT910 / MT950
    /// - Core banking GL credits
    /// - Customer sub-ledger updates
    /// 
    /// If posting not confirmed within SLA:
    /// - Auto-escalate to treasury + ops
    /// - Freeze customer-facing status
    /// - Generate audit log entry
    /// </summary>
    public class PostingSentinelService : IPostingSentinelService
    {
        private readonly PaymentFinalityDbContext _dbContext;
        private readonly IPaymentFinalityService _paymentFinalityService;
        private readonly ILogger<PostingSentinelService> _logger;

        public PostingSentinelService(
            PaymentFinalityDbContext dbContext,
            IPaymentFinalityService paymentFinalityService,
            ILogger<PostingSentinelService> logger)
        {
            _dbContext = dbContext;
            _paymentFinalityService = paymentFinalityService;
            _logger = logger;
        }

        public async Task<SentinelMonitorResult> MonitorPostingAsync(string koreId, CancellationToken cancellationToken = default)
        {
            var payment = await _dbContext.PaymentFinalities
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken);

            if (payment == null)
            {
                return new SentinelMonitorResult
                {
                    Success = false,
                    KoreId = koreId,
                    SentinelType = SentinelTypes.POSTING
                };
            }

            var now = DateTime.UtcNow;
            var result = new SentinelMonitorResult
            {
                Success = true,
                KoreId = koreId,
                SentinelType = SentinelTypes.POSTING,
                ConfirmationReceived = payment.GLPosted && payment.SubledgerPosted
            };

            // Check if both GL and sub-ledger are posted
            if (payment.GLPosted && payment.SubledgerPosted)
            {
                _logger.LogDebug("Posting confirmed for {KoreId}", koreId);
                return result;
            }

            // Check GL posting SLA breach
            if (!payment.GLPosted && payment.GLPostingSlaDeadline.HasValue && now > payment.GLPostingSlaDeadline.Value)
            {
                result.SlaBreached = true;
                _logger.LogWarning("GL posting SLA breached for {KoreId}. Deadline was {Deadline}",
                    koreId, payment.GLPostingSlaDeadline);

                var alert = await EscalatePostingBreachAsync(koreId, PostingBreachType.GLNotPosted, cancellationToken);
                result.AlertId = alert.Id;
            }

            // Check sub-ledger posting SLA breach
            if (!payment.SubledgerPosted && payment.SubledgerSlaDeadline.HasValue && now > payment.SubledgerSlaDeadline.Value)
            {
                result.SlaBreached = true;
                _logger.LogWarning("Sub-ledger posting SLA breached for {KoreId}. Deadline was {Deadline}",
                    koreId, payment.SubledgerSlaDeadline);

                if (result.AlertId == null)
                {
                    var alert = await EscalatePostingBreachAsync(koreId, PostingBreachType.SubledgerNotPosted, cancellationToken);
                    result.AlertId = alert.Id;
                }
            }

            // Schedule next check
            result.NextCheckAt = now.AddMinutes(5);

            return result;
        }

        public async Task<PostingCheckResult> CheckGLPostingStatusAsync(string koreId, CancellationToken cancellationToken = default)
        {
            var payment = await _dbContext.PaymentFinalities
                .AsNoTracking()
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken)
                ?? throw new KeyNotFoundException($"Payment {koreId} not found");

            var now = DateTime.UtcNow;
            var timeToSla = payment.GLPostingSlaDeadline.HasValue
                ? payment.GLPostingSlaDeadline.Value - now
                : (TimeSpan?)null;

            return new PostingCheckResult
            {
                Posted = payment.GLPosted,
                PostingReference = payment.GLPostingRef,
                PostedAt = payment.GLPostedAt,
                WithinSla = !payment.SlaBreached && (timeToSla == null || timeToSla > TimeSpan.Zero),
                TimeToSla = timeToSla
            };
        }

        public async Task<PostingCheckResult> CheckSubledgerPostingStatusAsync(string koreId, CancellationToken cancellationToken = default)
        {
            var payment = await _dbContext.PaymentFinalities
                .AsNoTracking()
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken)
                ?? throw new KeyNotFoundException($"Payment {koreId} not found");

            var now = DateTime.UtcNow;
            var timeToSla = payment.SubledgerSlaDeadline.HasValue
                ? payment.SubledgerSlaDeadline.Value - now
                : (TimeSpan?)null;

            return new PostingCheckResult
            {
                Posted = payment.SubledgerPosted,
                PostingReference = payment.SubledgerPostingRef,
                PostedAt = payment.SubledgerPostedAt,
                WithinSla = !payment.SlaBreached && (timeToSla == null || timeToSla > TimeSpan.Zero),
                TimeToSla = timeToSla
            };
        }

        public async Task<IEnumerable<PaymentFinalityEntity>> GetAwaitingGLPostingAsync(int limit = 100, CancellationToken cancellationToken = default)
        {
            return await _dbContext.PaymentFinalities
                .AsNoTracking()
                .Where(p => p.CurrentState == PaymentFinalityStates.TREASURY_BOOKED && !p.GLPosted)
                .OrderBy(p => p.CreatedAt)
                .Take(limit)
                .ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<PaymentFinalityEntity>> GetAwaitingSubledgerPostingAsync(int limit = 100, CancellationToken cancellationToken = default)
        {
            return await _dbContext.PaymentFinalities
                .AsNoTracking()
                .Where(p => p.CurrentState == PaymentFinalityStates.GL_POSTED && !p.SubledgerPosted)
                .OrderBy(p => p.CreatedAt)
                .Take(limit)
                .ToListAsync(cancellationToken);
        }

        public async Task<PaymentFinalityResult> ProcessPostingConfirmationAsync(PostingConfirmationMessage message, CancellationToken cancellationToken = default)
        {
            _logger.LogInformation("Processing posting confirmation for {KoreId}. Type: {Type}",
                message.KoreId, message.PostingType);

            if (message.PostingType == "GL")
            {
                var eventData = new GLPostingEvent
                {
                    GLPostingRef = message.PostingReference,
                    GLAccount = message.Account,
                    Amount = message.Amount,
                    Currency = message.Currency,
                    PostedAt = message.PostedAt,
                    JournalRef = message.JournalRef,
                    Evidence = new Dictionary<string, object>
                    {
                        { "source", "POSTING_SENTINEL" },
                        { "posting_type", "GL" },
                        { "journal_ref", message.JournalRef ?? "" }
                    }
                };

                return await _paymentFinalityService.RecordGLPostingAsync(message.KoreId, eventData, cancellationToken);
            }
            else if (message.PostingType == "SUBLEDGER")
            {
                var eventData = new SubledgerPostingEvent
                {
                    SubledgerPostingRef = message.PostingReference,
                    SubledgerAccount = message.Account,
                    Amount = message.Amount,
                    Currency = message.Currency,
                    PostedAt = message.PostedAt,
                    CustomerRef = message.JournalRef,
                    Evidence = new Dictionary<string, object>
                    {
                        { "source", "POSTING_SENTINEL" },
                        { "posting_type", "SUBLEDGER" }
                    }
                };

                return await _paymentFinalityService.RecordSubledgerPostingAsync(message.KoreId, eventData, cancellationToken);
            }

            return new PaymentFinalityResult
            {
                Success = false,
                KoreId = message.KoreId,
                ErrorMessage = $"Unknown posting type: {message.PostingType}"
            };
        }

        public async Task<SentinelAlertEntity> EscalatePostingBreachAsync(string koreId, PostingBreachType breachType, CancellationToken cancellationToken = default)
        {
            var payment = await _dbContext.PaymentFinalities
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken)
                ?? throw new KeyNotFoundException($"Payment {koreId} not found");

            var now = DateTime.UtcNow;

            var slaDeadline = breachType switch
            {
                PostingBreachType.GLNotPosted => payment.GLPostingSlaDeadline,
                PostingBreachType.SubledgerNotPosted => payment.SubledgerSlaDeadline,
                _ => payment.GLPostingSlaDeadline
            };

            var slaBreachMinutes = slaDeadline.HasValue
                ? (int)(now - slaDeadline.Value).TotalMinutes
                : 0;

            var escalationLevel = DetermineEscalationLevel(slaBreachMinutes);
            var escalationTarget = EscalationTargets.GetTargetForLevel(escalationLevel);

            var alertType = breachType switch
            {
                PostingBreachType.GLNotPosted => SentinelAlertTypes.GL_NOT_POSTED,
                PostingBreachType.SubledgerNotPosted => SentinelAlertTypes.SUBLEDGER_NOT_POSTED,
                _ => SentinelAlertTypes.POSTING_NOT_CONFIRMED
            };

            var expectedState = breachType switch
            {
                PostingBreachType.GLNotPosted => PaymentFinalityStates.GL_POSTED,
                PostingBreachType.SubledgerNotPosted => PaymentFinalityStates.SUBLEDGER_POSTED,
                _ => PaymentFinalityStates.GL_POSTED
            };

            var alert = new SentinelAlertEntity
            {
                Id = Guid.NewGuid(),
                PaymentFinalityId = payment.Id,
                KoreId = koreId,
                CorrelationId = payment.CorrelationId,
                SentinelType = SentinelTypes.POSTING,
                AlertType = alertType,
                Severity = escalationLevel >= 3 ? AlertSeverity.CRITICAL : AlertSeverity.HIGH,
                Title = $"Posting SLA Breach ({breachType}): {koreId}",
                Description = $"{breachType} not confirmed within SLA. Payment has been waiting for {slaBreachMinutes} minutes past deadline.",
                ExpectedState = expectedState,
                ActualState = payment.CurrentState,
                SlaDeadline = slaDeadline,
                SlaBreachMinutes = slaBreachMinutes,
                Status = SentinelAlertStatus.OPEN,
                EscalationLevel = escalationLevel,
                EscalationTarget = escalationTarget,
                EscalatedAt = now,
                DownstreamBlocked = true,
                DownstreamBlockedAt = now,
                CustomerStatusFrozen = true,
                CustomerStatusFrozenAt = now,
                OpsIncidentGenerated = true,
                OpsIncidentId = $"INC-POST-{koreId}-{now:yyyyMMddHHmmss}",
                MonitoredArtifact = breachType == PostingBreachType.GLNotPosted ? "GL_POSTING" : "SUBLEDGER_POSTING",
                MonitoredArtifactType = breachType == PostingBreachType.GLNotPosted
                    ? MonitoredArtifactTypes.GL_POSTING
                    : MonitoredArtifactTypes.SUBLEDGER_POSTING,
                LastCheckedAt = now,
                CheckCount = 1,
                NextCheckAt = now.AddMinutes(5),
                CreatedAt = now,
                CreatedBy = "POSTING_SENTINEL"
            };

            _dbContext.SentinelAlerts.Add(alert);

            // Update payment with SLA breach info
            payment.SlaBreached = true;
            payment.SlaBreachType = breachType.ToString();
            payment.SlaBreachedAt = now;
            payment.EscalationLevel = Math.Max(payment.EscalationLevel, escalationLevel);
            payment.CustomerStatusFrozen = true;
            payment.UpdatedAt = now;

            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogWarning("Posting SLA breach escalated for {KoreId}. Type: {BreachType}, Level: {Level}, Target: {Target}",
                koreId, breachType, escalationLevel, escalationTarget);

            return alert;
        }

        public async Task<PaymentFinalityResult> FreezeCustomerStatusAsync(string koreId, string reason, CancellationToken cancellationToken = default)
        {
            var payment = await _dbContext.PaymentFinalities
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken)
                ?? throw new KeyNotFoundException($"Payment {koreId} not found");

            var now = DateTime.UtcNow;

            payment.CustomerStatusFrozen = true;
            payment.UpdatedAt = now;

            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogWarning("Customer status frozen for {KoreId}. Reason: {Reason}", koreId, reason);

            return new PaymentFinalityResult
            {
                Success = true,
                KoreId = koreId,
                CurrentState = payment.CurrentState,
                EconomicallyFinal = payment.EconomicallyFinal,
                Timestamp = now
            };
        }

        private static int DetermineEscalationLevel(int breachMinutes)
        {
            // Tier-based escalation per KoreNet Sentinel configuration
            return breachMinutes switch
            {
                < 30 => 0,      // Tier 0: OBSERVATION
                < 60 => 1,      // Tier 1: TECHNICAL_NUDGE
                < 120 => 2,     // Tier 2: OPERATIONS_ESCALATION
                < 240 => 3,     // Tier 3: COMPLIANCE_NOTICE
                < 360 => 4,     // Tier 4: EXECUTIVE_NOTICE
                _ => 5          // Tier 5: REGULATORY_READINESS (requires human gate)
            };
        }
    }
}
