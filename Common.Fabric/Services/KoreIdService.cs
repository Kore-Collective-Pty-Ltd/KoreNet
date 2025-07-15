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
        ClearingChannel
        OracleData,
        CrossChainBridge

    }

    public class KoreIdService : IKoreIdService
    {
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
            return type switch
            {
                KoreIdType.Vault => GenerateVaultKoreId(),
                KoreIdType.Transaction => GenerateTransactionKoreId(),
                KoreIdType.Message => GenerateMessageKoreId(),
                KoreIdType.Voucher => GenerateVoucherKoreId(),
                KoreIdType.Krpt => GenerateKrptKoreId(),
                KoreIdType.Lick => GenerateLickKoreId(),
                KoreIdType.Entity => GenerateEntityKoreId(),
                KoreIdType.BiometricIdentity => GenerateTypedKoreId("BIO"),
                KoreIdType.SovereignRegistry => GenerateTypedKoreId("SOV"),
                KoreIdType.QuantumSatellite => GenerateTypedKoreId("QST"),
                KoreIdType.OracleData => GenerateTypedKoreId("ORC"),
                KoreIdType.CrossChainBridge => GenerateTypedKoreId("CCB"),
                _ => GenerateStandardKoreId()
            };
        }

        public string GenerateVaultKoreId()
        {
            return GenerateTypedKoreId("VLT");
        }

        public string GenerateTransactionKoreId()
        {
            return GenerateTypedKoreId("TXN");
        }

        public string GenerateMessageKoreId()
        {
            return GenerateTypedKoreId("MSG");
        }

        public string GenerateVoucherKoreId()
        {
            return GenerateTypedKoreId("VCH");
        }

        public string GenerateKrptKoreId()
        {
            return GenerateTypedKoreId("KRP");
        }

        public string GenerateLickKoreId()
        {
            return GenerateTypedKoreId("LCK");
        }

        public string GenerateEntityKoreId()
        {
            return GenerateTypedKoreId("ENT");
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

            return StandardKoreIdPattern.IsMatch(koreId) ||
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

            throw new ArgumentException($"Invalid KoreId format: {koreId}", nameof(koreId));
        }

        private string GenerateStandardKoreId()
        {
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var random = GenerateSecureRandomString(8);
            var hash = GenerateSecureRandomString(4);
            var checksum = GenerateSecureRandomString(4);

            return $"KORE-{random}-{hash}-{checksum}";
        }

        private string GenerateTypedKoreId(string typePrefix)
        {
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var random = GenerateSecureRandomString(8);
            var hash = GenerateSecureRandomString(4);

            return $"KORE-{typePrefix}-{random}-{hash}";
        }

        private string GenerateSecureRandomString(int length)
        {
            const string chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
            using var rng = RandomNumberGenerator.Create();
            var bytes = new byte[length];
            rng.GetBytes(bytes);

            var result = new StringBuilder(length);
            for (int i = 0; i < length; i++)
            {
                result.Append(chars[bytes[i] % chars.Length]);
            }

            return result.ToString();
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
