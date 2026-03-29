using System.Text;
using System.Text.Json;
using KoreNet.Verification.Interfaces;
using KoreNet.Verification.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.Verification.Services;

/// <summary>
/// Unified verification layer that checks all KoreNet entities against real external registries
/// and produces a consolidated verification report showing what is verified vs. unverified.
/// </summary>
public class EntityVerificationService : IEntityVerificationService
{
    private readonly ICompanyRegistrationService _companyRegistrationService;
    private readonly ISwiftBicVerificationService _swiftBicService;
    private readonly ILogger<EntityVerificationService> _logger;

    public EntityVerificationService(
        ICompanyRegistrationService companyRegistrationService,
        ISwiftBicVerificationService swiftBicService,
        ILogger<EntityVerificationService> logger)
    {
        _companyRegistrationService = companyRegistrationService;
        _swiftBicService = swiftBicService;
        _logger = logger;
    }

    public async Task<EntityVerificationReport> VerifyEntityAsync(
        EntityToVerify entity, CancellationToken ct = default)
    {
        _logger.LogInformation("Verifying entity: {EntityName}", entity.EntityName);

        var report = new EntityVerificationReport
        {
            EntityName = entity.EntityName,
            LegalName = entity.LegalName
        };

        // 1. Company Registration Verification
        if (!string.IsNullOrEmpty(entity.RegistrationNumber))
        {
            var regCheck = await _companyRegistrationService.VerifyRegistrationAsync(
                entity.RegistrationNumber, entity.Jurisdiction, entity.LegalName ?? entity.EntityName, ct);
            report.RegistryChecks.Add(regCheck);
        }
        else
        {
            report.Warnings.Add("No registration number provided — company registration cannot be verified.");
        }

        // 2. SWIFT/BIC Verification
        if (!string.IsNullOrEmpty(entity.SwiftBic))
        {
            var bicCheck = await _swiftBicService.VerifyBicCodeAsync(
                entity.SwiftBic, entity.EntityName, ct);
            report.RegistryChecks.Add(bicCheck);
        }

        // 3. Check for claimed attributes that cannot be verified
        CheckUnverifiableClaims(entity, report);

        // Compute summary
        report.TotalChecks = report.RegistryChecks.Count;
        report.PassedChecks = report.RegistryChecks.Count(c =>
            c.Status == VerificationStatus.Verified || c.Status == VerificationStatus.PartiallyVerified);
        report.FailedChecks = report.RegistryChecks.Count(c =>
            c.Status == VerificationStatus.Failed || c.Status == VerificationStatus.NotFound || c.Status == VerificationStatus.Error);
        report.PendingChecks = report.RegistryChecks.Count(c =>
            c.Status == VerificationStatus.Pending);

        // Determine overall status
        report.OverallStatus = DetermineOverallStatus(report);

        return report;
    }

    public async Task<VerificationSummaryReport> VerifyAllEntitiesAsync(
        IEnumerable<EntityToVerify> entities, CancellationToken ct = default)
    {
        var summary = new VerificationSummaryReport();

        foreach (var entity in entities)
        {
            var entityReport = await VerifyEntityAsync(entity, ct);
            summary.EntityReports.Add(entityReport);
        }

        summary.TotalEntities = summary.EntityReports.Count;
        summary.VerifiedEntities = summary.EntityReports.Count(r =>
            r.OverallStatus == VerificationStatus.Verified);
        summary.PartiallyVerifiedEntities = summary.EntityReports.Count(r =>
            r.OverallStatus == VerificationStatus.PartiallyVerified);
        summary.UnverifiedEntities = summary.EntityReports.Count(r =>
            r.OverallStatus == VerificationStatus.Unverified ||
            r.OverallStatus == VerificationStatus.Pending);
        summary.FailedEntities = summary.EntityReports.Count(r =>
            r.OverallStatus == VerificationStatus.Failed ||
            r.OverallStatus == VerificationStatus.Error ||
            r.OverallStatus == VerificationStatus.NotFound);

        // Add global warnings
        if (summary.FailedEntities > 0)
            summary.GlobalWarnings.Add(
                $"{summary.FailedEntities} entities failed verification against external registries.");
        if (summary.UnverifiedEntities > 0)
            summary.GlobalWarnings.Add(
                $"{summary.UnverifiedEntities} entities could not be verified (missing data or registry unavailable).");

        return summary;
    }

