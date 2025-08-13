using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IForcedCreditService
    {
        Task<ForcedCreditResult> ExecuteForcedCreditAsync(ForcedCreditRequest request);
        Task<EmergencyOverrideResult> ExecuteEmergencyOverrideAsync(EmergencyOverrideRequest request);
        Task<ForcedCreditSystemStatus> GetSystemStatusAsync();
    }
}
