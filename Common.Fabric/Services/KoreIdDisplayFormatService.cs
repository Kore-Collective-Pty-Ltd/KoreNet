using System;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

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
        private static readonly string DISPLAY_FORMAT_PATTERN = @"^KoreID\s+[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$";
        private static readonly string ID_FORMAT_PATTERN = @"^koreid-[a-z0-9]{4}-[a-z0-9]{4}-[a-z0-9]{4}$";
        private static readonly Regex DISPLAY_REGEX = new(DISPLAY_FORMAT_PATTERN, RegexOptions.Compiled);
        private static readonly Regex ID_REGEX = new(ID_FORMAT_PATTERN, RegexOptions.Compiled);
        
        public KoreIdDisplayFormatService(ILogger<KoreIdDisplayFormatService> logger, IAuditTrail auditTrail)
        {
            _logger = logger ?? throw new ArgumentNullException(nameof(logger));
            _auditTrail = auditTrail ?? throw new ArgumentNullException(nameof(auditTrail));
        }

        /// <summary>
        /// SINGLE POINT: Generate a new KoreID with proper display format
        /// Display Format: "KoreID XXXX-XXXX-XXXX"
        /// ID Format: "koreid-xxxx-xxxx-xxxx"
        /// </summary>
        public async Task<KoreIdPair> GenerateKoreIdAsync(string context = "system")
        {
            var timestamp = DateTime.UtcNow;
            var random = new Random();
            
            // Generate 12 character segments (4-4-4)
            var segment1 = GenerateSegment(random);
            var segment2 = GenerateSegment(random);
            var segment3 = GenerateSegment(random);
            
            var displayFormat = $"KoreID {segment1}-{segment2}-{segment3}";
            var idFormat = $"koreid-{segment1.ToLowerInvariant()}-{segment2.ToLowerInvariant()}-{segment3.ToLowerInvariant()}";
            
            var koreIdPair = new KoreIdPair
            {
                DisplayFormat = displayFormat,
                IdFormat = idFormat,
                GeneratedAt = timestamp,
                GeneratedBy = context,
                IsValid = true
            };
            
            // IMMUTABLE AUDIT TRAIL
            await _auditTrail.LogAsync("KoreIdGenerated", new
            {
                DisplayFormat = displayFormat,
                IdFormat = idFormat,
                Context = context,
                Timestamp = timestamp,
                Source = "KoreIdDisplayFormatService.GenerateKoreIdAsync"
            });
            
            _logger.LogInformation("Generated KoreID: Display='{DisplayFormat}', ID='{IdFormat}', Context='{Context}'", 
                displayFormat, idFormat, context);
            
            return koreIdPair;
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
                result.Errors.Add($"Display format '{displayFormat}' does not match required pattern 'KoreID XXXX-XXXX-XXXX'");
            }
            
            // Validate ID format
            if (string.IsNullOrWhiteSpace(idFormat))
            {
                result.Errors.Add("ID format cannot be null or empty");
            }
            else if (!ID_REGEX.IsMatch(idFormat))
            {
                result.Errors.Add($"ID format '{idFormat}' does not match required pattern 'koreid-xxxx-xxxx-xxxx'");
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
            
            var idFormat = $"koreid-{segments[0].ToLowerInvariant()}-{segments[1].ToLowerInvariant()}-{segments[2].ToLowerInvariant()}";
            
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
            
            var displayFormat = $"KoreID {segments[0].ToUpperInvariant()}-{segments[1].ToUpperInvariant()}-{segments[2].ToUpperInvariant()}";
            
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
        private static string GenerateSegment(Random random)
        {
            const string chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
            var segment = new char[4];
            for (int i = 0; i < 4; i++)
            {
                segment[i] = chars[random.Next(chars.Length)];
            }
            return new string(segment);
        }

        private static string[]? ExtractSegmentsFromDisplay(string displayFormat)
        {
            var match = DISPLAY_REGEX.Match(displayFormat);
            if (!match.Success) return null;
            
            var segmentsPart = displayFormat.Substring(7); // Remove "KoreID "
            return segmentsPart.Split('-');
        }

        private static string[]? ExtractSegmentsFromId(string idFormat)
        {
            var match = ID_REGEX.Match(idFormat);
            if (!match.Success) return null;
            
            var segmentsPart = idFormat.Substring(7); // Remove "koreid-"
            return segmentsPart.Split('-');
        }

        private static bool SegmentsMatch(string[] displaySegments, string[] idSegments)
        {
            if (displaySegments.Length != 3 || idSegments.Length != 3) return false;
            
            for (int i = 0; i < 3; i++)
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