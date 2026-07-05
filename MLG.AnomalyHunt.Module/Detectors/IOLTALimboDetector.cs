using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using MLG.AnomalyHunt.Module.Configuration;
using MLG.AnomalyHunt.Module.Data;
using MLG.AnomalyHunt.Module.Entities;
using MLG.AnomalyHunt.Module.Models;

namespace MLG.AnomalyHunt.Module.Detectors
{
    /// <summary>
    /// Detector A: IOLTA Limbo / Bank-Held Block
    /// Detects when bank held funds "in limbo" destined for/through lawyer trust (IOLTA)
    /// such that settlement/tender could not occur
    /// </summary>
    public interface IIOLTALimboDetector
    {
        Task<List<DetectionResult>> DetectAsync(DateTime windowStart, DateTime windowEnd, string? bankCodeFilter = null, CancellationToken ct = default);
        Task<DetectionResult> AnalyzeTransactionAsync(MLGTransactionEntity transaction, CancellationToken ct = default);
    }

    public class IOLTALimboDetector : IIOLTALimboDetector
    {
        private readonly MLGAnomalyHuntDbContext _dbContext;
        private readonly ILogger<IOLTALimboDetector> _logger;
        private readonly MLGAnomalyHuntConfig _config;

        public IOLTALimboDetector(
            MLGAnomalyHuntDbContext dbContext,
            ILogger<IOLTALimboDetector> logger,
            MLGAnomalyHuntConfig config)
        {
            _dbContext = dbContext;
            _logger = logger;
            _config = config;
        }

        public async Task<List<DetectionResult>> DetectAsync(
            DateTime windowStart,
            DateTime windowEnd,
            string? bankCodeFilter = null,
            CancellationToken ct = default)
        {
            var results = new List<DetectionResult>();

            _logger.LogInformation("Starting IOLTA Limbo detection for window {Start} to {End}", windowStart, windowEnd);

            var query = _dbContext.Transactions
                .Include(t => t.Credits)
                .Include(t => t.Rejections)
                .Include(t => t.StatusEvents)
                .Include(t => t.Notifications)
                .Include(t => t.Account)
                .AsNoTracking()
                .Where(t => t.ValueDate >= windowStart && t.ValueDate <= windowEnd);

            if (!string.IsNullOrEmpty(bankCodeFilter))
                query = query.Where(t => t.BankCode == bankCodeFilter);

            var transactions = await query.ToListAsync(ct);

            _logger.LogInformation("Analyzing {Count} transactions for IOLTA Limbo", transactions.Count);

            foreach (var transaction in transactions)
            {
                ct.ThrowIfCancellationRequested();

                var result = await AnalyzeTransactionAsync(transaction, ct);
                if (result.IsAnomaly)
                {
                    results.Add(result);
                    _logger.LogWarning("IOLTA Limbo detected for transaction {TxnId}: {Summary}",
                        transaction.TransactionId, result.ExplanationSummary);
                }
            }

            _logger.LogInformation("IOLTA Limbo detection completed: {Count} anomalies found", results.Count);

            return results;
        }

        public async Task<DetectionResult> AnalyzeTransactionAsync(MLGTransactionEntity transaction, CancellationToken ct = default)
        {
            var result = new DetectionResult
            {
                TransactionId = transaction.TransactionId,
                IsAnomaly = false,
                ScenarioType = MLGScenarioType.IOLTA_LIMBO,
                Severity = CaseSeverity.INFO,
                MatchedConditions = new List<DetectionCondition>(),
                UnmatchedConditions = new List<DetectionCondition>(),
                Timeline = new List<TimelineEvent>()
            };

            var condition1 = await EvaluateCondition1_IOLTADestination(transaction, ct);
            AddConditionResult(result, condition1);

            var condition2 = await EvaluateCondition2_CustodyIndicators(transaction, ct);
            AddConditionResult(result, condition2);

            var condition3 = await EvaluateCondition3_SettlementBlocked(transaction, ct);
            AddConditionResult(result, condition3);

            var condition4 = await EvaluateCondition4_MissingNotification(transaction, ct);
            AddConditionResult(result, condition4);

            var allConditionsMet = condition1.IsMet && condition2.IsMet && condition3.IsMet && condition4.IsMet;

            if (allConditionsMet)
            {
                result.IsAnomaly = true;
                result.Severity = CaseSeverity.HIGH;
                result.ExplanationSummary = BuildExplanationSummary(transaction, condition1, condition2, condition3, condition4);

                result.CustodyEvidence = ExtractCustodyEvidence(transaction);
                result.MissingNoticeEvidence = ExtractMissingNoticeEvidence(transaction, condition4);
                result.Timeline = BuildTimeline(transaction);
            }
            else if (condition1.IsMet && condition2.IsMet && (condition3.IsMet || condition4.IsMet))
            {
                result.IsAnomaly = true;
                result.Severity = CaseSeverity.MEDIUM;
                result.ExplanationSummary = "Partial IOLTA Limbo indicators detected - needs review";
            }

            return result;
        }

