using KoreNet.Verification.Models;

namespace KoreNet.Verification.Interfaces;

/// <summary>
/// Service for verifying company registrations against real government registries.
/// Supports CIPC (South Africa) and Companies House (United Kingdom).
/// </summary>
public interface ICompanyRegistrationService
{
    /// <summary>
    /// Look up a South African company by CIPC registration number.
    /// </summary>
    Task<RegistryCheckResult> VerifyCipcRegistrationAsync(
        string registrationNumber, string? expectedName = null, CancellationToken ct = default);

    /// <summary>
    /// Look up a UK company by Companies House company number.
    /// </summary>
    Task<RegistryCheckResult> VerifyCompaniesHouseRegistrationAsync(
        string companyNumber, string? expectedName = null, CancellationToken ct = default);

    /// <summary>
    /// Search Companies House by company name.
    /// </summary>
    Task<List<CompanyRegistrationRecord>> SearchCompaniesHouseAsync(
        string companyName, CancellationToken ct = default);

    /// <summary>
    /// Auto-detect jurisdiction from registration number format and verify accordingly.
    /// </summary>
    Task<RegistryCheckResult> VerifyRegistrationAsync(
        string registrationNumber, string? jurisdiction = null, string? expectedName = null,
        CancellationToken ct = default);
}

/// <summary>
/// Service for verifying SWIFT/BIC codes against real SWIFT directory data.
/// </summary>
public interface ISwiftBicVerificationService
{
    /// <summary>
    /// Validate a SWIFT/BIC code format and look up the institution.
    /// </summary>
    Task<RegistryCheckResult> VerifyBicCodeAsync(
        string bicCode, string? expectedInstitutionName = null, CancellationToken ct = default);

    /// <summary>
    /// Parse and validate the structure of a BIC code (format-only, no network lookup).
    /// </summary>
    SwiftBicRecord ParseBicCode(string bicCode);

    /// <summary>
    /// Search for BIC codes by institution name.
    /// </summary>
    Task<List<SwiftBicRecord>> SearchByInstitutionNameAsync(
        string institutionName, CancellationToken ct = default);

    /// <summary>
    /// Check whether a BIC code is a known, real SWIFT-connected institution.
    /// Uses the SWIFT public directory and known BIC registries.
    /// </summary>
    Task<SwiftBicRecord> LookupBicAsync(string bicCode, CancellationToken ct = default);
}

/// <summary>
/// Unified verification layer that checks all entities against all relevant registries
/// and produces a consolidated verification report.
/// </summary>
public interface IEntityVerificationService
{
    /// <summary>
    /// Verify a single entity against all applicable registries.
    /// </summary>
    Task<EntityVerificationReport> VerifyEntityAsync(
        EntityToVerify entity, CancellationToken ct = default);

    /// <summary>
    /// Verify multiple entities and produce a summary report.
    /// </summary>
    Task<VerificationSummaryReport> VerifyAllEntitiesAsync(
        IEnumerable<EntityToVerify> entities, CancellationToken ct = default);

    /// <summary>
    /// Load entities from the existing banking license JSON files and verify them.
    /// </summary>
    Task<VerificationSummaryReport> VerifyBankingLicenseEntitiesAsync(
        string licensesDirectoryPath, CancellationToken ct = default);

    /// <summary>
    /// Produce a human-readable verification report.
    /// </summary>
    string GenerateTextReport(VerificationSummaryReport report);
}
