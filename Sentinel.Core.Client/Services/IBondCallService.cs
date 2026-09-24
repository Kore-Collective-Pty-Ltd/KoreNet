using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IBondCallService
{
    Task<string> ForceBondCall(BondCallRequest request);
    Task<bool> ValidateBondCall(Guid bondId);
    Task<List<Bond>> GetActiveBonds();
    Task<string> IssueBond(BondIssuanceRequest request);
    Task<string> CreateCallableBond(CallableBondRequest request);
}
