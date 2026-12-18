namespace KoreNet.AzureSql.Entities.Payments;

/// <summary>Who bears the charges. Present in existing messages, modelled nowhere (§18A.2).</summary>
public static class ChargeBearer
{
    public const string Our = "OUR";
    public const string Shared = "SHA";
    public const string Beneficiary = "BEN";

    public static readonly IReadOnlyList<string> All = [Our, Shared, Beneficiary];

    public static string SqlInList() => string.Join(",", All.Select(v => $"'{v}'"));
}

/// <summary>
/// How much a record can be relied upon (§0.5).
/// </summary>
/// <remarks>
/// The existing population splits cleanly: of 1,084 settlement transactions, 552
/// are defensible, 417 are duplicated or never GL-posted, and 115 are implausible
/// — their maxima are exact round trillions. All 109 bank-reconciled records are
/// in the defensible tier and none is implausible, so plausibility and
/// reconciliation agree completely. Carrying the tier means an implausible record
/// can be stored without being treated as true.
/// </remarks>
public static class EvidenceTier
{
    /// <summary>Corroborated or plausible, and eligible for settlement.</summary>
    public const string Defensible = "DEFENSIBLE";

    /// <summary>Duplicated, or never posted to the general ledger.</summary>
    public const string Unposted = "UNPOSTED";

    /// <summary>Implausible on its face. Quarantined; never settles.</summary>
    public const string Implausible = "IMPLAUSIBLE";

    /// <summary>Migrated without enough evidence to classify.</summary>
    public const string Unclassified = "UNCLASSIFIED";

    public static readonly IReadOnlyList<string> All =
        [Defensible, Unposted, Implausible, Unclassified];

    /// <summary>Only this tier may proceed to settlement.</summary>
    public const string SettlementEligible = Defensible;

    public static string SqlInList() => string.Join(",", All.Select(v => $"'{v}'"));
}
