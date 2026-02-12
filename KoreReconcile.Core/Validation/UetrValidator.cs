using System.Text.RegularExpressions;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;

namespace KoreReconcile.Core.Validation
{
    /// <summary>
    /// UETR (Unique End-to-End Transaction Reference) validator and normalizer.
    /// Validates UUID format (36 chars: 8-4-4-4-12) and normalizes to lowercase.
    /// </summary>
    public interface IUetrValidator
    {
        UetrValidationResult Validate(string? uetr);
        string Normalize(string uetr);
        string GenerateUetr();
        bool IsValidFormat(string? uetr);
        bool IsTruncated(string? uetr);
        UetrComparisonResult Compare(string canonical, string observed);
    }

    public class UetrValidator : IUetrValidator
    {
        private readonly ILogger<UetrValidator> _logger;
        
        private static readonly Regex UuidRegex = new(
            @"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$",
            RegexOptions.Compiled);
        
        private static readonly Regex TruncatedUuidRegex = new(
            @"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{11}$",
            RegexOptions.Compiled);
        
        private static readonly Regex PartialUuidRegex = new(
            @"^[0-9a-fA-F-]{20,35}$",
            RegexOptions.Compiled);

        public UetrValidator(ILogger<UetrValidator> logger)
        {
            _logger = logger;
        }

        public UetrValidationResult Validate(string? uetr)
        {
            var result = new UetrValidationResult
            {
                OriginalValue = uetr,
                ValidatedAt = DateTime.UtcNow
            };

            if (string.IsNullOrWhiteSpace(uetr))
            {
                result.IsValid = false;
                result.ErrorCode = UetrErrorCode.Empty;
                result.ErrorMessage = "UETR cannot be null or empty";
                _logger.LogWarning("UETR validation failed: empty value");
                return result;
            }

            var trimmed = uetr.Trim();
            result.TrimmedValue = trimmed;

            if (trimmed.Length != 36)
            {
                if (trimmed.Length == 35)
                {
                    result.IsValid = false;
                    result.IsTruncated = true;
                    result.ErrorCode = UetrErrorCode.Truncated;
                    result.ErrorMessage = $"UETR is truncated (35 chars instead of 36): {trimmed}";
                    _logger.LogWarning("UETR validation failed: truncated UETR {Uetr}", trimmed);
                    return result;
                }

                result.IsValid = false;
                result.ErrorCode = UetrErrorCode.InvalidLength;
                result.ErrorMessage = $"UETR must be 36 characters, got {trimmed.Length}";
                _logger.LogWarning("UETR validation failed: invalid length {Length} for {Uetr}", trimmed.Length, trimmed);
                return result;
            }

            if (!UuidRegex.IsMatch(trimmed))
            {
                result.IsValid = false;
                result.ErrorCode = UetrErrorCode.InvalidFormat;
                result.ErrorMessage = $"UETR does not match UUID format (8-4-4-4-12): {trimmed}";
                _logger.LogWarning("UETR validation failed: invalid format {Uetr}", trimmed);
                return result;
            }

            result.IsValid = true;
            result.NormalizedValue = trimmed.ToLowerInvariant();
            result.ErrorCode = UetrErrorCode.None;
            _logger.LogDebug("UETR validation successful: {Uetr} -> {Normalized}", trimmed, result.NormalizedValue);
            return result;
        }

        public string Normalize(string uetr)
        {
            if (string.IsNullOrWhiteSpace(uetr))
            {
                throw new ArgumentException("UETR cannot be null or empty", nameof(uetr));
            }

            var trimmed = uetr.Trim();
            if (!UuidRegex.IsMatch(trimmed))
            {
                throw new ArgumentException($"UETR does not match UUID format: {trimmed}", nameof(uetr));
            }

            return trimmed.ToLowerInvariant();
        }

        public string GenerateUetr()
        {
            var uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString().ToLowerInvariant();
            _logger.LogDebug("Generated new UETR: {Uetr}", uetr);
            return uetr;
        }

        public bool IsValidFormat(string? uetr)
        {
            if (string.IsNullOrWhiteSpace(uetr))
            {
                return false;
            }

            return UuidRegex.IsMatch(uetr.Trim());
        }

