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
using System.Security.Cryptography;

namespace MLG.AnomalyHunt.Module.Services
{
    /// <summary>
    /// Correlation engine for linking transactions across multiple data sources
    /// Uses strongest identifiers first: UETR → IMAD/OMAD → trace → end-to-end id → fuzzy
    /// </summary>
    public interface ICorrelationEngine
    {
        Task<List<CorrelationResult>> CorrelateTransactionsAsync(CancellationToken ct = default);
        Task<CorrelationResult?> FindCorrelationsForTransactionAsync(long transactionId, CancellationToken ct = default);
        Task<List<MLGTransactionEntity>> GetCorrelatedTransactionsAsync(long transactionId, CancellationToken ct = default);
    }

    public class CorrelationResult
    {
        public long SourceTransactionId { get; set; }
        public long TargetTransactionId { get; set; }
        public CorrelationType CorrelationType { get; set; }
        public decimal ConfidenceScore { get; set; }
        public string MatchExplanation { get; set; } = string.Empty;
        public Dictionary<string, object> MatchDetails { get; set; } = new();
    }

    public class CorrelationEngine : ICorrelationEngine
    {
        private readonly MLGAnomalyHuntDbContext _dbContext;
        private readonly ILogger<CorrelationEngine> _logger;
        private readonly MLGAnomalyHuntConfig _config;

        public CorrelationEngine(
            MLGAnomalyHuntDbContext dbContext,
            ILogger<CorrelationEngine> logger,
            MLGAnomalyHuntConfig config)
        {
            _dbContext = dbContext;
            _logger = logger;
            _config = config;
        }

        public async Task<List<CorrelationResult>> CorrelateTransactionsAsync(CancellationToken ct = default)
        {
            var results = new List<CorrelationResult>();
            var transactions = await _dbContext.Transactions
                .AsNoTracking()
                .ToListAsync(ct);

            _logger.LogInformation("Starting correlation engine for {Count} transactions", transactions.Count);

            var correlationConfig = _config.IdentifierCorrelation;

            for (int i = 0; i < transactions.Count; i++)
            {
                ct.ThrowIfCancellationRequested();

                var source = transactions[i];

                for (int j = i + 1; j < transactions.Count; j++)
                {
                    var target = transactions[j];

                    var existingCorrelation = await _dbContext.Correlations
                        .AnyAsync(c => 
                            (c.SourceTransactionId == source.Id && c.TargetTransactionId == target.Id) ||
                            (c.SourceTransactionId == target.Id && c.TargetTransactionId == source.Id), ct);

                    if (existingCorrelation)
                        continue;

                    var correlation = TryCorrelate(source, target, correlationConfig);
                    if (correlation != null)
                    {
                        results.Add(correlation);

                        var entity = new MLGCorrelationEntity
                        {
                            CorrelationId = $"CORR-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 64),
                            SourceTransactionId = correlation.SourceTransactionId,
                            TargetTransactionId = correlation.TargetTransactionId,
                            CorrelationType = correlation.CorrelationType.ToString(),
                            ConfidenceScore = correlation.ConfidenceScore,
                            MatchExplanation = correlation.MatchExplanation,
                            MatchDetailsJson = System.Text.Json.JsonSerializer.Serialize(correlation.MatchDetails),
                            CreatedAt = DateTime.UtcNow
                        };

                        _dbContext.Correlations.Add(entity);
                    }
                }

                if (i % 100 == 0 && i > 0)
                {
                    await _dbContext.SaveChangesAsync(ct);
                    _logger.LogInformation("Processed {Count}/{Total} transactions for correlation", i, transactions.Count);
                }
            }

            await _dbContext.SaveChangesAsync(ct);
            _logger.LogInformation("Correlation engine completed: {Count} correlations found", results.Count);

            return results;
        }

        public async Task<CorrelationResult?> FindCorrelationsForTransactionAsync(long transactionId, CancellationToken ct = default)
        {
            var transaction = await _dbContext.Transactions
                .AsNoTracking()
                .FirstOrDefaultAsync(t => t.Id == transactionId, ct);

            if (transaction == null)
                return null;

            var correlationConfig = _config.IdentifierCorrelation;

            var otherTransactions = await _dbContext.Transactions
                .AsNoTracking()
                .Where(t => t.Id != transactionId)
                .ToListAsync(ct);

            foreach (var target in otherTransactions)
            {
                var correlation = TryCorrelate(transaction, target, correlationConfig);
                if (correlation != null)
                    return correlation;
            }

            return null;
        }

