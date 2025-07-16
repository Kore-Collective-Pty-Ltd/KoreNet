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
        OracleData,
        CrossChainBridge
    }

    public class KoreIdService : IKoreIdService
    {
        private static readonly Regex PdfKoreIdPattern = new(@"^[0-9]{6}[0-9a-f]{2}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", RegexOptions.Compiled);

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

        public bool ValidateKoreId(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return false;

            return PdfKoreIdPattern.IsMatch(koreId);
        }

        public KoreIdType GetKoreIdType(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                throw new ArgumentException("KoreId cannot be null or empty", nameof(koreId));

            if (!PdfKoreIdPattern.IsMatch(koreId))
                throw new ArgumentException($"Invalid KoreId format: {koreId}", nameof(koreId));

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
