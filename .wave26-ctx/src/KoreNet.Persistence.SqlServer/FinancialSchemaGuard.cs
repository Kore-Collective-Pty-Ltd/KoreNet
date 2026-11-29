using Microsoft.Extensions.Logging;

namespace KoreNet.Persistence.SqlServer;

/// <summary>
/// Guards financial-schema tables against destructive migration SQL. Mirror of
/// the Postgres FinancialSchemaGuard, extended for T-SQL dialect: SQL Server
/// expresses a column retype as "ALTER TABLE t ALTER COLUMN c <type>" (no TYPE
/// keyword), so the ALTER COLUMN check is dialect-neutral here.
/// </summary>
public sealed class FinancialSchemaGuard
{
    private static readonly string[] ProtectedTablePatterns =
    [
        "ledger", "treasury", "payment", "vault", "settlement", "compliance", "audit",
        "genesis_anchor", "forensic_event", "evidence_bundle"
    ];

    public static bool IsProtectedTable(string tableName)
    {
        var lower = tableName.ToLowerInvariant();
        return ProtectedTablePatterns.Any(p => lower.Contains(p));
    }

    public static MigrationSafetyResult ValidateMigrationSql(string sql, ILogger? logger = null)
    {
        var result = new MigrationSafetyResult();
        var lines = sql.Split('\n', StringSplitOptions.RemoveEmptyEntries);

        foreach (var line in lines)
        {
            var upper = line.Trim().ToUpperInvariant();

            if (upper.StartsWith("DROP TABLE") || upper.StartsWith("DROP COLUMN") || upper.Contains("DROP TABLE"))
            {
                var tableName = ExtractTableName(line);
                if (IsProtectedTable(tableName))
                {
                    result.BlockedOperations.Add($"FORBIDDEN: DROP on protected table '{tableName}': {line.Trim()}");
                    logger?.LogError("[SCHEMA-GUARD] BLOCKED: {Operation}", line.Trim());
                }
            }

            if (upper.Contains("ALTER COLUMN"))
            {
                var tableName = ExtractTableName(line);
                if (IsProtectedTable(tableName))
                {
                    if (upper.Contains("NOT NULL"))
                    {
                        result.BlockedOperations.Add($"REVIEW REQUIRED: Nullability tightening on protected table '{tableName}': {line.Trim()}");
                        logger?.LogWarning("[SCHEMA-GUARD] REVIEW: {Operation}", line.Trim());
                    }
                    else
                    {
                        // Postgres emits "ALTER COLUMN c TYPE t"; SqlServer emits
                        // "ALTER COLUMN c t [NULL|NOT NULL]" — either is a retype.
                        result.BlockedOperations.Add($"REVIEW REQUIRED: TYPE change on protected table '{tableName}': {line.Trim()}");
                        logger?.LogWarning("[SCHEMA-GUARD] REVIEW: {Operation}", line.Trim());
                    }
                }
            }
        }

        result.IsSafe = result.BlockedOperations.Count == 0;
        return result;
    }

    private static string ExtractTableName(string sql)
    {
        var parts = sql.Split(' ', StringSplitOptions.RemoveEmptyEntries);
        for (int i = 0; i < parts.Length - 1; i++)
        {
            if (parts[i].Equals("TABLE", StringComparison.OrdinalIgnoreCase)
                || parts[i].Equals("INTO", StringComparison.OrdinalIgnoreCase))
            {
                return parts[i + 1].Trim('"', '\'', '[', ']', '`', ';');
            }
        }
        return sql;
    }
}

public sealed class MigrationSafetyResult
{
    public bool IsSafe { get; set; } = true;
    public List<string> BlockedOperations { get; set; } = [];
}
