using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface ILickSignatureService
    {
        Task<bool> VerifyLickSignature(string signature, string authorizedBy);
        Task<string> GenerateLickSignature(string data, string authorizedBy);
        bool IsValidLickSignature(string signature);
        Task<Dictionary<string, string>> GenerateBatchLickSignatures(Dictionary<string, string> dataItems, string authorizedBy);
        Task<Dictionary<string, bool>> ValidateBatchLickSignatures(Dictionary<string, string> signatures, string authorizedBy);
        Task<LickSignatureLifecycle> ManageSignatureLifecycle(string operationId, string data, string authorizedBy);
        Task<bool> ValidateSignatureAsync(string data, string signature, string authorizedBy);
        Task<string> SignOperationAsync(string operationId, string operationType, string authorizedBy);
    }

    public class LickSignatureService : ILickSignatureService
    {
        private readonly ILogger<LickSignatureService> _logger;
        private readonly ISentinelTracerService _tracerService;
        private readonly IDistributedCache _cache;
        // W26 credential scrub: the LICK domain key must come from env / Key
        // Vault — never a literal. Fails closed when unset.
        private static string GeneralBenjiiKey =>
            Environment.GetEnvironmentVariable("GENERAL_BENJII_LICK_KEY")
            ?? throw new InvalidOperationException(
                "GENERAL_BENJII_LICK_KEY env var is required (W26 — no hardcoded fallback)");
        private const int MAX_SIGNATURE_AGE_HOURS = 24;

        private static readonly DistributedCacheEntryOptions SignatureTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(MAX_SIGNATURE_AGE_HOURS + 1) };

        public LickSignatureService(
            ILogger<LickSignatureService> logger,
            ISentinelTracerService tracerService,
            IDistributedCache cache)
        {
            _logger = logger;
            _tracerService = tracerService;
            _cache = cache;
        }

        public async Task<bool> VerifyLickSignature(string signature, string authorizedBy)
        {
            var operationId = $"OP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                if (string.IsNullOrEmpty(signature) || string.IsNullOrEmpty(authorizedBy))
                    return false;

                // Verify authorization by General Benjii
                if (!authorizedBy.Equals("General Benjii", StringComparison.OrdinalIgnoreCase))
                {
                    _logger.LogWarning($"LICK signature verification failed: Not authorized by General Benjii. Provided: {authorizedBy}");
                    await _tracerService.TraceSignatureValidation(operationId, "LickSignatureService", false);
                    return false;
                }

                // Verify signature format and validity
                if (!IsValidLickSignature(signature))
                {
                    _logger.LogWarning("LICK signature verification failed: Invalid signature format");
                    await _tracerService.TraceSignatureValidation(operationId, "LickSignatureService", false);
                    return false;
                }

                if (await _cache.GetStringAsync($"lick:used:{signature}") != null)
                {
                    _logger.LogWarning("LICK signature verification failed: Signature already used (replay attack detected)");
                    await _tracerService.TraceSignatureValidation(operationId, "LickSignatureService", false);
                    return false;
                }

                // Extract timestamp from signature for replay attack prevention
                if (!IsSignatureTimestampValid(signature))
                {
                    _logger.LogWarning("LICK signature verification failed: Signature timestamp expired");
                    await _tracerService.TraceSignatureValidation(operationId, "LickSignatureService", false);
                    return false;
                }

                await _cache.SetStringAsync($"lick:used:{signature}", "1", SignatureTtl);

                _logger.LogInformation($"LICK signature verified successfully for {authorizedBy}");
                await _tracerService.TraceSignatureValidation(operationId, "LickSignatureService", true);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error verifying LICK signature");
                await _tracerService.TraceSignatureValidation(operationId, "LickSignatureService", false);
                return false;
            }
        }

        public async Task<string> GenerateLickSignature(string data, string authorizedBy)
        {
            var operationId = $"OP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signatureData = $"{data}|{authorizedBy}|{timestamp}|{GeneralBenjiiKey}";
                
                using (var sha256 = SHA256.Create())
                {
                    var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(signatureData));
                    var signature = $"LICK_{Convert.ToBase64String(hashBytes)}_{timestamp}";
                    
                    _logger.LogInformation($"Generated LICK signature for {authorizedBy}");
                    await _tracerService.TraceSignatureGeneration(operationId, "LickSignatureService", authorizedBy);
                    
                    return signature;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating LICK signature");
                throw;
            }
        }

        public bool IsValidLickSignature(string signature)
        {
            if (string.IsNullOrEmpty(signature))
                return false;

            // LICK signature format: LICK_{hash}_{timestamp}
            var parts = signature.Split('_');
            if (parts.Length != 3 || parts[0] != "LICK")
                return false;

            // Validate base64 hash
            try
            {
                Convert.FromBase64String(parts[1]);
            }
            catch
            {
                return false;
            }

            // Validate timestamp
            if (!long.TryParse(parts[2], out _))
                return false;

            return true;
        }

        private bool IsSignatureTimestampValid(string signature)
        {
            try
            {
                var parts = signature.Split('_');
                if (parts.Length < 3)
                    return false;

                if (!long.TryParse(parts[2], out long timestamp))
                    return false;

                var signatureTime = DateTimeOffset.FromUnixTimeSeconds(timestamp);
                var currentTime = DateTimeOffset.UtcNow;
                
                var timeDifference = currentTime - signatureTime;
                return timeDifference.TotalHours <= MAX_SIGNATURE_AGE_HOURS;
            }
            catch
            {
                return false;
            }
        }

        public async Task<Dictionary<string, string>> GenerateBatchLickSignatures(
            Dictionary<string, string> dataItems, 
            string authorizedBy)
        {
            var signatures = new Dictionary<string, string>();
            foreach (var item in dataItems)
            {
                var signature = await GenerateLickSignature(item.Value, authorizedBy);
                signatures[item.Key] = signature;
            }
            return signatures;
        }

        public async Task<Dictionary<string, bool>> ValidateBatchLickSignatures(
            Dictionary<string, string> signatures, 
            string authorizedBy)
        {
            var results = new Dictionary<string, bool>();
            foreach (var sig in signatures)
            {
                var isValid = await VerifyLickSignature(sig.Value, authorizedBy);
                results[sig.Key] = isValid;
            }
            return results;
        }

        public async Task<LickSignatureLifecycle> ManageSignatureLifecycle(
            string operationId, 
            string data, 
            string authorizedBy)
        {
            var lifecycle = new LickSignatureLifecycle
            {
                OperationId = operationId,
                GeneratedAt = DateTime.UtcNow,
                Signature = await GenerateLickSignature(data, authorizedBy),
                Status = "Active"
            };
            _logger.LogInformation($"LICK signature lifecycle created for operation {operationId}");
            return lifecycle;
        }

        public async Task<bool> ValidateSignatureAsync(string data, string signature, string authorizedBy)
        {
            return await VerifyLickSignature(signature, authorizedBy);
        }

        public async Task<string> SignOperationAsync(string operationId, string operationType, string authorizedBy)
        {
            return await GenerateLickSignature($"{operationId}:{operationType}", authorizedBy);
        }
    }

    public class LickSignatureLifecycle
    {
        public string OperationId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? ValidatedAt { get; set; }
        public DateTime? ExpiredAt { get; set; }
    }
}
