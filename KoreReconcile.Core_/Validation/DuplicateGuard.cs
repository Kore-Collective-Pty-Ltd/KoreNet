using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Logging;

namespace KoreReconcile.Core.Validation
{
    /// <summary>
    /// Duplicate guard for transaction idempotency.
    /// Idempotency key: (UETR) + (Amount) + (Currency) + (ValueDate) + (BeneficiaryKey)
    /// </summary>
    public interface IDuplicateGuard
    {
        string GenerateIdempotencyKey(DuplicateCheckRequest request);
        DuplicateCheckResult CheckForDuplicate(DuplicateCheckRequest request, IEnumerable<ExistingTransaction> existingTransactions);
        bool IsExplicitReplacement(DuplicateCheckRequest request);
    }

    public class DuplicateGuard : IDuplicateGuard
    {
        private readonly ILogger<DuplicateGuard> _logger;
        private readonly IUetrValidator _uetrValidator;

        public DuplicateGuard(ILogger<DuplicateGuard> logger, IUetrValidator uetrValidator)
        {
            _logger = logger;
            _uetrValidator = uetrValidator;
        }

        public string GenerateIdempotencyKey(DuplicateCheckRequest request)
        {
            if (request == null)
            {
                throw new ArgumentNullException(nameof(request)); // Production: null guard
            }

            var uetrValidation = _uetrValidator.Validate(request.Uetr);
            var normalizedUetr = uetrValidation.IsValid 
                ? uetrValidation.NormalizedValue 
                : request.Uetr?.ToLowerInvariant() ?? string.Empty;

            var keyComponents = new[]
            {
                normalizedUetr,
                request.Amount.ToString("F2"),
                request.Currency?.ToUpperInvariant() ?? string.Empty,
                request.ValueDate.ToString("yyyy-MM-dd"),
                NormalizeBeneficiaryKey(request.BeneficiaryKey)
            };

            var combinedKey = string.Join("|", keyComponents);
            var hash = ComputeSha256Hash(combinedKey);

            _logger.LogDebug("Generated idempotency key for UETR {Uetr}: {Hash}", normalizedUetr, hash);
            return hash;
        }

        public DuplicateCheckResult CheckForDuplicate(DuplicateCheckRequest request, IEnumerable<ExistingTransaction> existingTransactions)
        {
            var result = new DuplicateCheckResult
            {
                CheckedAt = DateTime.UtcNow,
                RequestUetr = request.Uetr,
                RequestAmount = request.Amount,
                RequestCurrency = request.Currency,
                RequestValueDate = request.ValueDate,
                RequestBeneficiaryKey = request.BeneficiaryKey
            };

            var idempotencyKey = GenerateIdempotencyKey(request);
            result.IdempotencyKey = idempotencyKey;

            if (existingTransactions == null || !existingTransactions.Any())
            {
                result.IsDuplicate = false;
                result.DuplicateType = DuplicateType.None;
                _logger.LogDebug("No existing transactions to check against for UETR {Uetr}", request.Uetr);
                return result;
            }

            var matches = new List<DuplicateMatch>();

            foreach (var existing in existingTransactions)
            {
                var existingKey = GenerateIdempotencyKeyFromExisting(existing);
                
                if (existingKey == idempotencyKey)
                {
                    var match = new DuplicateMatch
                    {
                        ExistingTransactionId = existing.TransactionId,
                        ExistingUetr = existing.Uetr,
                        ExistingAmount = existing.Amount,
                        ExistingCurrency = existing.Currency,
                        ExistingValueDate = existing.ValueDate,
                        ExistingBeneficiaryKey = existing.BeneficiaryKey,
                        ExistingState = existing.State,
                        ExistingCreatedAt = existing.CreatedAt,
                        MatchType = DetermineMatchType(request, existing)
                    };
                    matches.Add(match);
                }
            }

            if (matches.Count == 0)
            {
                result.IsDuplicate = false;
                result.DuplicateType = DuplicateType.None;
                _logger.LogDebug("No duplicates found for UETR {Uetr}", request.Uetr);
                return result;
            }

            result.IsDuplicate = true;
            result.Matches = matches;
            result.DuplicateType = DetermineDuplicateType(matches);

            if (IsExplicitReplacement(request))
            {
                result.IsAllowedReplacement = true;
                result.ReplacementReason = request.ReplacementReason;
                result.PriorUetrReference = request.PriorUetrReference;
                _logger.LogInformation("Duplicate detected for UETR {Uetr} but marked as explicit replacement. Prior UETR: {PriorUetr}, Reason: {Reason}",
                    request.Uetr, request.PriorUetrReference, request.ReplacementReason);
            }
            else
            {
                result.IsAllowedReplacement = false;
                _logger.LogWarning("Potential duplicate detected for UETR {Uetr}. Found {Count} matching transactions",
                    request.Uetr, matches.Count);
            }

            return result;
        }

