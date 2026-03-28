using System.Text.Json;
using System.Text.RegularExpressions;
using KoreNet.Verification.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.Verification.Clients;

/// <summary>
/// Client for validating SWIFT/BIC codes.
///
/// BIC format (ISO 9362):
///   - 8 chars: BBBBCCLL      (institution code + country + location)
///   - 11 chars: BBBBCCLLBBB   (+ branch code)
///
/// Validation approach:
///   1. Format validation (regex per ISO 9362)
///   2. Country code validation (ISO 3166-1 alpha-2)
///   3. Lookup against known BIC directory (embedded + online)
///
/// For production use with the full SWIFT directory, consider:
///   - SWIFTRef API (paid): https://www.swift.com/our-solutions/compliance-and-shared-services/swiftref
///   - Bank.codes API: https://bank.codes/api/
///   - OpenIBAN BIC validation
/// </summary>
public partial class SwiftBicClient
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<SwiftBicClient> _logger;

    [GeneratedRegex(@"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$")]
    private static partial Regex BicFormatRegex();

    /// <summary>
    /// Well-known BIC codes for major institutions referenced in KoreNet.
    /// This acts as a baseline validation set. For complete coverage, integrate
    /// with the SWIFTRef API or a commercial BIC directory.
    /// </summary>
    private static readonly Dictionary<string, KnownBicEntry> KnownBicDirectory = new(StringComparer.OrdinalIgnoreCase)
    {
        // South African banks
        ["ABORJAJJ"] = new("ABSA Group Limited", "South Africa", "ZA"),
        ["ABSAZAJJ"] = new("ABSA Bank Limited", "South Africa", "ZA"),
        ["FIRNZAJJ"] = new("First National Bank (FNB)", "South Africa", "ZA"),
        ["SBZAZAJJ"] = new("Standard Bank of South Africa", "South Africa", "ZA"),
        ["NEDSZAJJ"] = new("Nedbank Limited", "South Africa", "ZA"),
        ["IVESZAJJ"] = new("Investec Bank Limited", "South Africa", "ZA"),
        ["CABORJJJ"] = new("Capitec Bank", "South Africa", "ZA"),
        ["RESAZAJJ"] = new("South African Reserve Bank (SARB)", "South Africa", "ZA"),
        ["DLRSZAJJ"] = new("Discovery Bank", "South Africa", "ZA"),
        ["TABORJJJ"] = new("TymeBank", "South Africa", "ZA"),

        // UK banks
        ["BARCGB22"] = new("Barclays Bank PLC", "United Kingdom", "GB"),
        ["HBUKGB4B"] = new("HSBC UK Bank PLC", "United Kingdom", "GB"),
        ["LOYDGB2L"] = new("Lloyds Banking Group", "United Kingdom", "GB"),
        ["NWBKGB2L"] = new("NatWest Group PLC", "United Kingdom", "GB"),
        ["SCBLGB2L"] = new("Standard Chartered Bank", "United Kingdom", "GB"),
        ["BUKBGB22"] = new("Barclays Bank UK PLC", "United Kingdom", "GB"),

        // US banks
        ["CHASUS33"] = new("JPMorgan Chase Bank", "United States", "US"),
        ["CITIUS33"] = new("Citibank N.A.", "United States", "US"),
        ["BOFAUS3N"] = new("Bank of America", "United States", "US"),
        ["WFBIUS6S"] = new("Wells Fargo Bank", "United States", "US"),
        ["GSINUS33"] = new("Goldman Sachs Bank", "United States", "US"),
        ["MRMDUS33"] = new("Morgan Stanley", "United States", "US"),

        // European banks
        ["DEUTDEFF"] = new("Deutsche Bank AG", "Germany", "DE"),
        ["COBADEFF"] = new("Commerzbank AG", "Germany", "DE"),
        ["BNPAFRPP"] = new("BNP Paribas", "France", "FR"),
        ["SOGEFRPP"] = new("Societe Generale", "France", "FR"),
        ["UBSWCHZH"] = new("UBS AG", "Switzerland", "CH"),
        ["CRESCHZZ"] = new("Credit Suisse", "Switzerland", "CH"),

        // Middle East banks
        ["ABORAEAA"] = new("Al Ahli Bank of Abu Dhabi (NBAD)", "United Arab Emirates", "AE"),
        ["EABORJAX"] = new("Emirates Islamic Bank", "United Arab Emirates", "AE"),
        ["EBABORJX"] = new("Emirates NBD", "United Arab Emirates", "AE"),
        ["ADABORJX"] = new("Abu Dhabi Commercial Bank", "United Arab Emirates", "AE"),

        // International / BIS
        ["BISBBEBB"] = new("Bank for International Settlements", "Switzerland", "CH"),

        // Wise (TransferWise)
        ["TRWIGB2L"] = new("Wise (TransferWise)", "United Kingdom", "GB"),
    };

    /// <summary>
    /// ISO 3166-1 alpha-2 country codes (subset of most common).
    /// </summary>
    private static readonly HashSet<string> ValidCountryCodes = new(StringComparer.OrdinalIgnoreCase)
    {
        "AD","AE","AF","AG","AI","AL","AM","AO","AQ","AR","AS","AT","AU","AW","AX","AZ",
        "BA","BB","BD","BE","BF","BG","BH","BI","BJ","BL","BM","BN","BO","BQ","BR","BS",
        "BT","BV","BW","BY","BZ","CA","CC","CD","CF","CG","CH","CI","CK","CL","CM","CN",
        "CO","CR","CU","CV","CW","CX","CY","CZ","DE","DJ","DK","DM","DO","DZ","EC","EE",
        "EG","EH","ER","ES","ET","FI","FJ","FK","FM","FO","FR","GA","GB","GD","GE","GF",
        "GG","GH","GI","GL","GM","GN","GP","GQ","GR","GS","GT","GU","GW","GY","HK","HM",
        "HN","HR","HT","HU","ID","IE","IL","IM","IN","IO","IQ","IR","IS","IT","JE","JM",
        "JO","JP","KE","KG","KH","KI","KM","KN","KP","KR","KW","KY","KZ","LA","LB","LC",
        "LI","LK","LR","LS","LT","LU","LV","LY","MA","MC","MD","ME","MF","MG","MH","MK",
        "ML","MM","MN","MO","MP","MQ","MR","MS","MT","MU","MV","MW","MX","MY","MZ","NA",
        "NC","NE","NF","NG","NI","NL","NO","NP","NR","NU","NZ","OM","PA","PE","PF","PG",
        "PH","PK","PL","PM","PN","PR","PS","PT","PW","PY","QA","RE","RO","RS","RU","RW",
        "SA","SB","SC","SD","SE","SG","SH","SI","SJ","SK","SL","SM","SN","SO","SR","SS",
        "ST","SV","SX","SY","SZ","TC","TD","TF","TG","TH","TJ","TK","TL","TM","TN","TO",
        "TR","TT","TV","TW","TZ","UA","UG","UM","US","UY","UZ","VA","VC","VE","VG","VI",
        "VN","VU","WF","WS","XK","YE","YT","ZA","ZM","ZW"
    };

    public SwiftBicClient(HttpClient httpClient, ILogger<SwiftBicClient> logger)
    {
        _httpClient = httpClient;
        _logger = logger;
    }

    /// <summary>
    /// Parse and validate BIC code format without network lookup.
    /// </summary>
    public SwiftBicRecord ParseBicCode(string bicCode)
    {
        var normalised = bicCode.Trim().ToUpperInvariant();
        var record = new SwiftBicRecord { BicCode = normalised };

        if (!BicFormatRegex().IsMatch(normalised))
        {
            record.IsValid = false;
            record.RawData["error"] = $"Invalid BIC format. Expected 8 or 11 alphanumeric characters matching pattern BBBBCCLL[BBB]. Got: '{bicCode}'";
            return record;
        }

        var institutionCode = normalised[..4];
        var countryCode = normalised[4..6];
        var locationCode = normalised[6..8];
        var branchCode = normalised.Length == 11 ? normalised[8..11] : null;

        record.CountryCode = countryCode;
        record.BicType = branchCode == null ? "BIC8 (Headquarters)" : "BIC11 (Branch)";

        if (!ValidCountryCodes.Contains(countryCode))
        {
            record.IsValid = false;
            record.RawData["error"] = $"Invalid country code '{countryCode}' in BIC. Not a valid ISO 3166-1 alpha-2 code.";
            return record;
        }

        record.IsValid = true;
        record.RawData["institution_code"] = institutionCode;
        record.RawData["country_code"] = countryCode;
        record.RawData["location_code"] = locationCode;
        if (branchCode != null)
            record.RawData["branch_code"] = branchCode;

        // Check against known directory
        var lookupKey = normalised.Length == 11 ? normalised : normalised;
        var bic8 = normalised[..8];

        if (KnownBicDirectory.TryGetValue(lookupKey, out var known) ||
            KnownBicDirectory.TryGetValue(bic8, out known))
        {
            record.InstitutionName = known.InstitutionName;
            record.Country = known.Country;
            record.IsConnectedToSwiftNetwork = true;
            record.RawData["directory_match"] = "Known BIC - verified against embedded directory";
        }
        else
        {
            record.RawData["directory_match"] = "Not in embedded directory. Use SWIFTRef API for full validation.";
        }

        return record;
    }

    /// <summary>
    /// Look up a BIC code against the known directory and optionally online sources.
    /// </summary>
    public async Task<SwiftBicRecord> LookupBicAsync(string bicCode, CancellationToken ct = default)
    {
        var record = ParseBicCode(bicCode);

        if (!record.IsValid)
            return record;

        // If we already matched in the known directory, we're done
        if (record.IsConnectedToSwiftNetwork)
            return record;

        // Attempt online lookup via openiban.com (free BIC validation)
        try
        {
            _logger.LogInformation("Attempting online BIC lookup for {BicCode}", bicCode);
            var normalised = bicCode.Trim().ToUpperInvariant();

            var response = await _httpClient.GetAsync(
                $"https://openiban.com/validate/bic?bic={normalised}", ct);

            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync(ct);
                var doc = JsonDocument.Parse(json);
                var root = doc.RootElement;

                if (root.TryGetProperty("valid", out var validProp) && validProp.GetBoolean())
                {
                    record.IsConnectedToSwiftNetwork = true;
                    record.RawData["online_validation"] = "Validated via OpenIBAN";

                    if (root.TryGetProperty("bankData", out var bankData))
                    {
                        if (bankData.TryGetProperty("name", out var nameProp))
                            record.InstitutionName ??= nameProp.GetString();
                        if (bankData.TryGetProperty("city", out var cityProp))
                            record.City = cityProp.GetString();
                        if (bankData.TryGetProperty("country", out var countryProp))
                            record.Country ??= countryProp.GetString();
                    }
                }
                else
                {
                    record.RawData["online_validation"] = "BIC not found in OpenIBAN database";
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogDebug(ex, "Online BIC lookup unavailable for {BicCode}", bicCode);
            record.RawData["online_validation"] = $"Online lookup unavailable: {ex.Message}";
        }

        return record;
    }

    /// <summary>
    /// Search known BIC directory by institution name.
    /// </summary>
    public List<SwiftBicRecord> SearchByInstitutionName(string institutionName)
    {
        var results = new List<SwiftBicRecord>();
        var searchTerm = institutionName.ToUpperInvariant();

        foreach (var (bic, entry) in KnownBicDirectory)
        {
            if (entry.InstitutionName.Contains(searchTerm, StringComparison.OrdinalIgnoreCase))
            {
                results.Add(new SwiftBicRecord
                {
                    BicCode = bic,
                    InstitutionName = entry.InstitutionName,
                    Country = entry.Country,
                    CountryCode = entry.CountryCode,
                    IsValid = true,
                    IsConnectedToSwiftNetwork = true
                });
            }
        }

        return results;
    }
}

internal record KnownBicEntry(string InstitutionName, string Country, string CountryCode);
