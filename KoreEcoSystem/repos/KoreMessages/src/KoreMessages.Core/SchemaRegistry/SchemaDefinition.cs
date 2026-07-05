namespace KoreMessages.Core.SchemaRegistry;

public sealed record SchemaDefinition
{
    public required string SchemaType { get; init; }
    public required string Version { get; init; }
    public required string Description { get; init; }
    public required IReadOnlyList<string> RequiredFields { get; init; }
}

public static class KnownSchemas
{
    public static readonly SchemaDefinition Pacs008 = new()
    {
        SchemaType = "ISO20022.pacs.008", Version = "1.0",
        Description = "FI to FI Customer Credit Transfer",
        RequiredFields = new[] { "GrpHdr", "CdtTrfTxInf" }
    };
    public static readonly SchemaDefinition Mt103 = new()
    {
        SchemaType = "SWIFT.MT103", Version = "1.0",
        Description = "Single Customer Credit Transfer",
        RequiredFields = new[] { "SenderReference", "BeneficiaryCustomer", "Amount" }
    };
    public static readonly SchemaDefinition Camt053 = new()
    {
        SchemaType = "ISO20022.camt.053", Version = "1.0",
        Description = "Bank To Customer Statement",
        RequiredFields = new[] { "GrpHdr", "Stmt" }
    };
    public static readonly SchemaDefinition Fix = new()
    {
        SchemaType = "FIX.4.4", Version = "4.4",
        Description = "Financial Information eXchange",
        RequiredFields = new[] { "MsgType", "SenderCompID", "TargetCompID" }
    };
    public static readonly SchemaDefinition FpMl = new()
    {
        SchemaType = "FpML.5.12", Version = "5.12",
        Description = "Financial products Markup Language",
        RequiredFields = new[] { "trade" }
    };

    private static readonly IReadOnlyDictionary<string, SchemaDefinition> _all = new Dictionary<string, SchemaDefinition>
    {
        [Pacs008.SchemaType] = Pacs008,
        [Mt103.SchemaType] = Mt103,
        [Camt053.SchemaType] = Camt053,
        [Fix.SchemaType] = Fix,
        [FpMl.SchemaType] = FpMl,
    };

    public static IReadOnlyDictionary<string, SchemaDefinition> All => _all;
}
