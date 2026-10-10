using System.ComponentModel.DataAnnotations;
using KoreNet.Common.Persistence;
using Microsoft.Data.SqlClient;
using Npgsql;

namespace MicrosoftFabric.Integration.Module.Services;

public sealed class MicrosoftFabricOptions
{
    public const string SectionName = "MicrosoftFabric";

    [Required]
    public string WorkspaceId { get; init; } = string.Empty;

    [Required]
    public string CapacityId { get; init; } = string.Empty;

    [Required]
    public string ExpectedWorkspaceName { get; init; } = string.Empty;

    [Required]
    public string LakehouseId { get; init; } = string.Empty;

    [Required]
    public string SqlEndpointId { get; init; } = string.Empty;

    [Required]
    public string SqlEndpointServer { get; init; } = string.Empty;

    [Required]
    public string WarehouseName { get; init; } = string.Empty;

    public string ApiBaseUrl { get; init; } = "https://api.fabric.microsoft.com/v1/";

    public string Scope { get; init; } = "https://api.fabric.microsoft.com/.default";

}

public sealed class MicrosoftFabricLedgerOptions
{
    public const string SectionName = "MicrosoftFabricLedger";

    [Required]
    public string ConnectionString { get; init; } = string.Empty;

    public static bool IsValidConnectionString(string value)
    {
        try
        {
            if (KoreDb.IsSqlServer(KoreDb.Provider()))
            {
                var sql = new SqlConnectionStringBuilder(value);
                var dataSource = sql.DataSource;
                if (dataSource.StartsWith("tcp:", StringComparison.OrdinalIgnoreCase))
                {
                    dataSource = dataSource[4..];
                }
                var portIndex = dataSource.IndexOf(',');
                if (portIndex >= 0)
                {
                    dataSource = dataSource[..portIndex];
                }
                return !string.IsNullOrWhiteSpace(dataSource)
                    && dataSource.EndsWith(".database.windows.net", StringComparison.OrdinalIgnoreCase)
                    && sql.Encrypt
                    && !sql.TrustServerCertificate
                    && !string.IsNullOrWhiteSpace(sql.InitialCatalog);
            }
            var connection = new NpgsqlConnectionStringBuilder(value);
            return !string.IsNullOrWhiteSpace(connection.Host)
                && connection.Host.EndsWith(".postgres.database.azure.com", StringComparison.OrdinalIgnoreCase)
                && string.Equals(connection.Database, "korenet_fabric", StringComparison.Ordinal);
        }
        catch (ArgumentException)
        {
            return false;
        }
    }
}
