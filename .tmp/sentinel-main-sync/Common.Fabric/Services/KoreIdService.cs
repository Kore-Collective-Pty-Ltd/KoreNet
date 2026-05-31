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
            var timestamp = DateTime.UtcNow;
            var randomPart = GenerateRandomAlphanumeric(8);
            return $"KORE{timestamp:yyyyMMdd}{randomPart}";
        }

        private string GenerateTypedKoreId(string typePrefix)
        {
            // Use cryptographically secure random number generator for production
            using var rng = RandomNumberGenerator.Create();
            var bytes = new byte[6];
            rng.GetBytes(bytes);
            var randomHex = BitConverter.ToString(bytes).Replace("-", "").ToUpperInvariant();
            return $"KORE-{typePrefix}-{randomHex.Substring(0, 8)}-{randomHex.Substring(8, 4)}";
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

            return GenerateKoreIdDisplay("01", null, "USD");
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
                   ClearingChannelKoreIdPattern.IsMatch(koreId);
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

            if (PdfKoreIdPattern.IsMatch(koreId)) return KoreIdType.Standard;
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

            return KoreIdType.Unknown;
        }

        private string GenerateKoreIdDisplay(string currentIdType, string? parentKoreId = null, string currency = "USD")
        {
            var utcNow = DateTime.UtcNow;
            var datePrefix = utcNow.ToString("ddMMyy");
            var s1 = $"{datePrefix}{currentIdType}";

            var s2 = "01140001";
            
            var currencyHex = GetCurrencyHex(currency);
            var checksum = CalculateXorChecksum(currencyHex);
            var s3 = $"{currencyHex}{checksum:x}";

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

            return $"{s1}/{s2}-{s3}-{s4}-{s5}-{s6}";
        }

        private string GetCurrencyHex(string currency)
        {
            var currencyMappings = new Dictionary<string, string>
            {
                { "EUR", "978" },
                { "USD", "840" },
                { "GBP", "826" },
                { "ZAR", "710" },
                { "AED", "784" }
            };
            
            if (currencyMappings.TryGetValue(currency, out var hex))
                return hex;

            var bytes = System.Text.Encoding.ASCII.GetBytes(currency.PadRight(3).Substring(0, 3));
            return $"{bytes[0]:x2}{bytes[1]:x2}{bytes[2]:x2}".Substring(0, 3);
        }

        private int CalculateXorChecksum(string currencyHex)
        {
            return int.Parse(currencyHex[0].ToString(), System.Globalization.NumberStyles.HexNumber) ^
                   int.Parse(currencyHex[1].ToString(), System.Globalization.NumberStyles.HexNumber) ^
                   int.Parse(currencyHex[2].ToString(), System.Globalization.NumberStyles.HexNumber);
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
            var utcNow = DateTime.UtcNow;
            var datePrefix = utcNow.ToString("ddMMyy");
            
            var idTypeHex = GetIdTypeHex(idType);
            var s1 = $"{datePrefix}{idTypeHex}";

            var parentIdType = "01";
            var parentTreasury = "1";
            var parentNetwork = "40001";
            var s2 = $"{parentIdType}{parentTreasury}{parentNetwork}";
            
            var currencyHex = GetCurrencyHex(currency);
            var checksum = CalculateXorChecksum(currencyHex);
            var s3 = $"{currencyHex}{checksum:x}";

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

            return $"{s1}/{s2}-{s3}-{s4}-{s5}-{s6}";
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
                _ => "01"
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
        ChatMessage
    }
}
