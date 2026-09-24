using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// Simple in-memory SSI mapping for v2.
/// In production this would query a proper SSI datastore.
/// </summary>
public sealed class SsiMappingService : ISsiMappingService
{
    private readonly List<SettlementInstruction> _instructions = new();

    public SsiMappingService()
    {
        // Example seed data; replace with KoreNet reality.
        _instructions.Add(new SettlementInstruction
        {
            KoreId = "KORE-ZA-FNB-0001",
            BankName = "FNB",
            Country = "ZA",
            SwiftBic = "FIRNZAJJ",
            LocalRoutingCode = "250655",
            AccountNumber = "62000000001",
            IbanTemplate = null,
            IsDefaultForBank = true
        });

        _instructions.Add(new SettlementInstruction
        {
            KoreId = "KORE-UK-BARCLAYS-0001",
            BankName = "Barclays",
            Country = "GB",
            SwiftBic = "BARCGB22",
            LocalRoutingCode = "20-00-00",
            AccountNumber = "12345678",
            IbanTemplate = "GB{check}BARC20000012345678",
            IsDefaultForBank = true
        });
    }

    public SettlementInstruction? ResolveByKoreId(string koreId)
        => _instructions.FirstOrDefault(x => string.Equals(x.KoreId, koreId, StringComparison.OrdinalIgnoreCase));

    public SettlementInstruction? ResolveByBankAndCountry(string bankName, string country)
        => _instructions.FirstOrDefault(x =>
            string.Equals(x.BankName, bankName, StringComparison.OrdinalIgnoreCase) &&
            string.Equals(x.Country, country, StringComparison.OrdinalIgnoreCase) &&
            x.IsDefaultForBank);

    public IReadOnlyList<SettlementInstruction> GetAll() => _instructions.AsReadOnly();
}
