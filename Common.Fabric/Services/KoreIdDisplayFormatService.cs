<<<<<<< HEAD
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
        /// Display Format: "DDMMYYTT/PPTNNNNN-CCCK-AAAA-BBBB-PPPPTCCCCRRR"
        /// The id is NOT opaque random hex: it carries the KoreNet platform
        /// lineage (parent/current network, treasury, currency) and a
        /// tamper-evident S3 XOR checksum, exactly as the KoreID Display Number
        /// specification requires (mirrors the canonical Python
        /// symbolic/core/koreid_display_service.build_display_number).
        /// </summary>
        public async Task<KoreIdPair> GenerateKoreIdAsync(string context = "system")
        {
            using var rng = System.Security.Cryptography.RandomNumberGenerator.Create();

            var now = DateTime.UtcNow;
            // CT (current id-type): 2 hex. Retained random here for the
            // context-only convenience path; callers that know their real
            // lineage should pass explicit segments (future overload).
            var typeCode = RandomHex(rng, 2);

            var koreId = BuildDisplayNumber(
                now: now,
                currentIdType: typeCode,
                parentIdType: typeCode,
                parentTreasury: DEFAULT_TREASURY,
                parentNetwork: DEFAULT_PARENT_NETWORK,
                currencyIsoNumeric: DEFAULT_CURRENCY_ISO,
                currentNetwork: DEFAULT_CURRENT_NETWORK,
                currentTreasury: DEFAULT_TREASURY,
                parentMonthlySeq: 0,
                currentMonthlySeq: 0,
                rng: rng);

            var result = new KoreIdPair
            {
                DisplayFormat = koreId,
                IdFormat = koreId,
                GeneratedAt = now,
                GeneratedBy = context,
                IsValid = DISPLAY_REGEX.IsMatch(koreId) && VerifyChecksum(koreId)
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

        // Canonical KoreNet platform lineage defaults for the convenience path.
        // These anchor an id to the KoreNet identity plane (KoreChain
        // origin/mainnet, KoreNet Sovereign treasury family, USD). Kept in sync
        // with koreid_service._KORENET_* / koreid_display_service._DEFAULT_*.
        private const string DEFAULT_PARENT_NETWORK = "40001";      // 5 hex
        private const string DEFAULT_CURRENT_NETWORK = "0a1b03e8";  // 8 hex
        private const string DEFAULT_TREASURY = "5";                // 1 hex
        private const int DEFAULT_CURRENCY_ISO = 840;               // USD

        /// <summary>
        /// Deterministically assemble a spec-compliant display number. Mirrors
        /// the canonical Python build_display_number: encodes parent lineage
        /// (S2 + PPPP), current/child network/treasury/currency/sequence
        /// (S1/S3/S4/S5/S6), with the S3 nibble a tamper-evident XOR checksum.
        /// </summary>
        private static string BuildDisplayNumber(
            DateTime now,
            string currentIdType,
            string parentIdType,
            string parentTreasury,
            string parentNetwork,
            int currencyIsoNumeric,
            string currentNetwork,
            string currentTreasury,
            int parentMonthlySeq,
            int currentMonthlySeq,
            System.Security.Cryptography.RandomNumberGenerator rng)
        {
            string s1 = now.ToString("ddMMyy") + NormHex(currentIdType, 2, nameof(currentIdType));
            string s2 = NormHex(parentIdType, 2, nameof(parentIdType))
                        + NormHex(parentTreasury, 1, nameof(parentTreasury))
                        + NormHex(parentNetwork, 5, nameof(parentNetwork));

            string net8 = NormHex(currentNetwork, 8, nameof(currentNetwork));
            string s4 = net8.Substring(0, 4);
            string s5 = net8.Substring(4, 4);

            string rrr = RandomHex(rng, 3);
            string s6 = HexN(parentMonthlySeq, 4, nameof(parentMonthlySeq))
                        + NormHex(currentTreasury, 1, nameof(currentTreasury))
                        + HexN(currentMonthlySeq, 4, nameof(currentMonthlySeq))
                        + rrr;

            string ccc = CurrencyIsoToHex(currencyIsoNumeric);
            string s3 = ccc + XorChecksum(s1 + s2 + ccc + s4 + s5 + s6);

            return $"{s1}/{s2}-{s3}-{s4}-{s5}-{s6}";
        }

        /// <summary>Single-nibble XOR checksum over every hex nibble of <paramref name="hexPayload"/>.</summary>
        private static string XorChecksum(string hexPayload)
        {
            int acc = 0;
            foreach (char ch in hexPayload.ToLowerInvariant())
            {
                acc ^= Convert.ToInt32(ch.ToString(), 16);
            }
            return (acc & 0xF).ToString("x");
        }

        /// <summary>Verify the S3 XOR checksum of a structurally valid display number.</summary>
        private static bool VerifyChecksum(string display)
        {
            var m = DISPLAY_REGEX.Match(display);
            if (!m.Success) return false;
            var parts = display.Split('/');
            var head = parts[0];                 // S1
            var rest = parts[1].Split('-');      // S2, S3, S4, S5, S6
            if (rest.Length != 5) return false;
            string s2 = rest[0], s3 = rest[1], s4 = rest[2], s5 = rest[3], s6 = rest[4];
            string ccc = s3.Substring(0, 3);
            string expected = XorChecksum(head + s2 + ccc + s4 + s5 + s6);
            return s3.Substring(3, 1) == expected;
        }

        private static string CurrencyIsoToHex(int isoNumeric)
        {
            if (isoNumeric < 0 || isoNumeric > 0xFFF)
                throw new ArgumentOutOfRangeException(nameof(isoNumeric),
                    $"currency must be the ISO-4217 numeric code in [0,4095], got {isoNumeric}");
            return HexN(isoNumeric, 3, nameof(isoNumeric));
        }

        private static string HexN(int value, int width, string field)
        {
            if (value < 0 || value >= (1 << (4 * width)))
                throw new ArgumentOutOfRangeException(field,
                    $"{field}={value} does not fit in {width} hex digits");
            return value.ToString("x").PadLeft(width, '0');
        }

        private static string NormHex(string value, int width, string field)
        {
            var v = (value ?? string.Empty).Trim().ToLowerInvariant();
            if (!Regex.IsMatch(v, $"^[0-9a-f]{{{width}}}$"))
                throw new ArgumentException($"{field} must be exactly {width} hex digits, got '{value}'", field);
            return v;
        }

        /// <summary>Cryptographically-random string of exactly <paramref name="nibbles"/> hex digits.</summary>
        private static string RandomHex(System.Security.Cryptography.RandomNumberGenerator rng, int nibbles)
        {
            var bytes = new byte[nibbles];
            rng.GetBytes(bytes);
            var sb = new System.Text.StringBuilder(nibbles);
            foreach (var b in bytes) sb.Append((b & 0xF).ToString("x"));
            return sb.ToString();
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
            var bytes = new byte[length];
            rng.GetBytes(bytes);
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }
        
        private static string GenerateSegment(System.Security.Cryptography.RandomNumberGenerator rng)
        {
            var bytes = new byte[4];
            rng.GetBytes(bytes);
            return Convert.ToHexString(bytes).ToLowerInvariant();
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
=======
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
        /// Display Format: "DDMMYYTT/PPTNNNNN-CCCK-AAAA-BBBB-PPPPTCCCCRRR"
        /// The id is NOT opaque random hex: it carries the KoreNet platform
        /// lineage (parent/current network, treasury, currency) and a
        /// tamper-evident S3 XOR checksum, exactly as the KoreID Display Number
        /// specification requires (mirrors the canonical Python
        /// symbolic/core/koreid_display_service.build_display_number).
        /// </summary>
        public async Task<KoreIdPair> GenerateKoreIdAsync(string context = "system")
        {
            using var rng = System.Security.Cryptography.RandomNumberGenerator.Create();

            var now = DateTime.UtcNow;
            // CT (current id-type): 2 hex. Retained random here for the
            // context-only convenience path; callers that know their real
            // lineage should pass explicit segments (future overload).
            var typeCode = RandomHex(rng, 2);

            var koreId = BuildDisplayNumber(
                now: now,
                currentIdType: typeCode,
                parentIdType: typeCode,
                parentTreasury: DEFAULT_TREASURY,
                parentNetwork: DEFAULT_PARENT_NETWORK,
                currencyIsoNumeric: DEFAULT_CURRENCY_ISO,
                currentNetwork: DEFAULT_CURRENT_NETWORK,
                currentTreasury: DEFAULT_TREASURY,
                parentMonthlySeq: 0,
                currentMonthlySeq: 0,
                rng: rng);

            var result = new KoreIdPair
            {
                DisplayFormat = koreId,
                IdFormat = koreId,
                GeneratedAt = now,
                GeneratedBy = context,
                IsValid = DISPLAY_REGEX.IsMatch(koreId) && VerifyChecksum(koreId)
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

        // Canonical KoreNet platform lineage defaults for the convenience path.
        // These anchor an id to the KoreNet identity plane (KoreChain
        // origin/mainnet, KoreNet Sovereign treasury family, USD). Kept in sync
        // with koreid_service._KORENET_* / koreid_display_service._DEFAULT_*.
        private const string DEFAULT_PARENT_NETWORK = "40001";      // 5 hex
        private const string DEFAULT_CURRENT_NETWORK = "0a1b03e8";  // 8 hex
        private const string DEFAULT_TREASURY = "5";                // 1 hex
        private const int DEFAULT_CURRENCY_ISO = 840;               // USD

        /// <summary>
        /// Deterministically assemble a spec-compliant display number. Mirrors
        /// the canonical Python build_display_number: encodes parent lineage
        /// (S2 + PPPP), current/child network/treasury/currency/sequence
        /// (S1/S3/S4/S5/S6), with the S3 nibble a tamper-evident XOR checksum.
        /// </summary>
        private static string BuildDisplayNumber(
            DateTime now,
            string currentIdType,
            string parentIdType,
            string parentTreasury,
            string parentNetwork,
            int currencyIsoNumeric,
            string currentNetwork,
            string currentTreasury,
            int parentMonthlySeq,
            int currentMonthlySeq,
            System.Security.Cryptography.RandomNumberGenerator rng)
        {
            string s1 = now.ToString("ddMMyy") + NormHex(currentIdType, 2, nameof(currentIdType));
            string s2 = NormHex(parentIdType, 2, nameof(parentIdType))
                        + NormHex(parentTreasury, 1, nameof(parentTreasury))
                        + NormHex(parentNetwork, 5, nameof(parentNetwork));

            string net8 = NormHex(currentNetwork, 8, nameof(currentNetwork));
            string s4 = net8.Substring(0, 4);
            string s5 = net8.Substring(4, 4);

            string rrr = RandomHex(rng, 3);
            string s6 = HexN(parentMonthlySeq, 4, nameof(parentMonthlySeq))
                        + NormHex(currentTreasury, 1, nameof(currentTreasury))
                        + HexN(currentMonthlySeq, 4, nameof(currentMonthlySeq))
                        + rrr;

            string ccc = CurrencyIsoToHex(currencyIsoNumeric);
            string s3 = ccc + XorChecksum(s1 + s2 + ccc + s4 + s5 + s6);

            return $"{s1}/{s2}-{s3}-{s4}-{s5}-{s6}";
        }

        /// <summary>Single-nibble XOR checksum over every hex nibble of <paramref name="hexPayload"/>.</summary>
        private static string XorChecksum(string hexPayload)
        {
            int acc = 0;
            foreach (char ch in hexPayload.ToLowerInvariant())
            {
                acc ^= Convert.ToInt32(ch.ToString(), 16);
            }
            return (acc & 0xF).ToString("x");
        }

        /// <summary>Verify the S3 XOR checksum of a structurally valid display number.</summary>
        private static bool VerifyChecksum(string display)
        {
            var m = DISPLAY_REGEX.Match(display);
            if (!m.Success) return false;
            var parts = display.Split('/');
            var head = parts[0];                 // S1
            var rest = parts[1].Split('-');      // S2, S3, S4, S5, S6
            if (rest.Length != 5) return false;
            string s2 = rest[0], s3 = rest[1], s4 = rest[2], s5 = rest[3], s6 = rest[4];
            string ccc = s3.Substring(0, 3);
            string expected = XorChecksum(head + s2 + ccc + s4 + s5 + s6);
            return s3.Substring(3, 1) == expected;
        }

        private static string CurrencyIsoToHex(int isoNumeric)
        {
            if (isoNumeric < 0 || isoNumeric > 0xFFF)
                throw new ArgumentOutOfRangeException(nameof(isoNumeric),
                    $"currency must be the ISO-4217 numeric code in [0,4095], got {isoNumeric}");
            return HexN(isoNumeric, 3, nameof(isoNumeric));
        }

        private static string HexN(int value, int width, string field)
        {
            if (value < 0 || value >= (1 << (4 * width)))
                throw new ArgumentOutOfRangeException(field,
                    $"{field}={value} does not fit in {width} hex digits");
            return value.ToString("x").PadLeft(width, '0');
        }

        private static string NormHex(string value, int width, string field)
        {
            var v = (value ?? string.Empty).Trim().ToLowerInvariant();
            if (!Regex.IsMatch(v, $"^[0-9a-f]{{{width}}}$"))
                throw new ArgumentException($"{field} must be exactly {width} hex digits, got '{value}'", field);
            return v;
        }

        /// <summary>Cryptographically-random string of exactly <paramref name="nibbles"/> hex digits.</summary>
        private static string RandomHex(System.Security.Cryptography.RandomNumberGenerator rng, int nibbles)
        {
            var bytes = new byte[nibbles];
            rng.GetBytes(bytes);
            var sb = new System.Text.StringBuilder(nibbles);
            foreach (var b in bytes) sb.Append((b & 0xF).ToString("x"));
            return sb.ToString();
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
            var bytes = new byte[length];
            rng.GetBytes(bytes);
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }
        
        private static string GenerateSegment(System.Security.Cryptography.RandomNumberGenerator rng)
        {
            var bytes = new byte[4];
            rng.GetBytes(bytes);
            return Convert.ToHexString(bytes).ToLowerInvariant();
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
>>>>>>> origin/main
