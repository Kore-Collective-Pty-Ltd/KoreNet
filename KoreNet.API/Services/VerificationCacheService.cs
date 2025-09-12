using System;
using System.Collections.Concurrent;

namespace KoreNet.API.Services
{
    public sealed record VerificationMeta(
        string KoreId,
        string BondId,
        string CertificateNumber,
        string VerificationUrl,
        string SecureCode,
        string LickHash,
        string QrDataUri,
        DateTime CreatedAtUtc);

    public interface IVerificationCacheService
    {
        void SaveMeta(VerificationMeta meta);
        VerificationMeta? GetMeta(string koreId);
        VerificationMeta? GetMetaByBondId(string bondId);
        void SavePdf(string koreId, byte[] bytes, string sha256Hex);
        (byte[]? bytes, string? sha256Hex) GetPdf(string koreId);
    }

    public sealed class VerificationCacheService : IVerificationCacheService
    {
        private readonly ConcurrentDictionary<string, VerificationMeta> _metaByKoreId = new();
        private readonly ConcurrentDictionary<string, string> _koreIdByBondId = new();
        private readonly ConcurrentDictionary<string, (byte[] bytes, string sha)> _pdfByKoreId = new();

        public void SaveMeta(VerificationMeta meta)
        {
            _metaByKoreId[meta.KoreId] = meta;
            if (!string.IsNullOrWhiteSpace(meta.BondId))
                _koreIdByBondId[meta.BondId] = meta.KoreId;
        }

        public VerificationMeta? GetMeta(string koreId)
        {
            return _metaByKoreId.TryGetValue(koreId, out var m) ? m : null;
        }

        public VerificationMeta? GetMetaByBondId(string bondId)
        {
            if (_koreIdByBondId.TryGetValue(bondId, out var koreId))
                return GetMeta(koreId);
            return null;
        }

        public void SavePdf(string koreId, byte[] bytes, string sha256Hex)
        {
            _pdfByKoreId[koreId] = (bytes, sha256Hex);
        }

        public (byte[]? bytes, string? sha256Hex) GetPdf(string koreId)
        {
            return _pdfByKoreId.TryGetValue(koreId, out var t) ? (t.bytes, t.sha) : (null, null);
        }
    }
}