        private async Task<DetectionCondition> EvaluateCondition1_IOLTADestination(MLGTransactionEntity transaction, CancellationToken ct)
        {
            var condition = new DetectionCondition
            {
                ConditionId = "IOLTA_LIMBO_C1",
                Description = "Transaction intended destination is IOLTA/trust OR clearly designated for settlement/tender",
                IsMet = false
            };

            if (transaction.Account?.IsIOLTA == true || transaction.Account?.IsTrustAccount == true)
            {
                condition.IsMet = true;
                condition.EvidencePointer = $"Account type: {transaction.Account.AccountType}";
                condition.EvaluationDetails = "Account is marked as IOLTA/Trust account";
                return condition;
            }

            var iotaKeywords = new[] { "IOLTA", "TRUST", "ESCROW", "CLIENT FUNDS", "SETTLEMENT", "TENDER", "ATTORNEY", "LAW FIRM", "LEGAL" };
            var narrative = transaction.Narrative?.ToUpperInvariant() ?? "";
            var counterparty = transaction.CounterpartyName?.ToUpperInvariant() ?? "";

            foreach (var keyword in iotaKeywords)
            {
                if (narrative.Contains(keyword) || counterparty.Contains(keyword))
                {
                    condition.IsMet = true;
                    condition.EvidencePointer = $"Keyword match: {keyword}";
                    condition.EvaluationDetails = $"Found IOLTA/settlement keyword '{keyword}' in narrative/counterparty";
                    return condition;
                }
            }

            if (transaction.IsSettlementRelated || transaction.IsTenderRelated)
            {
                condition.IsMet = true;
                condition.EvidencePointer = "Transaction flags";
                condition.EvaluationDetails = "Transaction marked as settlement/tender related";
                return condition;
            }

            var targetEntities = _config.TargetEntities.RelatedEntities;
            foreach (var entity in targetEntities)
            {
                if (counterparty.Contains(entity.ToUpperInvariant()))
                {
                    condition.IsMet = true;
                    condition.EvidencePointer = $"Entity match: {entity}";
                    condition.EvaluationDetails = $"Counterparty matches target entity '{entity}'";
                    return condition;
                }
            }

            condition.EvaluationDetails = "No IOLTA/trust/settlement indicators found";
            return condition;
        }

        private async Task<DetectionCondition> EvaluateCondition2_CustodyIndicators(MLGTransactionEntity transaction, CancellationToken ct)
        {
            var condition = new DetectionCondition
            {
                ConditionId = "IOLTA_LIMBO_C2",
                Description = "Custody indicators exist (credit event, gpi milestone, or bank internal event showing received)",
                IsMet = false
            };

            var credits = transaction.Credits?.ToList() ?? new List<MLGCreditEntity>();
            if (credits.Any())
            {
                var creditTypes = string.Join(", ", credits.Select(c => c.CreditType).Distinct());
                condition.IsMet = true;
                condition.EvidencePointer = $"Credit events: {credits.Count}";
                condition.EvaluationDetails = $"Found {credits.Count} credit event(s) of type(s): {creditTypes}";
                return condition;
            }

            var statusEvents = transaction.StatusEvents?.ToList() ?? new List<MLGStatusEventEntity>();
            var gpiMilestones = statusEvents.Where(e =>
                e.GpiStatus?.ToUpperInvariant() is "ACCC" or "ACSP" or "ACSC" or "CREDITED" or "RECEIVED" or "PROCESSED").ToList();

            if (gpiMilestones.Any())
            {
                var milestones = string.Join(", ", gpiMilestones.Select(m => m.GpiStatus).Distinct());
                condition.IsMet = true;
                condition.EvidencePointer = $"GPI milestones: {milestones}";
                condition.EvaluationDetails = $"Found gpi milestone(s) indicating received/credited: {milestones}";
                return condition;
            }

            var holdKeywords = new[] { "RECEIVED", "PENDING REVIEW", "COMPLIANCE", "HOLD", "SUSPENSE", "PROCESSING" };
            var bankInternalEvents = statusEvents.Where(e =>
                !string.IsNullOrEmpty(e.BankInternalStatus) &&
                holdKeywords.Any(k => e.BankInternalStatus.ToUpperInvariant().Contains(k))).ToList();

            if (bankInternalEvents.Any())
            {
                var statuses = string.Join(", ", bankInternalEvents.Select(e => e.BankInternalStatus).Distinct());
                condition.IsMet = true;
                condition.EvidencePointer = $"Bank internal status: {statuses}";
                condition.EvaluationDetails = $"Found bank internal event(s) showing received/pending: {statuses}";
                return condition;
            }

            condition.EvaluationDetails = "No custody indicators found (no credits, gpi milestones, or bank internal events)";
            return condition;
        }

