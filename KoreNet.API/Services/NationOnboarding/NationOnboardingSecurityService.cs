using System;
using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public class NationOnboardingSecurityService : INationOnboardingSecurityService
    {
        private readonly IConfiguration _configuration;
        private readonly ILogger<NationOnboardingSecurityService> _logger;
        private static readonly ConcurrentDictionary<string, string> IdempotencyCache = new();
        private static readonly ConcurrentDictionary<string, (string Ip, DateTime Timestamp)> GeoVelocityCache = new();

        public NationOnboardingSecurityService(IConfiguration configuration, ILogger<NationOnboardingSecurityService> logger)
        {
            _configuration = configuration;
            _logger = logger;
        }

        public bool ValidateTimestampWindow(long timestamp, int windowSeconds = 300)
        {
            var requestTime = DateTimeOffset.FromUnixTimeSeconds(timestamp).UtcDateTime;
            var now = DateTime.UtcNow;
            var diff = Math.Abs((now - requestTime).TotalSeconds);
            return diff <= windowSeconds;
        }

        public Task<bool> ValidateSignatureAsync(string payload, string signature, string timestamp)
        {
            if (string.IsNullOrEmpty(signature))
                return Task.FromResult(true);

            var secret = _configuration["NationOnboarding:HmacSecret"]
                ?? Environment.GetEnvironmentVariable("NATION_ONBOARDING_HMAC_SECRET")
                ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
                ?? throw new InvalidOperationException("HMAC secret not configured. Set NationOnboarding:HmacSecret, NATION_ONBOARDING_HMAC_SECRET, or KORE_LICK_HMAC_KEY environment variable.");

            var dataToSign = $"{payload}\n{timestamp}";
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var computedHash = Convert.ToBase64String(hmac.ComputeHash(Encoding.UTF8.GetBytes(dataToSign)));

            var isValid = computedHash == signature;
            if (!isValid)
            {
                _logger.LogWarning("Invalid signature for nation onboarding request");
            }

            return Task.FromResult(isValid);
        }

        public Task<bool> CheckIdempotencyAsync(string idempotencyKey)
        {
            if (string.IsNullOrEmpty(idempotencyKey))
                return Task.FromResult(true);

            return Task.FromResult(!IdempotencyCache.ContainsKey(idempotencyKey));
        }

        public Task RecordIdempotencyAsync(string idempotencyKey, string applicationId)
        {
            if (!string.IsNullOrEmpty(idempotencyKey))
            {
                IdempotencyCache.TryAdd(idempotencyKey, applicationId);
            }
            return Task.CompletedTask;
        }

        public string ComputeAuditHash(string data)
        {
            var hashBytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
            return BitConverter.ToString(hashBytes).Replace("-", "").ToLowerInvariant();
        }

        public Task<bool> ValidateDevicePostureAsync(string deviceInfo)
        {
            if (string.IsNullOrEmpty(deviceInfo))
                return Task.FromResult(true);

            _logger.LogInformation("Device posture validation for nation onboarding: {DeviceInfo}", deviceInfo);
            return Task.FromResult(true);
        }

        public Task<bool> DetectGeoVelocityAnomalyAsync(string userId, string currentIp)
        {
            if (GeoVelocityCache.TryGetValue(userId, out var previous))
            {
                var timeDiff = (DateTime.UtcNow - previous.Timestamp).TotalMinutes;
                if (timeDiff < 5 && previous.Ip != currentIp)
                {
                    _logger.LogWarning(
                        "Geo-velocity anomaly detected for {UserId}: IP changed from {OldIp} to {NewIp} in {Minutes}min",
                        userId, previous.Ip, currentIp, timeDiff);
                    return Task.FromResult(true);
                }
            }

            GeoVelocityCache[userId] = (currentIp, DateTime.UtcNow);
            return Task.FromResult(false);
        }

        public Task<bool> RequiresStepUpAuthAsync(string action, int riskScore)
        {
            var highRiskActions = new[] { "approve_application", "provision_tenant", "revoke_credential", "deactivate_tenant" };
            var isHighRisk = Array.Exists(highRiskActions, a => a == action) || riskScore >= 70;
            return Task.FromResult(isHighRisk);
        }
    }
}
