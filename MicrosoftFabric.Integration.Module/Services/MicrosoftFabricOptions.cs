using System.ComponentModel.DataAnnotations;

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
    [RegularExpression(
        @"^[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?\.database\.windows\.net$",
        ErrorMessage = "MicrosoftFabricLedger server must be an Azure SQL Database endpoint")]
    public string Server { get; init; } = string.Empty;

    [Required]
    public string Database { get; init; } = string.Empty;

    public string SqlScope { get; init; } = "https://database.windows.net/.default";
}
