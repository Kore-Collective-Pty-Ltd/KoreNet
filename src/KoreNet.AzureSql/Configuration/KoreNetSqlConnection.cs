namespace KoreNet.AzureSql.Configuration;

/// <summary>
/// Resolves the one connection string the operational store is reached through.
/// </summary>
/// <remarks>
/// <para>
/// Before consolidation the estate carried at least eighteen distinct keys for
/// the same database (<c>POSTGRES_CONNECTION_STRING</c> in 55 files,
/// <c>ConnectionStrings:FabricDb</c> in 20, <c>DefaultConnection</c> in 13, plus
/// a long tail of per-module names). Repointing one of those at Azure SQL leaves
/// the rest silently on the old platform, so a cutover can be reported as done
/// while most services never moved.
/// </para>
/// <para>
/// Resolution fails closed. A missing connection string throws rather than
/// falling back to a volatile in-memory store — that fallback is why services
/// could run, appear healthy and retain nothing.
/// </para>
/// </remarks>
public static class KoreNetSqlConnection
{
    /// <summary>The only key that is read.</summary>
    public const string CanonicalKey = "KORENET_SQL_CONNECTION_STRING";

    /// <summary>
    /// Keys that previously addressed the same store. Detected only so the
    /// failure message can name them; never used as a value.
    /// </summary>
    public static readonly IReadOnlyList<string> SupersededKeys =
    [
        "POSTGRES_CONNECTION_STRING",
        "FABRIC_DB_CONNECTION_STRING",
        "AZURE_POSTGRESQL_CONNECTION_STRING",
        "DATABASE_CONNECTION_STRING",
        "DB_CONNECTION_STRING",
        "KORENET_PG_CONNECTION_STRING",
        "ALIE_DB_CONNECTION_STRING",
        "BLOCK07_DB_CONNECTION_STRING",
        "BLOCKCHAINMONITOR_DB_CONNECTION_STRING",
        "CARDMGMT_DB_CONNECTION_STRING",
        "ConnectionStrings__FabricDb",
        "ConnectionStrings__DefaultConnection",
        "ConnectionStrings__SentinelDb",
        "ConnectionStrings__KoreNetDb",
        "ConnectionStrings__GenesisDb",
    ];

    /// <summary>Resolves from the process environment.</summary>
    /// <exception cref="InvalidOperationException">No connection string is configured.</exception>
    public static string Resolve()
        => Resolve(key => Environment.GetEnvironmentVariable(key));

    /// <summary>Resolves using a caller-supplied lookup, for testing and hosting.</summary>
    /// <param name="lookup">Returns the configured value for a key, or null.</param>
    /// <exception cref="ArgumentNullException"><paramref name="lookup"/> is null.</exception>
    /// <exception cref="InvalidOperationException">No connection string is configured.</exception>
    public static string Resolve(Func<string, string?> lookup)
    {
        ArgumentNullException.ThrowIfNull(lookup);

        var value = lookup(CanonicalKey);
        if (!string.IsNullOrWhiteSpace(value))
        {
            return value;
        }

        var stillSet = SupersededKeys
            .Where(k => !string.IsNullOrWhiteSpace(lookup(k)))
            .ToArray();

        var detail = stillSet.Length > 0
            ? $" These superseded keys are still set and are NOT read: {string.Join(", ", stillSet)}. " +
              $"Rename the intended one to {CanonicalKey}."
            : string.Empty;

        throw new InvalidOperationException(
            $"{CanonicalKey} is not configured. The operational store is required; " +
            $"there is no in-memory fallback.{detail}");
    }

    /// <summary>
    /// Superseded keys that are set in the supplied environment. Lets a service
    /// report configuration drift at startup instead of discovering it at cutover.
    /// </summary>
    /// <param name="lookup">Returns the configured value for a key, or null.</param>
    /// <exception cref="ArgumentNullException"><paramref name="lookup"/> is null.</exception>
    public static IReadOnlyList<string> DetectSupersededKeys(Func<string, string?> lookup)
    {
        ArgumentNullException.ThrowIfNull(lookup);
        return SupersededKeys
            .Where(k => !string.IsNullOrWhiteSpace(lookup(k)))
            .ToArray();
    }
}
