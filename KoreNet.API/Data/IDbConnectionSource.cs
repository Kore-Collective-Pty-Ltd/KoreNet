using System.Data.Common;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.Common.Persistence;
using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Data;

/// <summary>
/// Provider-neutral connection factory for direct-ADO call sites that used to
/// open <c>NpgsqlConnection</c> against the managed store. The concrete
/// implementation is selected by the <c>KORENET_DB_PROVIDER</c>/<c>DbProvider</c>
/// configuration (postgresql | sqlserver) so the same code paths run on the
/// Azure SQL system-of-record after the provider flip.
/// </summary>
public interface IDbConnectionSource
{
    /// <summary>True when the configured provider is SQL Server (Azure SQL).</summary>
    bool IsSqlServer { get; }

    /// <summary>
    /// Opens a connection on the configured provider's driver. When
    /// <paramref name="connectionStringOverride"/> is supplied the returned
    /// connection targets that string (still on the configured provider's
    /// driver) — for call sites that resolve their own store-specific strings.
    /// </summary>
    Task<DbConnection> OpenConnectionAsync(string? connectionStringOverride = null, CancellationToken cancellationToken = default);

    /// <summary>
    /// Creates an unopened connection on the configured provider's driver —
    /// for Dapper call sites that open lazily.
    /// </summary>
    DbConnection CreateConnection(string? connectionStringOverride = null);
}

/// <summary>
/// Default provider-neutral implementation, resolved through
/// <see cref="KoreDb"/>. SQL Server (Azure SQL) is the authoritative default;
/// PostgreSQL is only reached when the provider is explicitly selected as the
/// legacy arm (KoreDb:Provider / FabricDb:Provider / DbProvider or the provider
/// environment variables). The supplied connection string is expected to be
/// already resolved and managed-service-policy validated by the caller; use
/// <see cref="Resolve"/> for a fully configuration-driven path.
/// </summary>
public sealed class KoreDbConnectionSource : IDbConnectionSource
{
    private readonly string _provider;
    private readonly string _connectionString;

    public KoreDbConnectionSource(string connectionString, IConfiguration? configuration = null)
    {
        if (string.IsNullOrWhiteSpace(connectionString))
            throw new ArgumentException("connection string must be non-empty", nameof(connectionString));
        _provider = KoreDb.Provider(configuration);
        _connectionString = connectionString;
    }

    public bool IsSqlServer => KoreDb.IsSqlServer(_provider);

    /// <summary>
    /// Fully configuration-driven resolution for call sites that do not
    /// already hold a validated connection string: the SqlServer arm resolves
    /// through <see cref="KoreDb.ResolveConnectionString"/>
    /// (KORENET_SQL_CONNECTION_STRING / ConnectionStrings:FabricSqlDb); the
    /// PostgreSQL legacy arm uses <paramref name="pgConnectionString"/> or the
    /// configured PostgreSQL chain. Fails closed when nothing resolves.
    /// </summary>
    public static KoreDbConnectionSource Resolve(
        IConfiguration configuration, string? csName = null, string? pgConnectionString = null)
    {
        var provider = KoreDb.Provider(configuration);
        var cs = KoreDb.IsSqlServer(provider)
            ? KoreDb.ResolveConnectionString(configuration, csName, provider)
            : pgConnectionString ?? KoreDb.ResolveConnectionString(configuration, csName, provider);
        if (string.IsNullOrWhiteSpace(cs))
            throw new InvalidOperationException(
                $"[IDbConnectionSource] No connection string resolvable for provider '{provider}'. " +
                "SqlServer: set KORENET_SQL_CONNECTION_STRING or ConnectionStrings:FabricSqlDb. " +
                $"PostgreSQL (legacy): pass an explicit connection string or ConnectionStrings:{csName ?? "FabricDb"}.");
        return new KoreDbConnectionSource(cs, configuration);
    }

    public async Task<DbConnection> OpenConnectionAsync(string? connectionStringOverride = null, CancellationToken cancellationToken = default)
        => await KoreDb.OpenAsync(connectionStringOverride ?? _connectionString, _provider, cancellationToken);

    public DbConnection CreateConnection(string? connectionStringOverride = null)
        => KoreDb.Create(connectionStringOverride ?? _connectionString, _provider);
}

/// <summary>PostgreSQL implementation (legacy estate / korenet_crm).</summary>
public sealed class NpgsqlConnectionSource : IDbConnectionSource
{
    private readonly Npgsql.NpgsqlDataSource _dataSource;

    public bool IsSqlServer => false;

    public NpgsqlConnectionSource(string connectionString)
    {
        _dataSource = Npgsql.NpgsqlDataSource.Create(connectionString);
    }

    public async Task<DbConnection> OpenConnectionAsync(string? connectionStringOverride = null, CancellationToken cancellationToken = default)
    {
        if (connectionStringOverride is not null)
        {
            var conn = new Npgsql.NpgsqlConnection(connectionStringOverride);
            await conn.OpenAsync(cancellationToken);
            return conn;
        }
        return await _dataSource.OpenConnectionAsync(cancellationToken);
    }

    public DbConnection CreateConnection(string? connectionStringOverride = null)
        => new Npgsql.NpgsqlConnection(connectionStringOverride ?? _dataSource.ConnectionString);
}

/// <summary>Azure SQL implementation (KoreNetProd system-of-record).</summary>
public sealed class SqlConnectionSource : IDbConnectionSource
{
    private readonly string _connectionString;

    public bool IsSqlServer => true;

    public SqlConnectionSource(string connectionString)
    {
        _connectionString = connectionString;
    }

    public async Task<DbConnection> OpenConnectionAsync(string? connectionStringOverride = null, CancellationToken cancellationToken = default)
    {
        var conn = new Microsoft.Data.SqlClient.SqlConnection(connectionStringOverride ?? _connectionString);
        await conn.OpenAsync(cancellationToken);
        return conn;
    }

    public DbConnection CreateConnection(string? connectionStringOverride = null)
        => new Microsoft.Data.SqlClient.SqlConnection(connectionStringOverride ?? _connectionString);
}
