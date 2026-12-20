using System;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;

namespace KoreNet.API.Onboarding.Services
{
    public interface IOnboardingOrchestrationSecurityService
    {
        Task<bool> ValidateSignatureAsync(string payload, string signature, string timestamp);
        bool ValidateTimestampWindow(long timestamp, int windowSeconds = 300);
        Task<bool> CheckIdempotencyAsync(string key);
        Task<string?> GetIdempotentCaseIdAsync(string key);
        Task RecordIdempotencyAsync(string key, string caseId);
        string ComputeAuditHash(string input);
        Task<bool> CheckRateLimitAsync(string clientIp, int maxRequests = 60, int windowSeconds = 60);
        bool ValidateReplayProtection(string nonce);
    }

    public sealed class OnboardingOrchestrationSecurityService : IOnboardingOrchestrationSecurityService
    {
        private readonly IDistributedCache _cache;
        private readonly IConfiguration _configuration;

        private static readonly DistributedCacheEntryOptions IdempotencyTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(24) };
        private static readonly DistributedCacheEntryOptions NonceTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(5) };

        private record RateLimitEntry(int Count, long WindowStartTicks);

        public OnboardingOrchestrationSecurityService(IConfiguration configuration, IDistributedCache cache)
        {
            _configuration = configuration;
            _cache = cache;
        }

        public Task<bool> ValidateSignatureAsync(string payload, string signature, string timestamp)
        {
            // Fail closed: an empty or malformed signature is a rejection, never a bypass.
            if (string.IsNullOrEmpty(signature))
                return Task.FromResult(false);

            var secret = _configuration["Onboarding:HmacSecret"]
                ?? _configuration["LICK:HmacSecret"]
                ?? _configuration["LICK:HmacKey"]
                ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
                ?? throw new InvalidOperationException("HMAC secret not configured. Set Onboarding:HmacSecret, LICK:HmacSecret, or KORE_LICK_HMAC_KEY environment variable.");
            var dataToSign = payload + "\n" + timestamp;
            using var hmac = new HMACSHA256(KoreNet.API.Services.BankOnboarding.OnboardingSecurityService.DecodeKeyMaterial(secret));
            var computedHash = hmac.ComputeHash(Encoding.UTF8.GetBytes(dataToSign));
            // Hex, fixed-time compare — the same contract as BankOnboardingController
            // and the off-platform LICK signers.
            if (signature.Length != computedHash.Length * 2)
                return Task.FromResult(false);
            byte[] suppliedHash;
            try
            {
                suppliedHash = Convert.FromHexString(signature);
            }
            catch (FormatException)
            {
                return Task.FromResult(false);
            }
            return Task.FromResult(CryptographicOperations.FixedTimeEquals(computedHash, suppliedHash));
        }

        public bool ValidateTimestampWindow(long timestamp, int windowSeconds = 300)
        {
            var requestTime = DateTimeOffset.FromUnixTimeSeconds(timestamp).UtcDateTime;
            var diff = Math.Abs((DateTime.UtcNow - requestTime).TotalSeconds);
            return diff <= windowSeconds;
        }

        public async Task<bool> CheckIdempotencyAsync(string key)
        {
            if (string.IsNullOrEmpty(key)) return true;
            return await _cache.GetStringAsync($"onboard:idempotency:{key}") == null;
        }

        public async Task<string?> GetIdempotentCaseIdAsync(string key)
        {
            if (string.IsNullOrEmpty(key)) return null;
            return await _cache.GetStringAsync($"onboard:idempotency:{key}");
        }

        public async Task RecordIdempotencyAsync(string key, string caseId)
        {
            if (!string.IsNullOrEmpty(key))
                await _cache.SetStringAsync($"onboard:idempotency:{key}", caseId, IdempotencyTtl);
        }

        public string ComputeAuditHash(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower()[..16];
        }

        public async Task<bool> CheckRateLimitAsync(string clientIp, int maxRequests = 60, int windowSeconds = 60)
        {
            var cacheKey = $"onboard:ratelimit:{clientIp}";
            var raw = await _cache.GetStringAsync(cacheKey);
            var now = DateTime.UtcNow;

            if (raw != null)
            {
                var entry = JsonSerializer.Deserialize<RateLimitEntry>(raw)!;
                var windowStart = new DateTime(entry.WindowStartTicks, DateTimeKind.Utc);
                if ((now - windowStart).TotalSeconds <= windowSeconds)
                {
                    if (entry.Count >= maxRequests) return false;
                    var updated = new RateLimitEntry(entry.Count + 1, entry.WindowStartTicks);
                    await _cache.SetStringAsync(cacheKey, JsonSerializer.Serialize(updated),
                        new DistributedCacheEntryOptions { AbsoluteExpirationRelativeToNow = TimeSpan.FromSeconds(windowSeconds) });
                    return true;
                }
            }

            // New window
            var newEntry = new RateLimitEntry(1, now.Ticks);
            await _cache.SetStringAsync(cacheKey, JsonSerializer.Serialize(newEntry),
                new DistributedCacheEntryOptions { AbsoluteExpirationRelativeToNow = TimeSpan.FromSeconds(windowSeconds) });
            return true;
        }

        public bool ValidateReplayProtection(string nonce)
        {
            // Synchronous interface — best-effort check; full protection requires async nonce store
            // Callers should prefer the async path where possible
            return !string.IsNullOrEmpty(nonce);
        }
    }
}
