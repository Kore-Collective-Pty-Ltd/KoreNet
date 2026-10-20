using System.Text.Json;
using Microsoft.Extensions.Logging;
using RailSync.Module.Entities;
using System.Security.Cryptography;

namespace RailSync.Module.Matching
{
    /// <summary>
    /// Matching Engine - The "brain" of Rail Sync.
    /// Implements hierarchical matching with 4 tiers and confidence scoring.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    public interface IMatchingEngine
    {
        /// <summary>Attempt to match an external event to a canonical payment</summary>
        Task<MatchResult> MatchEventAsync(
            ExternalEventEntity externalEvent,
            IEnumerable<CanonicalPaymentEntity> candidates,
            MatchingContext context,
            CancellationToken cancellationToken = default);

        /// <summary>Find candidate payments for an external event</summary>
        Task<List<MatchCandidate>> FindCandidatesAsync(
            ExternalEventEntity externalEvent,
            CancellationToken cancellationToken = default);

        /// <summary>Validate amount variance against tolerance rules</summary>
        VarianceResult ValidateAmountVariance(
            decimal expectedAmount,
            decimal actualAmount,
            string currency,
            string corridor,
            string? feeModel);

        /// <summary>Create a manual match with audit trail</summary>
        Task<ArtifactLinkEntity> CreateManualMatchAsync(
            Guid externalEventId,
            Guid paymentId,
            string reason,
            string matchedBy,
            CancellationToken cancellationToken = default);
    }

    /// <summary>Result of a matching attempt</summary>
    public class MatchResult
    {
        public bool IsMatched { get; set; }
        public MatchCandidate? BestMatch { get; set; }
        public List<MatchCandidate> AllCandidates { get; set; } = new();
        public int MatchingTier { get; set; }
        public string MatchStrength { get; set; } = MatchStrengthLevel.WEAK;
        public decimal ConfidenceScore { get; set; }
        public string MatchReason { get; set; } = string.Empty;
        public List<string> MatchedFields { get; set; } = new();
        public VarianceResult? AmountVariance { get; set; }
        public bool RequiresManualReview { get; set; }
        public string? ManualReviewReason { get; set; }
    }

    /// <summary>A candidate payment for matching</summary>
    public class MatchCandidate
    {
        public CanonicalPaymentEntity Payment { get; set; } = null!;
        public int MatchingTier { get; set; }
        public string MatchStrength { get; set; } = MatchStrengthLevel.WEAK;
        public decimal ConfidenceScore { get; set; }
        public string MatchReason { get; set; } = string.Empty;
        public List<string> MatchedFields { get; set; } = new();
        public VarianceResult? AmountVariance { get; set; }
    }

    /// <summary>Context for matching operations</summary>
    public class MatchingContext
    {
        public string Corridor { get; set; } = string.Empty;
        public VarianceToleranceConfig? ToleranceConfig { get; set; }
        public bool AllowFuzzyMatching { get; set; } = true;
        public TimeSpan DateWindowTolerance { get; set; } = TimeSpan.FromDays(3);
        public Guid? CorrelationId { get; set; }
    }

    /// <summary>Result of amount variance validation</summary>
    public class VarianceResult
    {
        public decimal ExpectedAmount { get; set; }
        public decimal ActualAmount { get; set; }
        public decimal Variance { get; set; }
        public decimal VariancePercentage { get; set; }
        public bool WithinTolerance { get; set; }
        public string? Explanation { get; set; }
        public string? VarianceType { get; set; }
    }

    /// <summary>Variance tolerance configuration</summary>
    public class VarianceToleranceConfig
    {
        public decimal AbsoluteTolerance { get; set; } = 0.01m;
        public decimal PercentageTolerance { get; set; } = 0.001m; // 0.1%
        public Dictionary<string, decimal> CorridorTolerances { get; set; } = new();
        public Dictionary<string, decimal> FeeModelTolerances { get; set; } = new();
    }

    /// <summary>Implementation of IMatchingEngine</summary>
    public class MatchingEngine : IMatchingEngine
    {
        private readonly IPaymentRepository _paymentRepository;
        private readonly IArtifactLinkRepository _artifactLinkRepository;
        private readonly ILogger<MatchingEngine> _logger;
        private readonly VarianceToleranceConfig _defaultToleranceConfig;

