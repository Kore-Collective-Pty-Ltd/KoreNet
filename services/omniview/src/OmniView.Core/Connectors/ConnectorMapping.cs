namespace OmniView.Core.Connectors;

/// <summary>
/// Configuration mapping for a bank/core system connector.
/// </summary>
public sealed class ConnectorMapping
{
    /// <summary>
    /// Bank name to match against VisibilityRecord.BankName.
    /// </summary>
    public string BankName { get; set; } = string.Empty;

    /// <summary>
    /// HTTP endpoint to call for visibility repair.
    /// Supports placeholders: {vaultId}, {koreId}, {uetr}, {amount}, {currency}.
    /// </summary>
    public string Endpoint { get; set; } = string.Empty;

    /// <summary>
    /// Environment variable name containing the auth token/header value.
    /// </summary>
    public string? AuthHeaderEnv { get; set; }

    /// <summary>
    /// HTTP method to use (default: POST).
    /// </summary>
    public string HttpMethod { get; set; } = "POST";

    /// <summary>
    /// Optional custom headers as key-value pairs.
    /// </summary>
    public Dictionary<string, string>? CustomHeaders { get; set; }
}

/// <summary>
/// Root configuration for visibility connectors.
/// </summary>
public sealed class VisibilityConnectorsConfig
{
    public const string SectionName = "VisibilityConnectors";

    /// <summary>
    /// List of bank/core system mappings.
    /// </summary>
    public List<ConnectorMapping> Mappings { get; set; } = new();
}
