using System;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

namespace Common.Fabric.Services
{
    public interface IKoreIdService
    {
        string GenerateKoreId(KoreIdType type = KoreIdType.Standard);
        string GenerateVaultKoreId();
        string GenerateTransactionKoreId();
        string GenerateMessageKoreId();
        string GenerateVoucherKoreId();
        string GenerateKrptKoreId();
        string GenerateLickKoreId();
        string GenerateEntityKoreId();
        string GenerateBiometricIdentityKoreId();
        string GenerateSovereignRegistryKoreId();
        string GenerateQuantumSatelliteKoreId();
        string GenerateAssetRegistryKoreId();
        string GenerateClearingChannelKoreId();
        bool ValidateKoreId(string koreId);
        KoreIdType GetKoreIdType(string koreId);
    }

    public enum KoreIdType
    {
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
        CrossChainBridge

    }

    public class KoreIdService : IKoreIdService
    {
        private static readonly Regex PdfKoreIdPattern = new(@"^[0-9]{6}[0-9a-f]{2}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", RegexOptions.Compiled);
        private static readonly Regex StandardKoreIdPattern = new(@"^KORE-[A-Z0-9]{8}-[A-Z0-9]{4}-[A-Z0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex VaultKoreIdPattern = new(@"^KORE-VLT-[A-Z0-9]{8}-[A-Z0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex TransactionKoreIdPattern = new(@"^KORE-TXN-[A-Z0-9]{8}-[A-Z0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex MessageKoreIdPattern = new(@"^KORE-MSG-[A-Z0-9]{8}-[A-Z0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex VoucherKoreIdPattern = new(@"^KORE-VCH-[A-Z0-9]{8}-[A-Z0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex KrptKoreIdPattern = new(@"^KORE-KRP-[A-Z0-9]{8}-[A-Z0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex LickKoreIdPattern = new(@"^KORE-LCK-[A-Z0-9]{8}-[A-Z0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex EntityKoreIdPattern = new(@"^KORE-ENT-[A-Z0-9]{8}-[A-Z0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex BiometricIdentityKoreIdPattern = new(@"^KORE-BIO-[A-Z0-9]{8}-[A-Z0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex SovereignRegistryKoreIdPattern = new(@"^KORE-SOV-[A-Z0-9]{8}-[A-Z0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex QuantumSatelliteKoreIdPattern = new(@"^KORE-SAT-[A-Z0-9]{8}-[A-Z0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex AssetRegistryKoreIdPattern = new(@"^KORE-ASR-[A-Z0-9]{8}-[A-Z0-9]{4}$", RegexOptions.Compiled);
        private static readonly Regex ClearingChannelKoreIdPattern = new(@"^KORE-CLR-[A-Z0-9]{8}-[A-Z0-9]{4}$", RegexOptions.Compiled);

        public string GenerateKoreId(KoreIdType type = KoreIdType.Standard)
        {
            var typeCode = type switch
            {
                KoreIdType.Vault => "01",
                KoreIdType.Transaction => "02", 
                KoreIdType.Message => "03",
                KoreIdType.Voucher => "04",
                KoreIdType.Krpt => "05",
                KoreIdType.Lick => "06",
                KoreIdType.Entity => "07",
                KoreIdType.BiometricIdentity => "08",
                KoreIdType.SovereignRegistry => "09",
                KoreIdType.QuantumSatellite => "0a",
                KoreIdType.OracleData => "0b",
                KoreIdType.CrossChainBridge => "0c",
                _ => "00"
            };
            
            return GenerateKoreIdDisplay(typeCode, null, "USD");
        }

        public string GenerateVaultKoreId()
        {
            return GenerateKoreIdDisplay("01", null, "USD");
        }

        public string GenerateTransactionKoreId()
        {
            return GenerateKoreIdDisplay("02", null, "USD");
        }

        public string GenerateMessageKoreId()
        {
            return GenerateKoreIdDisplay("03", null, "USD");
        }

        public string GenerateVoucherKoreId()
        {
            return GenerateKoreIdDisplay("04", null, "USD");
        }

        public string GenerateKrptKoreId()
        {
            return GenerateKoreIdDisplay("05", null, "USD");
        }

        public string GenerateLickKoreId()
        {
            return GenerateKoreIdDisplay("06", null, "USD");
        }

        public string GenerateEntityKoreId()
        {
            return GenerateKoreIdDisplay("07", null, "USD");
        }

        public string GenerateBiometricIdentityKoreId()
        {
            return GenerateTypedKoreId("BIO");
        }

        public string GenerateSovereignRegistryKoreId()
        {
            return GenerateTypedKoreId("SOV");
        }

        public string GenerateQuantumSatelliteKoreId()
        {
            return GenerateTypedKoreId("SAT");
        }

        public string GenerateAssetRegistryKoreId()
        {
            return GenerateTypedKoreId("ASR");
        }

        public string GenerateClearingChannelKoreId()
        {
            return GenerateTypedKoreId("CLR");
        }

        public bool ValidateKoreId(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return false;


            return PdfKoreIdPattern.IsMatch(koreId) ||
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

        public KoreIdType GetKoreIdType(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                throw new ArgumentException("KoreId cannot be null or empty", nameof(koreId));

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


            var typeCode = koreId.Substring(6, 2);
            return typeCode switch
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
                "0b" => KoreIdType.OracleData,
                "0c" => KoreIdType.CrossChainBridge,
                _ => KoreIdType.Standard
            };
        }

        private string GenerateKoreIdDisplay(string currentIdType, string parentKoreId = null, string currency = "USD")
        {
            var utcNow = DateTime.UtcNow;
            var datePrefix = utcNow.ToString("ddMMyy");
            var s1 = $"{datePrefix}{currentIdType}";

            var s2 = "01140001";
            
            var currencyHex = GetCurrencyHex(currency);
            var checksum = CalculateXorChecksum(currencyHex);
            var s3 = $"{currencyHex}{checksum:x}";

            var currentNetwork = "0a1b03e8";
            var s4 = currentNetwork.Substring(0, 4);
            var s5 = currentNetwork.Substring(4, 4);

            var treasury = "0";
            var parentSequence = 1;
            var currentSequence = new Random().Next(1, 0xFFFF);
            var nonce = new Random().Next(0, 0xFFF);
            var s6 = $"{parentSequence:x4}{treasury}{currentSequence:x4}{nonce:x3}";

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

        private string GenerateTypedKoreId(string typePrefix)
        {
            var random = new Random();
            var part1 = random.Next(10000000, 99999999).ToString("X8");
            var part2 = random.Next(1000, 9999).ToString("X4");
            
            return $"KORE-{typePrefix}-{part1}-{part2}";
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
}