        public MatchingEngine(
            IPaymentRepository paymentRepository,
            IArtifactLinkRepository artifactLinkRepository,
            ILogger<MatchingEngine> logger)
        {
            _paymentRepository = paymentRepository;
            _artifactLinkRepository = artifactLinkRepository;
            _logger = logger;
            _defaultToleranceConfig = new VarianceToleranceConfig
            {
                AbsoluteTolerance = 0.01m,
                PercentageTolerance = 0.005m, // 0.5%
                CorridorTolerances = new Dictionary<string, decimal>
                {
                    ["USD->ZAR"] = 0.02m,
                    ["EUR->ZAR"] = 0.02m,
                    ["GBP->ZAR"] = 0.02m,
                    ["USD->EUR"] = 0.01m,
                    ["EUR->USD"] = 0.01m
                },
                FeeModelTolerances = new Dictionary<string, decimal>
                {
                    ["OUR"] = 0.03m,
                    ["SHA"] = 0.02m,
                    ["BEN"] = 0.05m
                }
            };
        }

        public async Task<MatchResult> MatchEventAsync(
            ExternalEventEntity externalEvent,
            IEnumerable<CanonicalPaymentEntity> candidates,
            MatchingContext context,
            CancellationToken cancellationToken = default)
        {
            var result = new MatchResult();
            var candidateList = candidates.ToList();

            if (!candidateList.Any())
            {
                _logger.LogDebug("No candidates provided for matching event {EventId}", externalEvent.Id);
                result.RequiresManualReview = true;
                result.ManualReviewReason = "No candidate payments found";
                return result;
            }

            // Tier 1: Strong match on UETR/end-to-end ID/rail tx ref
            var tier1Match = TryTier1Match(externalEvent, candidateList);
            if (tier1Match != null)
            {
                result.IsMatched = true;
                result.BestMatch = tier1Match;
                result.MatchingTier = MatchingTier.TIER_1_EXACT;
                result.MatchStrength = MatchStrengthLevel.STRONG;
                result.ConfidenceScore = tier1Match.ConfidenceScore;
                result.MatchReason = tier1Match.MatchReason;
                result.MatchedFields = tier1Match.MatchedFields;
                result.AllCandidates.Add(tier1Match);

                _logger.LogInformation(
                    "Tier 1 match found for event {EventId} to payment {PaymentId} with confidence {Confidence}",
                    externalEvent.Id,
                    tier1Match.Payment.Id,
                    tier1Match.ConfidenceScore);

                return result;
            }

            // Tier 2: Medium match on identifiers + amount + currency + date + account
            var tier2Matches = TryTier2Match(externalEvent, candidateList, context);
            if (tier2Matches.Any())
            {
                var bestTier2 = tier2Matches.OrderByDescending(m => m.ConfidenceScore).First();

                if (bestTier2.ConfidenceScore >= 0.85m && tier2Matches.Count == 1)
                {
                    result.IsMatched = true;
                    result.BestMatch = bestTier2;
                    result.MatchingTier = MatchingTier.TIER_2_COMPOSITE;
                    result.MatchStrength = MatchStrengthLevel.MEDIUM;
                    result.ConfidenceScore = bestTier2.ConfidenceScore;
                    result.MatchReason = bestTier2.MatchReason;
                    result.MatchedFields = bestTier2.MatchedFields;
                    result.AmountVariance = bestTier2.AmountVariance;
                    result.AllCandidates.AddRange(tier2Matches);

                    _logger.LogInformation(
                        "Tier 2 match found for event {EventId} to payment {PaymentId} with confidence {Confidence}",
                        externalEvent.Id,
                        bestTier2.Payment.Id,
                        bestTier2.ConfidenceScore);

                    return result;
                }

                result.AllCandidates.AddRange(tier2Matches);
            }

            // Tier 3: Weak match with fuzzy tolerances
            if (context.AllowFuzzyMatching)
            {
                var tier3Matches = TryTier3Match(externalEvent, candidateList, context);
                if (tier3Matches.Any())
                {
                    var bestTier3 = tier3Matches.OrderByDescending(m => m.ConfidenceScore).First();

                    if (bestTier3.ConfidenceScore >= 0.70m && tier3Matches.Count == 1)
                    {
                        result.IsMatched = true;
                        result.BestMatch = bestTier3;
                        result.MatchingTier = MatchingTier.TIER_3_FUZZY;
                        result.MatchStrength = MatchStrengthLevel.WEAK;
                        result.ConfidenceScore = bestTier3.ConfidenceScore;
                        result.MatchReason = bestTier3.MatchReason;
                        result.MatchedFields = bestTier3.MatchedFields;
                        result.AmountVariance = bestTier3.AmountVariance;
                        result.AllCandidates.AddRange(tier3Matches);

                        _logger.LogInformation(
                            "Tier 3 fuzzy match found for event {EventId} to payment {PaymentId} with confidence {Confidence}",
                            externalEvent.Id,
                            bestTier3.Payment.Id,
                            bestTier3.ConfidenceScore);

                        return result;
                    }

                    result.AllCandidates.AddRange(tier3Matches);
                }
            }

            // Tier 4: Manual review required
            result.RequiresManualReview = true;
            result.MatchingTier = MatchingTier.TIER_4_MANUAL;
            result.ManualReviewReason = result.AllCandidates.Any()
                ? $"Multiple ambiguous candidates found ({result.AllCandidates.Count})"
                : "No matching candidates found";

            _logger.LogWarning(
                "Manual review required for event {EventId}: {Reason}",
                externalEvent.Id,
                result.ManualReviewReason);

            return result;
        }

