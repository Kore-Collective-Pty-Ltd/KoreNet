using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IRbzFicComplianceService
    {
        Task<RegulatoryValidationResult> ValidateRegulatoryPreAuthorizationAsync(ForcedCreditRequest request);
        Task<EmergencyOverrideValidation> ValidateEmergencyOverrideAsync(EmergencyOverrideRequest request);
        Task<SanctionsScreeningResult> ScreenEntityAsync(string entityId, string countryCode);
        Task<bool> IsRbzConnectedAsync();
        Task<bool> IsFicConnectedAsync();
    }
}
