using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// Very simple KoreID → SSI translator using pattern + SSI mapping.
/// </summary>
public sealed class KoreIdTranslator : IKoreIdTranslator
{
    private readonly ISsiMappingService _ssiMappingService;

    public KoreIdTranslator(ISsiMappingService ssiMappingService)
    {
        _ssiMappingService = ssiMappingService;
    }

    public SettlementInstruction? TranslateKoreIdToSsi(string koreId)
    {
        // Strategy v1:
        // 1. Direct lookup via KoreId
        // 2. If no direct hit, try parse region/bank from KoreId and ask SSI service.

        var direct = _ssiMappingService.ResolveByKoreId(koreId);
        if (direct is not null)
            return direct;

        // Simple pattern: KORE-<CC>-<BANK>-<...>
        var parts = koreId.Split('-', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length >= 3 && string.Equals(parts[0], "KORE", StringComparison.OrdinalIgnoreCase))
        {
            var country = parts[1];
            var bank = parts[2];
            return _ssiMappingService.ResolveByBankAndCountry(bank, country);
        }

        return null;
    }
}
