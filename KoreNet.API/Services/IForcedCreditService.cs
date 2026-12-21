using KoreNet.API.Models;
using Fabric.Data.Entities;

namespace KoreNet.API.Services
{
    public interface IForcedCreditService
    {
        Task<ForcedCreditResult> ExecuteForcedCreditAsync(ForcedCreditRequest request);
        Task<EmergencyOverrideResult> ExecuteEmergencyOverrideAsync(EmergencyOverrideRequest request);
        Task<ForcedCreditSystemStatus> GetSystemStatusAsync();
        
        // Query endpoints
        Task<List<ForcedCreditListItem>> GetForcedCreditsByLookbackAsync(int lookbackHours, string? currency = null, string? bankName = null);
        Task<ForcedCreditDetailResponse?> GetForcedCreditByIdAsync(Guid id);
        Task<ForcedCreditDetailResponse?> GetForcedCreditByCorrelationIdAsync(string correlationId);
        Task<List<ForcedCreditListItem>> GetForcedCreditsByStatusAsync(string status);
        Task<List<ForcedCreditListItem>> GetForcedCreditsByClassificationAsync(string classification);
        Task<ForcedCreditSummaryResponse> GetForcedCreditSummaryAsync(int lookbackHours);
        Task<ForcedCreditTraceResponse?> TraceForcedCreditAsync(Guid id);
        
        // Fix/Repair endpoints - Production operations
        Task<ForcedCreditFixResult> FixForcedCreditAsync(Guid id);
        Task<ForcedCreditFixResult> PushToUniversalSettlementAsync(Guid id);
        Task<ForcedCreditFixResult> ReleaseFromSuspenseAsync(Guid id);
        Task<ForcedCreditFixResult> TriggerPostingAuthorityAsync(Guid id);
        Task<ForcedCreditFixResult> SyncVisibilityAsync(Guid id);
        Task<ForcedCreditFixResult> ApplyLickSignaturesAsync(Guid id, string vaultType);
    }
}
