using OmniView.Core.Models;

namespace OmniView.Core.Services;

public interface IKoreIdTranslator
{
    /// <summary>
    /// Attempts to derive a settlement instruction from a KoreId using SSI mappings.
    /// </summary>
    SettlementInstruction? TranslateKoreIdToSsi(string koreId);
}
