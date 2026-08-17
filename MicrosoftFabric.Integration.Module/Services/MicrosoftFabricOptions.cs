using System.ComponentModel.DataAnnotations;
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
