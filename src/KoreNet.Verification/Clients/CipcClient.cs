using System.Text.RegularExpressions;
using KoreNet.Verification.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.Verification.Clients;

/// <summary>
/// Client for verifying South African company registrations against the CIPC
/// (Companies and Intellectual Property Commission) registry.
///
/// CIPC does not provide a free public REST API. This client uses the publicly
/// accessible CIPC eServices web portal to perform lookups.
///
/// For production use, consider applying for CIPC API access:
/// https://eservices.cipc.co.za/
///
/// Alternatively, third-party providers like Windeed, Pty Checker, or
/// BizPortal offer commercial APIs for CIPC data.
/// </summary>
public partial class CipcClient
{
    private readonly ILogger<CipcClient> _logger;

    /// <summary>
    /// Known CIPC registration number formats:
    /// - yyyy/nnnnnn/nn  (e.g., 2020/118214/07)
    /// - Knnnnnnnnn       (e.g., K2020118214)
    /// </summary>
    [GeneratedRegex(@"^\d{4}/\d{5,6}/\d{2}$")]
    private static partial Regex CipcSlashFormatRegex();

    [GeneratedRegex(@"^K\d{10}$", RegexOptions.IgnoreCase)]
    private static partial Regex CipcKFormatRegex();

    public CipcClient(
        HttpClient httpClient,
        ILogger<CipcClient> logger)
    {
        // HttpClient reserved for future use when CIPC API access is obtained
        _ = httpClient;
        _logger = logger;
    }

    /// <summary>
    /// Validate the format of a CIPC registration number.
    /// </summary>
    public bool IsValidFormat(string registrationNumber)
    {
        return CipcSlashFormatRegex().IsMatch(registrationNumber) ||
               CipcKFormatRegex().IsMatch(registrationNumber);
    }

    /// <summary>
    /// Look up a company registration against the CIPC registry.
    /// CIPC does not provide a free public REST API — the portal requires an
    /// interactive ASP.NET WebForms session. This method performs format validation
    /// and returns a record directing the user to verify manually or via a
    /// commercial API provider.
    /// </summary>
    public Task<CompanyRegistrationRecord?> LookupAsync(
        string registrationNumber, CancellationToken ct = default)
    {
        _logger.LogInformation("Looking up CIPC registration: {RegNumber}", registrationNumber);

        if (!IsValidFormat(registrationNumber))
        {
            _logger.LogWarning("Invalid CIPC registration format: {RegNumber}", registrationNumber);
            return Task.FromResult<CompanyRegistrationRecord?>(null);
        }

        var record = CreateUnverifiedRecord(registrationNumber,
            "CIPC does not provide a free public API. " +
            "For automated verification, use a commercial CIPC API provider " +
            "(e.g., Windeed, BizPortal, or apply for direct CIPC API access). " +
            $"Manual lookup: https://eservices.cipc.co.za — search for '{registrationNumber}'");

        return Task.FromResult<CompanyRegistrationRecord?>(record);
    }

    /// <summary>
    /// Parse CIPC registration number components.
    /// Format: YYYY/SEQNUM/TYPE
    /// Type codes: 06 = Close Corporation, 07 = Private Company,
    ///             08 = Non-Profit, 23 = Incorporated, etc.
    /// </summary>
    public static CipcRegistrationComponents? ParseRegistrationNumber(string registrationNumber)
    {
        // Try slash format: YYYY/NNNNNN/NN
        if (CipcSlashFormatRegex().IsMatch(registrationNumber))
        {
            var parts = registrationNumber.Split('/');
            if (parts.Length != 3)
                return null;

            return new CipcRegistrationComponents
            {
                Year = parts[0],
                SequenceNumber = parts[1],
                TypeCode = parts[2],
                TypeDescription = parts[2] switch
            {
                "06" => "Close Corporation",
                "07" => "Private Company (Pty) Ltd",
                "08" => "Non-Profit Company (NPC)",
                "09" => "Personal Liability Company (Inc)",
                "10" => "State Owned Company (SOC)",
                "23" => "Incorporated Company",
                "24" => "External Company",
                "30" => "Public Company (Ltd)",
                _ => $"Unknown type ({parts[2]})"
            }
        };
        }

        // Try K-format: Knnnnnnnnn (e.g., K2020118214)
        if (CipcKFormatRegex().IsMatch(registrationNumber))
        {
            return new CipcRegistrationComponents
            {
                Year = registrationNumber[1..5],
                SequenceNumber = registrationNumber[5..],
                TypeCode = string.Empty,
                TypeDescription = "K-format (type code not embedded)"
            };
        }

        return null;
    }

    private static CompanyRegistrationRecord CreateUnverifiedRecord(
        string registrationNumber, string note)
    {
        var components = ParseRegistrationNumber(registrationNumber);

        var record = new CompanyRegistrationRecord
        {
            RegistrationNumber = registrationNumber,
            CompanyName = string.Empty,
            Country = "South Africa",
            Jurisdiction = "CIPC",
            CompanyType = components?.TypeDescription,
            IsActive = false
        };

        record.RawData["source"] = "CIPC eServices Portal";
        record.RawData["verification_note"] = note;
        record.RawData["manual_lookup_url"] = "https://eservices.cipc.co.za";

        if (components != null)
        {
            record.RawData["registration_year"] = components.Year;
            record.RawData["entity_type_code"] = components.TypeCode;
            record.RawData["entity_type"] = components.TypeDescription;
        }

        return record;
    }
}

/// <summary>
/// Parsed components of a CIPC registration number.
/// </summary>
public class CipcRegistrationComponents
{
    public string Year { get; set; } = string.Empty;
    public string SequenceNumber { get; set; } = string.Empty;
    public string TypeCode { get; set; } = string.Empty;
    public string TypeDescription { get; set; } = string.Empty;
}
