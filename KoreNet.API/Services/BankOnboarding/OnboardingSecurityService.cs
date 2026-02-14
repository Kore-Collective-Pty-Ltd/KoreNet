using System;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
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
        private readonly System.Collections.Concurrent.ConcurrentDictionary<string, string> _idempotencyStore = new();

        public OnboardingSecurityService(
            ILogger<OnboardingSecurityService> logger,
            IConfiguration configuration)
        {
            _logger = logger;
            _configuration = configuration;
        }

        public Task<bool> ValidateSignatureAsync(string payload, string signature, string timestamp)
        {
            try
            {
                var secret = _configuration["Onboarding:SigningSecret"] ?? _configuration["LICK:HmacSecret"] ?? "";
                if (string.IsNullOrEmpty(secret))
                {
                    _logger.LogWarning("No signing secret configured, skipping signature validation");
                    return Task.FromResult(true);
                }

                var dataToSign = $"{payload}\n{timestamp}";
                using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
                var computedHash = hmac.ComputeHash(Encoding.UTF8.GetBytes(dataToSign));
                var computedSignature = Convert.ToHexString(computedHash).ToLower();

                var isValid = string.Equals(computedSignature, signature, StringComparison.OrdinalIgnoreCase);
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

        public Task<bool> CheckIdempotencyAsync(string idempotencyKey)
        {
            if (string.IsNullOrEmpty(idempotencyKey))
                return Task.FromResult(false);

            var exists = _idempotencyStore.ContainsKey(idempotencyKey);
            return Task.FromResult(!exists);
        }

        public Task RecordIdempotencyAsync(string idempotencyKey, string applicationId)
        {
            _idempotencyStore.TryAdd(idempotencyKey, applicationId);
            return Task.CompletedTask;
        }

        public string ComputeAuditHash(string data)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hashBytes).ToLower();
        }
    }
}