        public async Task<List<MLGTransactionEntity>> GetCorrelatedTransactionsAsync(long transactionId, CancellationToken ct = default)
        {
            var correlations = await _dbContext.Correlations
                .AsNoTracking()
                .Where(c => c.SourceTransactionId == transactionId || c.TargetTransactionId == transactionId)
                .ToListAsync(ct);

            var correlatedIds = correlations
                .SelectMany(c => new[] { c.SourceTransactionId, c.TargetTransactionId })
                .Where(id => id != transactionId)
                .Distinct()
                .ToList();

            return await _dbContext.Transactions
                .AsNoTracking()
                .Where(t => correlatedIds.Contains(t.Id))
                .ToListAsync(ct);
        }

        private CorrelationResult? TryCorrelate(
            MLGTransactionEntity source,
            MLGTransactionEntity target,
            IdentifierCorrelationConfig config)
        {
            if (config.EnableUETR && TryCorrelateByUETR(source, target, out var uetrResult))
                return uetrResult;

            if (config.EnableIMAD_OMAD && TryCorrelateByIMAD_OMAD(source, target, out var imadResult))
                return imadResult;

            if (config.EnableACHTrace && TryCorrelateByACHTrace(source, target, out var achResult))
                return achResult;

            if (config.EnableSEPAEndToEnd && TryCorrelateBySepaE2E(source, target, out var sepaResult))
                return sepaResult;

            if (config.EnableInternalTxnId && TryCorrelateByInternalTxnId(source, target, out var internalResult))
                return internalResult;

            if (TryCorrelateByMT103Ref(source, target, out var mt103Result))
                return mt103Result;

            if (config.EnableFuzzyMatching && TryFuzzyCorrelate(source, target, config, out var fuzzyResult))
                return fuzzyResult;

            return null;
        }

        private bool TryCorrelateByUETR(MLGTransactionEntity source, MLGTransactionEntity target, out CorrelationResult? result)
        {
            result = null;

            if (string.IsNullOrEmpty(source.UETR) || string.IsNullOrEmpty(target.UETR))
                return false;

            if (!source.UETR.Equals(target.UETR, StringComparison.OrdinalIgnoreCase))
                return false;

            result = new CorrelationResult
            {
                SourceTransactionId = source.Id,
                TargetTransactionId = target.Id,
                CorrelationType = CorrelationType.UETR_EXACT,
                ConfidenceScore = 1.0m,
                MatchExplanation = $"Exact UETR match: {source.UETR}",
                MatchDetails = new Dictionary<string, object>
                {
                    ["uetr"] = source.UETR,
                    ["sourceBank"] = source.BankCode,
                    ["targetBank"] = target.BankCode
                }
            };

            return true;
        }

        private bool TryCorrelateByIMAD_OMAD(MLGTransactionEntity source, MLGTransactionEntity target, out CorrelationResult? result)
        {
            result = null;

            bool imadMatch = !string.IsNullOrEmpty(source.IMAD) && !string.IsNullOrEmpty(target.IMAD) &&
                            source.IMAD.Equals(target.IMAD, StringComparison.OrdinalIgnoreCase);

            bool omadMatch = !string.IsNullOrEmpty(source.OMAD) && !string.IsNullOrEmpty(target.OMAD) &&
                            source.OMAD.Equals(target.OMAD, StringComparison.OrdinalIgnoreCase);

            bool crossMatch = (!string.IsNullOrEmpty(source.IMAD) && !string.IsNullOrEmpty(target.OMAD) &&
                              source.IMAD.Equals(target.OMAD, StringComparison.OrdinalIgnoreCase)) ||
                             (!string.IsNullOrEmpty(source.OMAD) && !string.IsNullOrEmpty(target.IMAD) &&
                              source.OMAD.Equals(target.IMAD, StringComparison.OrdinalIgnoreCase));

            if (!imadMatch && !omadMatch && !crossMatch)
                return false;

            var matchType = imadMatch ? "IMAD" : (omadMatch ? "OMAD" : "IMAD/OMAD cross");
            var matchValue = imadMatch ? source.IMAD : (omadMatch ? source.OMAD : (source.IMAD ?? source.OMAD));

            result = new CorrelationResult
            {
                SourceTransactionId = source.Id,
                TargetTransactionId = target.Id,
                CorrelationType = CorrelationType.IMAD_OMAD_EXACT,
                ConfidenceScore = 0.98m,
                MatchExplanation = $"Exact {matchType} match: {matchValue}",
                MatchDetails = new Dictionary<string, object>
                {
                    ["matchType"] = matchType,
                    ["matchValue"] = matchValue ?? "",
                    ["sourceIMAD"] = source.IMAD ?? "",
                    ["sourceOMAD"] = source.OMAD ?? "",
                    ["targetIMAD"] = target.IMAD ?? "",
                    ["targetOMAD"] = target.OMAD ?? ""
                }
            };

            return true;
        }

