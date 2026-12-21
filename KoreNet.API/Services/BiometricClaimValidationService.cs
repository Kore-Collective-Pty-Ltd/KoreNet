using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Models;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IBiometricClaimValidationService
    {
        Task<BiometricValidationResult> ValidateClaimBiometricsAsync(string biometricHash, string obligeeKoreId, string lenderKoreId);
        Task<BiometricValidationResult> ProcessDualBiometricAuthAsync(string obligeeBiometric, string lenderBiometric, string obligeeKoreId, string lenderKoreId);
    }

    public class BiometricClaimValidationService : IBiometricClaimValidationService
    {
        private readonly ILogger<BiometricClaimValidationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreDnaIdentityService _biometricService;

        public BiometricClaimValidationService(
            ILogger<BiometricClaimValidationService> logger,
            IAuditTrail auditTrail,
            IKoreDnaIdentityService biometricService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _biometricService = biometricService;
        }

        public async Task<BiometricValidationResult> ValidateClaimBiometricsAsync(string biometricHash, string obligeeKoreId, string lenderKoreId)
        {
            _logger.LogInformation("Validating claim biometrics for Obligee {ObligeeKoreId} and Lender {LenderKoreId}", 
                obligeeKoreId, lenderKoreId);

            var obligeeValidation = await _biometricService.ValidateBiometricHashAsync(biometricHash, obligeeKoreId);

            await _auditTrail.LogAsync("BiometricClaimValidation", new
            {
                obligeeKoreId,
                lenderKoreId,
                obligeeValidation,
                validationType = "SINGLE_BIOMETRIC"
            });

            return new BiometricValidationResult
            {
                Success = obligeeValidation,
                ObligeeValidated = obligeeValidation,
                LenderValidated = true,
                ValidationMethod = "SINGLE_HASH",
                ErrorMessage = obligeeValidation ? string.Empty : "Obligee biometric validation failed"
            };
        }

        public async Task<BiometricValidationResult> ProcessDualBiometricAuthAsync(string obligeeBiometric, string lenderBiometric, string obligeeKoreId, string lenderKoreId)
        {
            _logger.LogInformation("Processing dual biometric authentication for claim processing");

            var obligeeValidation = await _biometricService.ValidateBiometricHashAsync(obligeeBiometric, obligeeKoreId);
            var lenderValidation = await _biometricService.ValidateBiometricHashAsync(lenderBiometric, lenderKoreId);

            var overallSuccess = obligeeValidation && lenderValidation;

            await _auditTrail.LogAsync("DualBiometricAuthentication", new
            {
                obligeeKoreId,
                lenderKoreId,
                obligeeValidation,
                lenderValidation,
                overallSuccess,
                validationType = "DUAL_BIOMETRIC"
            });

            return new BiometricValidationResult
            {
                Success = overallSuccess,
                ObligeeValidated = obligeeValidation,
                LenderValidated = lenderValidation,
                ValidationMethod = "DUAL_HASH",
                ErrorMessage = overallSuccess ? string.Empty : 
                    $"Biometric validation failed - Obligee: {obligeeValidation}, Lender: {lenderValidation}"
            };
        }
    }

    public class BiometricValidationResult
    {
        public bool Success { get; set; }
        public bool ObligeeValidated { get; set; }
        public bool LenderValidated { get; set; }
        public string ValidationMethod { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime ValidatedAt { get; set; } = DateTime.UtcNow;
    }
}
