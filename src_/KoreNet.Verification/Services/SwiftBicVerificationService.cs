using KoreNet.Verification.Clients;
using KoreNet.Verification.Interfaces;
using KoreNet.Verification.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.Verification.Services;

/// <summary>
/// Verifies SWIFT/BIC codes against real directory data.
/// Combines format validation, embedded known-BIC directory, and online lookups.
/// </summary>
public class SwiftBicVerificationService : ISwiftBicVerificationService
{
    private readonly SwiftBicClient _swiftBicClient;
    private readonly ILogger<SwiftBicVerificationService> _logger;

    public SwiftBicVerificationService(
        SwiftBicClient swiftBicClient,
        ILogger<SwiftBicVerificationService> logger)
    {
        _swiftBicClient = swiftBicClient;
        _logger = logger;
    }

    public async Task<RegistryCheckResult> VerifyBicCodeAsync(
        string bicCode, string? expectedInstitutionName = null, CancellationToken ct = default)
    {
        var result = new RegistryCheckResult
        {
            RegistryType = RegistryType.SwiftBic,
            RegistryName = "SWIFT/BIC Directory",
            RegistryUrl = "https://www.swift.com",
            QueryReference = bicCode
        };

        var record = await _swiftBicClient.LookupBicAsync(bicCode, ct);

        if (!record.IsValid)
        {
            result.Status = VerificationStatus.Failed;
            result.ErrorMessage = record.RawData.GetValueOrDefault("error", "Invalid BIC format");
            return result;
        }

        foreach (var (key, value) in record.RawData)
        {
            result.AdditionalData[key] = value;
        }

        if (record.IsConnectedToSwiftNetwork)
        {
            result.Status = VerificationStatus.Verified;
            result.MatchedName = record.InstitutionName;
            result.AdditionalData["country"] = record.Country ?? string.Empty;
            result.AdditionalData["country_code"] = record.CountryCode ?? string.Empty;
            result.AdditionalData["bic_type"] = record.BicType ?? string.Empty;
            result.AdditionalData["swift_connected"] = "true";

            // Check name match if expected
            if (!string.IsNullOrEmpty(expectedInstitutionName) &&
                !string.IsNullOrEmpty(record.InstitutionName))
            {
                var nameMatch = record.InstitutionName.Contains(
                    expectedInstitutionName, StringComparison.OrdinalIgnoreCase) ||
                    expectedInstitutionName.Contains(
                    record.InstitutionName, StringComparison.OrdinalIgnoreCase);

                result.AdditionalData["name_match"] = nameMatch.ToString();

                if (!nameMatch)
                {
                    result.Status = VerificationStatus.PartiallyVerified;
                    result.AdditionalData["name_discrepancy"] =
                        $"Expected '{expectedInstitutionName}', directory returned '{record.InstitutionName}'";
                }
            }
        }
        else
        {
            // Valid format but not in our known directory
            result.Status = VerificationStatus.Pending;
            result.AdditionalData["bic_type"] = record.BicType ?? string.Empty;
            result.AdditionalData["country_code"] = record.CountryCode ?? string.Empty;
            result.ErrorMessage = "BIC format is valid but institution not found in embedded directory. " +
                                  "For full verification, integrate with SWIFTRef API (https://www.swift.com/our-solutions/compliance-and-shared-services/swiftref).";
        }

        return result;
    }

    public SwiftBicRecord ParseBicCode(string bicCode)
    {
        return _swiftBicClient.ParseBicCode(bicCode);
    }

    public Task<List<SwiftBicRecord>> SearchByInstitutionNameAsync(
        string institutionName, CancellationToken ct = default)
    {
        var results = _swiftBicClient.SearchByInstitutionName(institutionName);
        return Task.FromResult(results);
    }

    public async Task<SwiftBicRecord> LookupBicAsync(string bicCode, CancellationToken ct = default)
    {
        return await _swiftBicClient.LookupBicAsync(bicCode, ct);
    }
}
