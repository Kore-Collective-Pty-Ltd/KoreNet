using System.Collections.Concurrent;
using System.Data.Common;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using Microsoft.EntityFrameworkCore.Metadata.Conventions;
using Microsoft.Extensions.Configuration;

namespace KoreNet.Common.Persistence;

/// <summary>
/// Provider-neutral database entry point for the KoreNet consolidation.
/// Resolves the configured provider ("sqlserver" default, "mssql"/"azuresql" aliases)
/// and produces the matching <see cref="DbConnection"/>, DbCommand and EF provider
/// binding. SQL Server / Azure SQL is the only supported application provider.
/// Legacy parameter signatures remain for source compatibility. Callers that embed provider-specific SQL must
/// branch on <see cref="IsSqlServer(string?)"/> — the helper intentionally does not
/// rewrite SQL text automatically.
/// </summary>
public static partial class KoreDb
{
    public const string SqlServer = "sqlserver";

    /// <summary>True when the provider name selects Microsoft SQL Server / Azure SQL.</summary>
    public static bool IsSqlServer(string? provider) =>
        NormalizeProvider(provider ?? Provider()) == SqlServer;

    private static string NormalizeProvider(string provider) => provider.Trim().ToLowerInvariant() switch
    {
        "sqlserver" or "mssql" or "azuresql" => SqlServer,
        "postgres" or "postgresql" or "npgsql" => throw new InvalidOperationException(
            "[KoreDb] PostgreSQL is no longer an application persistence provider. " +
            "Migrate the schema and SQL dialect, configure sqlserver, mssql or azuresql, " +
            "and supply a SQL Server connection string."),
        _ => throw new InvalidOperationException(
            "[KoreDb] Unsupported database provider. Configure sqlserver, mssql or azuresql.")
    };

    /// <summary>
    /// Reads the active provider from configuration: KoreDb:Provider, FabricDb:Provider,
    /// then provider environment variables. Defaults to SQL Server.
    /// Legacy PostgreSQL selections and invalid configuration fail closed.
    /// </summary>
    public static string Provider(IConfiguration? cfg = null)
    {
        var v = cfg?["KoreDb:Provider"]
                ?? cfg?["FabricDb:Provider"]
                ?? cfg?["DbProvider"]
                ?? Environment.GetEnvironmentVariable("KORENET_DB_PROVIDER")
                ?? Environment.GetEnvironmentVariable("KORE_DB_PROVIDER")
                ?? Environment.GetEnvironmentVariable("FABRIC_DB_PROVIDER")
                ?? Environment.GetEnvironmentVariable("DB_PROVIDER");
        return NormalizeProvider(v ?? SqlServer);
    }

