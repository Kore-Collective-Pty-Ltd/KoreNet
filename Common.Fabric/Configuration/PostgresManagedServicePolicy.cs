using System;

namespace Common.Fabric.Configuration
{
    /// <summary>
    /// Enforces Azure Database for PostgreSQL (managed) only — no in-cluster Postgres pods.
    /// </summary>
    public static class PostgresManagedServicePolicy
    {
        public const string ManagedHostSuffix = ".postgres.database.azure.com";
        public const string DefaultManagedHost = "korenetprog.postgres.database.azure.com";

        private static readonly string[] ForbiddenFragments =
        {
            "postgresql-service",
            "postgresql-headless",
            "postgresql.korenet",
            "korenet-postgresql",
            "postgres.korenet",
            "Host=postgresql",
            "Host=postgres;",
            "Host=postgres ",
            ".svc.cluster.local",
            "localhost:5432",
            "127.0.0.1:5432"
        };

        public static bool IsManagedServiceEndpoint(string? connectionString)
        {
            if (string.IsNullOrWhiteSpace(connectionString))
                return false;

            var normalized = connectionString.Trim();

            if (normalized.Contains(ManagedHostSuffix, StringComparison.OrdinalIgnoreCase))
                return true;

            foreach (var fragment in ForbiddenFragments)
            {
                if (normalized.Contains(fragment, StringComparison.OrdinalIgnoreCase))
                    return false;
            }

            return false;
        }

        public static string? ValidateOrNull(string? connectionString) =>
            string.IsNullOrWhiteSpace(connectionString) || !IsManagedServiceEndpoint(connectionString)
                ? null
                : connectionString;
    }
}