    public async Task<VerificationSummaryReport> VerifyBankingLicenseEntitiesAsync(
        string licensesDirectoryPath, CancellationToken ct = default)
    {
        _logger.LogInformation("Loading entities from banking license directory: {Path}", licensesDirectoryPath);

        var entities = new List<EntityToVerify>();

        if (!Directory.Exists(licensesDirectoryPath))
        {
            _logger.LogWarning("Directory not found: {Path}", licensesDirectoryPath);
            return new VerificationSummaryReport
            {
                GlobalWarnings = { $"License directory not found: {licensesDirectoryPath}" }
            };
        }

        foreach (var jsonFile in Directory.GetFiles(licensesDirectoryPath, "*.json"))
        {
            var fileName = Path.GetFileName(jsonFile);
            if (fileName.StartsWith("ISSUANCE_SUMMARY", StringComparison.OrdinalIgnoreCase))
                continue;

            try
            {
                var json = await File.ReadAllTextAsync(jsonFile, ct);
                using var doc = JsonDocument.Parse(json);
                var root = doc.RootElement;

                var entity = new EntityToVerify
                {
                    EntityName = GetString(root, "entity_name") ?? Path.GetFileNameWithoutExtension(jsonFile),
                    LegalName = GetString(root, "entity_legal_name"),
                    RegistrationNumber = GetString(root, "registration_number"),
                    Jurisdiction = GetString(root, "registration_jurisdiction"),
                    EntityType = GetString(root, "entity_type"),
                    RegisteredAddress = GetString(root, "registered_address")
                };

                // Extract SWIFT/BIC if present
                var bic = GetString(root, "sarb_bic") ?? GetString(root, "swift_bic") ?? GetString(root, "bic_code");
                if (!string.IsNullOrEmpty(bic))
                    entity.SwiftBic = bic;

                // Store claimed attributes for discrepancy tracking
                var claimedCapital = GetString(root, "actual_capital_zar");
                if (!string.IsNullOrEmpty(claimedCapital))
                    entity.ClaimedAttributes["claimed_capital_zar"] = claimedCapital;

                var status = GetString(root, "status");
                if (!string.IsNullOrEmpty(status))
                    entity.ClaimedAttributes["claimed_license_status"] = status;

                var licenseId = GetString(root, "license_id");
                if (!string.IsNullOrEmpty(licenseId))
                    entity.ClaimedAttributes["claimed_license_id"] = licenseId;

                var sarbRef = GetString(root, "sarb_approval_reference");
                if (!string.IsNullOrEmpty(sarbRef))
                    entity.ClaimedAttributes["claimed_sarb_reference"] = sarbRef;

                entities.Add(entity);
            }
            catch (OperationCanceledException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to parse license file: {File}", jsonFile);
            }
        }

        _logger.LogInformation("Loaded {Count} entities from license files", entities.Count);

        return await VerifyAllEntitiesAsync(entities, ct);
    }

