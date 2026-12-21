using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IBondIssuanceService
{
    Task<string> IssueBond(BondIssuanceRequest request);
    Task<List<Bond>> GetIssuedBonds();
    Task<bool> ValidateBondIssuance(BondIssuanceRequest request);
}
