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

        // 32-char continuous hex — the dashless UETR form the ledger and
        // payment packs carry. Equivalent to the dashed UUID form.
        private static readonly Regex HexUetrRegex = new(
            @"^[0-9a-fA-F]{32}$",
            RegexOptions.Compiled);

        private const string UrnUuidPrefix = "urn:uuid:";

        private static readonly Regex TruncatedUuidRegex = new(
            @"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{11}$",
            RegexOptions.Compiled);

        private static readonly Regex PartialUuidRegex = new(
            @"^[0-9a-fA-F-]{20,35}$",
            RegexOptions.Compiled);

        /// <summary>
        /// Strips the urn:uuid: wrapper (case-insensitive) and converts the
        /// 32-hex dashless form into the canonical dashed representation.
        /// Returns null when the value cannot be canonicalized.
        /// </summary>
        private static string? Canonicalize(string trimmed)
        {
            var v = trimmed;
            if (v.StartsWith(UrnUuidPrefix, StringComparison.OrdinalIgnoreCase))
            {
                v = v.Substring(UrnUuidPrefix.Length).Trim();
            }

            if (HexUetrRegex.IsMatch(v))
            {
                v = $"{v.Substring(0, 8)}-{v.Substring(8, 4)}-{v.Substring(12, 4)}-{v.Substring(16, 4)}-{v.Substring(20, 12)}";
            }

            return UuidRegex.IsMatch(v) ? v.ToLowerInvariant() : null;
        }

        /// <summary>
        /// Canonical comparison key for a UETR: strips the urn:uuid: envelope and
        /// dashes, lowercases. Equivalent representations (dashed UUID, 32-hex,
        /// urn:uuid:) map to one key. Non-UUID identifiers (e.g. KORE-INT-UETR-*)
        /// fall through to lowercase-raw matching.
        /// </summary>
        public static string? CanonicalKey(string? raw)
        {
            if (string.IsNullOrWhiteSpace(raw)) return null;
            var v = raw.Trim();
            if (v.StartsWith(UrnUuidPrefix, StringComparison.OrdinalIgnoreCase))
                v = v.Substring(UrnUuidPrefix.Length).Trim();
            var hex = v.Replace("-", "");
            return hex.Length == 32 ? hex.ToLowerInvariant() : v.ToLowerInvariant();
        }

        /// <summary>
        /// All persisted spellings a supplied UETR may take in the ledger, for
        /// SQL-translatable matching (stored Uetr values are dashless hex,
        /// dashed UUID, urn:uuid: wrapped, or internal identifiers).
        /// </summary>
        public static List<string> MatchForms(string? raw)
        {
            var forms = new List<string>();
            if (string.IsNullOrWhiteSpace(raw)) return forms;
            var v = raw.Trim();
            forms.Add(v);
            forms.Add(v.ToLowerInvariant());
            if (v.StartsWith(UrnUuidPrefix, StringComparison.OrdinalIgnoreCase))
            {
                v = v.Substring(UrnUuidPrefix.Length).Trim();
                forms.Add(v);
                forms.Add(v.ToLowerInvariant());
            }
            var hex = v.Replace("-", "");
            if (hex.Length == 32)
            {
                forms.Add(hex);
                forms.Add(hex.ToLowerInvariant());
                forms.Add(hex.ToUpperInvariant());
                var dashed = $"{hex.Substring(0, 8)}-{hex.Substring(8, 4)}-{hex.Substring(12, 4)}-{hex.Substring(16, 4)}-{hex.Substring(20)}";
                forms.Add(dashed);
                forms.Add(dashed.ToLowerInvariant());
            }
            return forms.Distinct().ToList();
        }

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

            var canonical = Canonicalize(trimmed);
            if (canonical is not null)
            {
                result.IsValid = true;
                result.NormalizedValue = canonical;
                result.ErrorCode = UetrErrorCode.None;
                _logger.LogDebug("UETR validation successful: {Uetr} -> {Normalized}", trimmed, result.NormalizedValue);
                return result;
            }

            // Unwrap urn:uuid: before the length checks so the observed length
            // is that of the UETR itself, not the envelope.
            var bare = trimmed.StartsWith(UrnUuidPrefix, StringComparison.OrdinalIgnoreCase)
                ? trimmed.Substring(UrnUuidPrefix.Length).Trim()
                : trimmed;

            if (bare.Length == 35 && TruncatedUuidRegex.IsMatch(bare))
            {
                result.IsValid = false;
                result.IsTruncated = true;
                result.ErrorCode = UetrErrorCode.Truncated;
                result.ErrorMessage = $"UETR is truncated (35 chars instead of 36): {trimmed}";
                _logger.LogWarning("UETR validation failed: truncated UETR {Uetr}", trimmed);
                return result;
            }

            if (bare.Length == 36 || bare.Length == 32)
            {
                result.IsValid = false;
                result.ErrorCode = UetrErrorCode.InvalidFormat;
                result.ErrorMessage = $"UETR does not match UUID format (8-4-4-4-12 or 32-hex): {trimmed}";
                _logger.LogWarning("UETR validation failed: invalid format {Uetr}", trimmed);
                return result;
            }

            result.IsValid = false;
            result.ErrorCode = UetrErrorCode.InvalidLength;
            result.ErrorMessage = $"UETR must be a 36-char UUID or 32-hex value, got {bare.Length} characters";
            _logger.LogWarning("UETR validation failed: invalid length {Length} for {Uetr}", bare.Length, trimmed);
            return result;
        }

        public string Normalize(string uetr)
        {
            if (string.IsNullOrWhiteSpace(uetr))
            {
                throw new ArgumentException("UETR cannot be null or empty", nameof(uetr));
            }

            var canonical = Canonicalize(uetr.Trim());
            if (canonical is null)
            {
                throw new ArgumentException($"UETR does not match UUID format: {uetr.Trim()}", nameof(uetr));
            }

            return canonical;
        }

        public string GenerateUetr()
        {
            var uetr = Guid.NewGuid().ToString().ToLowerInvariant();
            _logger.LogDebug("Generated new UETR: {Uetr}", uetr);
            return uetr;
        }

        public bool IsValidFormat(string? uetr)
        {
            if (string.IsNullOrWhiteSpace(uetr))
            {
                return false;
            }

            var trimmed = uetr.Trim();
            if (trimmed.StartsWith(UrnUuidPrefix, StringComparison.OrdinalIgnoreCase))
            {
                trimmed = trimmed.Substring(UrnUuidPrefix.Length).Trim();
            }

            return UuidRegex.IsMatch(trimmed) || HexUetrRegex.IsMatch(trimmed);
        }

        public bool IsTruncated(string? uetr)
        {
            if (string.IsNullOrWhiteSpace(uetr))
            {
                return false;
            }

            var trimmed = uetr.Trim();
            if (trimmed.StartsWith(UrnUuidPrefix, StringComparison.OrdinalIgnoreCase))
            {
                trimmed = trimmed.Substring(UrnUuidPrefix.Length).Trim();
            }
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
