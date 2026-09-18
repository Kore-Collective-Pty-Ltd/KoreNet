using System;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.BankOnboarding
{
    public interface IOnboardingSecurityService
    {
        Task<bool> ValidateSignatureAsync(string payload, string signature, string timestamp);
        bool ValidateTimestampWindow(long timestamp, int windowSeconds = 300);
        Task<bool> CheckIdempotencyAsync(string idempotencyKey);
        Task RecordIdempotencyAsync(string idempotencyKey, string applicationId);
        string ComputeAuditHash(string data);
    }

    public class OnboardingSecurityService : IOnboardingSecurityService
    {
        private readonly ILogger<OnboardingSecurityService> _logger;
        private readonly IConfiguration _configuration;
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions IdempotencyTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(24) };
        private static string IdempKey(string key) => $"bankonboard:idempotency:{key}";

        public OnboardingSecurityService(
            ILogger<OnboardingSecurityService> logger,
            IConfiguration configuration,
            IDistributedCache cache)
        {
            _logger = logger;
            _configuration = configuration;
            _cache = cache;
        }

        public Task<bool> ValidateSignatureAsync(string payload, string signature, string timestamp)
        {
            try
            {
                var secret = _configuration["Onboarding:SigningSecret"] ?? _configuration["LICK:HmacSecret"] ?? "";
                if (string.IsNullOrWhiteSpace(secret))
                {
                    _logger.LogWarning("No signing secret configured, rejecting signature validation");
                    return Task.FromResult(false);
                }

                var dataToSign = $"{payload}\n{timestamp}";
                using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
                var computedHash = hmac.ComputeHash(Encoding.UTF8.GetBytes(dataToSign));
                if (string.IsNullOrEmpty(signature) || signature.Length != computedHash.Length * 2)
                    return Task.FromResult(false);
                var suppliedHash = Convert.FromHexString(signature);
                var isValid = CryptographicOperations.FixedTimeEquals(computedHash, suppliedHash);
                if (!isValid)
                {
                    _logger.LogWarning("Signature validation failed");
                }

                return Task.FromResult(isValid);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Signature validation error");
                return Task.FromResult(false);
            }
        }

        public bool ValidateTimestampWindow(long timestamp, int windowSeconds = 300)
        {
            var requestTime = DateTimeOffset.FromUnixTimeSeconds(timestamp);
            var now = DateTimeOffset.UtcNow;
            var diff = Math.Abs((now - requestTime).TotalSeconds);

            if (diff > windowSeconds)
            {
                _logger.LogWarning(
                    "Timestamp outside window: diff={DiffSeconds}s, max={MaxSeconds}s",
                    diff, windowSeconds);
                return false;
            }

            return true;
        }

        public async Task<bool> CheckIdempotencyAsync(string idempotencyKey)
        {
            if (string.IsNullOrEmpty(idempotencyKey))
                return false;
            var existing = await _cache.GetStringAsync(IdempKey(idempotencyKey));
            return existing == null; // true = new request, ok to proceed
        }

        public async Task RecordIdempotencyAsync(string idempotencyKey, string applicationId)
        {
            await _cache.SetStringAsync(IdempKey(idempotencyKey), applicationId, IdempotencyTtl);
        }

        public string ComputeAuditHash(string data)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hashBytes).ToLower();
        }
    }
}
