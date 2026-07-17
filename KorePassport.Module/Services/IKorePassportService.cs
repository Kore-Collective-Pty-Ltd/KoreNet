namespace KorePassport.Module.Services;

public interface IKorePassportService
{
    Task<HealthStatus> GetHealthAsync();
    Task<PassportCreationResult> CreatePassportAsync(PassportRequest request);
    Task<PassportValidationResult> ValidatePassportAsync(string passportId, string jwtToken);
    Task<PassportEnrichmentResult> EnrichPassportAsync(string jwtToken, Dictionary<string, string> headers);
}

public record HealthStatus(bool IsHealthy, string Version, DateTime Timestamp);

public record PassportRequest(
    string KoreId,
    string EntityType,
    string EntityName,
    List<string> Roles,
    int ClearanceLevel
);

public record PassportCreationResult
{
    public bool Success { get; init; }
    public string Message { get; init; } = string.Empty;
    public string PassportId { get; init; } = string.Empty;
    public string KoreId { get; init; } = string.Empty;
    public string JwtToken { get; init; } = string.Empty;
    public DateTime ExpiresAt { get; init; }
    public int ClearanceLevel { get; init; }
    public List<string> Roles { get; init; } = new();
    public Dictionary<string, decimal> TransactionLimits { get; init; } = new();
    public List<string> AllowedRails { get; init; } = new();
}

public record PassportValidationResult
{
    public bool IsValid { get; init; }
    public string Message { get; init; } = string.Empty;
    public string PassportId { get; init; } = string.Empty;
    public string KoreId { get; init; } = string.Empty;
    public string EntityName { get; init; } = string.Empty;
    public int ClearanceLevel { get; init; }
    public DateTime ExpiresAt { get; init; }
    public Dictionary<string, string> ValidationDetails { get; init; } = new();
}

public record PassportEnrichmentResult
{
    public bool Success { get; init; }
    public string Message { get; init; } = string.Empty;
    public string PassportId { get; init; } = string.Empty;
    public bool HasMtls { get; init; }
    public bool HasLick { get; init; }
    public string DeviceId { get; init; } = string.Empty;
    public string IpAddress { get; init; } = string.Empty;
}
