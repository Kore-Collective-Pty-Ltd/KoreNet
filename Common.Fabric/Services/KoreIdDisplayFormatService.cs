using System;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using System.Security.Cryptography;

namespace Common.Fabric.Services
{
    /// <summary>
    /// IMMUTABLE KOREID DISPLAY FORMAT ENFORCEMENT SERVICE
    /// This is the SINGLE POINT for all KoreID generation, verification, and tracing.
    /// ALL entities, components, anchors, name-value pairs, and messages MUST use this service.
    /// </summary>
    public sealed class KoreIdDisplayFormatService
    {
        private readonly ILogger<KoreIdDisplayFormatService> _logger;
        private readonly IAuditTrail _auditTrail;

        // IMMUTABLE DISPLAY FORMAT RULES - NEVER CHANGE THESE
        private static readonly string DISPLAY_FORMAT_PATTERN = @"^[0-9]{6}[0-9a-f]{2}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$";
        private static readonly string ID_FORMAT_PATTERN = @"^[0-9]{6}[0-9a-f]{2}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$";
        private static readonly Regex DISPLAY_REGEX = new(DISPLAY_FORMAT_PATTERN, RegexOptions.Compiled);
        private static readonly Regex ID_REGEX = new(ID_FORMAT_PATTERN, RegexOptions.Compiled);

        public KoreIdDisplayFormatService(ILogger<KoreIdDisplayFormatService> logger, IAuditTrail auditTrail)
        {
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
            _auditTrail = auditTrail ?? throw new ArgumentNullException(nameof(auditTrail)); // Production: null guard
        }

        /// <summary>
        /// SINGLE POINT: Generate a new KoreID with proper display format
        /// Display Format: "DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX"
        /// ID Format: "DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX"
        /// </summary>
        public async Task<KoreIdPair> GenerateKoreIdAsync(string context = "system")
        {
            using var rng = System.Security.Cryptography.RandomNumberGenerator.Create();
            
            var now = DateTime.UtcNow;
            var datePrefix = now.ToString("ddMMyy");
            var typeCode = GenerateHexSegmentInternal(rng, 2);
            var uuid = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("D").ToLowerInvariant();
            
            var koreId = $"{datePrefix}{typeCode}/{uuid}";
            
            var result = new KoreIdPair
            {
                DisplayFormat = koreId,
                IdFormat = koreId,
                GeneratedAt = now,
                GeneratedBy = context,
                IsValid = true
            };
            
            await _auditTrail.LogAsync("KoreIdGenerated", new
            {
                DisplayFormat = result.DisplayFormat,
                IdFormat = result.IdFormat,
                Context = context,
                Timestamp = result.GeneratedAt,
                Source = "KoreIdDisplayFormatService.GenerateKoreIdAsync"
            });
            
            _logger.LogInformation("KoreID generated: Display='{DisplayFormat}', Context='{Context}'",
                result.DisplayFormat, context);
            
            return result;
        }
        
        private static string GenerateHexSegmentInternal(System.Security.Cryptography.RandomNumberGenerator rng, int length)
        {
            var bytes = new byte[length];
            rng.GetBytes(bytes);
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }

        /// <summary>
        /// SINGLE POINT: Verify KoreID format compliance
        /// </summary>
        public async Task<KoreIdValidationResult> VerifyKoreIdAsync(string displayFormat, string idFormat, string context = "verification")
        {
            var result = new KoreIdValidationResult
            {
                DisplayFormat = displayFormat,
                IdFormat = idFormat,
                VerifiedAt = DateTime.UtcNow,
                VerifiedBy = context
            };

            // Validate display format
            if (string.IsNullOrWhiteSpace(displayFormat))
            {
                result.Errors.Add("Display format cannot be null or empty");
            }
            else if (!DISPLAY_REGEX.IsMatch(displayFormat))
            {
                result.Errors.Add($"Display format '{displayFormat}' does not match required pattern 'DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX'");
            }

            // Validate ID format
            if (string.IsNullOrWhiteSpace(idFormat))
            {
                result.Errors.Add("ID format cannot be null or empty");
            }
            else if (!ID_REGEX.IsMatch(idFormat))
            {
                result.Errors.Add($"ID format '{idFormat}' does not match required pattern 'DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX'");
            }

            // Validate correspondence between display and ID formats
            if (result.Errors.Count == 0)
            {
                var displaySegments = ExtractSegmentsFromDisplay(displayFormat);
                var idSegments = ExtractSegmentsFromId(idFormat);

                if (displaySegments == null || idSegments == null)
                {
                    result.Errors.Add("Failed to extract segments from formats");
                }
                else if (!SegmentsMatch(displaySegments, idSegments))
                {
                    result.Errors.Add("Display format and ID format segments do not correspond");
                }
            }

            result.IsValid = result.Errors.Count == 0;

            // IMMUTABLE AUDIT TRAIL
            await _auditTrail.LogAsync("KoreIdVerified", new
            {
                DisplayFormat = displayFormat,
                IdFormat = idFormat,
                IsValid = result.IsValid,
                Errors = result.Errors,
                Context = context,
                Timestamp = result.VerifiedAt,
                Source = "KoreIdDisplayFormatService.VerifyKoreIdAsync"
            });

            if (result.IsValid)
            {
                _logger.LogInformation("KoreID verification PASSED: Display='{DisplayFormat}', ID='{IdFormat}'",
                    displayFormat, idFormat);
            }
            else
            {
                _logger.LogWarning("KoreID verification FAILED: Display='{DisplayFormat}', ID='{IdFormat}', Errors='{Errors}'",
                    displayFormat, idFormat, string.Join("; ", result.Errors));
            }

            return result;
        }