        private MatchCandidate? TryTier1Match(
            ExternalEventEntity externalEvent,
            List<CanonicalPaymentEntity> candidates)
        {
            // Match on UETR (exact match, no hyphens per KoreNet requirements)
            if (externalEvent.Uetr.HasValue)
            {
                var externalUetr = externalEvent.Uetr.Value.ToString("N");
                var uetrMatch = candidates.FirstOrDefault(p =>
                    p.Uetr != null && p.Uetr.Replace("-", "").Equals(externalUetr, StringComparison.OrdinalIgnoreCase));

                if (uetrMatch != null)
                {
                    return new MatchCandidate
                    {
                        Payment = uetrMatch,
                        MatchingTier = MatchingTier.TIER_1_EXACT,
                        MatchStrength = MatchStrengthLevel.STRONG,
                        ConfidenceScore = 0.99m,
                        MatchReason = "Exact UETR match",
                        MatchedFields = new List<string> { "UETR" }
                    };
                }
            }

            // Match on transaction reference
            if (!string.IsNullOrEmpty(externalEvent.TransactionReference))
            {
                var refMatch = candidates.FirstOrDefault(p =>
                    !string.IsNullOrEmpty(p.Trn) &&
                    p.Trn.Equals(externalEvent.TransactionReference, StringComparison.OrdinalIgnoreCase));

                if (refMatch != null)
                {
                    return new MatchCandidate
                    {
                        Payment = refMatch,
                        MatchingTier = MatchingTier.TIER_1_EXACT,
                        MatchStrength = MatchStrengthLevel.STRONG,
                        ConfidenceScore = 0.98m,
                        MatchReason = "Exact transaction reference match",
                        MatchedFields = new List<string> { "TRN" }
                    };
                }

                // Also check rail reference
                var railRefMatch = candidates.FirstOrDefault(p =>
                    !string.IsNullOrEmpty(p.RailReference) &&
                    p.RailReference.Equals(externalEvent.TransactionReference, StringComparison.OrdinalIgnoreCase));

                if (railRefMatch != null)
                {
                    return new MatchCandidate
                    {
                        Payment = railRefMatch,
                        MatchingTier = MatchingTier.TIER_1_EXACT,
                        MatchStrength = MatchStrengthLevel.STRONG,
                        ConfidenceScore = 0.97m,
                        MatchReason = "Exact rail reference match",
                        MatchedFields = new List<string> { "RailReference" }
                    };
                }
            }

            return null;
        }

