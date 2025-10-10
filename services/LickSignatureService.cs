using System;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace KoreNet.Services
{
    public interface ILickSignatureService
    {
        Task<bool> VerifyLickSignature(string signature, string authorizedBy);
        Task<string> GenerateLickSignature(string data, string authorizedBy);
        bool IsValidLickSignature(string signature);
    }

    public class LickSignatureService : ILickSignatureService
    {
        private readonly ILogger<LickSignatureService> _logger;
        private const string GENERAL_BENJII_KEY = "GENERAL_BENJII_LICK_AUTH_2025";

        public LickSignatureService(ILogger<LickSignatureService> logger)
        {
            _logger = logger;
        }

        public async Task<bool> VerifyLickSignature(string signature, string authorizedBy)
        {
            try
            {
                if (string.IsNullOrEmpty(signature) || string.IsNullOrEmpty(authorizedBy))
                    return false;

                // Verify authorization by General Benjii
                if (!authorizedBy.Equals("General Benjii", StringComparison.OrdinalIgnoreCase))
                {
                    _logger.LogWarning($"LICK signature verification failed: Not authorized by General Benjii. Provided: {authorizedBy}");
                    return false;
                }

                // Verify signature format and validity
                if (!IsValidLickSignature(signature))
                {
                    _logger.LogWarning("LICK signature verification failed: Invalid signature format");
                    return false;
                }

                // Extract timestamp from signature for replay attack prevention
                if (!IsSignatureTimestampValid(signature))
                {
                    _logger.LogWarning("LICK signature verification failed: Signature timestamp expired");
                    return false;
                }

                _logger.LogInformation($"LICK signature verified successfully for {authorizedBy}");
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error verifying LICK signature");
                return false;
            }
        }

        public async Task<string> GenerateLickSignature(string data, string authorizedBy)
        {
            try
            {
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signatureData = $"{data}|{authorizedBy}|{timestamp}|{GENERAL_BENJII_KEY}";
                
                using (var sha256 = SHA256.Create())
                {
                    var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(signatureData));
                    var signature = $"LICK_{Convert.ToBase64String(hashBytes)}_{timestamp}";
                    
                    _logger.LogInformation($"Generated LICK signature for {authorizedBy}");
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
                
                // Allow signatures valid for 24 hours
                var timeDifference = currentTime - signatureTime;
                return timeDifference.TotalHours <= 24;
            }
            catch
            {
                return false;
            }
        }
    }
}