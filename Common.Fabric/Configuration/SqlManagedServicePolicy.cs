using System;

namespace Common.Fabric.Configuration
{
    /// <summary>
    /// Managed-service guard for the SQL Server provider path. The KoreNet
    /// system-of-record on SqlServer is Azure SQL Database — the policy requires
    /// the connection string to target an *.database.windows.net host (managed
    /// Azure SQL) and refuses local/in-cluster endpoints. Mirrors the posture of
    /// PostgreSQL is no longer a supported provider; this policy is the only
    /// silently downgrade the store to an unmanaged instance.
    /// </summary>
    public static class SqlManagedServicePolicy
    {
        private const string AzureSqlSuffix = "database.windows.net";

        /// <summary>
        /// Returns the connection string when it targets Azure SQL Database;
        /// returns null when empty/unset; throws when it targets anything that
        /// is not the managed Azure SQL estate (localhost, in-cluster, IP
        /// literals).
        /// </summary>
        public static string? ValidateOrNull(string? connectionString)
        {
            if (string.IsNullOrWhiteSpace(connectionString)
                || connectionString.StartsWith("${", StringComparison.Ordinal)
                || connectionString.StartsWith("#{", StringComparison.Ordinal))
            {
                return null;
            }

            var host = ExtractHost(connectionString);
            if (host is null || !host.EndsWith(AzureSqlSuffix, StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException(
                    "[SQL-MANAGED-POLICY] SqlServer provider requires a managed Azure SQL Database endpoint " +
                    "(Server/Host/Data Source must end with .database.windows.net). " +
                    $"Refusing connection to host '{host ?? "(unparseable)"}'. " +
                    "Local/in-cluster SQL endpoints are not an authoritative KoreNet store.");
            }

            return connectionString;
        }

        private static string? ExtractHost(string connectionString)
        {
            // SQL Server connection strings use Server=/Data Source=/Addr=/Address=/Host=/host=
            foreach (var part in connectionString.Split(';', StringSplitOptions.RemoveEmptyEntries))
            {
                var kv = part.Split('=', 2);
                if (kv.Length != 2) continue;
                var key = kv[0].Trim();
                if (key.Equals("server", StringComparison.OrdinalIgnoreCase)
                    || key.Equals("data source", StringComparison.OrdinalIgnoreCase)
                    || key.Equals("datasource", StringComparison.OrdinalIgnoreCase)
                    || key.Equals("addr", StringComparison.OrdinalIgnoreCase)
                    || key.Equals("address", StringComparison.OrdinalIgnoreCase)
                    || key.Equals("network address", StringComparison.OrdinalIgnoreCase)
                    || key.Equals("host", StringComparison.OrdinalIgnoreCase))
                {
                    var value = kv[1].Trim();
                    // Strip tcp: prefix and any ,port / \instance / :port suffixes
                    if (value.StartsWith("tcp:", StringComparison.OrdinalIgnoreCase))
                        value = value[4..];
                    var commaIdx = value.IndexOf(',');
                    if (commaIdx >= 0) value = value[..commaIdx];
                    var backslashIdx = value.IndexOf('\\');
                    if (backslashIdx >= 0) value = value[..backslashIdx];
                    var colonIdx = value.IndexOf(':');
                    if (colonIdx >= 0) value = value[..colonIdx];
                    return value.Trim();
                }
            }
            return null;
        }
    }
}
