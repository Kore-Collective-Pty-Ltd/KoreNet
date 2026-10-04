using System.Data.Common;
using System.Threading;
using System.Threading.Tasks;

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
