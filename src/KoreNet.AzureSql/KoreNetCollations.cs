namespace KoreNet.AzureSql;

/// <summary>
/// Collations used across the Azure SQL model.
/// </summary>
/// <remarks>
/// The <c>KoreNetProd</c> database default is <c>SQL_Latin1_General_CP1_CI_AS</c>.
/// Under a case-insensitive collation two signatures that differ only by case
/// compare equal, so any column holding a hash, signature, UETR, Base58 or
/// EIP-55 value must opt out explicitly at the column level.
/// </remarks>
public static class KoreNetCollations
{
    /// <summary>Case- and accent-sensitive. Required for identifiers and cryptographic material.</summary>
    public const string CaseSensitive = "SQL_Latin1_General_CP1_CS_AS";

    /// <summary>The database default. Appropriate for names and free text only.</summary>
    public const string CaseInsensitive = "SQL_Latin1_General_CP1_CI_AS";
}
