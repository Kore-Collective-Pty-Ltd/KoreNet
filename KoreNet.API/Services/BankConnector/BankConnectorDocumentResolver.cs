using System.Collections.Frozen;

namespace KoreNet.API.Services.BankConnector;

public sealed class BankConnectorDocumentRequest
{
    public string? BankBrand { get; set; }
    public string TransactionId { get; set; } = "";
    public string? InstructionId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "ZAR";
    public string? Uetr { get; set; }
    public string? KoreId { get; set; }
    public string BeneficiaryName { get; set; } = "";
    public string BeneficiaryAccount { get; set; } = "";
    public string? SourceName { get; set; }
    public string? SourceAccount { get; set; }
    public string? SourceSwift { get; set; }
    public string? BeneficiarySwift { get; set; }
    public string? Purpose { get; set; }
    public Dictionary<string, object> Parameters { get; set; } = new();

    public Dictionary<string, object> ToParameters()
    {
        var map = new Dictionary<string, object>(StringComparer.OrdinalIgnoreCase)
        {
            ["bankBrand"] = BankBrand ?? "FNB",
            ["transactionId"] = TransactionId,
            ["amount"] = Amount,
            ["currency"] = Currency,
            ["beneficiaryName"] = BeneficiaryName,
            ["beneficiaryAccount"] = BeneficiaryAccount,
        };

        if (!string.IsNullOrWhiteSpace(InstructionId))
            map["instructionId"] = InstructionId!;
        if (!string.IsNullOrWhiteSpace(Uetr))
            map["uetr"] = Uetr!;
        if (!string.IsNullOrWhiteSpace(KoreId))
            map["koreId"] = KoreId!;
        if (!string.IsNullOrWhiteSpace(SourceName))
            map["sourceName"] = SourceName!;
        if (!string.IsNullOrWhiteSpace(SourceAccount))
            map["sourceAccount"] = SourceAccount!;
        if (!string.IsNullOrWhiteSpace(SourceSwift))
            map["sourceSwift"] = SourceSwift!;
        if (!string.IsNullOrWhiteSpace(BeneficiarySwift))
            map["beneficiarySwift"] = BeneficiarySwift!;
        if (!string.IsNullOrWhiteSpace(Purpose))
            map["purpose"] = Purpose!;

        foreach (var kv in Parameters)
            map[kv.Key] = kv.Value;

        return map;
    }
}

public static class BankConnectorDocumentResolver
{
    private static readonly FrozenDictionary<string, Dictionary<string, object>> InstructionRegistry =
        new Dictionary<string, Dictionary<string, object>>(StringComparer.OrdinalIgnoreCase)
        {
            ["INSTR-FNB-FNB-20260601-299M"] = new Dictionary<string, object>(StringComparer.OrdinalIgnoreCase)
            {
                ["bankBrand"] = "FNB",
                ["transactionId"] = "LBT-20260601-29900000",
                ["amount"] = 29_900_000.0m,
                ["currency"] = "ZAR",
                ["uetr"] = "4a7e91c3-8b2d-4f16-9a05-3c8e91b4d67f",
                ["koreId"] = "KORE-TXN-C017DBE2-E64C",
                ["transactionReference"] = "OD5Z3XWTW4P",
                ["sourceName"] = "KORE COLLECTIVE PTY LTD",
                ["sourceAccount"] = "62792142095",
                ["sourceSwift"] = "FIRNZAJJ",
                ["beneficiaryName"] = "ENLOPROX (PTY) LTD",
                ["beneficiaryAccount"] = "62791811998",
                ["beneficiarySwift"] = "FIRNZAJJXXX",
                ["beneficiaryCountry"] = "ZA",
                ["purpose"] = "Fuel Investment",
            },
        }.ToFrozenDictionary(StringComparer.OrdinalIgnoreCase);

    private static readonly FrozenDictionary<string, string> DocTypeMap =
        new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            ["proof-of-payment"] = "pop",
            ["pop"] = "pop",
            ["ProofOfPayment"] = "pop",
            ["deposit-slip"] = "deposit-slip",
            ["PaymentSlip"] = "deposit-slip",
            ["mt103-confirmation"] = "mt103-confirmation",
            ["MT103Confirmation"] = "mt103-confirmation",
            ["wire-confirmation"] = "wire-confirmation",
            ["swift-screen"] = "blackscreen",
            ["mt910"] = "wire-confirmation",
            ["statement-extract"] = "release-notes",
            ["compliance-certificate"] = "compliance-certificate",
            ["SettlementConfirmation"] = "wire-confirmation",
            ["BankReply"] = "compliance-certificate",
        }.ToFrozenDictionary(StringComparer.OrdinalIgnoreCase);

    public static string? ResolveOperation(string docType) =>
        DocTypeMap.TryGetValue(docType, out var op) ? op : null;

    public static Dictionary<string, object> ResolveReferenceParams(
        string reference,
        string? bankBrand,
        string? transactionId,
        decimal? amount,
        string? currency,
        string? uetr)
    {
        var registry = InstructionRegistry.TryGetValue(reference, out var seeded)
            ? new Dictionary<string, object>(seeded!, StringComparer.OrdinalIgnoreCase)
            : new Dictionary<string, object>(StringComparer.OrdinalIgnoreCase);

        if (!string.IsNullOrWhiteSpace(bankBrand))
            registry["bankBrand"] = bankBrand!;
        if (!string.IsNullOrWhiteSpace(transactionId))
            registry["transactionId"] = transactionId!;
        if (amount.HasValue)
            registry["amount"] = amount.Value;
        if (!string.IsNullOrWhiteSpace(currency))
            registry["currency"] = currency!;
        if (!string.IsNullOrWhiteSpace(uetr))
            registry["uetr"] = uetr!;

        if (!string.IsNullOrWhiteSpace(reference)
            && !registry.TryGetValue("transactionId", out var txn)
            && (txn == null || !txn.ToString()!.Contains(reference, StringComparison.Ordinal)))
        {
            registry.TryAdd("instructionId", reference);
            registry.TryAdd("transactionReference", reference.Length > 16 ? reference[..16] : reference);
        }

        if (!registry.ContainsKey("transactionId") && !registry.ContainsKey("amount"))
            throw new InvalidOperationException(
                $"Unknown instruction/reference '{reference}'. Provide query params transactionId, amount, currency, uetr or use POST.");

        return registry;
    }
}
