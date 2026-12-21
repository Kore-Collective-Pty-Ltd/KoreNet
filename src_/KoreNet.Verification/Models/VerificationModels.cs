namespace KoreNet.Verification.Models;

/// <summary>
/// Overall verification status for an entity across all registries.
/// </summary>
public enum VerificationStatus
{
    Unverified,
    Pending,
    Verified,
    PartiallyVerified,
    Failed,
    NotFound,
    Error
}

/// <summary>
/// The type of registry being checked.
/// </summary>
public enum RegistryType
{
    CompanyRegistration,
    SwiftBic,
    BankingLicense,
    SovereignRecognition
}

/// <summary>
/// Jurisdiction of the company registry.
/// </summary>
public enum RegistryJurisdiction
{
    SouthAfrica_CIPC,
    UnitedKingdom_CompaniesHouse,
    Unknown
}

/// <summary>
/// Result of a single registry verification check.
/// </summary>
public class RegistryCheckResult
{
    public RegistryType RegistryType { get; set; }
    public RegistryJurisdiction Jurisdiction { get; set; }
    public VerificationStatus Status { get; set; }
    public string RegistryName { get; set; } = string.Empty;
    public string RegistryUrl { get; set; } = string.Empty;
    public string QueryReference { get; set; } = string.Empty;
    public string? MatchedName { get; set; }
    public string? MatchedRegistrationNumber { get; set; }
    public string? MatchedStatus { get; set; }
    public string? MatchedAddress { get; set; }
    public Dictionary<string, string> AdditionalData { get; set; } = new();
    public string? ErrorMessage { get; set; }
    public DateTime CheckedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Company registration data returned from a registry.
/// </summary>
public class CompanyRegistrationRecord
{
    public string RegistrationNumber { get; set; } = string.Empty;
    public string CompanyName { get; set; } = string.Empty;
    public string? CompanyType { get; set; }
    public string? Status { get; set; }
    public string? RegistrationDate { get; set; }
    public string? RegisteredAddress { get; set; }
    public string? Country { get; set; }
    public string? Jurisdiction { get; set; }
    public List<CompanyDirector> Directors { get; set; } = new();
    public Dictionary<string, string> RawData { get; set; } = new();
    public bool IsActive { get; set; }
}

/// <summary>
/// Director information from a company registry.
/// </summary>
public class CompanyDirector
{
    public string Name { get; set; } = string.Empty;
    public string? Role { get; set; }
    public string? AppointedDate { get; set; }
    public string? ResignedDate { get; set; }
    public bool IsActive { get; set; } = true;
}

/// <summary>
/// SWIFT/BIC code validation result.
/// </summary>
public class SwiftBicRecord
{
    public string BicCode { get; set; } = string.Empty;
    public string? InstitutionName { get; set; }
    public string? BranchName { get; set; }
    public string? City { get; set; }
    public string? Country { get; set; }
    public string? CountryCode { get; set; }
    public bool IsValid { get; set; }
    public bool IsConnectedToSwiftNetwork { get; set; }
    public string? BicType { get; set; }
    public Dictionary<string, string> RawData { get; set; } = new();
}

/// <summary>
/// An entity to be verified against external registries.
/// </summary>
public class EntityToVerify
{
    public string EntityName { get; set; } = string.Empty;
    public string? LegalName { get; set; }
    public string? RegistrationNumber { get; set; }
    public string? Jurisdiction { get; set; }
    public string? SwiftBic { get; set; }
    public string? RegisteredAddress { get; set; }
    public string? EntityType { get; set; }
    public Dictionary<string, string> ClaimedAttributes { get; set; } = new();
}

/// <summary>
/// Full verification report for a single entity.
/// </summary>
public class EntityVerificationReport
{
    public string EntityName { get; set; } = string.Empty;
    public string? LegalName { get; set; }
    public VerificationStatus OverallStatus { get; set; } = VerificationStatus.Unverified;
    public List<RegistryCheckResult> RegistryChecks { get; set; } = new();
    public int TotalChecks { get; set; }
    public int PassedChecks { get; set; }
    public int FailedChecks { get; set; }
    public int PendingChecks { get; set; }
    public List<string> Warnings { get; set; } = new();
    public List<string> Discrepancies { get; set; } = new();
    public DateTime GeneratedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Full verification report across all entities.
/// </summary>
public class VerificationSummaryReport
{
    public List<EntityVerificationReport> EntityReports { get; set; } = new();
    public int TotalEntities { get; set; }
    public int VerifiedEntities { get; set; }
    public int PartiallyVerifiedEntities { get; set; }
    public int UnverifiedEntities { get; set; }
    public int FailedEntities { get; set; }
    public List<string> GlobalWarnings { get; set; } = new();
    public DateTime GeneratedAtUtc { get; set; } = DateTime.UtcNow;
    public string ReportVersion { get; set; } = "1.0.0";
}

/// <summary>
/// Configuration for the verification services.
/// </summary>
public class VerificationOptions
{
    public const string SectionName = "KoreNet:Verification";

    /// <summary>
    /// UK Companies House API key. Get one at https://developer.company-information.service.gov.uk/
    /// </summary>
    public string? CompaniesHouseApiKey { get; set; }

    /// <summary>
    /// Base URL for Companies House API.
    /// </summary>
    public string CompaniesHouseBaseUrl { get; set; } = "https://api.company-information.service.gov.uk";

    /// <summary>
    /// Base URL for CIPC (South Africa) web lookups.
    /// </summary>
    public string CipcBaseUrl { get; set; } = "https://eservices.cipc.co.za";

    /// <summary>
    /// Timeout in seconds for external API calls.
    /// </summary>
    public int TimeoutSeconds { get; set; } = 30;

    /// <summary>
    /// Whether to cache verification results.
    /// </summary>
    public bool EnableCaching { get; set; } = true;

    /// <summary>
    /// Cache duration in minutes.
    /// </summary>
    public int CacheDurationMinutes { get; set; } = 60;
}
