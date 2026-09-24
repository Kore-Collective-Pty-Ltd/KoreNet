using KoreNet.Verification.Clients;
using KoreNet.Verification.Interfaces;
using KoreNet.Verification.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.Verification.Services;

/// <summary>
/// Verifies company registrations against real government registries:
/// - CIPC (South Africa) for SA companies
/// - Companies House (UK) for UK companies
/// </summary>
public class CompanyRegistrationService : ICompanyRegistrationService
{
    private readonly CipcClient _cipcClient;
    private readonly CompaniesHouseClient _companiesHouseClient;
    private readonly ILogger<CompanyRegistrationService> _logger;

    public CompanyRegistrationService(
        CipcClient cipcClient,
        CompaniesHouseClient companiesHouseClient,
        ILogger<CompanyRegistrationService> logger)
    {
        _cipcClient = cipcClient;
        _companiesHouseClient = companiesHouseClient;
        _logger = logger;
    }

    public async Task<RegistryCheckResult> VerifyCipcRegistrationAsync(
        string registrationNumber, string? expectedName = null, CancellationToken ct = default)
    {
        var result = new RegistryCheckResult
        {
            RegistryType = RegistryType.CompanyRegistration,
            Jurisdiction = RegistryJurisdiction.SouthAfrica_CIPC,
            RegistryName = "Companies and Intellectual Property Commission (CIPC)",
            RegistryUrl = "https://eservices.cipc.co.za",
            QueryReference = registrationNumber
        };

        if (!_cipcClient.IsValidFormat(registrationNumber))
        {
            result.Status = VerificationStatus.Failed;
            result.ErrorMessage = $"'{registrationNumber}' is not a valid CIPC registration number format. " +
                                  "Expected formats: YYYY/NNNNNN/NN (e.g., 2020/118214/07) or Knnnnnnnnn (e.g., K2020118214)";
            return result;
        }

        var components = CipcClient.ParseRegistrationNumber(registrationNumber);
        if (components != null)
        {
            result.AdditionalData["registration_year"] = components.Year;
            result.AdditionalData["entity_type_code"] = components.TypeCode;
            result.AdditionalData["entity_type"] = components.TypeDescription;
        }

        var record = await _cipcClient.LookupAsync(registrationNumber, ct);

        if (record == null)
        {
            result.Status = VerificationStatus.Error;
            result.ErrorMessage = "Failed to query CIPC registry.";
            return result;
        }

        // CIPC does not have a free public API, so we provide format validation
        // and guidance for manual/commercial verification.
        result.Status = VerificationStatus.Pending;
        result.MatchedRegistrationNumber = registrationNumber;
        result.ErrorMessage = record.RawData.GetValueOrDefault("verification_note",
            "Automated CIPC verification requires commercial API access. " +
            "Manual verification available at https://eservices.cipc.co.za");

        foreach (var (key, value) in record.RawData)
        {
            result.AdditionalData[key] = value;
        }

        result.AdditionalData["format_valid"] = "true";
        result.AdditionalData["manual_verification_url"] = "https://eservices.cipc.co.za";

        return result;
    }

    public async Task<RegistryCheckResult> VerifyCompaniesHouseRegistrationAsync(
        string companyNumber, string? expectedName = null, CancellationToken ct = default)
    {
        var result = new RegistryCheckResult
        {
            RegistryType = RegistryType.CompanyRegistration,
            Jurisdiction = RegistryJurisdiction.UnitedKingdom_CompaniesHouse,
            RegistryName = "UK Companies House",
            RegistryUrl = "https://find-and-update.company-information.service.gov.uk",
            QueryReference = companyNumber
        };

        var record = await _companiesHouseClient.GetCompanyAsync(companyNumber, ct);

        if (record == null)
        {
            // null means HTTP 404 — company genuinely not found
            result.Status = VerificationStatus.NotFound;
            result.ErrorMessage = $"Company number '{companyNumber}' not found in Companies House registry.";
            result.AdditionalData["public_lookup_url"] =
                $"https://find-and-update.company-information.service.gov.uk/company/{companyNumber}";
            return result;
        }

        // Check if the record indicates an API error (non-404 failure)
        if (record.RawData.TryGetValue("error", out var isError) && isError == "true")
        {
            result.Status = VerificationStatus.Error;
            result.ErrorMessage = record.RawData.GetValueOrDefault("error_message",
                "Companies House API request failed.") +
                " Verify that a valid CompaniesHouseApiKey is configured.";
            result.AdditionalData["public_lookup_url"] =
                $"https://find-and-update.company-information.service.gov.uk/company/{companyNumber}";
            if (record.RawData.TryGetValue("status_code", out var statusCode))
                result.AdditionalData["http_status_code"] = statusCode;
            return result;
        }

        result.Status = VerificationStatus.Verified;
        result.MatchedName = record.CompanyName;
        result.MatchedRegistrationNumber = record.RegistrationNumber;
        result.MatchedStatus = record.Status;
        result.MatchedAddress = record.RegisteredAddress;

        result.AdditionalData["company_type"] = record.CompanyType ?? "unknown";
        result.AdditionalData["registration_date"] = record.RegistrationDate ?? "unknown";
        result.AdditionalData["is_active"] = record.IsActive.ToString();
        result.AdditionalData["public_lookup_url"] =
            $"https://find-and-update.company-information.service.gov.uk/company/{companyNumber}";

        // Check name match if expected name was provided
        if (!string.IsNullOrEmpty(expectedName) && !string.IsNullOrEmpty(record.CompanyName))
        {
            var nameMatch = record.CompanyName.Contains(expectedName, StringComparison.OrdinalIgnoreCase) ||
                            expectedName.Contains(record.CompanyName, StringComparison.OrdinalIgnoreCase);
            result.AdditionalData["name_match"] = nameMatch.ToString();

            if (!nameMatch)
            {
                result.Status = VerificationStatus.PartiallyVerified;
                result.AdditionalData["name_discrepancy"] =
                    $"Expected '{expectedName}', registry returned '{record.CompanyName}'";
            }
        }

        // Fetch directors
        var directors = await _companiesHouseClient.GetOfficersAsync(companyNumber, ct);
        if (directors.Count > 0)
        {
            result.AdditionalData["directors_count"] = directors.Count.ToString();
            var activeDirectors = directors.Where(d => d.IsActive).Select(d => d.Name).ToList();
            if (activeDirectors.Count > 0)
                result.AdditionalData["active_directors"] = string.Join("; ", activeDirectors);
        }

        return result;
    }

