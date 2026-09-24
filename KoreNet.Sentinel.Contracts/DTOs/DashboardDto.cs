using System.Text.Json.Serialization;
using KoreNet.Sentinel.Contracts.Enums;

namespace KoreNet.Sentinel.Contracts.DTOs;

/// <summary>
/// Dashboard row with dynamic properties.
/// </summary>
public sealed class DashboardRowDto
{
    [JsonExtensionData]
    public Dictionary<string, object?> Properties { get; set; } = new();
}

/// <summary>
/// Dashboard view response with pagination.
/// </summary>
public sealed class DashboardViewResponseDto
{
    [JsonPropertyName("viewName")]
    public string ViewName { get; set; } = string.Empty;

    [JsonPropertyName("page")]
    public int Page { get; set; }

    [JsonPropertyName("pageSize")]
    public int PageSize { get; set; }

    [JsonPropertyName("total")]
    public int Total { get; set; }

    [JsonPropertyName("rows")]
    public List<DashboardRowDto> Rows { get; set; } = new();
}

/// <summary>
/// Export request for dashboard views.
/// </summary>
public sealed class ExportRequestDto
{
    [JsonPropertyName("format")]
    public ExportFormat Format { get; set; }

    [JsonPropertyName("filters")]
    public Dictionary<string, object>? Filters { get; set; }
}

/// <summary>
/// Export response with signed URL and hash.
/// </summary>
public sealed class ExportResponseDto
{
    [JsonPropertyName("export_id")]
    public string ExportId { get; set; } = string.Empty;

    [JsonPropertyName("viewName")]
    public string ViewName { get; set; } = string.Empty;

    [JsonPropertyName("format")]
    public ExportFormat Format { get; set; }

    [JsonPropertyName("uri")]
    public string Uri { get; set; } = string.Empty;

    [JsonPropertyName("sha256")]
    public string Sha256 { get; set; } = string.Empty;
}
