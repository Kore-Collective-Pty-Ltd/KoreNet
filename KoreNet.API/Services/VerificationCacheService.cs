using System;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;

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
        Task SaveMetaAsync(VerificationMeta meta);
        Task<VerificationMeta?> GetMetaAsync(string koreId);
        Task<VerificationMeta?> GetMetaByBondIdAsync(string bondId);
        Task SavePdfAsync(string koreId, byte[] bytes, string sha256Hex);
        Task<(byte[]? bytes, string? sha256Hex)> GetPdfAsync(string koreId);
    }

    public sealed class VerificationCacheService : IVerificationCacheService
    {
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions MetaTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(365) };
        private static readonly DistributedCacheEntryOptions PdfTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(90) };

        private record PdfEntry(byte[] Bytes, string Sha);

        public VerificationCacheService(IDistributedCache cache)
        {
            _cache = cache;
        }

        public async Task SaveMetaAsync(VerificationMeta meta)
        {
            var json = JsonSerializer.Serialize(meta);
            await _cache.SetStringAsync($"verify:meta:{meta.KoreId}", json, MetaTtl);
            if (!string.IsNullOrWhiteSpace(meta.BondId))
                await _cache.SetStringAsync($"verify:bond:{meta.BondId}", meta.KoreId, MetaTtl);
        }

        public async Task<VerificationMeta?> GetMetaAsync(string koreId)
        {
            var raw = await _cache.GetStringAsync($"verify:meta:{koreId}");
            return raw != null ? JsonSerializer.Deserialize<VerificationMeta>(raw) : null;
        }

        public async Task<VerificationMeta?> GetMetaByBondIdAsync(string bondId)
        {
            var koreId = await _cache.GetStringAsync($"verify:bond:{bondId}");
            return koreId != null ? await GetMetaAsync(koreId) : null;
        }

        public async Task SavePdfAsync(string koreId, byte[] bytes, string sha256Hex)
        {
            var entry = new PdfEntry(bytes, sha256Hex);
            await _cache.SetStringAsync($"verify:pdf:{koreId}", JsonSerializer.Serialize(entry), PdfTtl);
        }

        public async Task<(byte[]? bytes, string? sha256Hex)> GetPdfAsync(string koreId)
        {
            var raw = await _cache.GetStringAsync($"verify:pdf:{koreId}");
            if (raw == null) return (null, null);
            var entry = JsonSerializer.Deserialize<PdfEntry>(raw)!;
            return (entry.Bytes, entry.Sha);
        }
    }
}