    public string GenerateTextReport(VerificationSummaryReport report)
    {
        var sb = new StringBuilder();

        sb.AppendLine("================================================================================");
        sb.AppendLine("           KORENET ENTITY VERIFICATION REPORT");
        sb.AppendLine($"           Generated: {report.GeneratedAtUtc:yyyy-MM-dd HH:mm:ss} UTC");
        sb.AppendLine("================================================================================");
        sb.AppendLine();

        // Summary
        sb.AppendLine("SUMMARY");
        sb.AppendLine("--------------------------------------------------------------------------------");
        sb.AppendLine($"  Total Entities:              {report.TotalEntities}");
        sb.AppendLine($"  Verified:                    {report.VerifiedEntities}");
        sb.AppendLine($"  Partially Verified:          {report.PartiallyVerifiedEntities}");
        sb.AppendLine($"  Unverified / Pending:        {report.UnverifiedEntities}");
        sb.AppendLine($"  Failed:                      {report.FailedEntities}");
        sb.AppendLine();

        if (report.GlobalWarnings.Count > 0)
        {
            sb.AppendLine("GLOBAL WARNINGS:");
            foreach (var warning in report.GlobalWarnings)
                sb.AppendLine($"  ! {warning}");
            sb.AppendLine();
        }

        // Per-entity reports
        foreach (var entity in report.EntityReports)
        {
            sb.AppendLine("================================================================================");
            sb.AppendLine($"  ENTITY: {entity.EntityName}");
            if (!string.IsNullOrEmpty(entity.LegalName) && entity.LegalName != entity.EntityName)
                sb.AppendLine($"  Legal Name: {entity.LegalName}");
            sb.AppendLine($"  Overall Status: {entity.OverallStatus}");
            sb.AppendLine($"  Checks: {entity.PassedChecks} passed / {entity.FailedChecks} failed / {entity.PendingChecks} pending (of {entity.TotalChecks})");
            sb.AppendLine("--------------------------------------------------------------------------------");

            foreach (var check in entity.RegistryChecks)
            {
                var statusIcon = check.Status switch
                {
                    VerificationStatus.Verified => "[VERIFIED]",
                    VerificationStatus.PartiallyVerified => "[PARTIAL] ",
                    VerificationStatus.Pending => "[PENDING] ",
                    VerificationStatus.Failed => "[FAILED]  ",
                    VerificationStatus.NotFound => "[NOT FOUND]",
                    VerificationStatus.Error => "[ERROR]   ",
                    _ => "[UNKNOWN] "
                };

                sb.AppendLine();
                sb.AppendLine($"  {statusIcon} {check.RegistryName} ({check.RegistryType})");
                sb.AppendLine($"    Query: {check.QueryReference}");

                if (!string.IsNullOrEmpty(check.MatchedName))
                    sb.AppendLine($"    Registry Name: {check.MatchedName}");
                if (!string.IsNullOrEmpty(check.MatchedRegistrationNumber))
                    sb.AppendLine($"    Registry Reg#: {check.MatchedRegistrationNumber}");
                if (!string.IsNullOrEmpty(check.MatchedStatus))
                    sb.AppendLine($"    Registry Status: {check.MatchedStatus}");
                if (!string.IsNullOrEmpty(check.MatchedAddress))
                    sb.AppendLine($"    Registry Address: {check.MatchedAddress}");
                if (!string.IsNullOrEmpty(check.ErrorMessage))
                    sb.AppendLine($"    Note: {check.ErrorMessage}");

                foreach (var (key, value) in check.AdditionalData)
                {
                    if (key != "source" && !key.Contains("url"))
                        sb.AppendLine($"    {key}: {value}");
                }

                if (check.AdditionalData.TryGetValue("public_lookup_url", out var url))
                    sb.AppendLine($"    Verify: {url}");
                if (check.AdditionalData.TryGetValue("manual_verification_url", out var manualUrl) &&
                    manualUrl != url)
                    sb.AppendLine($"    Manual: {manualUrl}");
            }

            if (entity.Warnings.Count > 0)
            {
                sb.AppendLine();
                sb.AppendLine("  Warnings:");
                foreach (var warning in entity.Warnings)
                    sb.AppendLine($"    ! {warning}");
            }

            if (entity.Discrepancies.Count > 0)
            {
                sb.AppendLine();
                sb.AppendLine("  Discrepancies:");
                foreach (var disc in entity.Discrepancies)
                    sb.AppendLine($"    X {disc}");
            }

            sb.AppendLine();
        }

        sb.AppendLine("================================================================================");
        sb.AppendLine("  HOW TO IMPROVE VERIFICATION:");
        sb.AppendLine("--------------------------------------------------------------------------------");
        sb.AppendLine("  1. CIPC (South Africa): Apply for CIPC API access or use a commercial");
        sb.AppendLine("     provider (Windeed, BizPortal) for automated SA company lookups.");
        sb.AppendLine("  2. Companies House (UK): Get a free API key at");
        sb.AppendLine("     https://developer.company-information.service.gov.uk/");
        sb.AppendLine("  3. SWIFT/BIC: For full BIC directory access, subscribe to SWIFTRef at");
        sb.AppendLine("     https://www.swift.com/our-solutions/compliance-and-shared-services/swiftref");
        sb.AppendLine("  4. Banking Licenses: Verify SARB licenses at");
        sb.AppendLine("     https://www.resbank.co.za/en/home/what-we-do/Prudentialregulation/");
        sb.AppendLine("     list-of-registered-banks-and-representative-offices");
        sb.AppendLine("================================================================================");

        return sb.ToString();
    }

