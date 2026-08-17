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

    public string SqlScope { get; init; } = "https://database.windows.net/.default";
}
