using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using MLG.AnomalyHunt.Module.Configuration;
using MLG.AnomalyHunt.Module.Models;

namespace MLG.AnomalyHunt.Module.Evidence
{
    /// <summary>
    /// UV (Universal Visibility) verification service
    /// Applies all UV variants to verify LICK signatures
    /// </summary>
    public interface IUVVerificationService
    {
        Task<List<UVVerification>> VerifyAllVariantsAsync(string dataHash, List<LICKSignature> signatures, CancellationToken ct = default);
        Task<UVVerification> VerifyAsync(string dataHash, LICKSignature signature, string variant, CancellationToken ct = default);
    }

    public class UVVerificationService : IUVVerificationService
    {
        private readonly ILogger<UVVerificationService> _logger;
        private readonly MLGAnomalyHuntConfig _config;
        private readonly ILICKSigningService _lickService;

        private static readonly string[] UVVariants = new[]
        {
            "standard",
            "enhanced",
            "sovereign",
            "military",
            "omniversal",
            "universal",
            "realTime",
            "deepTrace",
            "crossLayer"
        };

        public UVVerificationService(
            ILogger<UVVerificationService> logger,
            MLGAnomalyHuntConfig config,
            ILICKSigningService lickService)
        {
            _logger = logger;
            _config = config;
            _lickService = lickService;
        }

        public async Task<List<UVVerification>> VerifyAllVariantsAsync(
            string dataHash,
            List<LICKSignature> signatures,
            CancellationToken ct = default)
        {
            var verifications = new List<UVVerification>();

            _logger.LogInformation("Verifying {SignatureCount} LICK signatures with {VariantCount} UV variants",
                signatures.Count, UVVariants.Length);

            foreach (var variant in UVVariants)
            {
                ct.ThrowIfCancellationRequested();

                try
                {
                    var verification = await VerifyVariantAsync(dataHash, signatures, variant, ct);
                    verifications.Add(verification);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to verify with UV variant {Variant}", variant);
                    verifications.Add(new UVVerification
                    {
                        Variant = variant,
                        IsValid = false,
                        VerifiedAt = DateTime.UtcNow,
                        VerificationDetails = $"Verification failed: {ex.Message}"
                    });
                }
            }

            var validCount = verifications.FindAll(v => v.IsValid).Count;
            _logger.LogInformation("UV verification completed: {Valid}/{Total} variants passed",
                validCount, verifications.Count);

            return verifications;
        }

        public async Task<UVVerification> VerifyAsync(
            string dataHash,
            LICKSignature signature,
            string variant,
            CancellationToken ct = default)
        {
            var isValid = await _lickService.VerifySignatureAsync(dataHash, signature, ct);

            var verificationHash = ComputeVerificationHash(dataHash, signature, variant);

            return new UVVerification
            {
                Variant = variant,
                IsValid = isValid,
                VerifiedAt = DateTime.UtcNow,
                VerificationHash = verificationHash,
                VerificationDetails = isValid
                    ? $"LICK signature {signature.Variant} verified successfully with UV {variant}"
                    : $"LICK signature {signature.Variant} verification failed with UV {variant}"
            };
        }

        private async Task<UVVerification> VerifyVariantAsync(
            string dataHash,
            List<LICKSignature> signatures,
            string variant,
            CancellationToken ct)
        {
            var verification = new UVVerification
            {
                Variant = variant,
                VerifiedAt = DateTime.UtcNow
            };

            var validSignatures = 0;
            var totalSignatures = signatures.Count;
            var verificationDetails = new List<string>();

            foreach (var signature in signatures)
            {
                ct.ThrowIfCancellationRequested();

                var isValid = await _lickService.VerifySignatureAsync(dataHash, signature, ct);
                if (isValid)
                {
                    validSignatures++;
                    verificationDetails.Add($"LICK-{signature.Variant}: VALID");
                }
                else
                {
                    verificationDetails.Add($"LICK-{signature.Variant}: INVALID");
                }
            }

            var threshold = GetVerificationThreshold(variant);
            var passRate = totalSignatures > 0 ? (double)validSignatures / totalSignatures : 0;

            verification.IsValid = passRate >= threshold;
            verification.VerificationHash = ComputeVerificationHash(dataHash, signatures, variant);
            verification.VerificationDetails = $"UV-{variant}: {validSignatures}/{totalSignatures} signatures valid ({passRate:P0}), " +
                                               $"threshold {threshold:P0}, result: {(verification.IsValid ? "PASS" : "FAIL")}. " +
                                               string.Join("; ", verificationDetails);

            return verification;
        }

        private double GetVerificationThreshold(string variant)
        {
            return variant switch
            {
                "standard" => 0.5,
                "enhanced" => 0.7,
                "sovereign" => 0.8,
                "military" => 0.9,
                "omniversal" => 0.95,
                "universal" => 0.8,
                "realTime" => 0.6,
                "deepTrace" => 0.85,
                "crossLayer" => 0.75,
                _ => 0.5
            };
        }

        private string ComputeVerificationHash(string dataHash, LICKSignature signature, string variant)
        {
            var input = $"{dataHash}|{signature.Signature}|{signature.Timestamp}|{variant}|{DateTime.UtcNow:O}";
            using var sha256 = SHA256.Create();
            var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return BitConverter.ToString(bytes).Replace("-", "").ToLowerInvariant();
        }

        private string ComputeVerificationHash(string dataHash, List<LICKSignature> signatures, string variant)
        {
            var signatureHashes = string.Join("|", signatures.ConvertAll(s => s.Signature));
            var input = $"{dataHash}|{signatureHashes}|{variant}|{DateTime.UtcNow:O}";
            using var sha256 = SHA256.Create();
            var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return BitConverter.ToString(bytes).Replace("-", "").ToLowerInvariant();
        }
    }
}
