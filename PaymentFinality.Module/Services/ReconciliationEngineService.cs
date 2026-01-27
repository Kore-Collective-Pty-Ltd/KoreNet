using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using PaymentFinality.Module.Entities;
using PaymentFinality.Module.Models;

namespace PaymentFinality.Module.Services
{
    /// <summary>
    /// Reconciliation Engine Service Implementation.
    /// 
    /// Builds a continuous reconciliation engine that ensures:
    /// - Nostro balance = GL balance
    /// - GL balance = Sum of sub-ledgers
    /// - No aged breaks > defined SLA
    /// 
    /// All mismatches produce:
    /// - Exception records
    /// - Aging timers
    /// - Immutable audit logs
    /// </summary>
    public class ReconciliationEngineService : IReconciliationEngineService
    {
        private readonly PaymentFinalityDbContext _dbContext;
        private readonly ILogger<ReconciliationEngineService> _logger;

        // Default SLA for reconciliation breaks (in hours)
        private const int DefaultBreakSlaHours = 24;

        public ReconciliationEngineService(
            PaymentFinalityDbContext dbContext,
            ILogger<ReconciliationEngineService> logger)
        {
            _dbContext = dbContext;
            _logger = logger;
        }

        public async Task<ReconciliationRecordEntity> PerformFullChainReconciliationAsync(string koreId, CancellationToken cancellationToken = default)
        {
            _logger.LogInformation("Performing full chain reconciliation for {KoreId}", koreId);

            var payment = await _dbContext.PaymentFinalities
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken)
                ?? throw new KeyNotFoundException($"Payment {koreId} not found");

            var now = DateTime.UtcNow;
            var correlationId = Guid.NewGuid();

            var record = new ReconciliationRecordEntity
            {
                Id = Guid.NewGuid(),
                PaymentFinalityId = payment.Id,
                KoreId = koreId,
                CorrelationId = correlationId,
                ReconciliationType = ReconciliationTypes.FULL_CHAIN,
                Currency = payment.Currency,
                Status = ReconciliationStatus.IN_PROGRESS,
                CreatedAt = now,
                CreatedBy = "RECONCILIATION_ENGINE"
            };

            // Step 1: Get Nostro balance (simulated - in production would call nostro service)
            var nostroBalance = await GetNostroBalanceAsync(payment, cancellationToken);
            record.NostroAccountRef = payment.NostroAccountRef;
            record.NostroBalance = nostroBalance;
            record.NostroBalanceAt = now;
            record.NostroStatementRef = payment.NostroStatementRef;

            // Step 2: Get GL balance (simulated - in production would call GL service)
            var glBalance = await GetGLBalanceAsync(payment, cancellationToken);
            record.GLAccountRef = payment.PostingGLAccount;
            record.GLBalance = glBalance;
            record.GLBalanceAt = now;
            record.GLPostingRef = payment.GLPostingRef;

            // Step 3: Get Sub-ledger balance (simulated - in production would call sub-ledger service)
            var subledgerBalance = await GetSubledgerBalanceAsync(payment, cancellationToken);
            record.SubledgerAccountRef = payment.SubledgerTarget;
            record.SubledgerBalance = subledgerBalance;
            record.SubledgerBalanceAt = now;
            record.SubledgerPostingRef = payment.SubledgerPostingRef;

            // Step 4: Get sum of all sub-ledgers for this GL account
            var subledgerSum = await GetSubledgerSumAsync(payment.PostingGLAccount, cancellationToken);
            record.SubledgerSum = subledgerSum;

            // Step 5: Check Nostro vs GL
            if (nostroBalance.HasValue && glBalance.HasValue)
            {
                var nostroGLDiff = nostroBalance.Value - glBalance.Value;
                record.NostroGLDifference = nostroGLDiff;
                record.NostroGLMismatch = Math.Abs(nostroGLDiff) > 0.01m; // Allow for rounding
            }

