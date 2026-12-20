using System;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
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
                var secret = _configuration["Onboarding:SigningSecret"]
                    ?? _configuration["LICK:HmacSecret"]
                    ?? _configuration["LICK:HmacKey"]
                    ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
                    ?? "";
                if (string.IsNullOrWhiteSpace(secret))
                {
                    _logger.LogWarning("No signing secret configured, rejecting signature validation");
                    return Task.FromResult(false);
                }

                var dataToSign = $"{payload}\n{timestamp}";
                using var hmac = new HMACSHA256(DecodeKeyMaterial(secret));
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

        // Key material interop: the platform's off-platform signers (korenet_lick_client)
        // base64-decode the secret when it is valid base64 and use raw UTF-8 otherwise.
        // Both sides must derive identical bytes or every signature rejects.
        internal static byte[] DecodeKeyMaterial(string secret)
        {
            var trimmed = secret.Trim();
            try
            {
                return Convert.FromBase64String(trimmed);
            }
            catch (FormatException)
            {
                return Encoding.UTF8.GetBytes(trimmed);
            }
        }

        // Canonical signing contract: parse the exact request bytes, excise the
        // signature property (a payload cannot sign itself), and re-serialize the
        // remaining properties compactly in document order — matching the platform
        // LICK canonicalization (Common.Fabric.Security.LickHmac) and the off-platform
        // Python canonicalize(). The HMAC then covers a layout both sides can actually
        // reproduce, instead of System.Text.Json binding internals.
        internal static string CanonicalizeForSigning(string rawBody)
        {
            if (string.IsNullOrWhiteSpace(rawBody))
                return string.Empty;
            try
            {
                using var doc = JsonDocument.Parse(rawBody);
                if (doc.RootElement.ValueKind != JsonValueKind.Object)
                    return JsonSerializer.Serialize(doc.RootElement);
                using var output = new MemoryStream();
                using (var writer = new Utf8JsonWriter(output, new JsonWriterOptions
                {
                    // Python json.dumps(ensure_ascii=False) does not escape HTML-sensitive
                    // or non-ASCII characters; the relaxed encoder keeps byte-identity
                    // with the off-platform signer for payloads containing them.
                    Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping
                }))
                {
                    writer.WriteStartObject();
                    foreach (var prop in doc.RootElement.EnumerateObject())
                    {
                        if (string.Equals(prop.Name, "signature", StringComparison.OrdinalIgnoreCase))
                            continue;
                        prop.WriteTo(writer);
                    }
                    writer.WriteEndObject();
                }
                return Encoding.UTF8.GetString(output.ToArray());
            }
            catch (JsonException)
            {
                return rawBody.Trim();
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
