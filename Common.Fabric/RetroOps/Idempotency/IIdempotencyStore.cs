using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;

namespace Common.Fabric.RetroOps.Idempotency
{
    public interface IIdempotencyStore
    {
        Task<bool> AcquireLockAsync(string key, TimeSpan ttl, CancellationToken cancellationToken = default);
        Task ReleaseLockAsync(string key, CancellationToken cancellationToken = default);
        Task MarkCompleteAsync(string key, string completionHash, DateTime completedAt, string runId, CancellationToken cancellationToken = default);
        Task<IdempotencyRecord?> GetRecordAsync(string key, CancellationToken cancellationToken = default);
        Task<bool> IsCompleteAsync(string key, CancellationToken cancellationToken = default);
        string GenerateIdempotencyKey(string txId, string uetr, DateTime originalReleaseTs, decimal amount, string currency);
    }

    public class IdempotencyKeyGenerator
    {
        public static string Generate(string txId, string uetr, DateTime originalReleaseTs, decimal amount, string currency)
        {
            var normalizedTs = originalReleaseTs.ToUniversalTime().ToString("O");
            var normalizedAmount = amount.ToString("F8", System.Globalization.CultureInfo.InvariantCulture);
            var normalizedCurrency = currency.ToUpperInvariant().Trim();
            var normalizedTxId = txId.Trim().ToUpperInvariant();
            var normalizedUetr = uetr.Trim().ToUpperInvariant();

            var composite = $"{normalizedTxId}|{normalizedUetr}|{normalizedTs}|{normalizedAmount}|{normalizedCurrency}";
            
            using var sha256 = System.Security.Cryptography.SHA256.Create();
            var hashBytes = sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(composite));
            return Convert.ToHexString(hashBytes).ToLowerInvariant();
        }
    }
}
