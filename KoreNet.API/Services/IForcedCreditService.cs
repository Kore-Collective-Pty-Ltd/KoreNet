using KoreNet.API.Models;
using Fabric.Data.Entities;

namespace KoreNet.API.Services
{
    public interface IForcedCreditService
    {
        Task<ForcedCreditResult> ExecuteForcedCreditAsync(ForcedCreditRequest request);
        Task<EmergencyOverrideResult> ExecuteEmergencyOverrideAsync(EmergencyOverrideRequest request);
        Task<ForcedCreditSystemStatus> GetSystemStatusAsync();
        
        Task<List<ForcedCreditListItem>> GetForcedCreditsByLookbackAsync(int lookbackHours, string? currency = null, string? bankName = null);
        Task<ForcedCreditDetailResponse?> GetForcedCreditByIdAsync(Guid id);
        Task<ForcedCreditDetailResponse?> GetForcedCreditByCorrelationIdAsync(string correlationId);
        Task<List<ForcedCreditListItem>> GetForcedCreditsByStatusAsync(string status);
        Task<List<ForcedCreditListItem>> GetForcedCreditsByClassificationAsync(string classification);
        Task<ForcedCreditSummaryResponse> GetForcedCreditSummaryAsync(int lookbackHours);
        Task<ForcedCreditTraceResponse?> TraceForcedCreditAsync(Guid id);
    }
}