        private List<MatchCandidate> TryTier2Match(
            ExternalEventEntity externalEvent,
            List<CanonicalPaymentEntity> candidates,
            MatchingContext context)
        {
            var matches = new List<MatchCandidate>();
            var toleranceConfig = context.ToleranceConfig ?? _defaultToleranceConfig;

            foreach (var payment in candidates)
            {
                var matchedFields = new List<string>();
                decimal score = 0m;

                // Currency match (required)
                if (string.IsNullOrEmpty(externalEvent.Currency) ||
                    !externalEvent.Currency.Equals(payment.Currency, StringComparison.OrdinalIgnoreCase))
                {
                    continue;
                }
                matchedFields.Add("Currency");
                score += 0.15m;

                // Amount match with variance
                if (externalEvent.Amount.HasValue)
                {
                    var variance = ValidateAmountVariance(
                        payment.ExpectedNetAmount,
                        externalEvent.Amount.Value,
                        payment.Currency,
                        context.Corridor,
                        payment.FeeModel);

                    if (!variance.WithinTolerance)
                    {
                        continue;
                    }
                    matchedFields.Add("Amount");
                    score += variance.VariancePercentage < 0.001m ? 0.25m : 0.20m;
                }

                // Date window match
                if (externalEvent.ValueDate.HasValue && payment.ValueDateExpected.HasValue)
                {
                    var dateDiff = Math.Abs((externalEvent.ValueDate.Value - payment.ValueDateExpected.Value).TotalDays);
                    if (dateDiff <= context.DateWindowTolerance.TotalDays)
                    {
                        matchedFields.Add("ValueDate");
                        score += dateDiff < 1 ? 0.20m : 0.15m;
                    }
                }

                // BIC/identifier match
                if (!string.IsNullOrEmpty(externalEvent.SenderBic) &&
                    !string.IsNullOrEmpty(payment.PayerBic) &&
                    externalEvent.SenderBic.StartsWith(payment.PayerBic.Substring(0, Math.Min(8, payment.PayerBic.Length)), StringComparison.OrdinalIgnoreCase))
                {
                    matchedFields.Add("SenderBIC");
                    score += 0.15m;
                }

                if (!string.IsNullOrEmpty(externalEvent.ReceiverBic) &&
                    !string.IsNullOrEmpty(payment.PayeeBic) &&
                    externalEvent.ReceiverBic.StartsWith(payment.PayeeBic.Substring(0, Math.Min(8, payment.PayeeBic.Length)), StringComparison.OrdinalIgnoreCase))
                {
                    matchedFields.Add("ReceiverBIC");
                    score += 0.15m;
                }

                // Account match
                if (!string.IsNullOrEmpty(externalEvent.AccountNumber))
                {
                    if (externalEvent.AccountNumber.Equals(payment.ReceivingAccount, StringComparison.OrdinalIgnoreCase) ||
                        externalEvent.AccountNumber.Equals(payment.SendingAccount, StringComparison.OrdinalIgnoreCase))
                    {
                        matchedFields.Add("Account");
                        score += 0.10m;
                    }
                }

                if (matchedFields.Count >= 3 && score >= 0.50m)
                {
                    var varianceResult = externalEvent.Amount.HasValue
                        ? ValidateAmountVariance(payment.ExpectedNetAmount, externalEvent.Amount.Value, payment.Currency, context.Corridor, payment.FeeModel)
                        : null;

                    matches.Add(new MatchCandidate
                    {
                        Payment = payment,
                        MatchingTier = MatchingTier.TIER_2_COMPOSITE,
                        MatchStrength = MatchStrengthLevel.MEDIUM,
                        ConfidenceScore = Math.Min(score, 0.95m),
                        MatchReason = $"Composite match on {string.Join(", ", matchedFields)}",
                        MatchedFields = matchedFields,
                        AmountVariance = varianceResult
                    });
                }
            }

            return matches;
        }