        private async Task<DetectionCondition> EvaluateCondition3_SettlementBlocked(MLGTransactionEntity transaction, CancellationToken ct)
        {
            var condition = new DetectionCondition
            {
                ConditionId = "IOLTA_LIMBO_C3",
                Description = "Settlement could not proceed (no posted credit within threshold, funds held, or debit/return without final posting)",
                IsMet = false
            };

            var limboHours = _config.DetectionThresholds.LimboHoldHours;
            if (_config.DetectionThresholds.BankSpecificLimboHours.TryGetValue(transaction.BankCode, out var bankSpecificHours))
                limboHours = bankSpecificHours;

            var credits = transaction.Credits?.ToList() ?? new List<MLGCreditEntity>();
            var postedCredits = credits.Where(c => c.IsPosted && c.CreditType == "POSTED").ToList();

            if (!postedCredits.Any())
            {
                var provisionalCredits = credits.Where(c => c.IsProvisional || c.IsSuspense || c.IsGpiReceived).ToList();
                if (provisionalCredits.Any())
                {
                    var oldestProvisional = provisionalCredits.Min(c => c.CreditTimeUtc);
                    var hoursSinceProvisional = (DateTime.UtcNow - oldestProvisional).TotalHours;

                    if (hoursSinceProvisional > limboHours)
                    {
                        condition.IsMet = true;
                        condition.EvidencePointer = $"Provisional credit at {oldestProvisional:u}, no posted credit after {hoursSinceProvisional:F1} hours";
                        condition.EvaluationDetails = $"Provisional/suspense credit exists but no posted credit within {limboHours} hours threshold";
                        return condition;
                    }
                }
            }

            var statusEvents = transaction.StatusEvents?.ToList() ?? new List<MLGStatusEventEntity>();
            var holdStatuses = new[] { "COMPLIANCE", "OPS REVIEW", "HOLD", "SUSPENSE", "BLOCKED", "PENDING REVIEW", "AML", "FRAUD" };
            var holdEvents = statusEvents.Where(e =>
                !string.IsNullOrEmpty(e.BankInternalStatus) &&
                holdStatuses.Any(h => e.BankInternalStatus.ToUpperInvariant().Contains(h))).ToList();

            if (holdEvents.Any())
            {
                var oldestHold = holdEvents.Min(e => e.EventTimeUtc);
                var hoursSinceHold = (DateTime.UtcNow - oldestHold).TotalHours;

                if (hoursSinceHold > limboHours)
                {
                    var holdStatus = holdEvents.First().BankInternalStatus;
                    condition.IsMet = true;
                    condition.EvidencePointer = $"Hold status '{holdStatus}' since {oldestHold:u} ({hoursSinceHold:F1} hours)";
                    condition.EvaluationDetails = $"Funds held with status '{holdStatus}' exceeding {limboHours} hour threshold";
                    return condition;
                }
            }

            var rejections = transaction.Rejections?.ToList() ?? new List<MLGRejectionEntity>();
            if (rejections.Any() && !postedCredits.Any())
            {
                var rejection = rejections.First();
                condition.IsMet = true;
                condition.EvidencePointer = $"Rejection at {rejection.RejectTimeUtc:u}, code: {rejection.RejectCode}";
                condition.EvaluationDetails = $"Debit/return occurred without successful final posting to IOLTA: {rejection.RejectReason}";
                return condition;
            }

            condition.EvaluationDetails = "Settlement appears to have proceeded normally or within threshold";
            return condition;
        }

