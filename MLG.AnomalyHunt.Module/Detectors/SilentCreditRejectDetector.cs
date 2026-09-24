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
    /// Detector B: Silent Credit → Reject/Reverse (No Notice)
    /// Detects when bank credited funds (posted OR internal/provisional/suspense), 
    /// then rejected/reversed WITHOUT notifying the lawyer/beneficiary of either 
    /// the credit or the rejection
    /// </summary>
    public interface ISilentCreditRejectDetector
    {
        Task<List<DetectionResult>> DetectAsync(DateTime windowStart, DateTime windowEnd, string? bankCodeFilter = null, CancellationToken ct = default);
        Task<DetectionResult> AnalyzeTransactionAsync(MLGTransactionEntity transaction, CancellationToken ct = default);
    }

    public class SilentCreditRejectDetector : ISilentCreditRejectDetector
    {
        private readonly MLGAnomalyHuntDbContext _dbContext;
        private readonly ILogger<SilentCreditRejectDetector> _logger;
        private readonly MLGAnomalyHuntConfig _config;

        public SilentCreditRejectDetector(
            MLGAnomalyHuntDbContext dbContext,
            ILogger<SilentCreditRejectDetector> logger,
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

            _logger.LogInformation("Starting Silent Credit-Reject detection for window {Start} to {End}", windowStart, windowEnd);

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

            _logger.LogInformation("Analyzing {Count} transactions for Silent Credit-Reject", transactions.Count);

            foreach (var transaction in transactions)
            {
                ct.ThrowIfCancellationRequested();

                var result = await AnalyzeTransactionAsync(transaction, ct);
                if (result.IsAnomaly)
                {
                    results.Add(result);
                    _logger.LogWarning("Silent Credit-Reject detected for transaction {TxnId}: {Summary}",
                        transaction.TransactionId, result.ExplanationSummary);
                }
            }

            _logger.LogInformation("Silent Credit-Reject detection completed: {Count} anomalies found", results.Count);

            return results;
        }

        public async Task<DetectionResult> AnalyzeTransactionAsync(MLGTransactionEntity transaction, CancellationToken ct = default)
        {
            var result = new DetectionResult
            {
                TransactionId = transaction.TransactionId,
                IsAnomaly = false,
                ScenarioType = MLGScenarioType.SILENT_CREDIT_REJECT,
                Severity = CaseSeverity.INFO,
                MatchedConditions = new List<DetectionCondition>(),
                UnmatchedConditions = new List<DetectionCondition>(),
                Timeline = new List<TimelineEvent>()
            };

            var condition1 = EvaluateCondition1_CreditExists(transaction);
            AddConditionResult(result, condition1);

            var condition2 = EvaluateCondition2_RejectionAfterCredit(transaction, condition1);
            AddConditionResult(result, condition2);

            var condition3 = EvaluateCondition3_MissingNotifications(transaction, condition1, condition2);
            AddConditionResult(result, condition3);

            var condition4 = EvaluateCondition4_LedgerEvidence(transaction);
            AddConditionResult(result, condition4);

            var allConditionsMet = condition1.IsMet && condition2.IsMet && condition3.IsMet && condition4.IsMet;

            if (allConditionsMet)
            {
                result.IsAnomaly = true;
                result.Severity = CaseSeverity.CRITICAL;
                result.ExplanationSummary = BuildExplanationSummary(transaction, condition1, condition2, condition3, condition4);

                result.CustodyEvidence = ExtractCustodyEvidence(transaction, condition1);
                result.RejectionEvidence = ExtractRejectionEvidence(transaction, condition2);
                result.MissingNoticeEvidence = ExtractMissingNoticeEvidence(transaction, condition3);
                result.Timeline = BuildTimeline(transaction);
            }
            else if (condition1.IsMet && condition2.IsMet && condition3.IsMet)
            {
                result.IsAnomaly = true;
                result.Severity = CaseSeverity.HIGH;
                result.ExplanationSummary = "Silent Credit-Reject detected with strong indicators - ledger evidence partial";
                result.CustodyEvidence = ExtractCustodyEvidence(transaction, condition1);
                result.RejectionEvidence = ExtractRejectionEvidence(transaction, condition2);
                result.MissingNoticeEvidence = ExtractMissingNoticeEvidence(transaction, condition3);
                result.Timeline = BuildTimeline(transaction);
            }
            else if (condition1.IsMet && condition2.IsMet)
            {
                result.IsAnomaly = true;
                result.Severity = CaseSeverity.MEDIUM;
                result.ExplanationSummary = "Credit followed by rejection detected - notification status needs review";
            }

            return result;
        }

        private DetectionCondition EvaluateCondition1_CreditExists(MLGTransactionEntity transaction)
        {
            var condition = new DetectionCondition
            {
                ConditionId = "SILENT_CREDIT_REJECT_C1",
                Description = "A credit indicator exists at time T1 (posted/provisional/suspense/gpi_received)",
                IsMet = false
            };

            var credits = transaction.Credits?.ToList() ?? new List<MLGCreditEntity>();

            if (credits.Any())
            {
                var credit = credits.OrderBy(c => c.CreditTimeUtc).First();
                condition.IsMet = true;
                condition.EvidencePointer = $"Credit at T1={credit.CreditTimeUtc:u}, type={credit.CreditType}";
                condition.EvaluationDetails = $"Found credit event: {credit.CreditType} at {credit.CreditTimeUtc:u}, amount={credit.CreditAmount} {credit.Currency}";
                return condition;
            }

            var statusEvents = transaction.StatusEvents?.ToList() ?? new List<MLGStatusEventEntity>();
            var gpiCredits = statusEvents.Where(e =>
                e.GpiStatus?.ToUpperInvariant() is "ACCC" or "ACSP" or "ACSC" or "CREDITED" or "RECEIVED").ToList();

            if (gpiCredits.Any())
            {
                var gpiCredit = gpiCredits.OrderBy(e => e.EventTimeUtc).First();
                condition.IsMet = true;
                condition.EvidencePointer = $"GPI credit at T1={gpiCredit.EventTimeUtc:u}, status={gpiCredit.GpiStatus}";
                condition.EvaluationDetails = $"Found gpi credit milestone: {gpiCredit.GpiStatus} at {gpiCredit.EventTimeUtc:u}";
                return condition;
            }

            condition.EvaluationDetails = "No credit indicator found (no credit events or gpi milestones)";
            return condition;
        }

        private DetectionCondition EvaluateCondition2_RejectionAfterCredit(MLGTransactionEntity transaction, DetectionCondition creditCondition)
        {
            var condition = new DetectionCondition
            {
                ConditionId = "SILENT_CREDIT_REJECT_C2",
                Description = "A rejection/reversal/return exists at time T2 where T2 > T1",
                IsMet = false
            };

            if (!creditCondition.IsMet)
            {
                condition.EvaluationDetails = "Cannot evaluate - no credit found (C1 not met)";
                return condition;
            }

            var rejections = transaction.Rejections?.ToList() ?? new List<MLGRejectionEntity>();

            if (!rejections.Any())
            {
                condition.EvaluationDetails = "No rejection/reversal/return events found";
                return condition;
            }

            DateTime? creditTime = null;
            var credits = transaction.Credits?.ToList() ?? new List<MLGCreditEntity>();
            if (credits.Any())
            {
                creditTime = credits.Min(c => c.CreditTimeUtc);
            }
            else
            {
                var statusEvents = transaction.StatusEvents?.ToList() ?? new List<MLGStatusEventEntity>();
                var gpiCredits = statusEvents.Where(e =>
                    e.GpiStatus?.ToUpperInvariant() is "ACCC" or "ACSP" or "ACSC" or "CREDITED" or "RECEIVED").ToList();
                if (gpiCredits.Any())
                {
                    creditTime = gpiCredits.Min(e => e.EventTimeUtc);
                }
            }

            if (!creditTime.HasValue)
            {
                condition.EvaluationDetails = "Could not determine credit time";
                return condition;
            }

            var rejectionsAfterCredit = rejections.Where(r => r.RejectTimeUtc > creditTime.Value).ToList();

            if (rejectionsAfterCredit.Any())
            {
                var rejection = rejectionsAfterCredit.OrderBy(r => r.RejectTimeUtc).First();
                var timeDiff = rejection.RejectTimeUtc - creditTime.Value;

                condition.IsMet = true;
                condition.EvidencePointer = $"Rejection at T2={rejection.RejectTimeUtc:u}, code={rejection.RejectCode}, T2-T1={timeDiff.TotalHours:F1}h";
                condition.EvaluationDetails = $"Found rejection after credit: {rejection.RejectionType} at {rejection.RejectTimeUtc:u}, " +
                                             $"code={rejection.RejectCode}, reason={rejection.RejectReason}, " +
                                             $"time since credit={timeDiff.TotalHours:F1} hours";
                return condition;
            }

            condition.EvaluationDetails = $"Rejections found but none after credit time {creditTime.Value:u}";
            return condition;
        }

        private DetectionCondition EvaluateCondition3_MissingNotifications(
            MLGTransactionEntity transaction,
            DetectionCondition creditCondition,
            DetectionCondition rejectionCondition)
        {
            var condition = new DetectionCondition
            {
                ConditionId = "SILENT_CREDIT_REJECT_C3",
                Description = "NO matching notification evidence of credit notice AND/OR rejection notice within SLA windows",
                IsMet = false
            };

            if (!creditCondition.IsMet || !rejectionCondition.IsMet)
            {
                condition.EvaluationDetails = "Cannot evaluate - credit or rejection not found";
                return condition;
            }

            var notifications = transaction.Notifications?.ToList() ?? new List<MLGNotificationEntity>();
            var creditSlaHours = _config.DetectionThresholds.SLACreditNoticeHours;
            var rejectSlaHours = _config.DetectionThresholds.SLARejectNoticeHours;

            DateTime? creditTime = null;
            var credits = transaction.Credits?.ToList() ?? new List<MLGCreditEntity>();
            if (credits.Any())
            {
                creditTime = credits.Min(c => c.CreditTimeUtc);
            }
            else
            {
                var statusEvents = transaction.StatusEvents?.ToList() ?? new List<MLGStatusEventEntity>();
                var gpiCredits = statusEvents.Where(e =>
                    e.GpiStatus?.ToUpperInvariant() is "ACCC" or "ACSP" or "ACSC" or "CREDITED" or "RECEIVED").ToList();
                if (gpiCredits.Any())
                {
                    creditTime = gpiCredits.Min(e => e.EventTimeUtc);
                }
            }

            var rejections = transaction.Rejections?.ToList() ?? new List<MLGRejectionEntity>();
            DateTime? rejectTime = rejections.Any() ? rejections.Min(r => r.RejectTimeUtc) : null;

            bool creditNotificationMissing = true;
            bool rejectNotificationMissing = true;

            if (creditTime.HasValue)
            {
                var creditSlaDeadline = creditTime.Value.AddHours(creditSlaHours);
                var creditNotifications = notifications.Where(n =>
                    n.NotifyType.ToUpperInvariant() is "CREDIT" or "RECEIVED" or "POSTED" or "CONFIRMATION" &&
                    n.NotifyTimeUtc <= creditSlaDeadline).ToList();

                creditNotificationMissing = !creditNotifications.Any();
            }

            if (rejectTime.HasValue)
            {
                var rejectSlaDeadline = rejectTime.Value.AddHours(rejectSlaHours);
                var rejectNotifications = notifications.Where(n =>
                    n.NotifyType.ToUpperInvariant() is "REJECT" or "RETURN" or "REVERSAL" or "DECLINED" or "FAILED" &&
                    n.NotifyTimeUtc <= rejectSlaDeadline).ToList();

                rejectNotificationMissing = !rejectNotifications.Any();
            }

            if (creditNotificationMissing && rejectNotificationMissing)
            {
                condition.IsMet = true;
                condition.EvidencePointer = "BOTH credit AND rejection notifications missing";
                condition.EvaluationDetails = $"No credit notification within {creditSlaHours}h SLA AND no rejection notification within {rejectSlaHours}h SLA";
            }
            else if (creditNotificationMissing)
            {
                condition.IsMet = true;
                condition.EvidencePointer = "Credit notification missing";
                condition.EvaluationDetails = $"No credit notification within {creditSlaHours}h SLA (rejection notification may exist)";
            }
            else if (rejectNotificationMissing)
            {
                condition.IsMet = true;
                condition.EvidencePointer = "Rejection notification missing";
                condition.EvaluationDetails = $"No rejection notification within {rejectSlaHours}h SLA (credit notification exists)";
            }
            else
            {
                condition.EvaluationDetails = "Both credit and rejection notifications found within SLA";
            }

            return condition;
        }

        private DetectionCondition EvaluateCondition4_LedgerEvidence(MLGTransactionEntity transaction)
        {
            var condition = new DetectionCondition
            {
                ConditionId = "SILENT_CREDIT_REJECT_C4",
                Description = "Ledger/statement shows transient credit, debit reversal without prior visible credit, or gpi credited then returned",
                IsMet = false
            };

            var credits = transaction.Credits?.ToList() ?? new List<MLGCreditEntity>();
            var rejections = transaction.Rejections?.ToList() ?? new List<MLGRejectionEntity>();
            var statusEvents = transaction.StatusEvents?.ToList() ?? new List<MLGStatusEventEntity>();

            var postedCredits = credits.Where(c => c.IsPosted).ToList();
            var provisionalCredits = credits.Where(c => c.IsProvisional || c.IsSuspense).ToList();

            if (provisionalCredits.Any() && !postedCredits.Any() && rejections.Any())
            {
                condition.IsMet = true;
                condition.EvidencePointer = "Transient credit pattern";
                condition.EvaluationDetails = "Provisional/suspense credit exists but no posted credit, followed by rejection - transient credit that disappeared";
                return condition;
            }

            if (rejections.Any())
            {
                var hasVisibleCredit = credits.Any() || statusEvents.Any(e =>
                    e.GpiStatus?.ToUpperInvariant() is "ACCC" or "ACSP" or "ACSC" or "CREDITED");

                if (!hasVisibleCredit)
                {
                    condition.IsMet = true;
                    condition.EvidencePointer = "Debit reversal without visible credit";
                    condition.EvaluationDetails = "Rejection/reversal entry exists without corresponding prior visible credit in statement";
                    return condition;
                }
            }

            var gpiCredited = statusEvents.Any(e =>
                e.GpiStatus?.ToUpperInvariant() is "ACCC" or "ACSP" or "ACSC" or "CREDITED");
            var gpiReturned = statusEvents.Any(e =>
                e.GpiStatus?.ToUpperInvariant() is "RJCT" or "RETURNED" or "RECALLED" or "CANC");

            if (gpiCredited && gpiReturned)
            {
                condition.IsMet = true;
                condition.EvidencePointer = "GPI credited then returned";
                condition.EvaluationDetails = "GPI tracker shows credited milestone followed by return/reject milestone";
                return condition;
            }

            if (credits.Any() && rejections.Any())
            {
                var creditTime = credits.Min(c => c.CreditTimeUtc);
                var rejectTime = rejections.Min(r => r.RejectTimeUtc);

                if (rejectTime > creditTime)
                {
                    condition.IsMet = true;
                    condition.EvidencePointer = "Credit followed by rejection in ledger";
                    condition.EvaluationDetails = $"Ledger shows credit at {creditTime:u} followed by rejection at {rejectTime:u}";
                    return condition;
                }
            }

            condition.EvaluationDetails = "No clear ledger evidence of silent credit-reject pattern";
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
            return $"SILENT CREDIT-REJECT DETECTED: Transaction {transaction.TransactionId} ({transaction.Amount} {transaction.Currency}) " +
                   $"was credited ({c1.EvidencePointer}) " +
                   $"then rejected ({c2.EvidencePointer}) " +
                   $"WITHOUT proper notification ({c3.EvidencePointer}). " +
                   $"Ledger evidence: {c4.EvidencePointer}";
        }

        private CustodyEvidence ExtractCustodyEvidence(MLGTransactionEntity transaction, DetectionCondition creditCondition)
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
            else
            {
                var gpiCredits = statusEvents.Where(e =>
                    e.GpiStatus?.ToUpperInvariant() is "ACCC" or "ACSP" or "ACSC" or "CREDITED" or "RECEIVED").ToList();

                if (gpiCredits.Any())
                {
                    var gpiCredit = gpiCredits.OrderBy(e => e.EventTimeUtc).First();
                    evidence.CreditTimestamp = gpiCredit.EventTimeUtc;
                    evidence.CreditType = CreditType.GPI_RECEIVED;
                    evidence.GpiMilestone = gpiCredit.GpiStatus;
                    evidence.SourceDocument = gpiCredit.RawPayloadLocation;
                    evidence.SourceHash = gpiCredit.RawPayloadHash;
                    evidence.Description = $"GPI credit milestone: {gpiCredit.GpiStatus} at {gpiCredit.EventTimeUtc:u}";
                }
            }

            return evidence;
        }

        private RejectionEvidence ExtractRejectionEvidence(MLGTransactionEntity transaction, DetectionCondition rejectionCondition)
        {
            var rejections = transaction.Rejections?.ToList() ?? new List<MLGRejectionEntity>();

            if (!rejections.Any())
                return new RejectionEvidence();

            var rejection = rejections.OrderBy(r => r.RejectTimeUtc).First();

            return new RejectionEvidence
            {
                RejectTimestamp = rejection.RejectTimeUtc,
                RejectionType = Enum.TryParse<RejectionType>(rejection.RejectionType, out var rt) ? rt : RejectionType.REJECT,
                RejectCode = rejection.RejectCode,
                RejectReason = rejection.RejectReason,
                SourceDocument = rejection.RawPayloadLocation,
                SourceHash = rejection.RawPayloadHash,
                Description = $"Rejection: {rejection.RejectionType} at {rejection.RejectTimeUtc:u}, code={rejection.RejectCode}"
            };
        }

        private MissingNoticeEvidence ExtractMissingNoticeEvidence(MLGTransactionEntity transaction, DetectionCondition notificationCondition)
        {
            var credits = transaction.Credits?.ToList() ?? new List<MLGCreditEntity>();
            var rejections = transaction.Rejections?.ToList() ?? new List<MLGRejectionEntity>();
            var notifications = transaction.Notifications?.ToList() ?? new List<MLGNotificationEntity>();

            var creditSlaHours = _config.DetectionThresholds.SLACreditNoticeHours;
            var rejectSlaHours = _config.DetectionThresholds.SLARejectNoticeHours;

            var evidence = new MissingNoticeEvidence
            {
                CreditNoticeExpected = credits.Any(),
                RejectNoticeExpected = rejections.Any(),
                SearchedChannels = new List<string> { "EMAIL", "APP_PUSH", "STATEMENT", "ADVICE_MT910", "SMS", "PORTAL" },
                SearchedSources = new List<string> { "Notifications table", "Statement narratives", "Email metadata", "Push notification logs" },
                Description = notificationCondition.EvaluationDetails
            };

            if (credits.Any())
            {
                var creditTime = credits.Min(c => c.CreditTimeUtc);
                evidence.CreditNoticeSLADeadline = creditTime.AddHours(creditSlaHours);
                evidence.CreditNoticeFound = notifications.Any(n =>
                    n.NotifyType.ToUpperInvariant() is "CREDIT" or "RECEIVED" or "POSTED" &&
                    n.NotifyTimeUtc <= evidence.CreditNoticeSLADeadline);
            }

            if (rejections.Any())
            {
                var rejectTime = rejections.Min(r => r.RejectTimeUtc);
                evidence.RejectNoticeSLADeadline = rejectTime.AddHours(rejectSlaHours);
                evidence.RejectNoticeFound = notifications.Any(n =>
                    n.NotifyType.ToUpperInvariant() is "REJECT" or "RETURN" or "REVERSAL" &&
                    n.NotifyTimeUtc <= evidence.RejectNoticeSLADeadline);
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
                    Description = $"Credit event: {credit.CreditType}, amount={credit.CreditAmount}",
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

            foreach (var rejection in transaction.Rejections?.OrderBy(r => r.RejectTimeUtc) ?? Enumerable.Empty<MLGRejectionEntity>())
            {
                timeline.Add(new TimelineEvent
                {
                    Order = order++,
                    Timestamp = rejection.RejectTimeUtc,
                    EventType = $"REJECTION_{rejection.RejectionType}",
                    Source = rejection.Source,
                    Description = $"REJECTION: {rejection.RejectCode} - {rejection.RejectReason}",
                    SourceHash = rejection.RawPayloadHash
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

            return timeline.OrderBy(t => t.Timestamp).Select((t, i) => { t.Order = i; return t; }).ToList();
        }
    }
}