        private bool TryCorrelateByACHTrace(MLGTransactionEntity source, MLGTransactionEntity target, out CorrelationResult? result)
        {
            result = null;

            if (string.IsNullOrEmpty(source.ACHTraceNumber) || string.IsNullOrEmpty(target.ACHTraceNumber))
                return false;

            if (!source.ACHTraceNumber.Equals(target.ACHTraceNumber, StringComparison.OrdinalIgnoreCase))
                return false;

            result = new CorrelationResult
            {
                SourceTransactionId = source.Id,
                TargetTransactionId = target.Id,
                CorrelationType = CorrelationType.ACH_TRACE_EXACT,
                ConfidenceScore = 0.97m,
                MatchExplanation = $"Exact ACH trace number match: {source.ACHTraceNumber}",
                MatchDetails = new Dictionary<string, object>
                {
                    ["achTraceNumber"] = source.ACHTraceNumber
                }
            };

            return true;
        }

        private bool TryCorrelateBySepaE2E(MLGTransactionEntity source, MLGTransactionEntity target, out CorrelationResult? result)
        {
            result = null;

            if (string.IsNullOrEmpty(source.SEPAEndToEndId) || string.IsNullOrEmpty(target.SEPAEndToEndId))
                return false;

            if (!source.SEPAEndToEndId.Equals(target.SEPAEndToEndId, StringComparison.OrdinalIgnoreCase))
                return false;

            result = new CorrelationResult
            {
                SourceTransactionId = source.Id,
                TargetTransactionId = target.Id,
                CorrelationType = CorrelationType.SEPA_E2E_EXACT,
                ConfidenceScore = 0.96m,
                MatchExplanation = $"Exact SEPA end-to-end ID match: {source.SEPAEndToEndId}",
                MatchDetails = new Dictionary<string, object>
                {
                    ["sepaEndToEndId"] = source.SEPAEndToEndId
                }
            };

            return true;
        }

        private bool TryCorrelateByInternalTxnId(MLGTransactionEntity source, MLGTransactionEntity target, out CorrelationResult? result)
        {
            result = null;

            if (string.IsNullOrEmpty(source.InternalTxnId) || string.IsNullOrEmpty(target.InternalTxnId))
                return false;

            if (!source.InternalTxnId.Equals(target.InternalTxnId, StringComparison.OrdinalIgnoreCase))
                return false;

            result = new CorrelationResult
            {
                SourceTransactionId = source.Id,
                TargetTransactionId = target.Id,
                CorrelationType = CorrelationType.INTERNAL_TXN_ID_EXACT,
                ConfidenceScore = 0.95m,
                MatchExplanation = $"Exact internal transaction ID match: {source.InternalTxnId}",
                MatchDetails = new Dictionary<string, object>
                {
                    ["internalTxnId"] = source.InternalTxnId
                }
            };

            return true;
        }

        private bool TryCorrelateByMT103Ref(MLGTransactionEntity source, MLGTransactionEntity target, out CorrelationResult? result)
        {
            result = null;

            if (string.IsNullOrEmpty(source.MT103Reference) || string.IsNullOrEmpty(target.MT103Reference))
                return false;

            if (!source.MT103Reference.Equals(target.MT103Reference, StringComparison.OrdinalIgnoreCase))
                return false;

            result = new CorrelationResult
            {
                SourceTransactionId = source.Id,
                TargetTransactionId = target.Id,
                CorrelationType = CorrelationType.MT103_REF_EXACT,
                ConfidenceScore = 0.94m,
                MatchExplanation = $"Exact MT103 reference match: {source.MT103Reference}",
                MatchDetails = new Dictionary<string, object>
                {
                    ["mt103Reference"] = source.MT103Reference
                }
            };

            return true;
        }

