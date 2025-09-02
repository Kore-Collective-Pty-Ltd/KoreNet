using KoreNet.API.Models;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public class RbzFicComplianceService : IRbzFicComplianceService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly IKoreIdService _koreIdService;
        private readonly ILogger<RbzFicComplianceService> _logger;

        public RbzFicComplianceService(
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            IKoreIdService koreIdService,
            ILogger<RbzFicComplianceService> logger)
        {
            _auditTrail = auditTrail;
            _encryption = encryption;
            _koreIdService = koreIdService;
            _logger = logger;
        }

        public async Task<RegulatoryValidationResult> ValidateRegulatoryPreAuthorizationAsync(ForcedCreditRequest request)
        {
            await _auditTrail.LogAsync("RegulatoryPreAuthValidation", new
            {
                requestId = request.RequestId,
                amount = request.TotalAmount,
                currency = request.Currency,
                priority = request.Priority
            });

            var rbzValidation = await ValidateWithRbzAsync(request);
            var ficValidation = await ValidateWithFicAsync(request);

            var result = new RegulatoryValidationResult
            {
                IsAuthorized = rbzValidation.IsValid && ficValidation.IsValid,
                RbzAuthorizationCode = rbzValidation.AuthCode,
                FicClearanceCode = ficValidation.ClearanceCode,
                ValidationTimestamp = DateTime.UtcNow.ToString("O")
            };

            if (!result.IsAuthorized)
            {
                result.RejectionReason = $"RBZ: {rbzValidation.Reason}, FIC: {ficValidation.Reason}";
            }

            await _auditTrail.LogAsync("RegulatoryPreAuthCompleted", new
            {
                requestId = request.RequestId,
                isAuthorized = result.IsAuthorized,
                rbzAuth = result.RbzAuthorizationCode,
                ficClearance = result.FicClearanceCode
            });

            return result;
        }

        public async Task<EmergencyOverrideValidation> ValidateEmergencyOverrideAsync(EmergencyOverrideRequest request)
        {
            await _auditTrail.LogAsync("EmergencyOverrideValidation", new
            {
                overrideId = request.OverrideId,
                reason = request.Reason,
                regulatoryAuth = request.RegulatoryAuthorizationCode
            });

            var isValidAuthCode = !string.IsNullOrEmpty(request.RegulatoryAuthorizationCode) &&
                                 (request.RegulatoryAuthorizationCode.StartsWith("RBZ_") ||
                                  request.RegulatoryAuthorizationCode.StartsWith("FIC_"));

            var result = new EmergencyOverrideValidation
            {
                IsValid = isValidAuthCode && request.AuthorizedSigners.Count >= 2,
                ValidationCode = isValidAuthCode ? $"VALID_{DateTime.UtcNow:yyyyMMdd}" : "INVALID_AUTH_CODE",
                Timestamp = DateTime.UtcNow.ToString("O")
            };

            if (!result.IsValid)
            {
                result.RejectionReason = !isValidAuthCode 
                    ? "Invalid regulatory authorization code format"
                    : "Insufficient authorized signers for emergency override";
            }

            return result;
        }

        public async Task<SanctionsScreeningResult> ScreenEntityAsync(string entityId, string countryCode)
        {
            await _auditTrail.LogAsync("SanctionsScreening", new
            {
                entityId,
                countryCode
            });

            var sanctionedCountries = new[] { "IR", "KP", "SY", "AF", "MM", "BY", "RU" };
            var sanctionedEntities = new[] { "SANCTIONED_ENTITY_1", "SANCTIONED_ENTITY_2" };

            var isBlocked = sanctionedCountries.Contains(countryCode) || sanctionedEntities.Contains(entityId);

            return new SanctionsScreeningResult
            {
                IsBlocked = isBlocked,
                Reason = isBlocked ? $"Entity/Country on sanctions list" : null,
                MatchedSanctionsList = isBlocked ? new List<string> { "OFAC", "UN_SANCTIONS" } : new List<string>(),
                ConfidenceScore = isBlocked ? 0.95 : 0.05
            };
        }

        public async Task<bool> IsRbzConnectedAsync()
        {
            await Task.Delay(1);
            return true; // Mock implementation
        }

        public async Task<bool> IsFicConnectedAsync()
        {
            await Task.Delay(1);
            return true; // Mock implementation
        }

        private async Task<(bool IsValid, string AuthCode, string Reason)> ValidateWithRbzAsync(ForcedCreditRequest request)
        {
            await Task.Delay(50);

            var isValid = request.TotalAmount <= 10000000000; // 10B limit
            var authCode = isValid ? $"RBZ_{DateTime.UtcNow:yyyyMMdd}_{_koreIdService.GenerateTransactionKoreId()[..8]}" : string.Empty;
            var reason = isValid ? "Approved" : "Exceeds RBZ transaction limits";

            return (isValid, authCode, reason);
        }

        private async Task<(bool IsValid, string ClearanceCode, string Reason)> ValidateWithFicAsync(ForcedCreditRequest request)
        {
            await Task.Delay(50);

            var isValid = !request.OriginCountry.Equals("SANCTIONED_COUNTRY");
            var clearanceCode = isValid ? $"FIC_{DateTime.UtcNow:yyyyMMdd}_{_koreIdService.GenerateTransactionKoreId()[..8]}" : string.Empty;
            var reason = isValid ? "Cleared" : "Failed sanctions screening";

            return (isValid, clearanceCode, reason);
        }
    }
}
