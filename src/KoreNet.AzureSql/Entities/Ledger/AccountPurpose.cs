namespace KoreNet.AzureSql.Entities.Ledger;

/// <summary>
/// Why an account exists. A non-nullable, first-class discriminator, not a tag.
/// </summary>
/// <remarks>
/// PSD2 Art. 10 / EMD2 Art. 7 require client funds to be segregated. Making
/// purpose part of the schema lets non-commingling be a constraint rather than
/// a convention someone remembers to follow.
/// </remarks>
public static class AccountPurpose
{
    public const string Safeguarding = "SAFEGUARDING";
    public const string Operational = "OPERATIONAL";
    public const string Settlement = "SETTLEMENT";
    public const string Nostro = "NOSTRO";
    public const string Suspense = "SUSPENSE";
    public const string Fee = "FEE";

    public static readonly IReadOnlyList<string> All =
        [Safeguarding, Operational, Settlement, Nostro, Suspense, Fee];

    /// <summary>Purposes holding third-party money, which may never be commingled.</summary>
    public static readonly IReadOnlyList<string> ClientFunds = [Safeguarding];

    public static string SqlInList() => string.Join(",", All.Select(p => $"'{p}'"));
}
