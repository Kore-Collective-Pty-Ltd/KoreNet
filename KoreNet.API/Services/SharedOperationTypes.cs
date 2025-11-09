namespace KoreNet.API.Services;

/// <summary>
/// </summary>
public enum SecurityLevel
{
    Basic = 1,
    Advanced = 2,
    Expert = 3,
    Master = 4,
    Enterprise = 5,
    WorldExpert = 6,
    Military = 7
}

/// <summary>
/// </summary>
public class VaultOperationResult
{
    public bool Success { get; set; }
    public string Message { get; set; } = string.Empty;
    public string VaultId { get; set; } = string.Empty;
    public string OperationId { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public Dictionary<string, object> Results { get; set; } = new();
}

/// <summary>
/// </summary>
public class QuantumIntegrationResult
{
    public string IntegrationId { get; set; } = string.Empty;
    public string ModuleId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string QuantumSecurityLevel { get; set; } = string.Empty;
    public string EncryptionAlgorithm { get; set; } = string.Empty;
    public string? ErrorMessage { get; set; }
    public DateTime Timestamp { get; set; }
    public List<QuantumLayerResult> Layers { get; set; } = new();
    public bool AllLayersIntegrated { get; set; }
}

/// <summary>
/// </summary>
public class QuantumLayerResult
{
    public string LayerName { get; set; } = string.Empty;
    public int LayerLevel { get; set; }
    public bool Success { get; set; }
    public string? ErrorMessage { get; set; }
    public Dictionary<string, object> Details { get; set; } = new();
}