        public bool IsExplicitReplacement(DuplicateCheckRequest request)
        {
            return request.IsReplacement &&
                   !string.IsNullOrWhiteSpace(request.ReplacementReason) &&
                   !string.IsNullOrWhiteSpace(request.PriorUetrReference);
        }

        private string GenerateIdempotencyKeyFromExisting(ExistingTransaction existing)
        {
            var request = new DuplicateCheckRequest
            {
                Uetr = existing.Uetr,
                Amount = existing.Amount,
                Currency = existing.Currency,
                ValueDate = existing.ValueDate,
                BeneficiaryKey = existing.BeneficiaryKey
            };
            return GenerateIdempotencyKey(request);
        }

        private static string NormalizeBeneficiaryKey(string? beneficiaryKey)
        {
            if (string.IsNullOrWhiteSpace(beneficiaryKey))
            {
                return string.Empty; // Production: empty string return
            }

            return beneficiaryKey
                .Trim()
                .ToUpperInvariant()
                .Replace(" ", "")
                .Replace("-", "")
                .Replace("_", "");
        }

        private static string ComputeSha256Hash(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }

        private static DuplicateMatchType DetermineMatchType(DuplicateCheckRequest request, ExistingTransaction existing)
        {
            var uetrMatch = string.Equals(
                request.Uetr?.ToLowerInvariant(),
                existing.Uetr?.ToLowerInvariant(),
                StringComparison.Ordinal);

            if (uetrMatch)
            {
                return DuplicateMatchType.ExactUetrMatch;
            }

            return DuplicateMatchType.IdempotencyKeyMatch;
        }

        private static DuplicateType DetermineDuplicateType(List<DuplicateMatch> matches)
        {
            if (matches.Any(m => m.MatchType == DuplicateMatchType.ExactUetrMatch))
            {
                return DuplicateType.ExactDuplicate;
            }

            return DuplicateType.PotentialDuplicate;
        }
    }

    public class DuplicateCheckRequest
    {
        public string? Uetr { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public DateTime ValueDate { get; set; }
        public string? BeneficiaryKey { get; set; }
        public bool IsReplacement { get; set; }
        public string? ReplacementReason { get; set; }
        public string? PriorUetrReference { get; set; }
    }

    public class ExistingTransaction
    {
        public long TransactionId { get; set; }
        public string? Uetr { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public DateTime ValueDate { get; set; }
        public string? BeneficiaryKey { get; set; }
        public string? State { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class DuplicateCheckResult
    {
        public DateTime CheckedAt { get; set; }
        public string? RequestUetr { get; set; }
        public decimal RequestAmount { get; set; }
        public string? RequestCurrency { get; set; }
        public DateTime RequestValueDate { get; set; }
        public string? RequestBeneficiaryKey { get; set; }
        public string? IdempotencyKey { get; set; }
        public bool IsDuplicate { get; set; }
        public DuplicateType DuplicateType { get; set; }
        public bool IsAllowedReplacement { get; set; }
        public string? ReplacementReason { get; set; }
        public string? PriorUetrReference { get; set; }
        public List<DuplicateMatch> Matches { get; set; } = new();
    }

    public class DuplicateMatch
    {
        public long ExistingTransactionId { get; set; }
        public string? ExistingUetr { get; set; }
        public decimal ExistingAmount { get; set; }
        public string? ExistingCurrency { get; set; }
        public DateTime ExistingValueDate { get; set; }
        public string? ExistingBeneficiaryKey { get; set; }
        public string? ExistingState { get; set; }
        public DateTime ExistingCreatedAt { get; set; }
        public DuplicateMatchType MatchType { get; set; }
    }

    public enum DuplicateType
    {
        None,
        ExactDuplicate,
        PotentialDuplicate
    }

    public enum DuplicateMatchType
    {
        ExactUetrMatch,
        IdempotencyKeyMatch
    }
}