            // Step 6: Check GL vs Sub-ledger sum
            if (glBalance.HasValue && subledgerSum.HasValue)
            {
                var glSubledgerDiff = glBalance.Value - subledgerSum.Value;
                record.GLSubledgerDifference = glSubledgerDiff;
                record.GLSubledgerMismatch = Math.Abs(glSubledgerDiff) > 0.01m; // Allow for rounding
            }

            // Step 7: Determine overall status
            record.HasMismatch = record.NostroGLMismatch || record.GLSubledgerMismatch;

            if (record.HasMismatch)
            {
                record.Status = ReconciliationStatus.MISMATCHED;
                record.ExceptionCreated = true;
                record.ExceptionId = Guid.NewGuid();
                record.ExceptionAgingStart = now;
                record.ExceptionSlaDeadline = now.AddHours(DefaultBreakSlaHours);

                if (record.NostroGLMismatch)
                {
                    record.ExceptionType = ReconciliationExceptionTypes.NOSTRO_GL_BREAK;
                    record.ExceptionDescription = $"Nostro ({record.NostroBalance}) != GL ({record.GLBalance}). Difference: {record.NostroGLDifference}";
                }
                else if (record.GLSubledgerMismatch)
                {
                    record.ExceptionType = ReconciliationExceptionTypes.GL_SUBLEDGER_BREAK;
                    record.ExceptionDescription = $"GL ({record.GLBalance}) != Sum(Sub-ledgers) ({record.SubledgerSum}). Difference: {record.GLSubledgerDifference}";
                }

                _logger.LogWarning("Reconciliation mismatch for {KoreId}: {ExceptionType} - {Description}",
                    koreId, record.ExceptionType, record.ExceptionDescription);
            }
            else
            {
                record.Status = ReconciliationStatus.MATCHED;
                record.ReconciledAt = now;

                _logger.LogInformation("Reconciliation matched for {KoreId}: Nostro={Nostro}, GL={GL}, SubledgerSum={SubledgerSum}",
                    koreId, nostroBalance, glBalance, subledgerSum);
            }

            // Step 8: Verify settlement artifact
            if (!string.IsNullOrEmpty(payment.SettlementReference))
            {
                record.SettlementArtifactRef = payment.SettlementReference;
                record.SettlementArtifactType = payment.SettlementArtifactType;
                record.SettlementArtifactHash = payment.SettlementArtifactHash;
                record.SettlementArtifactVerified = !string.IsNullOrEmpty(payment.SettlementArtifactHash);
            }
            else
            {
                record.ExceptionCreated = true;
                record.ExceptionType = ReconciliationExceptionTypes.MISSING_SETTLEMENT_ARTIFACT;
                record.ExceptionDescription = "No external settlement artifact found";
                record.HasMismatch = true;
                record.Status = ReconciliationStatus.EXCEPTION;
            }

            // Generate audit hash
            record.AuditHash = GenerateAuditHash(record);

            _dbContext.ReconciliationRecords.Add(record);
            await _dbContext.SaveChangesAsync(cancellationToken);

            return record;
        }

        public async Task<ReconciliationRecordEntity> PerformNostroGLReconciliationAsync(string koreId, CancellationToken cancellationToken = default)
        {
            _logger.LogInformation("Performing Nostro-GL reconciliation for {KoreId}", koreId);

            var payment = await _dbContext.PaymentFinalities
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken)
                ?? throw new KeyNotFoundException($"Payment {koreId} not found");

            var now = DateTime.UtcNow;

            var record = new ReconciliationRecordEntity
            {
                Id = Guid.NewGuid(),
                PaymentFinalityId = payment.Id,
                KoreId = koreId,
                CorrelationId = Guid.NewGuid(),
                ReconciliationType = ReconciliationTypes.NOSTRO_GL,
                Currency = payment.Currency,
                Status = ReconciliationStatus.IN_PROGRESS,
                CreatedAt = now,
                CreatedBy = "RECONCILIATION_ENGINE"
            };

