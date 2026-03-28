using System.Text.Json;
using System.Text.RegularExpressions;
using KoreNet.Verification.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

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
    private readonly HttpClient _httpClient;
    private readonly ILogger<CipcClient> _logger;
    private readonly VerificationOptions _options;

    /// <summary>
    /// Known CIPC registration number formats:
    /// - yyyy/nnnnnn/nn  (e.g., 2020/118214/07)
    /// - Knnnnnnnnn       (e.g., K2020118214)
    /// </summary>
    [GeneratedRegex(@"^\d{4}/\d{5,6}/\d{2}$")]
    private static partial Regex CipcFormatRegex();

    public CipcClient(
        HttpClient httpClient,
        ILogger<CipcClient> logger,
        IOptions<VerificationOptions> options)
    {
        _httpClient = httpClient;
        _logger = logger;
        _options = options.Value;
    }

    /// <summary>
    /// Validate the format of a CIPC registration number.
    /// </summary>
    public bool IsValidFormat(string registrationNumber)
    {
        return CipcFormatRegex().IsMatch(registrationNumber);
    }

    /// <summary>
    /// Attempt to look up a company registration on the CIPC portal.
    /// Returns the raw check result. Since CIPC has no free public API,
    /// this performs an HTTP lookup against the public eServices portal
    /// and parses the response.
    /// </summary>
    public async Task<CompanyRegistrationRecord?> LookupAsync(
        string registrationNumber, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Looking up CIPC registration: {RegNumber}", registrationNumber);

            if (!IsValidFormat(registrationNumber))
            {
                _logger.LogWarning("Invalid CIPC registration format: {RegNumber}", registrationNumber);
                return null;
            }

            // CIPC public eServices portal lookup
            // The portal requires a session and does not expose a clean REST API.
            // We attempt a GET to the public company name search endpoint.
            var searchUrl = $"{_options.CipcBaseUrl}/Search.aspx";

            var request = new HttpRequestMessage(HttpMethod.Get, searchUrl);
            request.Headers.Add("User-Agent", "KoreNet-Verification/1.0");

            var response = await _httpClient.SendAsync(request, ct);

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning(
                    "CIPC portal returned {StatusCode} for {RegNumber}",
                    response.StatusCode, registrationNumber);

                // Return a record indicating the portal was queried but no data retrieved
                return CreateUnverifiedRecord(registrationNumber,
                    $"CIPC portal returned HTTP {(int)response.StatusCode}. " +
                    "Manual verification required at https://eservices.cipc.co.za");
            }

            var html = await response.Content.ReadAsStringAsync(ct);

            // Attempt to parse company data from the portal response.
            // The CIPC portal uses ASP.NET WebForms and requires form posting,
            // so a simple GET won't return company data. We return a record that
            // directs the user to verify manually or use a commercial API.
            return CreateUnverifiedRecord(registrationNumber,
                "CIPC portal requires interactive session. " +
                "For automated verification, use a commercial CIPC API provider " +
                "(e.g., Windeed, BizPortal, or apply for direct CIPC API access). " +
                $"Manual lookup: https://eservices.cipc.co.za — search for '{registrationNumber}'");
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "Network error connecting to CIPC for {RegNumber}", registrationNumber);
            return CreateUnverifiedRecord(registrationNumber,
                $"Could not connect to CIPC portal: {ex.Message}. " +
                $"Verify manually at https://eservices.cipc.co.za");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error looking up CIPC registration: {RegNumber}", registrationNumber);
            return null;
        }
    }

    /// <summary>
    /// Parse CIPC registration number components.
    /// Format: YYYY/SEQNUM/TYPE
    /// Type codes: 06 = Close Corporation, 07 = Private Company,
    ///             08 = Non-Profit, 23 = Incorporated, etc.
    /// </summary>
    public static CipcRegistrationComponents? ParseRegistrationNumber(string registrationNumber)
    {
        var match = CipcFormatRegex().Match(registrationNumber);
        if (!match.Success)
            return null;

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
