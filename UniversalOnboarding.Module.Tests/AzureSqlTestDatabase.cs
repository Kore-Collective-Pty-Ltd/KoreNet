using Microsoft.Data.SqlClient;
using System.Text.RegularExpressions;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// Disposable Azure SQL (Basic) database for real-SQL regressions. Entra token
/// auth only (Active Directory Default: az login locally, Workload Identity
/// in-cluster). Replaces the former SQL Server LocalDB fixtures.
/// </summary>
public sealed class AzureSqlTestDatabase : IAsyncDisposable
{
    public const string ServerVariable = "KORENET_SQL_TEST_SERVER";
    private const string DefaultServer = "korenet-sql-san-prod.database.windows.net";
    private static readonly Regex TestDbName = new("^KoreNet[A-Za-z]*Test_[0-9a-fA-F]{8,32}$", RegexOptions.Compiled);

    public string Name { get; }
    public string ConnectionString { get; }
    private readonly string _master;

    private AzureSqlTestDatabase(string server, string name)
    {
        Name = name;
        ConnectionString = Build(server, name);
        _master = Build(server, "master");
    }

    public static bool IsConfigured =>
        !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable(ServerVariable)) ||
        Environment.GetEnvironmentVariable("KORENET_RUN_AZURE_SQL_TESTS") == "true";

    public static async Task<AzureSqlTestDatabase> CreateAsync(string prefix)
    {
        var server = Environment.GetEnvironmentVariable(ServerVariable);
        if (string.IsNullOrWhiteSpace(server)) server = DefaultServer;
        if (!server.EndsWith(".database.windows.net", StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException($"{ServerVariable} must be an Azure SQL FQDN.");
        var name = $"{prefix}_{Guid.NewGuid():N}";
        if (!TestDbName.IsMatch(name))
            throw new InvalidOperationException($"'{name}' is not a disposable test database name.");

        var db = new AzureSqlTestDatabase(server, name);
        await using (var master = new SqlConnection(db._master))
        {
            await master.OpenAsync();
            await using var cmd = master.CreateCommand();
            cmd.CommandText = $"CREATE DATABASE [{name}] (EDITION = 'Basic', SERVICE_OBJECTIVE = 'Basic', MAXSIZE = 100 MB)";
            cmd.CommandTimeout = 120;
            await cmd.ExecuteNonQueryAsync();
        }
        // Azure provisions asynchronously; wait until the database accepts connections.
        var deadline = DateTime.UtcNow.AddMinutes(5);
        while (true)
        {
            try
            {
                await using var probe = new SqlConnection(db.ConnectionString);
                await probe.OpenAsync();
                return db;
            }
            catch (SqlException) when (DateTime.UtcNow < deadline)
            {
                await Task.Delay(TimeSpan.FromSeconds(5));
            }
        }
    }

    public async ValueTask DisposeAsync()
    {
        SqlConnection.ClearAllPools();
        await using var master = new SqlConnection(_master);
        await master.OpenAsync();
        await using var cmd = master.CreateCommand();
        cmd.CommandText = $"DROP DATABASE IF EXISTS [{Name}]";
        cmd.CommandTimeout = 120;
        for (var attempt = 0; ; attempt++)
        {
            try { await cmd.ExecuteNonQueryAsync(); return; }
            catch (SqlException) when (attempt < 11) { await Task.Delay(TimeSpan.FromSeconds(5)); }
        }
    }

    private static string Build(string server, string database) => new SqlConnectionStringBuilder
    {
        DataSource = $"tcp:{server},1433",
        InitialCatalog = database,
        Authentication = SqlAuthenticationMethod.ActiveDirectoryDefault,
        Encrypt = SqlConnectionEncryptOption.Mandatory,
        TrustServerCertificate = false,
        ConnectTimeout = 30,
    }.ConnectionString;
}

/// <summary>Runs only when an Azure SQL test server is configured.</summary>
public sealed class AzureSqlFactAttribute : FactAttribute
{
    public AzureSqlFactAttribute()
    {
        if (!AzureSqlTestDatabase.IsConfigured)
            Skip = $"Set {AzureSqlTestDatabase.ServerVariable} (or KORENET_RUN_AZURE_SQL_TESTS=true) to run the Azure SQL regression.";
    }
}