        private List<MatchCandidate> TryTier3Match(
            ExternalEventEntity externalEvent,
            List<CanonicalPaymentEntity> candidates,
            MatchingContext context)
        {
            var matches = new List<MatchCandidate>();

            foreach (var payment in candidates)
            {
                var matchedFields = new List<string>();
                decimal score = 0m;

                // Fuzzy currency match
                if (!string.IsNullOrEmpty(externalEvent.Currency) &&
                    externalEvent.Currency.Equals(payment.Currency, StringComparison.OrdinalIgnoreCase))
                {
                    matchedFields.Add("Currency");
                    score += 0.10m;
                }

                // Fuzzy amount match with wider tolerance
                if (externalEvent.Amount.HasValue)
                {
                    var amountDiff = Math.Abs(payment.ExpectedNetAmount - externalEvent.Amount.Value);
                    var percentDiff = payment.ExpectedNetAmount > 0
                        ? amountDiff / payment.ExpectedNetAmount
                        : 1m;

                    if (percentDiff <= 0.10m) // 10% tolerance for fuzzy
                    {
                        matchedFields.Add("Amount (fuzzy)");
                        score += 0.20m - (percentDiff * 0.5m);
                    }
                }

                // Fuzzy date match with wider window
                if (externalEvent.ValueDate.HasValue && payment.ValueDateExpected.HasValue)
                {
                    var dateDiff = Math.Abs((externalEvent.ValueDate.Value - payment.ValueDateExpected.Value).TotalDays);
                    if (dateDiff <= 7) // 7 day window for fuzzy
                    {
                        matchedFields.Add("ValueDate (fuzzy)");
                        score += 0.15m - (decimal)(dateDiff * 0.02);
                    }
                }

                // Corridor match
                if (!string.IsNullOrEmpty(context.Corridor) &&
                    context.Corridor.Equals(payment.Corridor, StringComparison.OrdinalIgnoreCase))
                {
                    matchedFields.Add("Corridor");
                    score += 0.15m;
                }

                // Partial BIC match (first 4 characters)
                if (!string.IsNullOrEmpty(externalEvent.SenderBic) && externalEvent.SenderBic.Length >= 4 &&
                    !string.IsNullOrEmpty(payment.PayerBic) && payment.PayerBic.Length >= 4 &&
                    externalEvent.SenderBic.Substring(0, 4).Equals(payment.PayerBic.Substring(0, 4), StringComparison.OrdinalIgnoreCase))
                {
                    matchedFields.Add("SenderBIC (partial)");
                    score += 0.10m;
                }

                if (matchedFields.Count >= 2 && score >= 0.35m)
                {
                    var varianceResult = externalEvent.Amount.HasValue
                        ? ValidateAmountVariance(payment.ExpectedNetAmount, externalEvent.Amount.Value, payment.Currency, context.Corridor, payment.FeeModel)
                        : null;

                    matches.Add(new MatchCandidate
                    {
                        Payment = payment,
                        MatchingTier = MatchingTier.TIER_3_FUZZY,
                        MatchStrength = MatchStrengthLevel.WEAK,
                        ConfidenceScore = Math.Min(score, 0.75m),
                        MatchReason = $"Fuzzy match on {string.Join(", ", matchedFields)}",
                        MatchedFields = matchedFields,
                        AmountVariance = varianceResult
                    });
                }
            }

            return matches;
        }

        public async Task<List<MatchCandidate>> FindCandidatesAsync(
            ExternalEventEntity externalEvent,
            CancellationToken cancellationToken = default)
        {
            var candidates = await _paymentRepository.FindCandidatesForMatchingAsync(
                externalEvent.Currency,
                externalEvent.Amount,
                externalEvent.ValueDate,
                externalEvent.SenderBic,
                externalEvent.ReceiverBic,
                cancellationToken);

            var context = new MatchingContext
            {
                AllowFuzzyMatching = true,
                DateWindowTolerance = TimeSpan.FromDays(5)
            };

            var result = await MatchEventAsync(externalEvent, candidates, context, cancellationToken);
            return result.AllCandidates;
        }