        private async Task<DetectionCondition> EvaluateCondition4_MissingNotification(MLGTransactionEntity transaction, CancellationToken ct)
        {
            var condition = new DetectionCondition
            {
                ConditionId = "IOLTA_LIMBO_C4",
                Description = "Missing or delayed notification to the lawyer/trust holder beyond SLA threshold",
                IsMet = false
            };

            var slaHours = _config.DetectionThresholds.SLACreditNoticeHours;
            var notifications = transaction.Notifications?.ToList() ?? new List<MLGNotificationEntity>();

            var credits = transaction.Credits?.ToList() ?? new List<MLGCreditEntity>();
            if (!credits.Any())
            {
                condition.EvaluationDetails = "No credit events to check notification for";
                return condition;
            }

            var oldestCredit = credits.Min(c => c.CreditTimeUtc);
            var slaDeadline = oldestCredit.AddHours(slaHours);

            var creditNotifications = notifications.Where(n =>
                n.NotifyType.ToUpperInvariant() is "CREDIT" or "RECEIVED" or "POSTED" or "CONFIRMATION").ToList();

            if (!creditNotifications.Any())
            {
                condition.IsMet = true;
                condition.EvidencePointer = $"No credit notification found, SLA deadline was {slaDeadline:u}";
                condition.EvaluationDetails = $"No notification of credit found. Credit occurred at {oldestCredit:u}, SLA deadline was {slaDeadline:u}";
                return condition;
            }

            var earliestNotification = creditNotifications.Min(n => n.NotifyTimeUtc);
            if (earliestNotification > slaDeadline)
            {
                var delayHours = (earliestNotification - slaDeadline).TotalHours;
                condition.IsMet = true;
                condition.EvidencePointer = $"Notification delayed by {delayHours:F1} hours past SLA";
                condition.EvaluationDetails = $"Notification at {earliestNotification:u} was {delayHours:F1} hours past SLA deadline of {slaDeadline:u}";
                return condition;
            }

            condition.EvaluationDetails = $"Notification found within SLA: {earliestNotification:u}";
            return condition;
        }

        private void AddConditionResult(DetectionResult result, DetectionCondition condition)
        {
            if (condition.IsMet)
                result.MatchedConditions.Add(condition);
            else
                result.UnmatchedConditions.Add(condition);
        }

        private string BuildExplanationSummary(
            MLGTransactionEntity transaction,
            DetectionCondition c1,
            DetectionCondition c2,
            DetectionCondition c3,
            DetectionCondition c4)
        {
            return $"IOLTA LIMBO DETECTED: Transaction {transaction.TransactionId} ({transaction.Amount} {transaction.Currency}) " +
                   $"destined for IOLTA/trust account ({c1.EvidencePointer}) " +
                   $"shows custody indicators ({c2.EvidencePointer}) " +
                   $"but settlement blocked ({c3.EvidencePointer}) " +
                   $"with missing/delayed notification ({c4.EvidencePointer})";
        }

        private CustodyEvidence ExtractCustodyEvidence(MLGTransactionEntity transaction)
        {
            var credits = transaction.Credits?.ToList() ?? new List<MLGCreditEntity>();
            var statusEvents = transaction.StatusEvents?.ToList() ?? new List<MLGStatusEventEntity>();

            var evidence = new CustodyEvidence
            {
                Amount = transaction.Amount,
                Currency = transaction.Currency
            };

            if (credits.Any())
            {
                var credit = credits.OrderBy(c => c.CreditTimeUtc).First();
                evidence.CreditTimestamp = credit.CreditTimeUtc;
                evidence.CreditType = Enum.TryParse<CreditType>(credit.CreditType, out var ct) ? ct : CreditType.POSTED;
                evidence.SourceDocument = credit.RawPayloadLocation;
                evidence.SourceHash = credit.RawPayloadHash;
                evidence.Description = $"Credit event: {credit.CreditType} at {credit.CreditTimeUtc:u}";
            }

            var gpiEvent = statusEvents.FirstOrDefault(e => !string.IsNullOrEmpty(e.GpiStatus));
            if (gpiEvent != null)
            {
                evidence.GpiMilestone = gpiEvent.GpiStatus;
            }

            var bankEvent = statusEvents.FirstOrDefault(e => !string.IsNullOrEmpty(e.BankInternalStatus));
            if (bankEvent != null)
            {
                evidence.BankInternalStatus = bankEvent.BankInternalStatus;
            }

            return evidence;
        }

