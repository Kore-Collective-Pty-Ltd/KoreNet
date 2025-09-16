using System;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

namespace Common.Fabric.Services
{
    public interface IKoreIdService
    {
        string GenerateKoreId(KoreIdType type = KoreIdType.Standard);
<<<<<<< HEAD
        Task<string> GenerateKoreIdDisplayAsync(string currentIdType, string parentKoreId = null, string currency = "USD");
=======
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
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
<<<<<<< HEAD
        string GenerateCertificateKoreId();
        string GenerateSpecialKoreId(string prefix, string typeCode);
        bool ValidateKoreId(string koreId);
        Task<bool> ValidateKoreIdDisplayAsync(string displayId);
        Task<Guid?> GetFullGuidAsync(string displayId);
        KoreIdType GetKoreIdType(string koreId);
    }

    public interface IKoreIdDisplayService
    {
        Task<string> GenerateKoreIdDisplayAsync(string currentIdType, string parentKoreId = null, string currency = "USD");
        Task<bool> ValidateKoreIdDisplayAsync(string displayId);
        Task<Guid?> GetFullGuidAsync(string displayId);
    }

=======
        bool ValidateKoreId(string koreId);
        KoreIdType GetKoreIdType(string koreId);
    }

>>>>>>> origin/devin/1751987623-production-blockchain-transfers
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