        public bool IsTruncated(string? uetr)
        {
            if (string.IsNullOrWhiteSpace(uetr))
            {
                return false;
            }

            var trimmed = uetr.Trim();
            return trimmed.Length == 35 && TruncatedUuidRegex.IsMatch(trimmed);
        }

        public UetrComparisonResult Compare(string canonical, string observed)
        {
            var result = new UetrComparisonResult
            {
                CanonicalUetr = canonical,
                ObservedUetr = observed,
                ComparedAt = DateTime.UtcNow
            };

            var canonicalValidation = Validate(canonical);
            var observedValidation = Validate(observed);

            result.CanonicalIsValid = canonicalValidation.IsValid;
            result.ObservedIsValid = observedValidation.IsValid;

            if (!canonicalValidation.IsValid)
            {
                result.IsMatch = false;
                result.MismatchType = UetrMismatchType.CanonicalInvalid;
                result.MismatchDescription = $"Canonical UETR is invalid: {canonicalValidation.ErrorMessage}";
                return result;
            }

            if (!observedValidation.IsValid)
            {
                if (observedValidation.IsTruncated)
                {
                    result.IsMatch = false;
                    result.IsTruncatedMatch = CheckTruncatedMatch(canonicalValidation.NormalizedValue!, observed);
                    result.MismatchType = UetrMismatchType.ObservedTruncated;
                    result.MismatchDescription = $"Observed UETR is truncated (35 chars): {observed}";
                    return result;
                }

                result.IsMatch = false;
                result.MismatchType = UetrMismatchType.ObservedInvalid;
                result.MismatchDescription = $"Observed UETR is invalid: {observedValidation.ErrorMessage}";
                return result;
            }

            var normalizedCanonical = canonicalValidation.NormalizedValue!;
            var normalizedObserved = observedValidation.NormalizedValue!;

            if (normalizedCanonical == normalizedObserved)
            {
                result.IsMatch = true;
                result.MismatchType = UetrMismatchType.None;
                result.NormalizedCanonical = normalizedCanonical;
                result.NormalizedObserved = normalizedObserved;
                return result;
            }

            result.IsMatch = false;
            result.MismatchType = UetrMismatchType.ValueMismatch;
            result.MismatchDescription = $"UETR values do not match: canonical={normalizedCanonical}, observed={normalizedObserved}";
            result.NormalizedCanonical = normalizedCanonical;
            result.NormalizedObserved = normalizedObserved;
            return result;
        }

        private bool CheckTruncatedMatch(string canonical, string truncated)
        {
            if (string.IsNullOrEmpty(canonical) || string.IsNullOrEmpty(truncated))
            {
                return false;
            }

            var normalizedCanonical = canonical.ToLowerInvariant();
            var normalizedTruncated = truncated.Trim().ToLowerInvariant();

            if (normalizedTruncated.Length != 35)
            {
                return false;
            }

            return normalizedCanonical.StartsWith(normalizedTruncated);
        }
    }

    public class UetrValidationResult
    {
        public string? OriginalValue { get; set; }
        public string? TrimmedValue { get; set; }
        public string? NormalizedValue { get; set; }
        public bool IsValid { get; set; }
        public bool IsTruncated { get; set; }
        public UetrErrorCode ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public List<string> Errors { get; set; } = new();
        public DateTime ValidatedAt { get; set; }
    }

    public class UetrComparisonResult
    {
        public string? CanonicalUetr { get; set; }
        public string? ObservedUetr { get; set; }
        public string? NormalizedCanonical { get; set; }
        public string? NormalizedObserved { get; set; }
        public bool CanonicalIsValid { get; set; }
        public bool ObservedIsValid { get; set; }
        public bool IsMatch { get; set; }
        public bool IsTruncatedMatch { get; set; }
        public UetrMismatchType MismatchType { get; set; }
        public string? MismatchDescription { get; set; }
        public DateTime ComparedAt { get; set; }
    }

    public enum UetrErrorCode
    {
        None,
        Empty,
        InvalidLength,
        InvalidFormat,
        Truncated
    }

    public enum UetrMismatchType
    {
        None,
        CanonicalInvalid,
        ObservedInvalid,
        ObservedTruncated,
        ValueMismatch
    }
}