        private MissingNoticeEvidence ExtractMissingNoticeEvidence(MLGTransactionEntity transaction, DetectionCondition condition)
        {
            var credits = transaction.Credits?.ToList() ?? new List<MLGCreditEntity>();
            var notifications = transaction.Notifications?.ToList() ?? new List<MLGNotificationEntity>();
            var slaHours = _config.DetectionThresholds.SLACreditNoticeHours;

            var evidence = new MissingNoticeEvidence
            {
                CreditNoticeExpected = credits.Any(),
                CreditNoticeFound = notifications.Any(n => n.NotifyType.ToUpperInvariant() is "CREDIT" or "RECEIVED" or "POSTED"),
                RejectNoticeExpected = false,
                RejectNoticeFound = false,
                SearchedChannels = new List<string> { "EMAIL", "APP_PUSH", "STATEMENT", "ADVICE_MT910" },
                SearchedSources = new List<string> { "Notifications table", "Statement narratives", "Email metadata" },
                Description = condition.EvaluationDetails
            };

            if (credits.Any())
            {
                var oldestCredit = credits.Min(c => c.CreditTimeUtc);
                evidence.CreditNoticeSLADeadline = oldestCredit.AddHours(slaHours);
            }

            return evidence;
        }

        private List<TimelineEvent> BuildTimeline(MLGTransactionEntity transaction)
        {
            var timeline = new List<TimelineEvent>();
            int order = 0;

            if (transaction.ValueDate.HasValue)
            {
                timeline.Add(new TimelineEvent
                {
                    Order = order++,
                    Timestamp = transaction.ValueDate.Value,
                    EventType = "TRANSACTION_VALUE_DATE",
                    Source = "STATEMENT",
                    Description = $"Transaction value date: {transaction.Amount} {transaction.Currency}"
                });
            }

            foreach (var credit in transaction.Credits?.OrderBy(c => c.CreditTimeUtc) ?? Enumerable.Empty<MLGCreditEntity>())
            {
                timeline.Add(new TimelineEvent
                {
                    Order = order++,
                    Timestamp = credit.CreditTimeUtc,
                    EventType = $"CREDIT_{credit.CreditType}",
                    Source = credit.Source,
                    Description = $"Credit event: {credit.CreditType}",
                    SourceHash = credit.RawPayloadHash
                });
            }

            foreach (var statusEvent in transaction.StatusEvents?.OrderBy(e => e.EventTimeUtc) ?? Enumerable.Empty<MLGStatusEventEntity>())
            {
                timeline.Add(new TimelineEvent
                {
                    Order = order++,
                    Timestamp = statusEvent.EventTimeUtc,
                    EventType = statusEvent.EventType,
                    Source = statusEvent.Source,
                    Description = $"Status: {statusEvent.GpiStatus ?? statusEvent.BankInternalStatus ?? statusEvent.EventType}",
                    SourceHash = statusEvent.RawPayloadHash
                });
            }

            foreach (var notification in transaction.Notifications?.OrderBy(n => n.NotifyTimeUtc) ?? Enumerable.Empty<MLGNotificationEntity>())
            {
                timeline.Add(new TimelineEvent
                {
                    Order = order++,
                    Timestamp = notification.NotifyTimeUtc,
                    EventType = $"NOTIFICATION_{notification.NotifyType}",
                    Source = notification.Channel,
                    Description = $"Notification: {notification.NotifyType} via {notification.Channel}"
                });
            }

            foreach (var rejection in transaction.Rejections?.OrderBy(r => r.RejectTimeUtc) ?? Enumerable.Empty<MLGRejectionEntity>())
            {
                timeline.Add(new TimelineEvent
                {
                    Order = order++,
                    Timestamp = rejection.RejectTimeUtc,
                    EventType = $"REJECTION_{rejection.RejectionType}",
                    Source = rejection.Source,
                    Description = $"Rejection: {rejection.RejectCode} - {rejection.RejectReason}",
                    SourceHash = rejection.RawPayloadHash
                });
            }

            return timeline.OrderBy(t => t.Timestamp).Select((t, i) => { t.Order = i; return t; }).ToList();
        }
    }
}