    public async Task<List<CompanyRegistrationRecord>> SearchCompaniesHouseAsync(
        string companyName, CancellationToken ct = default)
    {
        return await _companiesHouseClient.SearchAsync(companyName, ct: ct);
    }

    public async Task<RegistryCheckResult> VerifyRegistrationAsync(
        string registrationNumber, string? jurisdiction = null, string? expectedName = null,
        CancellationToken ct = default)
    {
        // Auto-detect jurisdiction from registration number format
        var detectedJurisdiction = DetectJurisdiction(registrationNumber, jurisdiction);

        return detectedJurisdiction switch
        {
            RegistryJurisdiction.SouthAfrica_CIPC =>
                await VerifyCipcRegistrationAsync(registrationNumber, expectedName, ct),
            RegistryJurisdiction.UnitedKingdom_CompaniesHouse =>
                await VerifyCompaniesHouseRegistrationAsync(registrationNumber, expectedName, ct),
            _ => new RegistryCheckResult
            {
                RegistryType = RegistryType.CompanyRegistration,
                Jurisdiction = RegistryJurisdiction.Unknown,
                Status = VerificationStatus.Error,
                QueryReference = registrationNumber,
                ErrorMessage = $"Could not determine registry jurisdiction for registration number '{registrationNumber}'. " +
                               $"Supported jurisdictions: South Africa (CIPC), United Kingdom (Companies House). " +
                               $"Pass jurisdiction explicitly (e.g., 'South Africa', 'United Kingdom')."
            }
        };
    }

    private static RegistryJurisdiction DetectJurisdiction(string registrationNumber, string? jurisdiction)
    {
        // Check explicit jurisdiction first
        if (!string.IsNullOrEmpty(jurisdiction))
        {
            var j = jurisdiction.Trim().ToLowerInvariant();
            if (j.Contains("south africa") || j == "sa" || j.Contains("cipc") || j == "za")
                return RegistryJurisdiction.SouthAfrica_CIPC;
            if (j.Contains("united kingdom") || j == "uk" || j == "gb" ||
                j.Contains("companies house") || j.Contains("england"))
                return RegistryJurisdiction.UnitedKingdom_CompaniesHouse;
        }

        // Auto-detect from format
        // CIPC slash format: YYYY/NNNNNN/NN
        if (System.Text.RegularExpressions.Regex.IsMatch(registrationNumber, @"^\d{4}/\d{5,6}/\d{2}$"))
            return RegistryJurisdiction.SouthAfrica_CIPC;

        // CIPC K-format: Knnnnnnnnn (e.g., K2020118214)
        if (System.Text.RegularExpressions.Regex.IsMatch(registrationNumber, @"^K\d{10}$",
                System.Text.RegularExpressions.RegexOptions.IgnoreCase))
            return RegistryJurisdiction.SouthAfrica_CIPC;

        // Companies House format: 8 digits or 2 letters + 6 digits
        if (System.Text.RegularExpressions.Regex.IsMatch(registrationNumber, @"^\d{8}$") ||
            System.Text.RegularExpressions.Regex.IsMatch(registrationNumber, @"^[A-Z]{2}\d{6}$",
                System.Text.RegularExpressions.RegexOptions.IgnoreCase))
            return RegistryJurisdiction.UnitedKingdom_CompaniesHouse;

        return RegistryJurisdiction.Unknown;
    }
}