            var nostroBalance = await GetNostroBalanceAsync(payment, cancellationToken);
            var glBalance = await GetGLBalanceAsync(payment, cancellationToken);

            record.NostroAccountRef = payment.NostroAccountRef;
            record.NostroBalance = nostroBalance;
            record.NostroBalanceAt = now;
            record.GLAccountRef = payment.PostingGLAccount;
            record.GLBalance = glBalance;
            record.GLBalanceAt = now;

            if (nostroBalance.HasValue && glBalance.HasValue)
            {
                var diff = nostroBalance.Value - glBalance.Value;
                record.NostroGLDifference = diff;
                record.NostroGLMismatch = Math.Abs(diff) > 0.01m;
                record.HasMismatch = record.NostroGLMismatch;
            }

            record.Status = record.HasMismatch ? ReconciliationStatus.MISMATCHED : ReconciliationStatus.MATCHED;
            if (!record.HasMismatch)
            {
                record.ReconciledAt = now;
            }
            else
            {
                record.ExceptionCreated = true;
                record.ExceptionId = Guid.NewGuid();
                record.ExceptionType = ReconciliationExceptionTypes.NOSTRO_GL_BREAK;
                record.ExceptionAgingStart = now;
                record.ExceptionSlaDeadline = now.AddHours(DefaultBreakSlaHours);
            }

            record.AuditHash = GenerateAuditHash(record);

            _dbContext.ReconciliationRecords.Add(record);
            await _dbContext.SaveChangesAsync(cancellationToken);