        /// <summary>
        /// SINGLE POINT: Trace KoreID usage across the system
        /// </summary>
        public async Task TraceKoreIdUsageAsync(string displayFormat, string idFormat, string component, string operation, object? additionalData = null)
        {
            await _auditTrail.LogAsync("KoreIdTraced", new
            {
                DisplayFormat = displayFormat,
                IdFormat = idFormat,
                Component = component,
                Operation = operation,
                AdditionalData = additionalData,
                Timestamp = DateTime.UtcNow,
                Source = "KoreIdDisplayFormatService.TraceKoreIdUsageAsync"
            });

            _logger.LogInformation("KoreID traced: Display='{DisplayFormat}', ID='{IdFormat}', Component='{Component}', Operation='{Operation}'",
                displayFormat, idFormat, component, operation);
        }

        /// <summary>
        /// SINGLE POINT: Convert between display and ID formats
        /// </summary>
        public async Task<string?> ConvertDisplayToIdAsync(string displayFormat)
        {
            if (string.IsNullOrWhiteSpace(displayFormat) || !DISPLAY_REGEX.IsMatch(displayFormat))
            {
                await _auditTrail.LogAsync("KoreIdConversionFailed", new
                {
                    Input = displayFormat,
                    Type = "DisplayToId",
                    Reason = "Invalid display format",
                    Timestamp = DateTime.UtcNow
                });
                return null;
            }

            var segments = ExtractSegmentsFromDisplay(displayFormat);
            if (segments == null) return null;

            var idFormat = displayFormat;

            await _auditTrail.LogAsync("KoreIdConverted", new
            {
                From = displayFormat,
                To = idFormat,
                Type = "DisplayToId",
                Timestamp = DateTime.UtcNow
            });

            return idFormat;
        }

        /// <summary>
        /// SINGLE POINT: Convert ID format to display format
        /// </summary>
        public async Task<string?> ConvertIdToDisplayAsync(string idFormat)
        {
            if (string.IsNullOrWhiteSpace(idFormat) || !ID_REGEX.IsMatch(idFormat))
            {
                await _auditTrail.LogAsync("KoreIdConversionFailed", new
                {
                    Input = idFormat,
                    Type = "IdToDisplay",
                    Reason = "Invalid ID format",
                    Timestamp = DateTime.UtcNow
                });
                return null;
            }

            var segments = ExtractSegmentsFromId(idFormat);
            if (segments == null) return null;

            var displayFormat = idFormat;

            await _auditTrail.LogAsync("KoreIdConverted", new
            {
                From = idFormat,
                To = displayFormat,
                Type = "IdToDisplay",
                Timestamp = DateTime.UtcNow
            });

            return displayFormat;
        }

        // PRIVATE HELPER METHODS
        private static string GenerateHexSegment(System.Security.Cryptography.RandomNumberGenerator rng, int length)
        {
            // PRODUCTION: This method should only be called with cryptographically secure RNG
            throw new InvalidOperationException("Hex segment generation requires cryptographically secure random number generator. No Random() hex generation allowed in production."); // Production: operation guard
        }
        
        private static string GenerateSegment(System.Security.Cryptography.RandomNumberGenerator rng)
        {
            // PRODUCTION: This method should only be called with cryptographically secure RNG
            throw new InvalidOperationException("Segment generation requires cryptographically secure random number generator. No Random() segment generation allowed in production."); // Production: operation guard
        }

        private static string[]? ExtractSegmentsFromDisplay(string displayFormat)
        {
            var match = DISPLAY_REGEX.Match(displayFormat);
            if (!match.Success) return null;

            var parts = displayFormat.Split('/');
            if (parts.Length != 2) return null;
            
            var s1 = parts[0];
            var remaining = parts[1].Split('-');
            
            var segments = new string[6];
            segments[0] = s1;
            for (int i = 0; i < remaining.Length && i < 5; i++)
            {
                segments[i + 1] = remaining[i];
            }
            
            return segments;
        }

        private static string[]? ExtractSegmentsFromId(string idFormat)
        {
            return ExtractSegmentsFromDisplay(idFormat);
        }

        private static bool SegmentsMatch(string[] displaySegments, string[] idSegments)
        {
            if (displaySegments.Length != 6 || idSegments.Length != 6) return false;

            for (int i = 0; i < 6; i++)
            {
                if (!string.Equals(displaySegments[i], idSegments[i], StringComparison.OrdinalIgnoreCase))
                {
                    return false;
                }
            }

            return true;
        }
    }

    /// <summary>
    /// Immutable KoreID pair containing both display and ID formats
    /// </summary>
    public sealed class KoreIdPair
    {
        public required string DisplayFormat { get; init; }
        public required string IdFormat { get; init; }
        public required DateTime GeneratedAt { get; init; }
        public required string GeneratedBy { get; init; }
        public required bool IsValid { get; init; }
    }

    /// <summary>
    /// Immutable KoreID validation result
    /// </summary>
    public sealed class KoreIdValidationResult
    {
        public required string DisplayFormat { get; init; }
        public required string IdFormat { get; init; }
        public required DateTime VerifiedAt { get; init; }
        public required string VerifiedBy { get; init; }
        public bool IsValid { get; set; }
        public List<string> Errors { get; } = new();
    }
}