<<<<<<< HEAD
    public class KoreIdService : IKoreIdService, IKoreIdDisplayService
    {
        private static readonly Regex PdfKoreIdPattern = new(@"^[0-9]{6}[0-9a-f]{2}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", RegexOptions.Compiled);
=======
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
>>>>>>> origin/devin/1751987623-production-blockchain-transfers

        public string GenerateKoreId(KoreIdType type = KoreIdType.Standard)
        {
            var typeCode = type switch
            {
                KoreIdType.Vault => "01",
<<<<<<< HEAD
                KoreIdType.Transaction => "02",
=======
                KoreIdType.Transaction => "02", 
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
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
<<<<<<< HEAD

=======
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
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
<<<<<<< HEAD
            return GenerateKoreIdDisplay("08", null, "USD");
=======
            return GenerateTypedKoreId("BIO");
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        }

        public string GenerateSovereignRegistryKoreId()
        {
<<<<<<< HEAD
            return GenerateKoreIdDisplay("09", null, "USD");
=======
            return GenerateTypedKoreId("SOV");
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        }

        public string GenerateQuantumSatelliteKoreId()
        {
<<<<<<< HEAD
            return GenerateKoreIdDisplay("0a", null, "USD");
=======
            return GenerateTypedKoreId("SAT");
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        }

        public string GenerateAssetRegistryKoreId()
        {
<<<<<<< HEAD
            return GenerateKoreIdDisplay("0b", null, "USD");
=======
            return GenerateTypedKoreId("ASR");
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        }

        public string GenerateClearingChannelKoreId()
        {
<<<<<<< HEAD
            return GenerateKoreIdDisplay("0c", null, "USD");
        }

        public string GenerateCertificateKoreId()
        {
            return GenerateKoreIdDisplay("05", null, "USD");
        }

        public string GenerateSpecialKoreId(string prefix, string typeCode)
        {
            var baseKoreId = GenerateKoreIdDisplay(typeCode, null, "USD");
            return baseKoreId.Replace(baseKoreId.Substring(0, 8),
                DateTime.UtcNow.ToString("ddMMyy") + prefix.Substring(0, Math.Min(2, prefix.Length)).ToUpper());
=======
            return GenerateTypedKoreId("CLR");
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        }

        public bool ValidateKoreId(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return false;

<<<<<<< HEAD
            return PdfKoreIdPattern.IsMatch(koreId);
        }

        public async Task<bool> ValidateKoreIdDisplayAsync(string displayId)
        {
            if (string.IsNullOrEmpty(displayId) || displayId.Length != 34)
                return false;

            try
            {
                var parts = displayId.Split('/');
                if (parts.Length != 2) return false;

                var s1 = parts[0];
                var remaining = parts[1].Split('-');
                if (remaining.Length != 5) return false;

                if (s1.Length != 8) return false;
                if (!DateTime.TryParseExact(s1.Substring(0, 6), "ddMMyy", null, System.Globalization.DateTimeStyles.None, out _))
                    return false;

                if (remaining[0].Length != 8 ||
                    remaining[1].Length != 4 ||
                    remaining[2].Length != 4 ||
                    remaining[3].Length != 4 ||
                    remaining[4].Length != 12)
                    return false;

                return true;
            }
            catch
            {
                return false;
            }
        }

        public async Task<Guid?> GetFullGuidAsync(string displayId)
        {
            if (string.IsNullOrEmpty(displayId))
                return null;

            var bytes = System.Text.Encoding.UTF8.GetBytes(displayId);
            var hash = System.Security.Cryptography.MD5.HashData(bytes);
            return new Guid(hash);
=======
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
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        }

        public KoreIdType GetKoreIdType(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                throw new ArgumentException("KoreId cannot be null or empty", nameof(koreId));

<<<<<<< HEAD
            if (!PdfKoreIdPattern.IsMatch(koreId))
                throw new ArgumentException("KoreId must follow PDF specification format", nameof(koreId));
=======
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
>>>>>>> origin/devin/1751987623-production-blockchain-transfers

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

<<<<<<< HEAD
        public async Task<string> GenerateKoreIdDisplayAsync(string currentIdType, string parentKoreId = null, string currency = "USD")
        {
            var utcNow = DateTime.UtcNow;
            var datePrefix = utcNow.ToString("ddMMyy");
            var s1 = $"{datePrefix}{currentIdType.PadLeft(2, '0')}";

            var parentIdType = await GetParentIdTypeAsync(parentKoreId) ?? "01";
            var parentTreasury = await GetParentTreasuryAsync(parentKoreId) ?? "1";
            var parentNetwork = await GetParentNetworkAsync(parentKoreId) ?? "40001";
            var s2 = $"{parentIdType}{parentTreasury}{parentNetwork}";

            var currencyHex = await GetCurrencyHexAsync(currency);
            var checksum = CalculateXorChecksum(currencyHex);
            var s3 = $"{currencyHex}{checksum:x}";

            var currentNetwork = await GetCurrentNetworkAsync() ?? "0a1b03e8";
            var s4 = currentNetwork.Substring(0, 4);
            var s5 = currentNetwork.Substring(4, 4);

            var monthYear = utcNow.ToString("MMyy");
            var currentTreasury = await GetCurrentTreasuryAsync() ?? "0";
            var sequences = await UpsertSequenceAsync(monthYear, currentIdType, currentTreasury, parentNetwork, currencyHex);
            var nonce = GenerateNonce();
            var s6 = $"{sequences.ParentSeq:x4}{currentTreasury}{sequences.CurrentSeq:x4}{nonce:x3}";

            var displayId = $"{s1}/{s2}-{s3}-{s4}-{s5}-{s6}";

            var fullGuid = Guid.NewGuid();
            await StoreGuidLinkageAsync(displayId, fullGuid);

            return displayId;
        }

        private string GenerateKoreIdDisplay(string currentIdType, string parentKoreId = null, string currency = "USD")
        {
            return GenerateKoreIdDisplayAsync(currentIdType, parentKoreId, currency).GetAwaiter().GetResult();
        }

        private async Task<string> GetParentIdTypeAsync(string parentKoreId)
        {
            if (string.IsNullOrEmpty(parentKoreId))
                return "01";

            await Task.Delay(1);
            return "01";
        }

        private async Task<string> GetParentTreasuryAsync(string parentKoreId)
        {
            if (string.IsNullOrEmpty(parentKoreId))
                return "1";

            await Task.Delay(1);
            return "1";
        }

        private async Task<string> GetParentNetworkAsync(string parentKoreId)
        {
            if (string.IsNullOrEmpty(parentKoreId))
                return "40001";

            await Task.Delay(1);
            return "40001";
        }

        private async Task<string> GetCurrencyHexAsync(string currency)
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

        private async Task<string> GetCurrentNetworkAsync()
        {
            await Task.Delay(1);
            return "0a1b03e8";
        }

        private async Task<string> GetCurrentTreasuryAsync()
        {
            await Task.Delay(1);
            return "0";
        }

        private async Task<(int ParentSeq, int CurrentSeq)> UpsertSequenceAsync(string mmyy, string ct, string t, string net, string ccc)
        {
            await Task.Delay(1);
            var parentSeq = 1;
            var currentSeq = new Random().Next(1, 0xFFFF);
            return (parentSeq, currentSeq);
        }

        private async Task StoreGuidLinkageAsync(string displayId, Guid fullGuid)
        {
            await Task.Delay(1);
=======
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
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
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
<<<<<<< HEAD

=======
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            if (currencyMappings.TryGetValue(currency, out var hex))
                return hex;

            var bytes = System.Text.Encoding.ASCII.GetBytes(currency.PadRight(3).Substring(0, 3));
            return $"{bytes[0]:x2}{bytes[1]:x2}{bytes[2]:x2}".Substring(0, 3);
        }

        private int CalculateXorChecksum(string currencyHex)
        {
<<<<<<< HEAD
            if (currencyHex.Length != 3) return 0;

=======
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            return int.Parse(currencyHex[0].ToString(), System.Globalization.NumberStyles.HexNumber) ^
                   int.Parse(currencyHex[1].ToString(), System.Globalization.NumberStyles.HexNumber) ^
                   int.Parse(currencyHex[2].ToString(), System.Globalization.NumberStyles.HexNumber);
        }

<<<<<<< HEAD
        private int GenerateNonce()
        {
            return new Random().Next(0, 0xFFF);
        }

=======
        private string GenerateTypedKoreId(string typePrefix)
        {
            var random = new Random();
            var part1 = random.Next(10000000, 99999999).ToString("X8");
            var part2 = random.Next(1000, 9999).ToString("X4");
            return $"KORE-{typePrefix}-{part1}-{part2}";
        }
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
    }

    public static class KoreIdExtensions
    {
        public static bool IsValidKoreId(this string value)
        {
<<<<<<< HEAD
            if (string.IsNullOrWhiteSpace(value))
                return false;

            var pdfPattern = @"^[0-9]{6}[0-9a-f]{2}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$";
            return System.Text.RegularExpressions.Regex.IsMatch(value, pdfPattern);
=======
            var service = new KoreIdService();
            return service.ValidateKoreId(value);
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        }

        public static KoreIdType GetKoreIdType(this string value)
        {
<<<<<<< HEAD
            if (string.IsNullOrWhiteSpace(value) || !value.IsValidKoreId())
                return KoreIdType.Standard;

            var typeCode = value.Substring(6, 2);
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
=======
            var service = new KoreIdService();
            return service.GetKoreIdType(value);
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        }
    }
}