    private static void CheckUnverifiableClaims(EntityToVerify entity, EntityVerificationReport report)
    {
        // Flag entity types that cannot be self-created
        var entityType = entity.EntityType?.ToUpperInvariant() ?? string.Empty;

        if (entityType.Contains("CENTRAL_BANK"))
        {
            report.Warnings.Add(
                "Entity claims to be a Central Bank. Central banks are established by " +
                "national legislation and cannot be self-declared. Verify through the " +
                "relevant country's government gazette or central bank directory.");
            report.Discrepancies.Add("CENTRAL_BANK entity type requires sovereign government establishment.");
        }

        if (entityType.Contains("FINANCIAL_REGULATORY_AUTHORITY"))
        {
            report.Warnings.Add(
                "Entity claims to be a Financial Regulatory Authority. Regulatory authorities " +
                "are established by national legislation. Verify through the relevant " +
                "country's official government registry.");
            report.Discrepancies.Add("FINANCIAL_REGULATORY_AUTHORITY entity type requires legislative establishment.");
        }

        if (entityType.Contains("SOVEREIGN"))
        {
            report.Warnings.Add(
                "Entity claims sovereign status. Sovereignty requires international " +
                "recognition by other states and/or admission to international bodies " +
                "(e.g., UN General Assembly). This cannot be verified through a company registry.");
            report.Discrepancies.Add("Sovereign status claims require international diplomatic recognition.");
        }

        // Flag SARB references
        if (entity.ClaimedAttributes.ContainsKey("claimed_sarb_reference"))
        {
            report.Warnings.Add(
                $"Entity claims SARB approval reference: {entity.ClaimedAttributes["claimed_sarb_reference"]}. " +
                "Verify this reference directly with SARB Prudential Authority. " +
                "SARB publishes registered banks at: https://www.resbank.co.za/en/home/what-we-do/Prudentialregulation/list-of-registered-banks-and-representative-offices");
        }

        // Flag unrealistic capital claims
        if (entity.ClaimedAttributes.TryGetValue("claimed_capital_zar", out var capitalStr) &&
            decimal.TryParse(capitalStr, out var capital))
        {
            if (capital > 100_000_000_000m) // > R100 billion
            {
                report.Warnings.Add(
                    $"Entity claims ZAR {capital:N0} in capital. For reference, the largest SA bank " +
                    "(Standard Bank) has total assets of ~ZAR 3 trillion. Verify capital claims " +
                    "through audited financial statements.");
            }
        }

        // Flag registration numbers that don't match real formats
        if (!string.IsNullOrEmpty(entity.RegistrationNumber))
        {
            var regNum = entity.RegistrationNumber;
            // Check if it looks like a fabricated format (e.g., "2026/BL/KORENET/003")
            if (regNum.Contains("/BL/") || regNum.Contains("/CBL/") || regNum.Contains("/FRA/"))
            {
                report.Discrepancies.Add(
                    $"Registration number '{regNum}' uses a non-standard format. " +
                    "South African CIPC numbers follow YYYY/NNNNNN/NN format. " +
                    "UK Companies House numbers are 8 digits or 2 letters + 6 digits.");
            }
        }
    }

    private static VerificationStatus DetermineOverallStatus(EntityVerificationReport report)
    {
        if (report.TotalChecks == 0)
        {
            // No checks could be performed
            return report.Discrepancies.Count > 0
                ? VerificationStatus.Failed
                : VerificationStatus.Unverified;
        }

        if (report.PassedChecks == report.TotalChecks && report.Discrepancies.Count == 0)
        {
            var allFullyVerified = report.RegistryChecks.All(c => c.Status == VerificationStatus.Verified);
            return allFullyVerified ? VerificationStatus.Verified : VerificationStatus.PartiallyVerified;
        }

        if (report.PassedChecks > 0)
            return VerificationStatus.PartiallyVerified;

        if (report.FailedChecks > 0)
            return VerificationStatus.Failed;

        return VerificationStatus.Pending;
    }

    private static string? GetString(JsonElement element, string propertyName)
    {
        if (element.TryGetProperty(propertyName, out var prop))
        {
            return prop.ValueKind switch
            {
                JsonValueKind.String => prop.GetString(),
                JsonValueKind.Number => prop.GetRawText(),
                _ => null
            };
        }
        return null;
    }
}