        public VarianceResult ValidateAmountVariance(
            decimal expectedAmount,
            decimal actualAmount,
            string currency,
            string corridor,
            string? feeModel)
        {
            var variance = actualAmount - expectedAmount;
            var variancePercentage = expectedAmount > 0
                ? Math.Abs(variance) / expectedAmount
                : (variance == 0 ? 0 : 1);

            var tolerance = _defaultToleranceConfig.PercentageTolerance;

            // Apply corridor-specific tolerance
            if (!string.IsNullOrEmpty(corridor) &&
                _defaultToleranceConfig.CorridorTolerances.TryGetValue(corridor, out var corridorTolerance))
            {
                tolerance = Math.Max(tolerance, corridorTolerance);
            }

            // Apply fee model tolerance
            if (!string.IsNullOrEmpty(feeModel) &&
                _defaultToleranceConfig.FeeModelTolerances.TryGetValue(feeModel, out var feeModelTolerance))
            {
                tolerance = Math.Max(tolerance, feeModelTolerance);
            }

            var withinTolerance = variancePercentage <= tolerance ||
                                  Math.Abs(variance) <= _defaultToleranceConfig.AbsoluteTolerance;

            string? explanation = null;
            string? varianceType = null;

            if (!withinTolerance)
            {
                varianceType = variance > 0 ? "OVERPAYMENT" : "UNDERPAYMENT";
                explanation = $"Variance of {variance:F4} {currency} ({variancePercentage:P2}) exceeds tolerance of {tolerance:P2}";
            }
            else if (variance != 0)
            {
                varianceType = variance > 0 ? "MINOR_OVERPAYMENT" : "MINOR_UNDERPAYMENT";
                explanation = $"Variance of {variance:F4} {currency} within tolerance (likely fees or FX)";
            }

            return new VarianceResult
            {
                ExpectedAmount = expectedAmount,
                ActualAmount = actualAmount,
                Variance = variance,
                VariancePercentage = variancePercentage,
                WithinTolerance = withinTolerance,
                Explanation = explanation,
                VarianceType = varianceType
            };
        }

        public async Task<ArtifactLinkEntity> CreateManualMatchAsync(
            Guid externalEventId,
            Guid paymentId,
            string reason,
            string matchedBy,
            CancellationToken cancellationToken = default)
        {
            var now = DateTime.UtcNow;
            var link = new ArtifactLinkEntity
            {
                Id = Guid.NewGuid(),
                PaymentId = paymentId,
                ExternalEventId = externalEventId,
                MatchStrength = MatchStrengthLevel.MANUAL,
                MatchReason = reason,
                ConfidenceScore = 1.0m,
                MatchingTier = MatchingTier.TIER_4_MANUAL,
                IsManual = true,
                ManualLinkedBy = matchedBy,
                ManualLinkReason = reason,
                Verified = true,
                VerifiedAt = now,
                VerifiedBy = matchedBy,
                CreatedAt = now
            };

            await _artifactLinkRepository.AddAsync(link, cancellationToken);

            _logger.LogInformation(
                "Manual match created: Event {EventId} -> Payment {PaymentId} by {MatchedBy}",
                externalEventId,
                paymentId,
                matchedBy);

            return link;
        }
    }

    /// <summary>Repository interface for CanonicalPaymentEntity</summary>
    public interface IPaymentRepository
    {
        Task<CanonicalPaymentEntity?> GetByIdAsync(Guid id, CancellationToken cancellationToken = default);
        Task<CanonicalPaymentEntity?> GetByKoreIdAsync(string koreId, CancellationToken cancellationToken = default);
        Task<CanonicalPaymentEntity?> GetByUetrAsync(Guid uetr, CancellationToken cancellationToken = default);
        Task<List<CanonicalPaymentEntity>> FindCandidatesForMatchingAsync(
            string? currency,
            decimal? amount,
            DateTime? valueDate,
            string? senderBic,
            string? receiverBic,
            CancellationToken cancellationToken = default);
        Task AddAsync(CanonicalPaymentEntity entity, CancellationToken cancellationToken = default);
        Task UpdateAsync(CanonicalPaymentEntity entity, CancellationToken cancellationToken = default);
    }

    /// <summary>Repository interface for ArtifactLinkEntity</summary>
    public interface IArtifactLinkRepository
    {
        Task<ArtifactLinkEntity?> GetByIdAsync(Guid id, CancellationToken cancellationToken = default);
        Task<List<ArtifactLinkEntity>> GetByPaymentIdAsync(Guid paymentId, CancellationToken cancellationToken = default);
        Task<List<ArtifactLinkEntity>> GetByExternalEventIdAsync(Guid externalEventId, CancellationToken cancellationToken = default);
        Task AddAsync(ArtifactLinkEntity entity, CancellationToken cancellationToken = default);
        Task UpdateAsync(ArtifactLinkEntity entity, CancellationToken cancellationToken = default);
    }
}
