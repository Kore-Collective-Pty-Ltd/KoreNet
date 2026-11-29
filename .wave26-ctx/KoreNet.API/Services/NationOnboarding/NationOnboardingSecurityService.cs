using System;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public class NationOnboardingSecurityService : INationOnboardingSecurityService
    {
        private readonly IConfiguration _configuration;
        private readonly ILogger<NationOnboardingSecurityService> _logger;
        private readonly IDistributedCache _cache;

        public NationOnboardingSecurityService(IConfiguration configuration, ILogger<NationOnboardingSecurityService> logger, IDistributedCache cache)
        {
            _configuration = configuration;
            _logger = logger;
            _cache = cache;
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

        public async Task<bool> CheckIdempotencyAsync(string idempotencyKey)
        {
            if (string.IsNullOrEmpty(idempotencyKey))
                return true;

            var existing = await _cache.GetStringAsync($"nation:idempotency:{idempotencyKey}");
            return existing == null;
        }

        public async Task RecordIdempotencyAsync(string idempotencyKey, string applicationId)
        {
            if (!string.IsNullOrEmpty(idempotencyKey))
            {
                await _cache.SetStringAsync(
                    $"nation:idempotency:{idempotencyKey}",
                    applicationId,
                    new DistributedCacheEntryOptions { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(30) });
            }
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

        public async Task<bool> DetectGeoVelocityAnomalyAsync(string userId, string currentIp)
        {
            var cacheKey = $"nation:geovelocity:{userId}";
            var previousJson = await _cache.GetStringAsync(cacheKey);
            if (previousJson != null)
            {
                var previous = JsonSerializer.Deserialize<GeoVelocityEntry>(previousJson);
                if (previous != null)
                {
                    var timeDiff = (DateTime.UtcNow - previous.Timestamp).TotalMinutes;
                    if (timeDiff < 5 && previous.Ip != currentIp)
                    {
                        _logger.LogWarning(
                            "Geo-velocity anomaly detected for {UserId}: IP changed from {OldIp} to {NewIp} in {Minutes}min",
                            userId, previous.Ip, currentIp, timeDiff);
                        return true;
                    }
                }
            }

            await _cache.SetStringAsync(
                cacheKey,
                JsonSerializer.Serialize(new GeoVelocityEntry { Ip = currentIp, Timestamp = DateTime.UtcNow }),
                new DistributedCacheEntryOptions { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(1) });
            return false;
        }

        public Task<bool> RequiresStepUpAuthAsync(string action, int riskScore)
        {
            var highRiskActions = new[] { "approve_application", "provision_tenant", "revoke_credential", "deactivate_tenant" };
            var isHighRisk = Array.Exists(highRiskActions, a => a == action) || riskScore >= 70;
            return Task.FromResult(isHighRisk);
        }
    }

    internal sealed class GeoVelocityEntry
    {
        public string Ip { get; set; } = "";
        public DateTime Timestamp { get; set; }
    }
}