        private bool TryFuzzyCorrelate(
            MLGTransactionEntity source,
            MLGTransactionEntity target,
            IdentifierCorrelationConfig config,
            out CorrelationResult? result)
        {
            result = null;

            if (source.Currency != target.Currency)
                return false;

            var amountTolerance = config.AmountTolerancePercent / 100.0;
            var amountDiff = Math.Abs((double)(source.Amount - target.Amount));
            var maxAmount = Math.Max((double)source.Amount, (double)target.Amount);

            if (maxAmount == 0 || amountDiff / maxAmount > amountTolerance)
                return false;

            if (!source.ValueDate.HasValue || !target.ValueDate.HasValue)
                return false;

            var dateDiff = Math.Abs((source.ValueDate.Value - target.ValueDate.Value).TotalDays);
            if (dateDiff > config.DateToleranceDays)
                return false;

            decimal confidenceScore = 0.5m;

            var amountScore = 1.0 - (amountDiff / maxAmount);
            confidenceScore += (decimal)(amountScore * 0.2);

            var dateScore = 1.0 - (dateDiff / config.DateToleranceDays);
            confidenceScore += (decimal)(dateScore * 0.15);

            if (!string.IsNullOrEmpty(source.CounterpartyName) && !string.IsNullOrEmpty(target.CounterpartyName))
            {
                var counterpartyMatch = CalculateStringSimilarity(source.CounterpartyName, target.CounterpartyName);
                if (counterpartyMatch > 0.7)
                    confidenceScore += (decimal)(counterpartyMatch * 0.15);
            }

            if (confidenceScore < (decimal)config.FuzzyMatchConfidenceThreshold)
                return false;

            result = new CorrelationResult
            {
                SourceTransactionId = source.Id,
                TargetTransactionId = target.Id,
                CorrelationType = CorrelationType.FUZZY_AMOUNT_DATE_COUNTERPARTY,
                ConfidenceScore = Math.Min(confidenceScore, 0.89m),
                MatchExplanation = $"Fuzzy match: amount {source.Amount} vs {target.Amount}, date diff {dateDiff:F1} days",
                MatchDetails = new Dictionary<string, object>
                {
                    ["sourceAmount"] = source.Amount,
                    ["targetAmount"] = target.Amount,
                    ["amountDiffPercent"] = amountDiff / maxAmount * 100,
                    ["dateDiffDays"] = dateDiff,
                    ["sourceCounterparty"] = source.CounterpartyName ?? "",
                    ["targetCounterparty"] = target.CounterpartyName ?? ""
                }
            };

            return true;
        }

        private double CalculateStringSimilarity(string s1, string s2)
        {
            if (string.IsNullOrEmpty(s1) || string.IsNullOrEmpty(s2))
                return 0;

            s1 = s1.ToUpperInvariant().Trim();
            s2 = s2.ToUpperInvariant().Trim();

            if (s1 == s2)
                return 1.0;

            if (s1.Contains(s2) || s2.Contains(s1))
                return 0.9;

            var distance = LevenshteinDistance(s1, s2);
            var maxLength = Math.Max(s1.Length, s2.Length);

            return 1.0 - ((double)distance / maxLength);
        }

        private int LevenshteinDistance(string s1, string s2)
        {
            var n = s1.Length;
            var m = s2.Length;
            var d = new int[n + 1, m + 1];

            if (n == 0) return m;
            if (m == 0) return n;

            for (var i = 0; i <= n; i++) d[i, 0] = i;
            for (var j = 0; j <= m; j++) d[0, j] = j;

            for (var i = 1; i <= n; i++)
            {
                for (var j = 1; j <= m; j++)
                {
                    var cost = s2[j - 1] == s1[i - 1] ? 0 : 1;
                    d[i, j] = Math.Min(
                        Math.Min(d[i - 1, j] + 1, d[i, j - 1] + 1),
                        d[i - 1, j - 1] + cost);
                }
            }

            return d[n, m];
        }
    }
}
