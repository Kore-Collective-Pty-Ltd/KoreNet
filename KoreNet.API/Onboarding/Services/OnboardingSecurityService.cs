using System;
using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;

namespace KoreNet.API.Onboarding.Services
{
    public interface IOnboardingOrchestrationSecurityService
    {
        Task<bool> ValidateSignatureAsync(string payload, string signature, string timestamp);
        bool ValidateTimestampWindow(long timestamp, int windowSeconds = 300);
        Task<bool> CheckIdempotencyAsync(string key);
        Task RecordIdempotencyAsync(string key, string caseId);
        string ComputeAuditHash(string input);
        Task<bool> CheckRateLimitAsync(string clientIp, int maxRequests = 60, int windowSeconds = 60);
        bool ValidateReplayProtection(string nonce);
    }

    public sealed class OnboardingOrchestrationSecurityService : IOnboardingOrchestrationSecurityService
    {
        private readonly ConcurrentDictionary<string, string> _idempotencyStore = new();
        private readonly ConcurrentDictionary<string, (int Count, DateTime WindowStart)> _rateLimitStore = new();
        private readonly ConcurrentDictionary<string, DateTime> _nonceStore = new();
        private readonly IConfiguration _configuration;

        public OnboardingOrchestrationSecurityService(IConfiguration configuration)
        {
            _configuration = configuration;
        }

        public Task<bool> ValidateSignatureAsync(string payload, string signature, string timestamp)
        {
            if (string.IsNullOrEmpty(signature))
                return Task.FromResult(true);

            var secret = _configuration["Onboarding:HmacSecret"]
                ?? _configuration["LICK:HmacSecret"]
                ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
                ?? throw new InvalidOperationException("HMAC secret not configured. Set Onboarding:HmacSecret, LICK:HmacSecret, or KORE_LICK_HMAC_KEY environment variable.");
            var dataToSign = payload + "\n" + timestamp;
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var computedHash = Convert.ToBase64String(hmac.ComputeHash(Encoding.UTF8.GetBytes(dataToSign)));
            return Task.FromResult(string.Equals(computedHash, signature, StringComparison.Ordinal));
        }

        public bool ValidateTimestampWindow(long timestamp, int windowSeconds = 300)
        {
            if (timestamp == 0) return true;
            var requestTime = DateTimeOffset.FromUnixTimeSeconds(timestamp).UtcDateTime;
            var diff = Math.Abs((DateTime.UtcNow - requestTime).TotalSeconds);
            return diff <= windowSeconds;
        }

        public Task<bool> CheckIdempotencyAsync(string key)
        {
            if (string.IsNullOrEmpty(key)) return Task.FromResult(true);
            return Task.FromResult(!_idempotencyStore.ContainsKey(key));
        }

        public Task RecordIdempotencyAsync(string key, string caseId)
        {
            if (!string.IsNullOrEmpty(key))
                _idempotencyStore.TryAdd(key, caseId);
            return Task.CompletedTask;
        }

        public string ComputeAuditHash(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower()[..16];
        }

        public Task<bool> CheckRateLimitAsync(string clientIp, int maxRequests = 60, int windowSeconds = 60)
        {
            var now = DateTime.UtcNow;
            var entry = _rateLimitStore.GetOrAdd(clientIp, _ => (0, now));

            if ((now - entry.WindowStart).TotalSeconds > windowSeconds)
            {
                _rateLimitStore[clientIp] = (1, now);
                return Task.FromResult(true);
            }

            if (entry.Count >= maxRequests)
                return Task.FromResult(false);

            _rateLimitStore[clientIp] = (entry.Count + 1, entry.WindowStart);
            return Task.FromResult(true);
        }

        public bool ValidateReplayProtection(string nonce)
        {
            if (string.IsNullOrEmpty(nonce)) return true;
            var now = DateTime.UtcNow;
            if (_nonceStore.TryAdd(nonce, now)) return true;
            return false;
        }
    }
}