    /// <summary>
    /// Resolves a connection string for the active provider. For SqlServer the
    /// KORENET_SQL_CONNECTION_STRING / ConnectionStrings:FabricSqlDb /
    /// ConnectionStrings:&lt;csName&gt; chain is tried before falling back to the
    /// supplied default.
    /// </summary>
    public static string? ResolveConnectionString(IConfiguration? cfg, string? csName, string? provider = null)
    {
        provider ??= Provider(cfg);
        _ = IsSqlServer(provider);

        if (IsSqlServer(provider))
        {
            // SQL Server (Azure SQL) is the system of record: prefer the explicit
            // SQL env vars and never return a PostgreSQL/Npgsql connection string —
            // legacy ConnectionStrings:* slots may still point at Postgres.
            var envCs =
                Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("FABRIC_SQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("SQLSERVER_CONNECTION_STRING");
            if (!string.IsNullOrWhiteSpace(envCs) && !LooksLikeNpgsql(envCs))
                return ApplySqlPoolCap(envCs);

            foreach (var candidate in new[]
                     {
                         cfg?.GetConnectionString(csName ?? "FabricSqlDb"),
                         cfg?.GetConnectionString("FabricSqlDb"),
                         cfg?.GetConnectionString("SqlServer"),
                         cfg?.GetConnectionString("FabricDbSqlServer"),
                         cfg?.GetConnectionString(csName ?? "FabricDb"),
                     })
            {
                if (!string.IsNullOrWhiteSpace(candidate) && !LooksLikeNpgsql(candidate))
                    return ApplySqlPoolCap(candidate);
            }
            return null;
        }

        return cfg?.GetConnectionString(csName ?? "FabricSqlDb")
                   ?? cfg?.GetConnectionString("FabricSqlDb")
                   ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                   ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                   ?? Environment.GetEnvironmentVariable("FABRIC_SQL_CONNECTION_STRING")
                   ?? Environment.GetEnvironmentVariable("SQLSERVER_CONNECTION_STRING")
                   ?? cfg?.GetConnectionString("SqlServer")
                   ?? cfg?.GetConnectionString("FabricDbSqlServer")
                   ?? cfg?.GetConnectionString(csName ?? "FabricDb");
    }

    /// <summary>
    /// Appends a fleet-wide SqlClient pool ceiling to SQL Server connection
    /// strings that do not already declare one. Without a cap every pod can
    /// grow each pool to the 100-connection default; across hundreds of
    /// services that multiplies into the thousands of sessions that saturated
    /// KoreNetProd. Override with KORENET_SQL_MAX_POOL_SIZE; set to 0 or a
    /// value &gt;= 100 to effectively disable. Strings already carrying
    /// Max Pool Size / Pooling=, or non-SqlClient shapes (ODBC Driver=,
    /// Npgsql Host=), are returned unchanged.
    /// </summary>
    public static string ApplySqlPoolCap(string? connectionString)
    {
        if (string.IsNullOrWhiteSpace(connectionString)) return connectionString!;
        if (connectionString.IndexOf("Max Pool Size", StringComparison.OrdinalIgnoreCase) >= 0
            || connectionString.IndexOf("Pooling=", StringComparison.OrdinalIgnoreCase) >= 0
            || connectionString.IndexOf("Driver=", StringComparison.OrdinalIgnoreCase) >= 0
            || LooksLikeNpgsql(connectionString))
        {
            return connectionString;
        }

        var raw = Environment.GetEnvironmentVariable("KORENET_SQL_MAX_POOL_SIZE") ?? "50";
        if (!int.TryParse(raw, out var cap) || cap <= 0 || cap >= 100) return connectionString;
        return connectionString.TrimEnd(';') + $";Max Pool Size={cap}";
    }

    /// <summary>
    /// Heuristic: an Npgsql connection string carries Host=/Username= and no
    /// Server= token. Used to keep PostgreSQL strings out of the SQL Server path.
    /// </summary>
    private static bool LooksLikeNpgsql(string connectionString)
    {
        if (string.IsNullOrWhiteSpace(connectionString)) return false;
        return connectionString.IndexOf("Host=", StringComparison.OrdinalIgnoreCase) >= 0
               && connectionString.IndexOf("Server=", StringComparison.OrdinalIgnoreCase) < 0;
    }

    /// <summary>Creates a closed <see cref="DbConnection"/> for the active provider.</summary>
    public static DbConnection Create(string connectionString, string? provider = null)
    {
        _ = IsSqlServer(provider);
        return new SqlConnection(ApplySqlPoolCap(connectionString));
    }

    /// <summary>Creates and opens a <see cref="DbConnection"/> for the active provider.</summary>
    public static async Task<DbConnection> OpenAsync(
        string connectionString, string? provider = null, CancellationToken ct = default)
    {
        var conn = Create(connectionString, provider);
        await conn.OpenAsync(ct);
        return conn;
    }

    /// <summary>Creates a <see cref="DbCommand"/> bound to <paramref name="conn"/>.</summary>
    public static DbCommand Command(this DbConnection conn, string sql, DbTransaction? tx = null)
    {
        var cmd = conn.CreateCommand();
        cmd.CommandText = sql;
        if (tx is not null) cmd.Transaction = tx;
        return cmd;
    }

    /// <summary>
    /// Applies the active provider to a DbContextOptionsBuilder — the shared form
    /// of the per-module UseNpgsql call. When provider is SqlServer the caller is
    /// responsible for passing a SQL Server connection string (see
    /// <see cref="ResolveConnectionString"/>).
    /// </summary>
    public static DbContextOptionsBuilder UseProvider(
        this DbContextOptionsBuilder builder, string connectionString, string? provider = null)
    {
        _ = IsSqlServer(provider);
        return builder.UseSqlServer(ApplySqlPoolCap(connectionString));
    }

    public static DbContextOptionsBuilder<T> UseProvider<T>(
        this DbContextOptionsBuilder<T> builder, string connectionString, string? provider = null)
        where T : DbContext
    {
        _ = IsSqlServer(provider);
        return builder.UseSqlServer(ApplySqlPoolCap(connectionString));
    }

    /// <summary>Provider-aware "current UTC timestamp" SQL function name.</summary>
    public static string NowFn(string? provider = null)
    {
        _ = IsSqlServer(provider);
        return "SYSUTCDATETIME()";
    }

    /// <summary>Provider-aware "current UTC timestamp" via EF facade.</summary>
    public static string NowFn(this DatabaseFacade db) =>
        db.IsSqlServer() ? "SYSUTCDATETIME()" : throw new InvalidOperationException("[KoreDb] SQL Server context required.");

    /// <summary>
    /// Source-compatible replacement for legacy per-module provider calls.
    /// The SQL Server connection string is resolved through
    /// <see cref="ResolveConnectionString"/> (KORENET_SQL_CONNECTION_STRING /
    /// ConnectionStrings:FabricSqlDb). Legacy connection strings and Npgsql
    /// option delegates are ignored; SQL Server options retain history and retry configuration.
    /// </summary>
    public static DbContextOptionsBuilder UseKoreDb(
        this DbContextOptionsBuilder builder,
        string? pgConnectionString,
        IConfiguration? cfg = null,
        string? csName = null,
        Action<Microsoft.EntityFrameworkCore.Infrastructure.SqlServerDbContextOptionsBuilder>? sqlserver = null)
    {
        var provider = Provider(cfg);
        var cs = ResolveConnectionString(cfg, csName, provider)
                     ?? throw new InvalidOperationException(
                         "[KoreDb] SQL Server provider selected but no connection string found. " +
                         "Set KORENET_SQL_CONNECTION_STRING or ConnectionStrings:FabricSqlDb.");
        builder.ReplaceService<Microsoft.EntityFrameworkCore.Infrastructure.IModelCustomizer, PgLegacyTypeMapModelCustomizer>();
        return sqlserver is null
            ? builder.UseSqlServer(cs)
            : builder.UseSqlServer(cs, sqlserver);
    }

    /// <summary>Generic overload preserving <see cref="DbContextOptionsBuilder{T}"/> for design-time factories.</summary>
    public static DbContextOptionsBuilder<T> UseKoreDb<T>(
        this DbContextOptionsBuilder<T> builder,
        string? pgConnectionString,
        IConfiguration? cfg = null,
        string? csName = null,
        Action<Microsoft.EntityFrameworkCore.Infrastructure.SqlServerDbContextOptionsBuilder>? sqlserver = null)
        where T : DbContext
    {
        ((DbContextOptionsBuilder)builder).UseKoreDb(pgConnectionString, cfg, csName, sqlserver);
        return builder;
    }

    /// <summary>
    /// Resolves the connection string for the active provider and returns an OPEN
    /// <see cref="DbConnection"/>. Under SqlServer the PostgreSQL expression is
    /// ignored and the KORENET_SQL_CONNECTION_STRING / ConnectionStrings chain
    /// is used instead.
    /// </summary>
    public static async Task<DbConnection> OpenResolvedAsync(
        string? pgConnectionString, IConfiguration? cfg = null, string? csName = null,
        CancellationToken ct = default)
        => await OpenAsync(ResolvedString(pgConnectionString, cfg, csName), Provider(cfg), ct);

    /// <summary>Resolved (closed) <see cref="DbConnection"/> for the active provider.</summary>
    public static DbConnection CreateResolved(
        string? pgConnectionString, IConfiguration? cfg = null, string? csName = null)
        => Create(ResolvedString(pgConnectionString, cfg, csName), Provider(cfg));

    /// <summary>
    /// SQL Server <see cref="DbDataSource"/>. Microsoft.Data.SqlClient does
    /// not ship a DbDataSource type, so this uses a thin wrapper;
    /// SqlClient's own pool still governs connection reuse.
    /// </summary>
    public static DbDataSource CreateDataSource(string connectionString, string? provider = null)
    {
        _ = IsSqlServer(provider);
        return new SqlServerDataSource(ApplySqlPoolCap(connectionString));
    }

    /// <summary>
    /// Schema-shape probe cache for information_schema existence checks. Probes ran
    /// per-call and generated ~350k/day of catalog queries; schema does not change
    /// at runtime, so positives are cached for process lifetime and negatives for
    /// <see cref="NegativeSchemaCacheTtl"/> so late migrations still register.
    /// </summary>
    private static readonly ConcurrentDictionary<string, (bool Exists, DateTimeOffset CachedUtc)> s_schemaCache
        = new(StringComparer.OrdinalIgnoreCase);

    private static readonly TimeSpan NegativeSchemaCacheTtl = TimeSpan.FromMinutes(5);

    /// <summary>Clears the schema-probe cache (call after in-process migrations).</summary>
    public static void InvalidateSchemaCache() => s_schemaCache.Clear();

    public static bool TryGetCachedSchemaCheck(string key, out bool exists)
    {
        exists = false;
        if (!s_schemaCache.TryGetValue(key, out var e)) return false;
        if (e.Exists || DateTimeOffset.UtcNow - e.CachedUtc < NegativeSchemaCacheTtl)
        {
            exists = e.Exists;
            return true;
        }
        return false;
    }

    public static void CacheSchemaCheck(string key, bool exists)
        => s_schemaCache[key] = (exists, DateTimeOffset.UtcNow);

    /// <summary>
    /// Provider-neutral relation-existence check against information_schema.
    /// Used by compatibility providers to fail closed quietly when a table was
    /// never created/migrated, rather than surfacing a per-query exception.
    /// </summary>
    public static async Task<bool> RelationExistsAsync(
        DbConnection conn, string? schema, string table, CancellationToken ct = default,
        DbTransaction? tx = null)
    {
        var cacheKey = $"{conn.Database}|rel|{schema ?? "*"}|{table}";
        if (tx is null && TryGetCachedSchemaCheck(cacheKey, out var cached))
        {
            return cached;
        }

        await using var cmd = conn.Command(
            "SELECT COUNT(*) FROM information_schema.tables " +
            "WHERE table_name = @t AND (@s IS NULL OR table_schema = @s) " +
            "AND table_schema NOT IN ('pg_catalog', 'information_schema')", tx);
        cmd.AddParam("@t", table);
        cmd.AddParam("@s", (object?)schema ?? DBNull.Value);
        var result = await cmd.ExecuteScalarAsync(ct);
        var exists = result is not null && result != DBNull.Value && Convert.ToInt64(result) > 0;
        if (tx is null)
        {
            CacheSchemaCheck(cacheKey, exists);
        }
        return exists;
    }

    /// <summary>
    /// Provider-neutral column-existence check against information_schema, cached
    /// like <see cref="RelationExistsAsync"/>.
    /// </summary>
    public static async Task<bool> ColumnExistsAsync(
        DbConnection conn, string? schema, string table, string column, CancellationToken ct = default,
        DbTransaction? tx = null)
    {
        var cacheKey = $"{conn.Database}|col|{schema ?? "*"}|{table}|{column}";
        if (tx is null && TryGetCachedSchemaCheck(cacheKey, out var cached))
        {
            return cached;
        }

        await using var cmd = conn.Command(
            "SELECT COUNT(*) FROM information_schema.columns " +
            "WHERE table_name = @t AND column_name = @c AND (@s IS NULL OR table_schema = @s) " +
            "AND table_schema NOT IN ('pg_catalog', 'information_schema')", tx);
        cmd.AddParam("@t", table);
        cmd.AddParam("@c", column);
        cmd.AddParam("@s", (object?)schema ?? DBNull.Value);
        var result = await cmd.ExecuteScalarAsync(ct);
        var exists = result is not null && result != DBNull.Value && Convert.ToInt64(result) > 0;
        if (tx is null)
        {
            CacheSchemaCheck(cacheKey, exists);
        }
        return exists;
    }

    /// <summary>Resolved <see cref="DbDataSource"/> for the active provider.</summary>
    public static DbDataSource CreateDataSourceResolved(
        string? pgConnectionString, IConfiguration? cfg = null, string? csName = null)
        => CreateDataSource(ResolvedString(pgConnectionString, cfg, csName), Provider(cfg));

    private sealed class SqlServerDataSource : DbDataSource
    {
        private readonly string _connectionString;
        public SqlServerDataSource(string connectionString) => _connectionString = connectionString;
        public override string ConnectionString => _connectionString;
        protected override DbConnection CreateDbConnection() => new SqlConnection(_connectionString);
    }

    private static string ResolvedString(string? pgConnectionString, IConfiguration? cfg, string? csName)
    {
        var provider = Provider(cfg);
        return ResolveConnectionString(cfg, csName, provider)
                   ?? (!string.IsNullOrWhiteSpace(pgConnectionString) && !LooksLikeNpgsql(pgConnectionString)
                       ? pgConnectionString : null)
                   ?? throw new InvalidOperationException(
                       "[KoreDb] SQL Server provider selected but no connection string found. " +
                       "Set KORENET_SQL_CONNECTION_STRING or ConnectionStrings:FabricSqlDb.");
    }

    /// <summary>Adds a named parameter to a provider-neutral <see cref="DbCommand"/>.</summary>
    public static DbParameter AddParam(this DbCommand cmd, string name, object? value)
    {
        var p = cmd.CreateParameter();
        p.ParameterName = name.StartsWith('@') || name.StartsWith(':') || name.StartsWith('?')
            ? name
            : "@" + name;
        p.Value = value ?? DBNull.Value;
        cmd.Parameters.Add(p);
        return p;
    }

    /// <summary>Positional parameter matching the legacy AddWithValue(value) shape.
    /// Pairs with the $N -> @pN rewrite in <see cref="Sql"/>.</summary>
    public static DbParameter AddParam(this DbCommand cmd, object? value)
        => cmd.AddParam($"p{cmd.Parameters.Count + 1}", value);

    /// <summary>Provider-neutral positional typed parameter. SQL-only consumers
    /// (e.g. KoreNet.Persistence.SqlServer SDK) must not take an NpgsqlDbType
    /// dependency — this overload lets them declare intent with DbType.</summary>
    public static DbParameter AddParam(this DbCommand cmd,
        System.Data.DbType dbType, object? value)
    {
        var p = cmd.AddParam($"p{cmd.Parameters.Count + 1}", value);
        p.DbType = dbType;
        return p;
    }

    /// <summary>
    /// Resolves the consolidated target schema for a source database's public
    /// schema (e.g. korenet_fabric -> fabric). Unknown databases resolve to dbo.
    /// </summary>
    public static string TargetSchema(string? sourceDb)
    {
        if (!string.IsNullOrWhiteSpace(sourceDb)
            && SourceSchemaMap.TryGetValue(sourceDb, out var map)
            && map.TryGetValue("public", out var pub))
            return pub;
        return "dbo";
    }

    /// <summary>
    /// Quotes a single SQL identifier for the active provider — [name] on
    /// SqlServer, "name" on PostgreSQL. Fails closed on null/empty input.
    /// </summary>
    public static string QuoteIdent(string ident, string? provider = null)
    {
        if (string.IsNullOrWhiteSpace(ident))
            throw new ArgumentException("identifier must be non-empty", nameof(ident));
        if (ident.IndexOf('\0') >= 0)
            throw new ArgumentException("identifier contains NUL", nameof(ident));
        return IsSqlServer(provider ?? Provider())
            ? $"[{ident.Replace("]", "]]}")}]"
            : $"\"{ident.Replace("\"", "\"\"")}\"";
    }

    /// <summary>Quotes a schema-qualified name (a.b.c) part-by-part.</summary>
    public static string QuoteFqn(string qualified, string? provider = null)
        => string.Join(".", qualified.Split('.').Select(p => QuoteIdent(p, provider)));

    /// <summary>
    /// Translates the PostgreSQL idioms used across the KoreNet services into a
    /// SqlServer-equivalent statement. Covers: LIMIT n, COUNT(*) FILTER (WHERE c),
    /// expr::type casts, NOW(), ILIKE, boolean literals, gen_random_uuid(),
    /// expr - INTERVAL 'n unit', and optional schema qualification of unqualified
    /// table names in FROM/JOIN/INTO/UPDATE clauses. Write-path constructs that
    /// need hand-ported branches (ON CONFLICT, FOR UPDATE, RETURNING) throw —
    /// fail-closed rather than emit wrong SQL. The optional
    /// <paramref name="sourceDb"/> names the originating PostgreSQL database so
    /// table references can be re-qualified to their consolidated schema.
    /// </summary>
    public static string Sql(string pgSql, string? provider = null, string? sourceDb = null)
    {
        if (!IsSqlServer(provider ?? Provider()))
            return pgSql;

        var s = pgSql;

        // INSERT ... ON CONFLICT [(cols)|(ON CONSTRAINT x)] DO NOTHING
        //   -> BEGIN TRY INSERT ... END TRY BEGIN CATCH IF ERROR_NUMBER() NOT IN
        //      (2627, 2601) THROW; END CATCH   (unique-violation-swallow, same semantics)
        var doNothing = System.Text.RegularExpressions.Regex.Match(s,
            @"\s+ON\s+CONFLICT\s*(?:\([^)]*\)|ON\s+CONSTRAINT\s+\w+)?\s+DO\s+NOTHING\s*;?\s*$",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        if (doNothing.Success)
        {
            if (!System.Text.RegularExpressions.Regex.IsMatch(s, @"^\s*INSERT\s+INTO\b",
                    System.Text.RegularExpressions.RegexOptions.IgnoreCase))
                throw new NotSupportedException(
                    "[KoreDb] ON CONFLICT DO NOTHING on a non-INSERT statement requires a hand-ported branch.");
            s = s.Substring(0, doNothing.Index).TrimEnd();
            s = "BEGIN TRY\n" + s + "\nEND TRY\nBEGIN CATCH\nIF ERROR_NUMBER() NOT IN (2627, 2601) THROW;\nEND CATCH";
        }

        if (System.Text.RegularExpressions.Regex.IsMatch(s,
                @"\bON\s+CONFLICT\b|\bFOR\s+(?:NO\s+KEY\s+)?UPDATE\b|\bFOR\s+SHARE\b|\bSKIP\s+LOCKED\b",
                System.Text.RegularExpressions.RegexOptions.IgnoreCase))
            throw new NotSupportedException(
                "[KoreDb] Statement contains PostgreSQL-only write/lock syntax " +
                "(ON CONFLICT DO UPDATE / FOR UPDATE / SKIP LOCKED) that requires a hand-ported " +
                "SqlServer branch. Statement was not executed.");

        // $N positional parameters -> @pN (matches positional AddParam naming)
        s = System.Text.RegularExpressions.Regex.Replace(s, @"\$(\d+)", "@p$1");

        // INSERT/UPDATE/DELETE ... RETURNING cols  ->  ... OUTPUT INSERTED.cols / DELETED.cols
        var returning = System.Text.RegularExpressions.Regex.Match(s,
            @"\bRETURNING\s+([\w\.\*,\s]+?)\s*;?\s*$",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        if (returning.Success)
        {
            s = s.Substring(0, returning.Index).TrimEnd();
            var cols = returning.Groups[1].Value.Trim();
            var isDelete = System.Text.RegularExpressions.Regex.IsMatch(s, @"^\s*DELETE\b",
                System.Text.RegularExpressions.RegexOptions.IgnoreCase);
            var isUpdate = !isDelete && System.Text.RegularExpressions.Regex.IsMatch(s, @"^\s*UPDATE\b",
                System.Text.RegularExpressions.RegexOptions.IgnoreCase);
            var prefix = isDelete ? "DELETED" : "INSERTED";
            var outCols = string.Join(", ",
                cols.Split(',').Select(c => $"{prefix}.{c.Trim()}"));
            if (isUpdate)
            {
                // UPDATE t SET ... -> UPDATE t OUTPUT INSERTED.x SET ...
                s = System.Text.RegularExpressions.Regex.Replace(s,
                    @"^(\s*UPDATE\s+[\w\.\[\]]+)\s+SET\b",
                    $"$1 OUTPUT {outCols} SET",
                    System.Text.RegularExpressions.RegexOptions.IgnoreCase);
            }
            else if (isDelete)
            {
                // DELETE FROM t -> DELETE FROM t OUTPUT DELETED.x
                s = System.Text.RegularExpressions.Regex.Replace(s,
                    @"(\bDELETE\s+FROM\s+[\w\.\[\]]+)",
                    $"$1 OUTPUT {outCols}",
                    System.Text.RegularExpressions.RegexOptions.IgnoreCase);
            }
            else
            {
                // INSERT INTO t (a,b) VALUES -> INSERT INTO t (a,b) OUTPUT INSERTED.x VALUES
                s = System.Text.RegularExpressions.Regex.Replace(s,
                    @"(\bINSERT\s+INTO\s+[\w\.\[\]]+(?:\s*\([^)]*\))?)\s+(?=(?:OUTPUT\s+)?(?:VALUES|SELECT|EXEC|DEFAULT))",
                    $"$1 OUTPUT {outCols} ",
                    System.Text.RegularExpressions.RegexOptions.IgnoreCase);
            }
        }

        // expr - INTERVAL 'n unit'  ->  DATEADD(unit, -n, expr)   (before NOW() rewrite)
        s = System.Text.RegularExpressions.Regex.Replace(s,
            @"([\w\.\(\)@']+?)\s*-\s*INTERVAL\s*'(\d+)\s+(\w+)'",
            m => $"DATEADD({m.Groups[3].Value.ToLowerInvariant().TrimEnd('s')}, -{m.Groups[2].Value}, {m.Groups[1].Value})",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);

        // NOW() -> SYSUTCDATETIME()
        s = System.Text.RegularExpressions.Regex.Replace(s, @"\bNOW\s*\(\s*\)", "SYSUTCDATETIME()",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);

        // gen_random_uuid() -> NEWID()
        s = System.Text.RegularExpressions.Regex.Replace(s, @"\bgen_random_uuid\s*\(\s*\)", "NEWID()",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);

        // expr::type -> CAST(expr AS type)   (identifier, literal or parenthesised expr)
        s = System.Text.RegularExpressions.Regex.Replace(s,
            @"([@:\w\.'\[\]\(\)]+)::(jsonb?|text|varchar|int|integer|bigint|numeric|decimal|uuid|timestamptz|timestamp|date|bool|boolean|float8?|real)\b",
            m => $"CAST({m.Groups[1].Value} AS {MapPgType(m.Groups[2].Value)})",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);

        // COUNT(*) FILTER (WHERE c) / COUNT(col) FILTER (WHERE c) -> SUM(CASE WHEN c THEN 1 ELSE 0 END)
        s = RewriteFilteredAggregates(s);

        // ILIKE -> LIKE (SqlServer CI collation already case-insensitive)
        s = System.Text.RegularExpressions.Regex.Replace(s, @"\bILIKE\b", "LIKE",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);

        // string concat operator
        s = s.Replace("||", "+");

        // ORDER BY ... DESC NULLS LAST / ASC NULLS FIRST match SqlServer's
        // default null ordering - the clause can simply be dropped.
        s = System.Text.RegularExpressions.Regex.Replace(s, @"\bDESC\s+NULLS\s+LAST\b", "DESC",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        s = System.Text.RegularExpressions.Regex.Replace(s, @"\bASC\s+NULLS\s+FIRST\b", "ASC",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);

        // boolean literals in predicates
        s = System.Text.RegularExpressions.Regex.Replace(s, @"(=|<>|!=)\s*TRUE\b", "$1 1",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        s = System.Text.RegularExpressions.Regex.Replace(s, @"(=|<>|!=)\s*FALSE\b", "$1 0",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        s = System.Text.RegularExpressions.Regex.Replace(s, @"\bIS\s+TRUE\b", "= 1",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        s = System.Text.RegularExpressions.Regex.Replace(s, @"\bIS\s+FALSE\b", "= 0",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        s = System.Text.RegularExpressions.Regex.Replace(s, @"\bIS\s+NOT\s+TRUE\b", "<> 1",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        s = System.Text.RegularExpressions.Regex.Replace(s, @"\bIS\s+NOT\s+FALSE\b", "<> 0",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);

        // LIMIT n OFFSET m  ->  OFFSET m ROWS FETCH NEXT n ROWS ONLY
        s = System.Text.RegularExpressions.Regex.Replace(s,
            @"\bLIMIT\s+(\d+)\s+OFFSET\s+(\d+)\s*;?\s*$",
            "OFFSET $2 ROWS FETCH NEXT $1 ROWS ONLY",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);

        // LIMIT n (trailing) -> TOP n after first SELECT
        var limitMatch = System.Text.RegularExpressions.Regex.Match(s, @"\bLIMIT\s+(\d+|@\w+)\s*;?\s*$",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        if (limitMatch.Success)
        {
            s = s.Substring(0, limitMatch.Index).TrimEnd();
            var top = limitMatch.Groups[1].Value.StartsWith('@')
                ? $"TOP ({limitMatch.Groups[1].Value})"
                : $"TOP {limitMatch.Groups[1].Value}";
            s = System.Text.RegularExpressions.Regex.Replace(s, @"^\s*SELECT\b",
                "SELECT " + top,
                System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        }

        // schema qualification using the consolidated source-DB -> schema map
        if (!string.IsNullOrWhiteSpace(sourceDb)
            && SourceSchemaMap.TryGetValue(sourceDb, out var schemaMap))
        {
            // FROM/JOIN/INTO/UPDATE <srcschema>.<table> -> <targetschema>.<table>
            s = System.Text.RegularExpressions.Regex.Replace(s,
                @"\b(FROM|JOIN|INTO|UPDATE)\s+(\w+)\.(\w+)",
                m => schemaMap.TryGetValue(m.Groups[2].Value, out var tgt)
                    ? $"{m.Groups[1].Value} {tgt}.{m.Groups[3].Value}"
                    : m.Value,
                System.Text.RegularExpressions.RegexOptions.IgnoreCase);
            // FROM/JOIN/INTO/UPDATE <table> (unqualified) -> <public-target>.<table>
            // (?!\w) pins the full word so already-qualified names cannot backtrack-match.
            if (schemaMap.TryGetValue("public", out var pub))
                s = System.Text.RegularExpressions.Regex.Replace(s,
                    @"\b(FROM|JOIN|INTO|UPDATE)\s+(\w+)(?!\w)(?!\s*\.)",
                    m => $"{m.Groups[1].Value} {pub}.{m.Groups[2].Value}",
                    System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        }

        return s;
    }

    /// <summary>
    /// Translates the lazily-executed PostgreSQL DDL used by module stores into
    /// T-SQL. Handles CREATE SCHEMA IF NOT EXISTS, CREATE TABLE IF NOT EXISTS
    /// (with a PG->SqlServer column type map), CREATE [UNIQUE] INDEX IF NOT
    /// EXISTS, GENERATED ALWAYS AS IDENTITY, now() defaults and DEFAULT
    /// true/false. text columns that act as keys (PRIMARY KEY / UNIQUE /
    /// REFERENCES) become nvarchar(450) so they remain indexable; other text
    /// becomes nvarchar(max). timestamptz -> datetimeoffset (readers cast
    /// DateTimeOffset).
    /// </summary>
    public static string Ddl(string pgDdl, string? provider = null)
    {
        if (!IsSqlServer(provider ?? Provider()))
            return pgDdl;

        var statements = SplitTopLevel(pgDdl, ';');
        // nvarchar(max) columns cannot be indexed on SqlServer - collect every
        // column named in a CREATE INDEX so those get the indexable width.
        var indexedColumns = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var raw in statements)
        {
            var ix = System.Text.RegularExpressions.Regex.Match(raw,
                @"CREATE\s+(?:UNIQUE\s+)?INDEX\s+IF\s+NOT\s+EXISTS\s+\w+\s+ON\s+(?:\w+\.)?\w+\s*\(([^)]*)\)",
                System.Text.RegularExpressions.RegexOptions.IgnoreCase);
            if (ix.Success)
                foreach (var part in ix.Groups[1].Value.Split(','))
                {
                    var colName = part.Trim().Split(' ')[0].Trim('"');
                    if (colName.Length > 0)
                        indexedColumns.Add(colName);
                }
        }
        var output = new List<string>(statements.Count);
        foreach (var raw in statements)
        {
            var stmt = raw.Trim();
            if (stmt.Length == 0) continue;
            output.Add(TranslateDdlStatement(stmt, indexedColumns));
        }
        return string.Join("\n", output);
    }

    private static string TranslateDdlStatement(string stmt, HashSet<string> indexedColumns)
    {
        const System.Text.RegularExpressions.RegexOptions RO = System.Text.RegularExpressions.RegexOptions.IgnoreCase
                       | System.Text.RegularExpressions.RegexOptions.Singleline;

        var m = System.Text.RegularExpressions.Regex.Match(stmt, @"^CREATE\s+SCHEMA\s+IF\s+NOT\s+EXISTS\s+(\w+)\s*$", RO);
        if (m.Success)
            return $"IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'{m.Groups[1].Value}') EXEC(N'CREATE SCHEMA {m.Groups[1].Value}')";

        m = System.Text.RegularExpressions.Regex.Match(stmt,
            @"^CREATE\s+(UNIQUE\s+)?INDEX\s+IF\s+NOT\s+EXISTS\s+(\w+)\s+ON\s+((?:\w+\.)?\w+)\s*(\(.*)$", RO);
        if (m.Success)
        {
            var idx = m.Groups[2].Value;
            var table = NormalizeDdlTable(m.Groups[3].Value);
            var body = TrimTrailingSemicolon(m.Groups[4].Value);
            return $"IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'{idx}' AND object_id = OBJECT_ID(N'{table}')) CREATE {m.Groups[1].Value}INDEX {idx} ON {table} {body}";
        }

        m = System.Text.RegularExpressions.Regex.Match(stmt,
            @"^CREATE\s+TABLE\s+(IF\s+NOT\s+EXISTS\s+)?((?:\w+\.)?\w+)\s*(\(.*)$", RO);
        if (m.Success)
        {
            var table = NormalizeDdlTable(m.Groups[2].Value);
            var body = TrimTrailingSemicolon(m.Groups[3].Value.Trim());
            if (body.StartsWith("(") && body.EndsWith(")"))
            {
                var cols = SplitTopLevel(body.Substring(1, body.Length - 2), ',')
                    .Select(c => "    " + TranslateColumnDef(c.Trim(), indexedColumns))
                    .Where(c => c.Trim().Length > 4);
                var create = $"CREATE TABLE {table} (\n{string.Join(",\n", cols)}\n)";
                return m.Groups[1].Success
                    ? $"IF OBJECT_ID(N'{table}', 'U') IS NULL\n{create}"
                    : create;
            }
        }

        return stmt;
    }

    private static string NormalizeDdlTable(string name)
        => name.Contains('.') ? name : $"dbo.{name}";

    private static string TrimTrailingSemicolon(string s)
        => s.EndsWith(';') ? s[..^1].TrimEnd() : s;

    private static string TranslateColumnDef(string col, HashSet<string>? indexedColumns = null)
    {
        const System.Text.RegularExpressions.RegexOptions RO = System.Text.RegularExpressions.RegexOptions.IgnoreCase;

        var isKey = System.Text.RegularExpressions.Regex.IsMatch(col, @"\bPRIMARY\s+KEY\b|\bUNIQUE\b|\bREFERENCES\b", RO)
            || (indexedColumns is not null
                && System.Text.RegularExpressions.Regex.Match(col, @"^(\w+)\b") is { Success: true } colName
                && indexedColumns.Contains(colName.Groups[1].Value));
        var c = col;

        c = System.Text.RegularExpressions.Regex.Replace(c, @"\bGENERATED\s+(?:ALWAYS|BY\s+DEFAULT)\s+AS\s+IDENTITY\b", "IDENTITY(1,1)", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\bbigserial\b", "bigint IDENTITY(1,1)", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\bserial\b", "int IDENTITY(1,1)", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\btimestamptz\b|\btimestamp\s+with\s+time\s+zone\b", "datetimeoffset", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\btimestamp\b|\btimestamp\s+without\s+time\s+zone\b", "datetime2", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\bjsonb?\b", "nvarchar(max)", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\btext\b", isKey ? "nvarchar(450)" : "nvarchar(max)", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\bvarchar\s*\((\d+)\)", "nvarchar($1)", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\bcharacter\s+varying\s*\((\d+)\)", "nvarchar($1)", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\bchar\s*\((\d+)\)", "nchar($1)", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\buuid\b", "uniqueidentifier", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\bnumeric\s*\((\d+\s*,\s*\d+)\)", "decimal($1)", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\bnumeric\b|\bdecimal\b", "decimal(38,10)", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\bboolean\b|\bbool\b", "bit", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\binteger\b", "int", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\bdouble\s+precision\b|\bfloat8\b", "float", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\bbytea\b", "varbinary(max)", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\bnow\s*\(\s*\)", "SYSUTCDATETIME()", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\bgen_random_uuid\s*\(\s*\)", "NEWID()", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\bDEFAULT\s+true\b", "DEFAULT 1", RO);
        c = System.Text.RegularExpressions.Regex.Replace(c, @"\bDEFAULT\s+false\b", "DEFAULT 0", RO);
        return c;
    }

    /// <summary>Splits on <paramref name="delimiter"/> at paren-depth 0, ignoring
    /// delimiters inside single-quoted string literals ('' escape handled).</summary>
    private static List<string> SplitTopLevel(string s, char delimiter)
    {
        var parts = new List<string>();
        var depth = 0;
        var inString = false;
        var start = 0;
        for (var i = 0; i < s.Length; i++)
        {
            var ch = s[i];
            if (inString)
            {
                if (ch == '\'')
                {
                    if (i + 1 < s.Length && s[i + 1] == '\'') { i++; continue; }
                    inString = false;
                }
                continue;
            }
            if (ch == '\'') inString = true;
            else if (ch == '(') depth++;
            else if (ch == ')') depth--;
            else if (ch == delimiter && depth == 0)
            {
                parts.Add(s.Substring(start, i - start));
                start = i + 1;
            }
        }
        parts.Add(s.Substring(start));
        return parts;
    }

    private static string MapPgType(string pgType) => pgType.ToLowerInvariant() switch
    {
        "json" or "jsonb" or "text" => "nvarchar(max)",
        "varchar" => "nvarchar(4000)",
        "int" or "integer" => "int",
        "bigint" => "bigint",
        "numeric" or "decimal" => "decimal(38,10)",
        "uuid" => "uniqueidentifier",
        "timestamptz" or "timestamp" => "datetimeoffset",
        "date" => "date",
        "bool" or "boolean" => "bit",
        "float8" or "float" or "real" => "float",
        _ => pgType
    };

    private static string RewriteFilteredAggregates(string s)
    {
        const string marker = "FILTER (WHERE";
        var idx = s.IndexOf(marker, StringComparison.OrdinalIgnoreCase);
        while (idx >= 0)
        {
            // walk back to the aggregate call start (COUNT(...), SUM(...) etc.)
            var open = idx + "FILTER (".Length; // position after "(WHERE"? keep WHERE inside CASE WHEN
            // find matching close paren for FILTER (
            var depth = 1;
            var j = open + "WHERE".Length;
            var contentStart = open + "WHERE".Length;
            var k = j;
            while (k < s.Length && depth > 0)
            {
                if (s[k] == '(') depth++;
                else if (s[k] == ')') depth--;
                k++;
            }
            if (depth != 0) break;
            var cond = s.Substring(contentStart, k - 1 - contentStart).Trim();
            // find aggregate token preceding FILTER
            var head = s.Substring(0, idx).TrimEnd();
            var aggMatch = System.Text.RegularExpressions.Regex.Match(head,
                @"\b(COUNT|SUM|AVG|MIN|MAX)\s*\(\s*(\*|[\w\.]+)\s*\)\s*$",
                System.Text.RegularExpressions.RegexOptions.IgnoreCase);
            if (!aggMatch.Success) break;
            var agg = aggMatch.Groups[1].Value.ToUpperInvariant();
            var arg = aggMatch.Groups[2].Value;
            string repl = agg switch
            {
                "COUNT" when arg == "*" => $"SUM(CASE WHEN {cond} THEN 1 ELSE 0 END)",
                "COUNT" => $"SUM(CASE WHEN {cond} AND {arg} IS NOT NULL THEN 1 ELSE 0 END)",
                _ => $"{agg}(CASE WHEN {cond} THEN {arg} ELSE NULL END)"
            };
            s = head.Substring(0, aggMatch.Index) + repl + s.Substring(k);
            idx = s.IndexOf(marker, StringComparison.OrdinalIgnoreCase);
        }
        return s;
    }

    /// <summary>
    /// Rewrites legacy PostgreSQL store-type annotations on entity properties to
    /// their SQL Server equivalents after model build. Only registered on the
    /// SqlServer arm of <see cref="UseKoreDb"/> — PostgreSQL models keep their
    /// original types unchanged.
    /// </summary>
    public sealed class PgLegacyTypeMapModelCustomizer
        : Microsoft.EntityFrameworkCore.Infrastructure.ModelCustomizer
    {
        private static readonly IReadOnlyDictionary<string, string> Map =
            new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
            {
                ["jsonb"] = "nvarchar(max)",
                ["json"] = "nvarchar(max)",
                ["uuid"] = "uniqueidentifier",
                ["text"] = "nvarchar(max)",
                ["citext"] = "nvarchar(450)",
                ["timestamptz"] = "datetimeoffset",
                ["timestamp with time zone"] = "datetimeoffset",
                ["timestamp"] = "datetime2",
                ["timestamp without time zone"] = "datetime2",
                ["bytea"] = "varbinary(max)",
                ["inet"] = "nvarchar(45)",
                ["cidr"] = "nvarchar(45)",
                ["macaddr"] = "nvarchar(17)",
                ["serial"] = "int",
                ["bigserial"] = "bigint",
            };

        public PgLegacyTypeMapModelCustomizer(
            Microsoft.EntityFrameworkCore.Infrastructure.ModelCustomizerDependencies dependencies)
            : base(dependencies)
        {
        }

        public override void Customize(ModelBuilder modelBuilder, DbContext context)
        {
            base.Customize(modelBuilder, context);
            foreach (var entityType in modelBuilder.Model.GetEntityTypes())
            {
                foreach (var property in entityType.GetDeclaredProperties())
                {
                    var columnType = property.GetColumnType();
                    if (string.IsNullOrWhiteSpace(columnType))
                    {
                        continue;
                    }
                    var paren = columnType.IndexOf('(');
                    var baseName = (paren < 0 ? columnType : columnType[..paren]).Trim();
                    if (Map.TryGetValue(baseName, out var sqlType))
                    {
                        property.SetColumnType(sqlType);
                    }
                }
            }
        }
    }
}
