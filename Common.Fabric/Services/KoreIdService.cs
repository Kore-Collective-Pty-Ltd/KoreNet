<<<<<<< HEAD
using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    public interface IKoreIdService
    {
        string GenerateKoreId(KoreIdType type);
        bool ValidateKoreId(string koreId);
        Task<KoreIdAsyncValidationResult> ValidateKoreIdAsync(string koreId, CancellationToken ct = default);
        KoreIdType GetKoreIdType(string koreId);
        string GenerateTransactionKoreId();
        string GenerateEntityKoreId();
        string GenerateVaultKoreId();
        string GenerateSpecialKoreId(string specialType, string suffix);
        string GenerateCertificateKoreId();
        string GenerateDisplayId(string koreId);
        string FormatKoreIdForDisplay(string koreId);
        bool IsValidKoreIdFormat(string koreId);
        string ExtractTimestampFromKoreId(string koreId);
        string GenerateKoreIdWithCustomPrefix(string prefix);
        bool IsKoreIdExpired(string koreId, TimeSpan maxAge);
        
        string GenerateCardKoreId();
        string GeneratePairingKoreId();
        string GenerateSettlementKoreId();
        string GenerateRegistrationKoreId();
        string GenerateSyncKoreId();
        string GenerateBroadcastKoreId();
        
        bool ValidatePdfSpecificationFormat(string koreId);
        string GeneratePdfSpecificationKoreId(string idType, string currency);
        string GenerateOperationalKoreId(string operationPrefix, string currency = "USD");
        string FormatKoreIdForSwiftReference(string koreId);
        KoreIdValidationDetails ValidateWithDetails(string koreId);
    }
    
    public class KoreIdValidationDetails
    {
        public bool IsValid { get; set; }
        public bool IsPdfSpecificationFormat { get; set; }
        public KoreIdType Type { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public string DateSegment { get; set; } = string.Empty;
        public string IdTypeSegment { get; set; } = string.Empty;
        public string CurrencySegment { get; set; } = string.Empty;
        public string NetworkSegment { get; set; } = string.Empty;
        public string SequenceSegment { get; set; } = string.Empty;
    }
    
    public class KoreIdAsyncValidationResult
    {
        public bool IsValid { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class KoreIdService : IKoreIdService
    {
        private static readonly Regex PdfKoreIdPattern = new(@"^[0-9]{6}[0-9a-f]{2}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", RegexOptions.Compiled);
        private static readonly Regex StandardKoreIdPattern = new(@"^KORE[0-9]{8}[A-Z0-9]{8}$", RegexOptions.Compiled);
        private static readonly Regex VaultKoreIdPattern = new(@"^KORE-VLT-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex TransactionKoreIdPattern = new(@"^KORE-TXN-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex MessageKoreIdPattern = new(@"^KORE-MSG-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex VoucherKoreIdPattern = new(@"^KORE-VCH-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex KrptKoreIdPattern = new(@"^KORE-KRP-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex LickKoreIdPattern = new(@"^KORE-LCK-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex EntityKoreIdPattern = new(@"^KORE-ENT-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex BiometricIdentityKoreIdPattern = new(@"^KORE-BIO-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex SovereignRegistryKoreIdPattern = new(@"^KORE-SOV-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex QuantumSatelliteKoreIdPattern = new(@"^KORE-SAT-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex AssetRegistryKoreIdPattern = new(@"^KORE-ASR-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex ClearingChannelKoreIdPattern = new(@"^KORE-CLR-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex LegacyOperationalKoreIdPattern = new(
            @"^KORE-(?<prefix>[A-Z0-9]+(?:-[A-Z0-9]+)*)-(?<suffix>[A-F0-9]{8,32})$",
            RegexOptions.Compiled);
        private static readonly Regex CorridorVaultKoreIdPattern = new(@"^[A-Z0-9_]+_CORRIDOR$", RegexOptions.Compiled);
        private static readonly Regex NostroVaultKoreIdPattern = new(@"^[A-Z0-9_]+_NOMFC_[A-Z0-9_]+$", RegexOptions.Compiled);

        public string GenerateKoreId(KoreIdType type)
        {
            return type switch
            {
                KoreIdType.Vault => GenerateTypedKoreId("VLT"),
                KoreIdType.Transaction => GenerateTypedKoreId("TXN"),
                KoreIdType.Message => GenerateTypedKoreId("MSG"),
                KoreIdType.Voucher => GenerateTypedKoreId("VCH"),
                KoreIdType.Krpt => GenerateTypedKoreId("KRP"),
                KoreIdType.Lick => GenerateTypedKoreId("LCK"),
                KoreIdType.Entity => GenerateTypedKoreId("ENT"),
                KoreIdType.BiometricIdentity => GenerateTypedKoreId("BIO"),
                KoreIdType.SovereignRegistry => GenerateTypedKoreId("SOV"),
                KoreIdType.QuantumSatellite => GenerateTypedKoreId("SAT"),
                KoreIdType.AssetRegistry => GenerateTypedKoreId("ASR"),
                KoreIdType.ClearingChannel => GenerateTypedKoreId("CLR"),
                KoreIdType.ChatSession => GenerateTypedKoreId("CHS"),
                KoreIdType.ChatMessage => GenerateTypedKoreId("CHM"),
                _ => GenerateStandardKoreId()
            };
        }

        private string GenerateStandardKoreId()
        {
            // Path A cutover: new ids are canonical spec display numbers. The
            // legacy KORE<yyyyMMdd>... form is still ACCEPTED by ValidateKoreId
            // for existing persisted records.
            return GeneratePdfSpecificationKoreId("standard", "USD");
        }

        private string GenerateTypedKoreId(string typePrefix)
        {
            // Path A cutover: emit a canonical, lineage-bearing, checksum-valid
            // display number whose CT id-type encodes the type (decoded back by
            // GetKoreIdType). Legacy KORE-<TYPE>-... ids remain accepted.
            return GeneratePdfSpecificationKoreId(typePrefix, "USD");
        }

        public string GenerateTransactionKoreId()
        {
            return GenerateKoreId(KoreIdType.Transaction);
        }

        public string GenerateEntityKoreId()
        {
            return GenerateKoreId(KoreIdType.Entity);
        }

        public string GenerateVaultKoreId()
        {
            return GenerateKoreId(KoreIdType.Vault);
        }

        public string GenerateSpecialKoreId(string specialType, string suffix)
        {
            // Use cryptographically secure random number generator for production
            using var rng = RandomNumberGenerator.Create();
            var bytes = new byte[4];
            rng.GetBytes(bytes);
            var randomHex = BitConverter.ToString(bytes).Replace("-", "").ToUpperInvariant();
            return $"KORE-{specialType}-{randomHex}-{suffix}";
        }

        public string GenerateCertificateKoreId()
        {
            return GenerateKoreId(KoreIdType.AssetRegistry);
        }

        public string GenerateDisplayId(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return string.Empty; // Production: empty string return

            var type = GetKoreIdType(koreId);
            return type == KoreIdType.Unknown
                ? string.Empty
                : GenerateKoreIdDisplay(GetIdTypeHex(type.ToString()), null, "USD");
        }

        public bool ValidateKoreId(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return false;

            return PdfKoreIdPattern.IsMatch(koreId) ||
                   CorridorVaultKoreIdPattern.IsMatch(koreId) ||
                   NostroVaultKoreIdPattern.IsMatch(koreId) ||
                   StandardKoreIdPattern.IsMatch(koreId) ||
                   VaultKoreIdPattern.IsMatch(koreId) ||
                   TransactionKoreIdPattern.IsMatch(koreId) ||
                   MessageKoreIdPattern.IsMatch(koreId) ||
                   VoucherKoreIdPattern.IsMatch(koreId) ||
                   KrptKoreIdPattern.IsMatch(koreId) ||
                   LickKoreIdPattern.IsMatch(koreId) ||
                   EntityKoreIdPattern.IsMatch(koreId) ||
                   BiometricIdentityKoreIdPattern.IsMatch(koreId) ||
                   SovereignRegistryKoreIdPattern.IsMatch(koreId) ||
                   QuantumSatelliteKoreIdPattern.IsMatch(koreId) ||
                   AssetRegistryKoreIdPattern.IsMatch(koreId) ||
                   ClearingChannelKoreIdPattern.IsMatch(koreId) ||
                   TryGetLegacyOperationType(koreId, out _);
        }

        public Task<KoreIdAsyncValidationResult> ValidateKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            var isValid = ValidateKoreId(koreId);
            return Task.FromResult(new KoreIdAsyncValidationResult
            {
                IsValid = isValid,
                ErrorMessage = isValid ? string.Empty : "KoreID format validation failed"
            }); // Production: sync result wrapped
        }

        public KoreIdType GetKoreIdType(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return KoreIdType.Unknown;

            // Canonical (PDF-spec) ids encode the type in the CT id-type byte
            // (chars 6-7 of S1). Decode it so type survives the Path A cutover.
            if (PdfKoreIdPattern.IsMatch(koreId))
                return CtHexToType(koreId.Split('/')[0].Substring(6, 2));

            if (VaultKoreIdPattern.IsMatch(koreId)) return KoreIdType.Vault;
            if (TransactionKoreIdPattern.IsMatch(koreId)) return KoreIdType.Transaction;
            if (MessageKoreIdPattern.IsMatch(koreId)) return KoreIdType.Message;
            if (VoucherKoreIdPattern.IsMatch(koreId)) return KoreIdType.Voucher;
            if (KrptKoreIdPattern.IsMatch(koreId)) return KoreIdType.Krpt;
            if (LickKoreIdPattern.IsMatch(koreId)) return KoreIdType.Lick;
            if (EntityKoreIdPattern.IsMatch(koreId)) return KoreIdType.Entity;
            if (BiometricIdentityKoreIdPattern.IsMatch(koreId)) return KoreIdType.BiometricIdentity;
            if (SovereignRegistryKoreIdPattern.IsMatch(koreId)) return KoreIdType.SovereignRegistry;
            if (QuantumSatelliteKoreIdPattern.IsMatch(koreId)) return KoreIdType.QuantumSatellite;
            if (AssetRegistryKoreIdPattern.IsMatch(koreId)) return KoreIdType.AssetRegistry;
            if (ClearingChannelKoreIdPattern.IsMatch(koreId)) return KoreIdType.ClearingChannel;
            if (StandardKoreIdPattern.IsMatch(koreId)) return KoreIdType.Standard;
            if (TryGetLegacyOperationType(koreId, out var operationType)) return operationType;

            return KoreIdType.Unknown;
        }

        private static bool TryGetLegacyOperationType(string koreId, out KoreIdType type)
        {
            type = KoreIdType.Unknown;
            var match = LegacyOperationalKoreIdPattern.Match(koreId);
            if (!match.Success)
                return false;

            var ct = OperationClassForPrefix(match.Groups["prefix"].Value);
            if (ct == "00")
                return false;

            type = CtHexToType(ct);
            return type != KoreIdType.Standard && type != KoreIdType.Unknown;
        }

        // Reverse of GetIdTypeHex: canonical CT id-type byte -> KoreIdType.
        private static KoreIdType CtHexToType(string ct) => ct.ToLowerInvariant() switch
        {
            "01" => KoreIdType.Vault,
            "02" => KoreIdType.Transaction,
            "03" => KoreIdType.Message,
            "04" => KoreIdType.Voucher,
            "05" => KoreIdType.Krpt,
            "06" => KoreIdType.Lick,
            "07" => KoreIdType.Entity,
            "08" => KoreIdType.BiometricIdentity,
            "09" => KoreIdType.SovereignRegistry,
            "0a" => KoreIdType.QuantumSatellite,
            "0b" => KoreIdType.AssetRegistry,
            "0c" => KoreIdType.ClearingChannel,
            "20" => KoreIdType.Deposit,
            "21" => KoreIdType.Withdrawal,
            "22" => KoreIdType.Payment,
            "23" => KoreIdType.Mint,
            "24" => KoreIdType.Settle,
            "25" => KoreIdType.Redeem,
            "26" => KoreIdType.BurnSell,
            "27" => KoreIdType.Close,
            "28" => KoreIdType.AnchorConfirm,
            "29" => KoreIdType.GenesisOrchestration,
            "2a" => KoreIdType.Audit,
            "2b" => KoreIdType.HealthCheck,
            "2c" => KoreIdType.Cycle,
            _ => KoreIdType.Standard,
        };

        private string GenerateKoreIdDisplay(string currentIdType, string? parentKoreId = null, string currency = "USD")
        {
            var utcNow = DateTime.UtcNow;
            var datePrefix = utcNow.ToString("ddMMyy");
            var s1 = $"{datePrefix}{currentIdType}";

            var s2 = "01140001";

            // Use cryptographically secure random number generator for network and sequence
            using var rng = RandomNumberGenerator.Create();
            var networkBytes = new byte[4];
            rng.GetBytes(networkBytes);
            var currentNetwork = BitConverter.ToString(networkBytes).Replace("-", "").ToLowerInvariant();
            var s4 = currentNetwork.Substring(0, 4);
            var s5 = currentNetwork.Substring(4, 4);

            var sequenceBytes = new byte[6];
            rng.GetBytes(sequenceBytes);
            var s6 = BitConverter.ToString(sequenceBytes).Replace("-", "").ToLowerInvariant();

            // S3 = CCC (currency) + CK, where CK is the XOR checksum over the
            // FULL payload (s1+s2+ccc+s4+s5+s6) per the KoreID Display Number
            // spec — NOT only over the currency nibbles.
            var currencyHex = GetCurrencyHex(currency);
            var checksum = CalculateXorChecksum(s1 + s2 + currencyHex + s4 + s5 + s6);
            var s3 = $"{currencyHex}{checksum:x}";

            return $"{s1}/{s2}-{s3}-{s4}-{s5}-{s6}";
        }

        private string GetCurrencyHex(string currency)
        {
            // S3 CCC = the ISO-4217 NUMERIC code rendered as 3 hex digits, matching
            // the canonical Python currency_iso_to_hex (e.g. USD 840 -> "348"), so a
            // display number decodes to the same currency across .NET and Python.
            var isoNumeric = new Dictionary<string, int>
            {
                { "EUR", 978 },
                { "USD", 840 },
                { "GBP", 826 },
                { "ZAR", 710 },
                { "AED", 784 }
            };

            if (isoNumeric.TryGetValue(currency, out var code))
                return code.ToString("x").PadLeft(3, '0');

            // Fallback: hash the 3-letter code into the [0,4095] hex space.
            var bytes = System.Text.Encoding.ASCII.GetBytes(currency.PadRight(3).Substring(0, 3));
            var fallback = ((bytes[0] << 4) ^ (bytes[1] << 2) ^ bytes[2]) & 0xFFF;
            return fallback.ToString("x").PadLeft(3, '0');
        }

        private int CalculateXorChecksum(string hexPayload)
        {
            // Single-nibble XOR over EVERY hex nibble of the payload (spec CK).
            int acc = 0;
            foreach (var ch in hexPayload.ToLowerInvariant())
            {
                acc ^= int.Parse(ch.ToString(), System.Globalization.NumberStyles.HexNumber);
            }
            return acc & 0xF;
        }

        public string FormatKoreIdForDisplay(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return string.Empty; // Production: empty string return

            return koreId;
        }

        public bool IsValidKoreIdFormat(string koreId)
        {
            return ValidateKoreId(koreId);
        }

        public string ExtractTimestampFromKoreId(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId) || koreId.Length < 12)
                return string.Empty; // Production: empty string return

            // Canonical (PDF-spec) format: DDMMYYTT/... -> S1 date is ddMMyy.
            // Normalise to yyyyMMdd so IsKoreIdExpired can parse it uniformly.
            if (koreId.Contains('/') && PdfKoreIdPattern.IsMatch(koreId))
            {
                var d = koreId.Substring(0, 6); // ddMMyy
                if (DateTime.TryParseExact(d, "ddMMyy", null,
                        System.Globalization.DateTimeStyles.None, out var dt))
                    return dt.ToString("yyyyMMdd");
                return string.Empty;
            }

            // Typed format: KORE-XXX-YYYYMMDD-... (date at index 9)
            if (koreId.Length >= 17 && koreId[4] == '-' && koreId[8] == '-')
                return koreId.Substring(9, 8);

            // Standard format: KOREYYYYMMDDrandom (date at index 4)
            if (koreId.Length >= 12)
                return koreId.Substring(4, 8);

            return string.Empty;
        }

        public string GenerateKoreIdWithCustomPrefix(string prefix)
        {
            if (string.IsNullOrWhiteSpace(prefix))
                prefix = "KORE";

            var timestamp = DateTime.UtcNow;
            var randomPart = GenerateRandomAlphanumeric(8);
            return $"{prefix}{timestamp:yyyyMMdd}{randomPart}";
        }

        public bool IsKoreIdExpired(string koreId, TimeSpan maxAge)
        {
            var timestampStr = ExtractTimestampFromKoreId(koreId);
            if (string.IsNullOrEmpty(timestampStr))
                return true;

            if (!DateTime.TryParseExact(timestampStr, "yyyyMMdd", null, System.Globalization.DateTimeStyles.None, out var timestamp))
                return true;

            return DateTime.UtcNow - timestamp > maxAge;
        }

        private string GenerateRandomAlphanumeric(int length)
        {
            // Use cryptographically secure random number generator for production
            const string chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
            using var rng = RandomNumberGenerator.Create();
            var bytes = new byte[length];
            rng.GetBytes(bytes);
            var result = new char[length];
            for (int i = 0; i < length; i++)
            {
                result[i] = chars[bytes[i] % chars.Length];
            }
            return new string(result);
        }

        public string GenerateCardKoreId()
        {
            return GenerateTypedKoreId("CRD");
        }

        public string GeneratePairingKoreId()
        {
            return GenerateTypedKoreId("PAR");
        }

        public string GenerateSettlementKoreId()
        {
            return GenerateTypedKoreId("STL");
        }

        public string GenerateRegistrationKoreId()
        {
            return GenerateTypedKoreId("REG");
        }

        public string GenerateSyncKoreId()
        {
            return GenerateTypedKoreId("SYN");
        }

        public string GenerateBroadcastKoreId()
        {
            return GenerateTypedKoreId("BRD");
        }

        public bool ValidatePdfSpecificationFormat(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return false;
            return PdfKoreIdPattern.IsMatch(koreId);
        }

        public string GeneratePdfSpecificationKoreId(string idType, string currency)
        {
            return BuildCanonicalDisplayFromCt(GetIdTypeHex(idType), currency);
        }

        /// <summary>
        /// Generate a canonical KoreID for an operational context, mapping a
        /// legacy operation prefix (e.g. "GFR", "PASA-CROSS", "PAYMENT-P15") to
        /// its CT id-type per config/koreid/id-type-registry.json so the
        /// operation class stays recoverable from the id. Replaces the legacy
        /// KORE-&lt;PREFIX&gt;- minters on the money-path orchestrators.
        /// </summary>
        public string GenerateOperationalKoreId(string operationPrefix, string currency = "USD")
        {
            return BuildCanonicalDisplayFromCt(OperationClassForPrefix(operationPrefix), currency);
        }

        /// <summary>
        /// Static convenience for callers without a DI-resolved service (e.g.
        /// orchestrator-local minters migrating off legacy KORE-&lt;PREFIX&gt;-
        /// ids). Emits a canonical KoreID whose CT encodes the operation class.
        /// </summary>
        public static string OperationalKoreId(string operationPrefix, string currency = "USD")
        {
            return new KoreIdService().GenerateOperationalKoreId(operationPrefix, currency);
        }

        private string BuildCanonicalDisplayFromCt(string idTypeHex, string currency)
        {
            var utcNow = DateTime.UtcNow;
            var datePrefix = utcNow.ToString("ddMMyy");
            var s1 = $"{datePrefix}{idTypeHex}";

            var parentIdType = "01";
            var parentTreasury = "1";
            var parentNetwork = "40001";
            var s2 = $"{parentIdType}{parentTreasury}{parentNetwork}";

            // Use cryptographically secure random number generator for network and sequence
            using var rng = RandomNumberGenerator.Create();
            var networkBytes = new byte[4];
            rng.GetBytes(networkBytes);
            var networkHex = BitConverter.ToString(networkBytes).Replace("-", "").ToLowerInvariant();
            var s4 = networkHex.Substring(0, 4);
            var s5 = networkHex.Substring(4, 4);

            var sequenceBytes = new byte[6];
            rng.GetBytes(sequenceBytes);
            var s6 = BitConverter.ToString(sequenceBytes).Replace("-", "").ToLowerInvariant();

            // S3 checksum covers the FULL payload (spec-compliant).
            var currencyHex = GetCurrencyHex(currency);
            var checksum = CalculateXorChecksum(s1 + s2 + currencyHex + s4 + s5 + s6);
            var s3 = $"{currencyHex}{checksum:x}";

            return $"{s1}/{s2}-{s3}-{s4}-{s5}-{s6}";
        }

        // Legacy operation prefix -> CT id-type (mirrors id-type-registry.json
        // operationPrefixMap). Longest-match on the leading tokens of the old
        // KORE-&lt;PREFIX&gt;- id (e.g. "PAYMENT-BATCH-P15" -> PAYMENT -> "14").
        private static readonly (string Prefix, string Ct)[] OperationPrefixMap =
        {
            ("KIP-RESYNC", "28"), ("CL-CANCEL", "27"), ("LP-CANCEL", "27"),
            ("CARD-CANCEL", "27"), ("ACCT-CLOSE", "27"),
            ("FULL-CYCLE", "2c"), ("BRIDGE-CYCLE", "2c"), ("PAYMENT-CYCLE", "2c"),
            ("SWIFT-CYCLE", "2c"), ("CYCLE", "2c"),
            ("GENESIS", "29"), ("PAYMENT", "22"), ("PASA", "22"),
            ("STB", "22"), ("TD", "22"),
            ("SWIFT", "24"), ("RAILS", "24"), ("CORRIDORS", "24"), ("COMPLIANCE", "24"),
            ("BRIDGES", "24"), ("SECURITY", "24"), ("AIML", "24"),
            ("GFR", "24"), ("GOAA", "24"), ("GLIB", "24"), ("GBLR", "24"), ("GFRW", "24"),
            ("KORECHAIN", "23"), ("BRIDGE", "23"), ("AUDIT", "2a"),
            ("RECALL", "21"), ("DISS", "27"),
            ("GBLSYNC", "28"), ("USBS", "28"), ("GMSV", "28"), ("SYNC", "28"),
            ("NOTR", "28"), ("HEALTH", "2b"),
        };

        internal static string OperationClassForPrefix(string operationPrefix)
        {
            var p = (operationPrefix ?? string.Empty).Trim().ToUpperInvariant();
            foreach (var (prefix, ct) in OperationPrefixMap)
            {
                if (p == prefix || p.StartsWith(prefix + "-", StringComparison.Ordinal))
                    return ct;
            }
            return "00"; // standard fallback
        }


        public string FormatKoreIdForSwiftReference(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return string.Empty; // Production: empty string return

            var cleanId = koreId.Replace("/", "").Replace("-", "");
            if (cleanId.Length > 16)
                cleanId = cleanId.Substring(0, 16);
            
            return $"KOREID{cleanId}";
        }

        public KoreIdValidationDetails ValidateWithDetails(string koreId)
        {
            var details = new KoreIdValidationDetails();
            
            if (string.IsNullOrWhiteSpace(koreId))
            {
                details.IsValid = false;
                details.ErrorMessage = "KoreID cannot be null or empty";
                return details;
            }

            details.IsPdfSpecificationFormat = PdfKoreIdPattern.IsMatch(koreId);
            details.IsValid = ValidateKoreId(koreId);
            details.Type = GetKoreIdType(koreId);

            if (details.IsPdfSpecificationFormat)
            {
                var parts = koreId.Split('/');
                if (parts.Length == 2)
                {
                    details.DateSegment = parts[0].Substring(0, 6);
                    details.IdTypeSegment = parts[0].Substring(6, 2);
                    
                    var segments = parts[1].Split('-');
                    if (segments.Length >= 5)
                    {
                        details.CurrencySegment = segments[1].Substring(0, 3);
                        details.NetworkSegment = $"{segments[2]}{segments[3]}";
                        details.SequenceSegment = segments[4];
                    }
                }
            }

            if (!details.IsValid)
            {
                details.ErrorMessage = "KoreID format validation failed - does not match any known pattern";
            }

            return details;
        }

        private static string GetIdTypeHex(string idType)
        {
            return idType.ToLower() switch
            {
                "vault" or "vlt" => "01",
                "transaction" or "txn" => "02",
                "message" or "msg" => "03",
                "voucher" or "vch" => "04",
                "krpt" or "krp" => "05",
                "lick" or "lck" => "06",
                "entity" or "ent" => "07",
                "biometric" or "bio" => "08",
                "sovereign" or "sov" => "09",
                "satellite" or "sat" => "0a",
                "asset" or "asr" => "0b",
                "clearing" or "clr" => "0c",
                "card" or "crd" => "0d",
                "pairing" or "par" => "0e",
                "settlement" or "stl" => "0f",
                "sync" or "syn" => "10",
                "broadcast" or "brd" => "11",
                "registration" or "reg" => "12",
                "deposit" => "20",
                "withdrawal" => "21",
                "payment" => "22",
                "mint" => "23",
                "settle" => "24",
                "redeem" => "25",
                "burnsell" => "26",
                "close" => "27",
                "anchorconfirm" => "28",
                "genesisorchestration" => "29",
                "audit" => "2a",
                "healthcheck" => "2b",
                "cycle" => "2c",
                "standard" or "std" => "00",
                _ => "00"
            };
        }
    }

    public static class KoreIdExtensions
    {
        public static bool IsValidKoreId(this string value)
        {
            var service = new KoreIdService();
            return service.ValidateKoreId(value);
        }

        public static KoreIdType GetKoreIdType(this string value)
        {
            var service = new KoreIdService();
            return service.GetKoreIdType(value);
        }
    }

    public enum KoreIdType
    {
        Unknown,
        Standard,
        Vault,
        Transaction,
        Message,
        Voucher,
        Krpt,
        Lick,
        Entity,
        BiometricIdentity,
        SovereignRegistry,
        QuantumSatellite,
        AssetRegistry,
        ClearingChannel,
        OracleData,
        CrossChainBridge,
        ChatSession,
        ChatMessage,
        Deposit,
        Withdrawal,
        Payment,
        Mint,
        Settle,
        Redeem,
        BurnSell,
        Close,
        AnchorConfirm,
        GenesisOrchestration,
        Audit,
        HealthCheck,
        Cycle
    }
}
=======
using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    public interface IKoreIdService
    {
        string GenerateKoreId(KoreIdType type);
        bool ValidateKoreId(string koreId);
        Task<KoreIdAsyncValidationResult> ValidateKoreIdAsync(string koreId, CancellationToken ct = default);
        KoreIdType GetKoreIdType(string koreId);
        string GenerateTransactionKoreId();
        string GenerateEntityKoreId();
        string GenerateVaultKoreId();
        string GenerateSpecialKoreId(string specialType, string suffix);
        string GenerateCertificateKoreId();
        string GenerateDisplayId(string koreId);
        string FormatKoreIdForDisplay(string koreId);
        bool IsValidKoreIdFormat(string koreId);
        string ExtractTimestampFromKoreId(string koreId);
        string GenerateKoreIdWithCustomPrefix(string prefix);
        bool IsKoreIdExpired(string koreId, TimeSpan maxAge);
        
        string GenerateCardKoreId();
        string GeneratePairingKoreId();
        string GenerateSettlementKoreId();
        string GenerateRegistrationKoreId();
        string GenerateSyncKoreId();
        string GenerateBroadcastKoreId();
        
        bool ValidatePdfSpecificationFormat(string koreId);
        string GeneratePdfSpecificationKoreId(string idType, string currency);
        string GenerateOperationalKoreId(string operationPrefix, string currency = "USD");
        string FormatKoreIdForSwiftReference(string koreId);
        KoreIdValidationDetails ValidateWithDetails(string koreId);
    }
    
    public class KoreIdValidationDetails
    {
        public bool IsValid { get; set; }
        public bool IsPdfSpecificationFormat { get; set; }
        public KoreIdType Type { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public string DateSegment { get; set; } = string.Empty;
        public string IdTypeSegment { get; set; } = string.Empty;
        public string CurrencySegment { get; set; } = string.Empty;
        public string NetworkSegment { get; set; } = string.Empty;
        public string SequenceSegment { get; set; } = string.Empty;
    }
    
    public class KoreIdAsyncValidationResult
    {
        public bool IsValid { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class KoreIdService : IKoreIdService
    {
        private static readonly Regex PdfKoreIdPattern = new(@"^[0-9]{6}[0-9a-f]{2}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", RegexOptions.Compiled);
        private static readonly Regex StandardKoreIdPattern = new(@"^KORE[0-9]{8}[A-Z0-9]{8}$", RegexOptions.Compiled);
        private static readonly Regex VaultKoreIdPattern = new(@"^KORE-VLT-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex TransactionKoreIdPattern = new(@"^KORE-TXN-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex MessageKoreIdPattern = new(@"^KORE-MSG-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex VoucherKoreIdPattern = new(@"^KORE-VCH-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex KrptKoreIdPattern = new(@"^KORE-KRP-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex LickKoreIdPattern = new(@"^KORE-LCK-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex EntityKoreIdPattern = new(@"^KORE-ENT-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex BiometricIdentityKoreIdPattern = new(@"^KORE-BIO-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex SovereignRegistryKoreIdPattern = new(@"^KORE-SOV-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex QuantumSatelliteKoreIdPattern = new(@"^KORE-SAT-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex AssetRegistryKoreIdPattern = new(@"^KORE-ASR-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex ClearingChannelKoreIdPattern = new(@"^KORE-CLR-[A-F0-9]{8}-[A-F0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex LegacyOperationalKoreIdPattern = new(
            @"^KORE-(?<prefix>[A-Z0-9]+(?:-[A-Z0-9]+)*)-(?<suffix>[A-F0-9]{8,32})$",
            RegexOptions.Compiled);
        private static readonly Regex CorridorVaultKoreIdPattern = new(@"^[A-Z0-9_]+_CORRIDOR$", RegexOptions.Compiled);
        private static readonly Regex NostroVaultKoreIdPattern = new(@"^[A-Z0-9_]+_NOMFC_[A-Z0-9_]+$", RegexOptions.Compiled);

        public string GenerateKoreId(KoreIdType type)
        {
            return type switch
            {
                KoreIdType.Vault => GenerateTypedKoreId("VLT"),
                KoreIdType.Transaction => GenerateTypedKoreId("TXN"),
                KoreIdType.Message => GenerateTypedKoreId("MSG"),
                KoreIdType.Voucher => GenerateTypedKoreId("VCH"),
                KoreIdType.Krpt => GenerateTypedKoreId("KRP"),
                KoreIdType.Lick => GenerateTypedKoreId("LCK"),
                KoreIdType.Entity => GenerateTypedKoreId("ENT"),
                KoreIdType.BiometricIdentity => GenerateTypedKoreId("BIO"),
                KoreIdType.SovereignRegistry => GenerateTypedKoreId("SOV"),
                KoreIdType.QuantumSatellite => GenerateTypedKoreId("SAT"),
                KoreIdType.AssetRegistry => GenerateTypedKoreId("ASR"),
                KoreIdType.ClearingChannel => GenerateTypedKoreId("CLR"),
                KoreIdType.ChatSession => GenerateTypedKoreId("CHS"),
                KoreIdType.ChatMessage => GenerateTypedKoreId("CHM"),
                _ => GenerateStandardKoreId()
            };
        }

        private string GenerateStandardKoreId()
        {
            // Path A cutover: new ids are canonical spec display numbers. The
            // legacy KORE<yyyyMMdd>... form is still ACCEPTED by ValidateKoreId
            // for existing persisted records.
            return GeneratePdfSpecificationKoreId("standard", "USD");
        }

        private string GenerateTypedKoreId(string typePrefix)
        {
            // Path A cutover: emit a canonical, lineage-bearing, checksum-valid
            // display number whose CT id-type encodes the type (decoded back by
            // GetKoreIdType). Legacy KORE-<TYPE>-... ids remain accepted.
            return GeneratePdfSpecificationKoreId(typePrefix, "USD");
        }

        public string GenerateTransactionKoreId()
        {
            return GenerateKoreId(KoreIdType.Transaction);
        }

        public string GenerateEntityKoreId()
        {
            return GenerateKoreId(KoreIdType.Entity);
        }

        public string GenerateVaultKoreId()
        {
            return GenerateKoreId(KoreIdType.Vault);
        }

        public string GenerateSpecialKoreId(string specialType, string suffix)
        {
            // Use cryptographically secure random number generator for production
            using var rng = RandomNumberGenerator.Create();
            var bytes = new byte[4];
            rng.GetBytes(bytes);
            var randomHex = BitConverter.ToString(bytes).Replace("-", "").ToUpperInvariant();
            return $"KORE-{specialType}-{randomHex}-{suffix}";
        }

        public string GenerateCertificateKoreId()
        {
            return GenerateKoreId(KoreIdType.AssetRegistry);
        }

        public string GenerateDisplayId(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return string.Empty; // Production: empty string return

            var type = GetKoreIdType(koreId);
            return type == KoreIdType.Unknown
                ? string.Empty
                : GenerateKoreIdDisplay(GetIdTypeHex(type.ToString()), null, "USD");
        }

        public bool ValidateKoreId(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return false;

            return PdfKoreIdPattern.IsMatch(koreId) ||
                   CorridorVaultKoreIdPattern.IsMatch(koreId) ||
                   NostroVaultKoreIdPattern.IsMatch(koreId) ||
                   StandardKoreIdPattern.IsMatch(koreId) ||
                   VaultKoreIdPattern.IsMatch(koreId) ||
                   TransactionKoreIdPattern.IsMatch(koreId) ||
                   MessageKoreIdPattern.IsMatch(koreId) ||
                   VoucherKoreIdPattern.IsMatch(koreId) ||
                   KrptKoreIdPattern.IsMatch(koreId) ||
                   LickKoreIdPattern.IsMatch(koreId) ||
                   EntityKoreIdPattern.IsMatch(koreId) ||
                   BiometricIdentityKoreIdPattern.IsMatch(koreId) ||
                   SovereignRegistryKoreIdPattern.IsMatch(koreId) ||
                   QuantumSatelliteKoreIdPattern.IsMatch(koreId) ||
                   AssetRegistryKoreIdPattern.IsMatch(koreId) ||
                   ClearingChannelKoreIdPattern.IsMatch(koreId) ||
                   TryGetLegacyOperationType(koreId, out _);
        }

        public Task<KoreIdAsyncValidationResult> ValidateKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            var isValid = ValidateKoreId(koreId);
            return Task.FromResult(new KoreIdAsyncValidationResult
            {
                IsValid = isValid,
                ErrorMessage = isValid ? string.Empty : "KoreID format validation failed"
            }); // Production: sync result wrapped
        }

        public KoreIdType GetKoreIdType(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return KoreIdType.Unknown;

            // Canonical (PDF-spec) ids encode the type in the CT id-type byte
            // (chars 6-7 of S1). Decode it so type survives the Path A cutover.
            if (PdfKoreIdPattern.IsMatch(koreId))
                return CtHexToType(koreId.Split('/')[0].Substring(6, 2));

            if (VaultKoreIdPattern.IsMatch(koreId)) return KoreIdType.Vault;
            if (TransactionKoreIdPattern.IsMatch(koreId)) return KoreIdType.Transaction;
            if (MessageKoreIdPattern.IsMatch(koreId)) return KoreIdType.Message;
            if (VoucherKoreIdPattern.IsMatch(koreId)) return KoreIdType.Voucher;
            if (KrptKoreIdPattern.IsMatch(koreId)) return KoreIdType.Krpt;
            if (LickKoreIdPattern.IsMatch(koreId)) return KoreIdType.Lick;
            if (EntityKoreIdPattern.IsMatch(koreId)) return KoreIdType.Entity;
            if (BiometricIdentityKoreIdPattern.IsMatch(koreId)) return KoreIdType.BiometricIdentity;
            if (SovereignRegistryKoreIdPattern.IsMatch(koreId)) return KoreIdType.SovereignRegistry;
            if (QuantumSatelliteKoreIdPattern.IsMatch(koreId)) return KoreIdType.QuantumSatellite;
            if (AssetRegistryKoreIdPattern.IsMatch(koreId)) return KoreIdType.AssetRegistry;
            if (ClearingChannelKoreIdPattern.IsMatch(koreId)) return KoreIdType.ClearingChannel;
            if (StandardKoreIdPattern.IsMatch(koreId)) return KoreIdType.Standard;
            if (TryGetLegacyOperationType(koreId, out var operationType)) return operationType;

            return KoreIdType.Unknown;
        }

        private static bool TryGetLegacyOperationType(string koreId, out KoreIdType type)
        {
            type = KoreIdType.Unknown;
            var match = LegacyOperationalKoreIdPattern.Match(koreId);
            if (!match.Success)
                return false;

            var ct = OperationClassForPrefix(match.Groups["prefix"].Value);
            if (ct == "00")
                return false;

            type = CtHexToType(ct);
            return type != KoreIdType.Standard && type != KoreIdType.Unknown;
        }

        // Reverse of GetIdTypeHex: canonical CT id-type byte -> KoreIdType.
        private static KoreIdType CtHexToType(string ct) => ct.ToLowerInvariant() switch
        {
            "01" => KoreIdType.Vault,
            "02" => KoreIdType.Transaction,
            "03" => KoreIdType.Message,
            "04" => KoreIdType.Voucher,
            "05" => KoreIdType.Krpt,
            "06" => KoreIdType.Lick,
            "07" => KoreIdType.Entity,
            "08" => KoreIdType.BiometricIdentity,
            "09" => KoreIdType.SovereignRegistry,
            "0a" => KoreIdType.QuantumSatellite,
            "0b" => KoreIdType.AssetRegistry,
            "0c" => KoreIdType.ClearingChannel,
            "20" => KoreIdType.Deposit,
            "21" => KoreIdType.Withdrawal,
            "22" => KoreIdType.Payment,
            "23" => KoreIdType.Mint,
            "24" => KoreIdType.Settle,
            "25" => KoreIdType.Redeem,
            "26" => KoreIdType.BurnSell,
            "27" => KoreIdType.Close,
            "28" => KoreIdType.AnchorConfirm,
            "29" => KoreIdType.GenesisOrchestration,
            "2a" => KoreIdType.Audit,
            "2b" => KoreIdType.HealthCheck,
            "2c" => KoreIdType.Cycle,
            _ => KoreIdType.Standard,
        };

        private string GenerateKoreIdDisplay(string currentIdType, string? parentKoreId = null, string currency = "USD")
        {
            var utcNow = DateTime.UtcNow;
            var datePrefix = utcNow.ToString("ddMMyy");
            var s1 = $"{datePrefix}{currentIdType}";

            var s2 = "01140001";

            // Use cryptographically secure random number generator for network and sequence
            using var rng = RandomNumberGenerator.Create();
            var networkBytes = new byte[4];
            rng.GetBytes(networkBytes);
            var currentNetwork = BitConverter.ToString(networkBytes).Replace("-", "").ToLowerInvariant();
            var s4 = currentNetwork.Substring(0, 4);
            var s5 = currentNetwork.Substring(4, 4);

            var sequenceBytes = new byte[6];
            rng.GetBytes(sequenceBytes);
            var s6 = BitConverter.ToString(sequenceBytes).Replace("-", "").ToLowerInvariant();

            // S3 = CCC (currency) + CK, where CK is the XOR checksum over the
            // FULL payload (s1+s2+ccc+s4+s5+s6) per the KoreID Display Number
            // spec — NOT only over the currency nibbles.
            var currencyHex = GetCurrencyHex(currency);
            var checksum = CalculateXorChecksum(s1 + s2 + currencyHex + s4 + s5 + s6);
            var s3 = $"{currencyHex}{checksum:x}";

            return $"{s1}/{s2}-{s3}-{s4}-{s5}-{s6}";
        }

        private string GetCurrencyHex(string currency)
        {
            // S3 CCC = the ISO-4217 NUMERIC code rendered as 3 hex digits, matching
            // the canonical Python currency_iso_to_hex (e.g. USD 840 -> "348"), so a
            // display number decodes to the same currency across .NET and Python.
            var isoNumeric = new Dictionary<string, int>
            {
                { "EUR", 978 },
                { "USD", 840 },
                { "GBP", 826 },
                { "ZAR", 710 },
                { "AED", 784 }
            };

            if (isoNumeric.TryGetValue(currency, out var code))
                return code.ToString("x").PadLeft(3, '0');

            // Fallback: hash the 3-letter code into the [0,4095] hex space.
            var bytes = System.Text.Encoding.ASCII.GetBytes(currency.PadRight(3).Substring(0, 3));
            var fallback = ((bytes[0] << 4) ^ (bytes[1] << 2) ^ bytes[2]) & 0xFFF;
            return fallback.ToString("x").PadLeft(3, '0');
        }

        private int CalculateXorChecksum(string hexPayload)
        {
            // Single-nibble XOR over EVERY hex nibble of the payload (spec CK).
            int acc = 0;
            foreach (var ch in hexPayload.ToLowerInvariant())
            {
                acc ^= int.Parse(ch.ToString(), System.Globalization.NumberStyles.HexNumber);
            }
            return acc & 0xF;
        }

        public string FormatKoreIdForDisplay(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return string.Empty; // Production: empty string return

            return koreId;
        }

        public bool IsValidKoreIdFormat(string koreId)
        {
            return ValidateKoreId(koreId);
        }

        public string ExtractTimestampFromKoreId(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId) || koreId.Length < 12)
                return string.Empty; // Production: empty string return

            // Canonical (PDF-spec) format: DDMMYYTT/... -> S1 date is ddMMyy.
            // Normalise to yyyyMMdd so IsKoreIdExpired can parse it uniformly.
            if (koreId.Contains('/') && PdfKoreIdPattern.IsMatch(koreId))
            {
                var d = koreId.Substring(0, 6); // ddMMyy
                if (DateTime.TryParseExact(d, "ddMMyy", null,
                        System.Globalization.DateTimeStyles.None, out var dt))
                    return dt.ToString("yyyyMMdd");
                return string.Empty;
            }

            // Typed format: KORE-XXX-YYYYMMDD-... (date at index 9)
            if (koreId.Length >= 17 && koreId[4] == '-' && koreId[8] == '-')
                return koreId.Substring(9, 8);

            // Standard format: KOREYYYYMMDDrandom (date at index 4)
            if (koreId.Length >= 12)
                return koreId.Substring(4, 8);

            return string.Empty;
        }

        public string GenerateKoreIdWithCustomPrefix(string prefix)
        {
            if (string.IsNullOrWhiteSpace(prefix))
                prefix = "KORE";

            var timestamp = DateTime.UtcNow;
            var randomPart = GenerateRandomAlphanumeric(8);
            return $"{prefix}{timestamp:yyyyMMdd}{randomPart}";
        }

        public bool IsKoreIdExpired(string koreId, TimeSpan maxAge)
        {
            var timestampStr = ExtractTimestampFromKoreId(koreId);
            if (string.IsNullOrEmpty(timestampStr))
                return true;

            if (!DateTime.TryParseExact(timestampStr, "yyyyMMdd", null, System.Globalization.DateTimeStyles.None, out var timestamp))
                return true;

            return DateTime.UtcNow - timestamp > maxAge;
        }

        private string GenerateRandomAlphanumeric(int length)
        {
            // Use cryptographically secure random number generator for production
            const string chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
            using var rng = RandomNumberGenerator.Create();
            var bytes = new byte[length];
            rng.GetBytes(bytes);
            var result = new char[length];
            for (int i = 0; i < length; i++)
            {
                result[i] = chars[bytes[i] % chars.Length];
            }
            return new string(result);
        }

        public string GenerateCardKoreId()
        {
            return GenerateTypedKoreId("CRD");
        }

        public string GeneratePairingKoreId()
        {
            return GenerateTypedKoreId("PAR");
        }

        public string GenerateSettlementKoreId()
        {
            return GenerateTypedKoreId("STL");
        }

        public string GenerateRegistrationKoreId()
        {
            return GenerateTypedKoreId("REG");
        }

        public string GenerateSyncKoreId()
        {
            return GenerateTypedKoreId("SYN");
        }

        public string GenerateBroadcastKoreId()
        {
            return GenerateTypedKoreId("BRD");
        }

        public bool ValidatePdfSpecificationFormat(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return false;
            return PdfKoreIdPattern.IsMatch(koreId);
        }

        public string GeneratePdfSpecificationKoreId(string idType, string currency)
        {
            return BuildCanonicalDisplayFromCt(GetIdTypeHex(idType), currency);
        }

        /// <summary>
        /// Generate a canonical KoreID for an operational context, mapping a
        /// legacy operation prefix (e.g. "GFR", "PASA-CROSS", "PAYMENT-P15") to
        /// its CT id-type per config/koreid/id-type-registry.json so the
        /// operation class stays recoverable from the id. Replaces the legacy
        /// KORE-&lt;PREFIX&gt;- minters on the money-path orchestrators.
        /// </summary>
        public string GenerateOperationalKoreId(string operationPrefix, string currency = "USD")
        {
            return BuildCanonicalDisplayFromCt(OperationClassForPrefix(operationPrefix), currency);
        }

        /// <summary>
        /// Static convenience for callers without a DI-resolved service (e.g.
        /// orchestrator-local minters migrating off legacy KORE-&lt;PREFIX&gt;-
        /// ids). Emits a canonical KoreID whose CT encodes the operation class.
        /// </summary>
        public static string OperationalKoreId(string operationPrefix, string currency = "USD")
        {
            return new KoreIdService().GenerateOperationalKoreId(operationPrefix, currency);
        }

        private string BuildCanonicalDisplayFromCt(string idTypeHex, string currency)
        {
            var utcNow = DateTime.UtcNow;
            var datePrefix = utcNow.ToString("ddMMyy");
            var s1 = $"{datePrefix}{idTypeHex}";

            var parentIdType = "01";
            var parentTreasury = "1";
            var parentNetwork = "40001";
            var s2 = $"{parentIdType}{parentTreasury}{parentNetwork}";

            // Use cryptographically secure random number generator for network and sequence
            using var rng = RandomNumberGenerator.Create();
            var networkBytes = new byte[4];
            rng.GetBytes(networkBytes);
            var networkHex = BitConverter.ToString(networkBytes).Replace("-", "").ToLowerInvariant();
            var s4 = networkHex.Substring(0, 4);
            var s5 = networkHex.Substring(4, 4);

            var sequenceBytes = new byte[6];
            rng.GetBytes(sequenceBytes);
            var s6 = BitConverter.ToString(sequenceBytes).Replace("-", "").ToLowerInvariant();

            // S3 checksum covers the FULL payload (spec-compliant).
            var currencyHex = GetCurrencyHex(currency);
            var checksum = CalculateXorChecksum(s1 + s2 + currencyHex + s4 + s5 + s6);
            var s3 = $"{currencyHex}{checksum:x}";

            return $"{s1}/{s2}-{s3}-{s4}-{s5}-{s6}";
        }

        // Legacy operation prefix -> CT id-type (mirrors id-type-registry.json
        // operationPrefixMap). Longest-match on the leading tokens of the old
        // KORE-&lt;PREFIX&gt;- id (e.g. "PAYMENT-BATCH-P15" -> PAYMENT -> "14").
        private static readonly (string Prefix, string Ct)[] OperationPrefixMap =
        {
            ("KIP-RESYNC", "28"), ("CL-CANCEL", "27"), ("LP-CANCEL", "27"),
            ("CARD-CANCEL", "27"), ("ACCT-CLOSE", "27"),
            ("FULL-CYCLE", "2c"), ("BRIDGE-CYCLE", "2c"), ("PAYMENT-CYCLE", "2c"),
            ("SWIFT-CYCLE", "2c"), ("CYCLE", "2c"),
            ("GENESIS", "29"), ("PAYMENT", "22"), ("PASA", "22"),
            ("STB", "22"), ("TD", "22"),
            ("SWIFT", "24"), ("RAILS", "24"), ("CORRIDORS", "24"), ("COMPLIANCE", "24"),
            ("BRIDGES", "24"), ("SECURITY", "24"), ("AIML", "24"),
            ("GFR", "24"), ("GOAA", "24"), ("GLIB", "24"), ("GBLR", "24"), ("GFRW", "24"),
            ("KORECHAIN", "23"), ("BRIDGE", "23"), ("AUDIT", "2a"),
            ("RECALL", "21"), ("DISS", "27"),
            ("GBLSYNC", "28"), ("USBS", "28"), ("GMSV", "28"), ("SYNC", "28"),
            ("NOTR", "28"), ("HEALTH", "2b"),
        };

        internal static string OperationClassForPrefix(string operationPrefix)
        {
            var p = (operationPrefix ?? string.Empty).Trim().ToUpperInvariant();
            foreach (var (prefix, ct) in OperationPrefixMap)
            {
                if (p == prefix || p.StartsWith(prefix + "-", StringComparison.Ordinal))
                    return ct;
            }
            return "00"; // standard fallback
        }


        public string FormatKoreIdForSwiftReference(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return string.Empty; // Production: empty string return

            var cleanId = koreId.Replace("/", "").Replace("-", "");
            if (cleanId.Length > 16)
                cleanId = cleanId.Substring(0, 16);
            
            return $"KOREID{cleanId}";
        }

        public KoreIdValidationDetails ValidateWithDetails(string koreId)
        {
            var details = new KoreIdValidationDetails();
            
            if (string.IsNullOrWhiteSpace(koreId))
            {
                details.IsValid = false;
                details.ErrorMessage = "KoreID cannot be null or empty";
                return details;
            }

            details.IsPdfSpecificationFormat = PdfKoreIdPattern.IsMatch(koreId);
            details.IsValid = ValidateKoreId(koreId);
            details.Type = GetKoreIdType(koreId);

            if (details.IsPdfSpecificationFormat)
            {
                var parts = koreId.Split('/');
                if (parts.Length == 2)
                {
                    details.DateSegment = parts[0].Substring(0, 6);
                    details.IdTypeSegment = parts[0].Substring(6, 2);
                    
                    var segments = parts[1].Split('-');
                    if (segments.Length >= 5)
                    {
                        details.CurrencySegment = segments[1].Substring(0, 3);
                        details.NetworkSegment = $"{segments[2]}{segments[3]}";
                        details.SequenceSegment = segments[4];
                    }
                }
            }

            if (!details.IsValid)
            {
                details.ErrorMessage = "KoreID format validation failed - does not match any known pattern";
            }

            return details;
        }

        private static string GetIdTypeHex(string idType)
        {
            return idType.ToLower() switch
            {
                "vault" or "vlt" => "01",
                "transaction" or "txn" => "02",
                "message" or "msg" => "03",
                "voucher" or "vch" => "04",
                "krpt" or "krp" => "05",
                "lick" or "lck" => "06",
                "entity" or "ent" => "07",
                "biometric" or "bio" => "08",
                "sovereign" or "sov" => "09",
                "satellite" or "sat" => "0a",
                "asset" or "asr" => "0b",
                "clearing" or "clr" => "0c",
                "card" or "crd" => "0d",
                "pairing" or "par" => "0e",
                "settlement" or "stl" => "0f",
                "sync" or "syn" => "10",
                "broadcast" or "brd" => "11",
                "registration" or "reg" => "12",
                "deposit" => "20",
                "withdrawal" => "21",
                "payment" => "22",
                "mint" => "23",
                "settle" => "24",
                "redeem" => "25",
                "burnsell" => "26",
                "close" => "27",
                "anchorconfirm" => "28",
                "genesisorchestration" => "29",
                "audit" => "2a",
                "healthcheck" => "2b",
                "cycle" => "2c",
                "standard" or "std" => "00",
                _ => "00"
            };
        }
    }

    public static class KoreIdExtensions
    {
        public static bool IsValidKoreId(this string value)
        {
            var service = new KoreIdService();
            return service.ValidateKoreId(value);
        }

        public static KoreIdType GetKoreIdType(this string value)
        {
            var service = new KoreIdService();
            return service.GetKoreIdType(value);
        }
    }

    public enum KoreIdType
    {
        Unknown,
        Standard,
        Vault,
        Transaction,
        Message,
        Voucher,
        Krpt,
        Lick,
        Entity,
        BiometricIdentity,
        SovereignRegistry,
        QuantumSatellite,
        AssetRegistry,
        ClearingChannel,
        OracleData,
        CrossChainBridge,
        ChatSession,
        ChatMessage,
        Deposit,
        Withdrawal,
        Payment,
        Mint,
        Settle,
        Redeem,
        BurnSell,
        Close,
        AnchorConfirm,
        GenesisOrchestration,
        Audit,
        HealthCheck,
        Cycle
    }
}
>>>>>>> origin/main
