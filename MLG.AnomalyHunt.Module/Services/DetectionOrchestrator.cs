using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using MLG.AnomalyHunt.Module.Configuration;
using MLG.AnomalyHunt.Module.Data;
using MLG.AnomalyHunt.Module.Detectors;
using MLG.AnomalyHunt.Module.Entities;
using MLG.AnomalyHunt.Module.Evidence;
using MLG.AnomalyHunt.Module.Models;
using System.Security.Cryptography;

namespace MLG.AnomalyHunt.Module.Services
{
    /// <summary>
    /// Detection orchestrator that coordinates all detection activities
    /// Runs both detectors and creates cases for anomalies
    /// </summary>
    public interface IDetectionOrchestrator
    {
        Task<DetectionRunResult> RunDetectionAsync(DetectionRequest request, CancellationToken ct = default);
        Task<MLGCaseEntity> CreateCaseFromDetectionAsync(DetectionResult result, MLGTransactionEntity transaction, CancellationToken ct = default);
        Task<List<CaseIndexEntry>> ExportCaseIndexAsync(DateTime? windowStart = null, DateTime? windowEnd = null, CancellationToken ct = default);
    }

    public class DetectionOrchestrator : IDetectionOrchestrator
    {
        private readonly MLGAnomalyHuntDbContext _dbContext;
        private readonly ILogger<DetectionOrchestrator> _logger;
        private readonly MLGAnomalyHuntConfig _config;
        private readonly IIOLTALimboDetector _ioltaDetector;
        private readonly ISilentCreditRejectDetector _silentCreditRejectDetector;
        private readonly IEvidencePackGenerator _evidencePackGenerator;
        private readonly ISentinelEventPublisher _sentinelPublisher;

        public DetectionOrchestrator(
            MLGAnomalyHuntDbContext dbContext,
            ILogger<DetectionOrchestrator> logger,
            MLGAnomalyHuntConfig config,
            IIOLTALimboDetector ioltaDetector,
            ISilentCreditRejectDetector silentCreditRejectDetector,
            IEvidencePackGenerator evidencePackGenerator,
            ISentinelEventPublisher sentinelPublisher)
        {
            _dbContext = dbContext;
            _logger = logger;
            _config = config;
            _ioltaDetector = ioltaDetector;
            _silentCreditRejectDetector = silentCreditRejectDetector;
            _evidencePackGenerator = evidencePackGenerator;
            _sentinelPublisher = sentinelPublisher;
        }

        public async Task<DetectionRunResult> RunDetectionAsync(DetectionRequest request, CancellationToken ct = default)
        {
            var runIdBase = $"RUN-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}";
            var runId = runIdBase.Length > 64 ? runIdBase.Substring(0, 64) : runIdBase;

            _logger.LogInformation("Starting detection run {RunId} for window {Start} to {End}",
                runId, request.WindowStart, request.WindowEnd);

                        var runEntity = new MLGDetectionRunEntity
                        {
                            RunId = runId,
                            WindowStart = DateTime.SpecifyKind(request.WindowStart, DateTimeKind.Utc),
                            WindowEnd = DateTime.SpecifyKind(request.WindowEnd, DateTimeKind.Utc),
                            BankCodeFilter = request.BankCodeFilter,
                            Status = "RUNNING",
                            StartedAt = DateTime.UtcNow,
                            CreatedAt = DateTime.UtcNow
                        };

            _dbContext.DetectionRuns.Add(runEntity);
            await _dbContext.SaveChangesAsync(ct);

            var result = new DetectionRunResult
            {
                RunId = runId,
                WindowStart = request.WindowStart,
                WindowEnd = request.WindowEnd,
                StartedAt = runEntity.StartedAt,
                DetectedCases = new List<MLGCaseEntity>()
            };

            try
            {
                _logger.LogInformation("Running IOLTA Limbo detector...");
                var ioltaResults = await _ioltaDetector.DetectAsync(
                    request.WindowStart, request.WindowEnd, request.BankCodeFilter, ct);

                result.IOLTALimboCasesDetected = ioltaResults.Count(r => r.IsAnomaly);
                _logger.LogInformation("IOLTA Limbo detector found {Count} anomalies", result.IOLTALimboCasesDetected);

                foreach (var detection in ioltaResults.Where(r => r.IsAnomaly))
                {
                    ct.ThrowIfCancellationRequested();

                    var transaction = await _dbContext.Transactions
                        .Include(t => t.Account)
                        .FirstOrDefaultAsync(t => t.TransactionId == detection.TransactionId, ct);

                    if (transaction != null)
                    {
                        var caseEntity = await CreateCaseFromDetectionAsync(detection, transaction, ct);
                        result.DetectedCases.Add(caseEntity);
                    }
                }

                _logger.LogInformation("Running Silent Credit-Reject detector...");
                var silentCreditResults = await _silentCreditRejectDetector.DetectAsync(
                    request.WindowStart, request.WindowEnd, request.BankCodeFilter, ct);

                result.SilentCreditRejectCasesDetected = silentCreditResults.Count(r => r.IsAnomaly);
                _logger.LogInformation("Silent Credit-Reject detector found {Count} anomalies", result.SilentCreditRejectCasesDetected);

                foreach (var detection in silentCreditResults.Where(r => r.IsAnomaly))
                {
                    ct.ThrowIfCancellationRequested();

                    var transaction = await _dbContext.Transactions
                        .Include(t => t.Account)
                        .FirstOrDefaultAsync(t => t.TransactionId == detection.TransactionId, ct);

                    if (transaction != null)
                    {
                        var caseEntity = await CreateCaseFromDetectionAsync(detection, transaction, ct);
                        result.DetectedCases.Add(caseEntity);
                    }
                }

                runEntity.Status = "COMPLETED";
                runEntity.CompletedAt = DateTime.UtcNow;
                runEntity.TotalCasesDetected = result.DetectedCases.Count;
                runEntity.IOLTALimboCases = result.IOLTALimboCasesDetected;
                runEntity.SilentCreditRejectCases = result.SilentCreditRejectCasesDetected;

                result.CompletedAt = runEntity.CompletedAt;
                result.TotalCasesDetected = result.DetectedCases.Count;

                _logger.LogInformation("Detection run {RunId} completed: {Total} cases detected ({IOLTA} IOLTA Limbo, {Silent} Silent Credit-Reject)",
                    runId, result.TotalCasesDetected, result.IOLTALimboCasesDetected, result.SilentCreditRejectCasesDetected);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Detection run {RunId} failed", runId);
                runEntity.Status = "FAILED";
                runEntity.CompletedAt = DateTime.UtcNow;
                runEntity.ErrorMessage = ex.Message;
                result.Errors.Add(ex.Message);
            }

            await _dbContext.SaveChangesAsync(ct);

            return result;
        }