            return record;
        }

        public async Task<ReconciliationRecordEntity> PerformGLSubledgerReconciliationAsync(string koreId, CancellationToken cancellationToken = default)
        {
            _logger.LogInformation("Performing GL-Subledger reconciliation for {KoreId}", koreId);

            var payment = await _dbContext.PaymentFinalities
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken)
                ?? throw new KeyNotFoundException($"Payment {koreId} not found");

            var now = DateTime.UtcNow;

            var record = new ReconciliationRecordEntity
            {
                Id = Guid.NewGuid(),
                PaymentFinalityId = payment.Id,
                KoreId = koreId,
                CorrelationId = Guid.NewGuid(),
                ReconciliationType = ReconciliationTypes.GL_SUBLEDGER,
                Currency = payment.Currency,
                Status = ReconciliationStatus.IN_PROGRESS,
                CreatedAt = now,
                CreatedBy = "RECONCILIATION_ENGINE"
            };

            var glBalance = await GetGLBalanceAsync(payment, cancellationToken);
            var subledgerSum = await GetSubledgerSumAsync(payment.PostingGLAccount, cancellationToken);

            record.GLAccountRef = payment.PostingGLAccount;
            record.GLBalance = glBalance;
            record.GLBalanceAt = now;
            record.SubledgerSum = subledgerSum;

            if (glBalance.HasValue && subledgerSum.HasValue)
            {
                var diff = glBalance.Value - subledgerSum.Value;
                record.GLSubledgerDifference = diff;
                record.GLSubledgerMismatch = Math.Abs(diff) > 0.01m;
                record.HasMismatch = record.GLSubledgerMismatch;
            }

            record.Status = record.HasMismatch ? ReconciliationStatus.MISMATCHED : ReconciliationStatus.MATCHED;
            if (!record.HasMismatch)
            {
                record.ReconciledAt = now;
            }
            else
            {
                record.ExceptionCreated = true;
                record.ExceptionId = Guid.NewGuid();
                record.ExceptionType = ReconciliationExceptionTypes.GL_SUBLEDGER_BREAK;
                record.ExceptionAgingStart = now;
                record.ExceptionSlaDeadline = now.AddHours(DefaultBreakSlaHours);
            }

            record.AuditHash = GenerateAuditHash(record);

            _dbContext.ReconciliationRecords.Add(record);
            await _dbContext.SaveChangesAsync(cancellationToken);

            return record;
        }

        public async Task<IEnumerable<ReconciliationRecordEntity>> GetAgedBreaksAsync(TimeSpan maxAge, int limit = 100, CancellationToken cancellationToken = default)
        {
            var cutoff = DateTime.UtcNow - maxAge;

            return await _dbContext.ReconciliationRecords
                .AsNoTracking()
                .Where(r => r.HasMismatch && !r.Resolved && r.ExceptionAgingStart < cutoff)
                .OrderBy(r => r.ExceptionAgingStart)
                .Take(limit)
                .ToListAsync(cancellationToken);
        }

        public async Task<ReconciliationRecordEntity> ResolveExceptionAsync(Guid reconciliationId, ResolveExceptionRequest request, CancellationToken cancellationToken = default)
        {
            var record = await _dbContext.ReconciliationRecords
                .FirstOrDefaultAsync(r => r.Id == reconciliationId, cancellationToken)
                ?? throw new KeyNotFoundException($"Reconciliation record {reconciliationId} not found");

            var now = DateTime.UtcNow;

            record.Resolved = true;
            record.ResolvedAt = now;
            record.ResolutionType = request.ResolutionType;
            record.ResolutionRef = request.ResolutionRef;
            record.ResolutionNotes = request.ResolutionNotes;
            record.ResolvedBy = request.ResolvedBy;
            record.UpdatedAt = now;
            record.UpdatedBy = request.ResolvedBy;

            // Check if SLA was breached
            if (record.ExceptionSlaDeadline.HasValue && now > record.ExceptionSlaDeadline.Value)
            {
                record.ExceptionSlaBreached = true;
                record.ExceptionAgingMinutes = (int)(now - record.ExceptionAgingStart!.Value).TotalMinutes;
            }

            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogInformation("Reconciliation exception {Id} resolved by {ResolvedBy}. Type: {ResolutionType}",
                reconciliationId, request.ResolvedBy, request.ResolutionType);

            return record;
        }

        #region Private Methods

        private async Task<decimal?> GetNostroBalanceAsync(PaymentFinalityEntity payment, CancellationToken cancellationToken)
        {
            // In production, this would call the nostro balance service
            // For now, return the payment amount if nostro is confirmed
            if (payment.NostroConfirmed)
            {
                return payment.Amount;
            }
            return null;
        }

        private async Task<decimal?> GetGLBalanceAsync(PaymentFinalityEntity payment, CancellationToken cancellationToken)
        {
            // In production, this would call the GL service
            // For now, return the payment amount if GL is posted
            if (payment.GLPosted)
            {
                return payment.Amount;
            }
            return null;
        }

        private async Task<decimal?> GetSubledgerBalanceAsync(PaymentFinalityEntity payment, CancellationToken cancellationToken)
        {
            // In production, this would call the sub-ledger service
            // For now, return the payment amount if sub-ledger is posted
            if (payment.SubledgerPosted)
            {
                return payment.Amount;
            }
            return null;
        }

        private async Task<decimal?> GetSubledgerSumAsync(string? glAccount, CancellationToken cancellationToken)
        {
            if (string.IsNullOrEmpty(glAccount))
            {
                return null;
            }

            // In production, this would sum all sub-ledger balances for the GL account
            // For now, return the sum of all posted payments for this GL account
            var sum = await _dbContext.PaymentFinalities
                .Where(p => p.PostingGLAccount == glAccount && p.SubledgerPosted)
                .SumAsync(p => p.Amount, cancellationToken);

            return sum;
        }

        private static string GenerateAuditHash(ReconciliationRecordEntity record)
        {
            var hashInput = $"{record.Id}|{record.KoreId}|{record.ReconciliationType}|{record.NostroBalance}|{record.GLBalance}|{record.SubledgerSum}|{record.CreatedAt:O}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(hashInput));
            return Convert.ToHexString(hashBytes);
        }

        #endregion
    }
}
