using OmniView.Core.Models;

namespace OmniView.Core.Services;

public interface ISsiMappingService
{
    SettlementInstruction? ResolveByKoreId(string koreId);
    SettlementInstruction? ResolveByBankAndCountry(string bankName, string country);
    IReadOnlyList<SettlementInstruction> GetAll();
}