        public async Task<MLGCaseEntity> CreateCaseFromDetectionAsync(
            DetectionResult result,
            MLGTransactionEntity transaction,
            CancellationToken ct = default)
        {
            var caseIdBase = $"MLG-{transaction.BankCode}-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}";
            var caseId = caseIdBase.Length > 64 ? caseIdBase.Substring(0, 64) : caseIdBase;

            _logger.LogInformation("Creating case {CaseId} for transaction {TxnId}", caseId, transaction.TransactionId);

            var caseEntity = new MLGCaseEntity
            {
                CaseId = caseId,
                TransactionId = transaction.Id,
                BankCode = transaction.BankCode,
                BankName = GetBankName(transaction.BankCode),
                AccountToken = transaction.Account?.AccountToken ?? "UNKNOWN",
                Amount = transaction.Amount,
                Currency = transaction.Currency,
                ScenarioType = result.ScenarioType.ToString(),
                Severity = (int)result.Severity,
                Status = "DETECTED",
                DetectedAt = DateTime.UtcNow,
                ExplanationSummary = result.ExplanationSummary,
                UETR = transaction.UETR,
                IMAD = transaction.IMAD,
                OMAD = transaction.OMAD,
                ACHTraceNumber = transaction.ACHTraceNumber,
                MT103Reference = transaction.MT103Reference,
                KeyIdentifiersJson = JsonSerializer.Serialize(new KeyIdentifiers
                {
                    UETR = transaction.UETR,
                    IMAD = transaction.IMAD,
                    OMAD = transaction.OMAD,
                    ACHTraceNumber = transaction.ACHTraceNumber,
                    SEPAEndToEndId = transaction.SEPAEndToEndId,
                    MT103Reference = transaction.MT103Reference,
                    InternalTxnId = transaction.InternalTxnId
                }),
                TimelineJson = JsonSerializer.Serialize(result.Timeline),
                MatchedConditionsJson = JsonSerializer.Serialize(result.MatchedConditions),
                UnmatchedConditionsJson = JsonSerializer.Serialize(result.UnmatchedConditions),
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            if (result.CustodyEvidence != null)
            {
                caseEntity.CustodyEvidenceJson = JsonSerializer.Serialize(result.CustodyEvidence);
            }

            if (result.RejectionEvidence != null)
            {
                caseEntity.RejectionEvidenceJson = JsonSerializer.Serialize(result.RejectionEvidence);
            }

            if (result.MissingNoticeEvidence != null)
            {
                caseEntity.MissingNoticeEvidenceJson = JsonSerializer.Serialize(result.MissingNoticeEvidence);
            }

            var bankAsk = await GenerateBankAskAsync(caseEntity, result, ct);
            caseEntity.BankAskJson = JsonSerializer.Serialize(bankAsk);

            _dbContext.Cases.Add(caseEntity);
            await _dbContext.SaveChangesAsync(ct);

            foreach (var evt in result.Timeline)
            {
                var timelineEntity = new MLGCaseTimelineEventEntity
                {
                    CaseId = caseEntity.Id,
                    EventOrder = evt.Order,
                    EventTimeUtc = evt.Timestamp,
                    EventType = evt.EventType,
                    Source = evt.Source,
                    Description = evt.Description,
                    SourceHash = evt.SourceHash,
                    EventDataJson = evt.EventData != null ? JsonSerializer.Serialize(evt.EventData) : null
                };

                _dbContext.CaseTimelineEvents.Add(timelineEntity);
            }

            await _dbContext.SaveChangesAsync(ct);

            await _sentinelPublisher.PublishPaymentAnomalyDetectedAsync(caseEntity, ct);

            _logger.LogInformation("Case {CaseId} created with severity {Severity}", caseId, caseEntity.Severity);

            return caseEntity;
        }

        public async Task<List<CaseIndexEntry>> ExportCaseIndexAsync(
            DateTime? windowStart = null,
            DateTime? windowEnd = null,
            CancellationToken ct = default)
        {
            var query = _dbContext.Cases.AsNoTracking();

            if (windowStart.HasValue)
                query = query.Where(c => c.DetectedAt >= windowStart.Value);

            if (windowEnd.HasValue)
                query = query.Where(c => c.DetectedAt <= windowEnd.Value);

            var cases = await query.OrderByDescending(c => c.Severity)
                .ThenByDescending(c => c.DetectedAt)
                .ToListAsync(ct);

            return cases.Select(c => new CaseIndexEntry
            {
                CaseId = c.CaseId,
                BankCode = c.BankCode,
                BankName = c.BankName,
                ScenarioType = c.ScenarioType,
                Severity = c.Severity,
                Status = c.Status,
                Amount = c.Amount,
                Currency = c.Currency,
                DetectedAt = c.DetectedAt,
                UETR = c.UETR,
                ACHTraceNumber = c.ACHTraceNumber,
                MT103Reference = c.MT103Reference,
                CaseFolderPath = c.CaseFolderPath,
                ExplanationSummary = c.ExplanationSummary
            }).ToList();
        }

        private string GetBankName(string bankCode)
        {
            return bankCode switch
            {
                "ABSA" => "ABSA Bank",
                "FNB" => "First National Bank",
                "CAPITEC" => "Capitec Bank",
                "BOA" => "Bank of America",
                "CIRCLE_ONE" => "Circle One Credit Union",
                _ => bankCode
            };
        }

        private async Task<BankAsk> GenerateBankAskAsync(MLGCaseEntity caseEntity, DetectionResult result, CancellationToken ct)
        {
            var bankAsk = new BankAsk
            {
                BankName = caseEntity.BankName,
                BankCode = caseEntity.BankCode,
                AskItems = new List<BankAskItem>()
            };

            if (result.ScenarioType == MLGScenarioType.IOLTA_LIMBO)
            {
                bankAsk.AskItems.Add(new BankAskItem
                {
                    Question = "Please confirm the exact timestamp when funds were received/credited to the account",
                    Category = "CUSTODY_TIMESTAMP",
                    ReferenceId = caseEntity.UETR ?? caseEntity.ACHTraceNumber ?? caseEntity.MT103Reference,
                    ExpectedResponse = "UTC timestamp of credit posting"
                });

                bankAsk.AskItems.Add(new BankAskItem
                {
                    Question = "Please provide the reason code and explanation for any hold/block placed on the funds",
                    Category = "HOLD_REASON",
                    ExpectedResponse = "Hold reason code and description"
                });

                bankAsk.AskItems.Add(new BankAskItem
                {
                    Question = "Please confirm when notification was sent to the account holder regarding the credit and/or hold",
                    Category = "NOTIFICATION_AUDIT",
                    ExpectedResponse = "Notification timestamps and channels used"
                });
            }
            else
            {
                bankAsk.AskItems.Add(new BankAskItem
                {
                    Question = "Please confirm the exact timestamp when funds were credited (posted/provisional/suspense)",
                    Category = "CREDIT_TIMESTAMP",
                    ReferenceId = caseEntity.UETR ?? caseEntity.ACHTraceNumber ?? caseEntity.MT103Reference,
                    ExpectedResponse = "UTC timestamp of credit"
                });

                bankAsk.AskItems.Add(new BankAskItem
                {
                    Question = "Please confirm the exact timestamp and reason code for the rejection/reversal",
                    Category = "REJECT_TIMESTAMP",
                    ExpectedResponse = "UTC timestamp, reason code, and description"
                });

                bankAsk.AskItems.Add(new BankAskItem
                {
                    Question = "Please provide audit trail of all notifications sent regarding this transaction",
                    Category = "NOTIFICATION_AUDIT",
                    ExpectedResponse = "Complete notification log with timestamps, channels, and recipients"
                });
            }

            bankAsk.ContactInstructions = $"Please respond within 5 business days. Reference Case ID: {caseEntity.CaseId}";

            return bankAsk;
        }
    }
}
